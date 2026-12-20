"""One-shot, certificate-pinned HTTPS inventory for a standalone ESXi host."""
import hashlib
import socket
import ssl
import re
from fastapi import Request
from starlette.concurrency import run_in_threadpool
from backend.cisco import target
from backend.sync import merge_host
import json


class HostIdentityError(Exception):
    pass


class CertificateContext(ssl.SSLContext):
    def wrap_socket(self, *args, **kwargs):
        sock = super().wrap_socket(*args, **kwargs)
        digest = hashlib.sha256(sock.getpeercert(binary_form=True)).hexdigest()
        if self.expected and digest != self.expected:
            sock.close()
            raise HostIdentityError()
        self.observed = digest
        return sock


def context(expected):
    ctx = CertificateContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    ctx.expected = expected
    return ctx


def probe(ip):
    ctx = context(None)
    with socket.create_connection((ip,443), timeout=8) as sock:
        with ctx.wrap_socket(sock,server_hostname=ip):
            return ctx.observed


def percentage(value, capacity):
    if value is None or value < 0 or not capacity or capacity <= 0:
        return None
    return round(100 * value / capacity, 1)


def snapshot_info(item, props):
    if any(field.path.startswith('snapshot') for field in (item.missingSet or [])):
        return None
    pending = list(props.get('snapshot.rootSnapshotList') or [])
    dates = []
    while pending:
        snap = pending.pop()
        dates.append(snap.createTime)
        pending.extend(snap.childSnapshotList or [])
    return {'count':len(dates), 'oldest':min(dates).isoformat() if dates else None}


def read_inventory(content):
    from pyVmomi import vim, vmodl
    collector = vmodl.query.PropertyCollector
    view = content.viewManager.CreateContainerView(content.rootFolder,[vim.HostSystem,vim.VirtualMachine,vim.Datastore],True)
    fields = {
        vim.HostSystem:['name','summary.hardware','summary.quickStats','summary.config.product.fullName'],
        vim.VirtualMachine:['name','summary.config','summary.runtime.powerState','summary.guest.ipAddress','snapshot.rootSnapshotList'],
        vim.Datastore:['name','summary.capacity','summary.freeSpace','summary.accessible'],
    }
    traversal = collector.TraversalSpec(name='items',type=vim.view.ContainerView,path='view',skip=False)
    spec = collector.FilterSpec(
        objectSet=[collector.ObjectSpec(obj=view,skip=True,selectSet=[traversal])],
        propSet=[collector.PropertySpec(type=kind,pathSet=paths,all=False) for kind,paths in fields.items()])
    try:
        objects = content.propertyCollector.RetrieveContents([spec])
    finally:
        view.Destroy()
    hosts, machines, stores = [], [], []
    for item in objects:
        props = {p.name:p.val for p in (item.propSet or [])}
        if isinstance(item.obj,vim.HostSystem):
            hw = props.get('summary.hardware')
            if not hw:
                raise HostIdentityError()
            stats = props.get('summary.quickStats')
            cpu_pct = percentage(getattr(stats,'overallCpuUsage',None),(hw.cpuMhz or 0)*(hw.numCpuCores or 0))
            ram_pct = percentage(getattr(stats,'overallMemoryUsage',None),(hw.memorySize or 0)/2**20)
            hosts.append(dict(cpuPct=cpu_pct,ramPct=ram_pct,uuid=(hw.uuid or '').lower(), hostname=props.get('name',''),
                model=' '.join(filter(None,[hw.vendor,hw.model])),
                cpu=f'{hw.numCpuCores} cores · {hw.cpuModel}' if hw.numCpuCores else '',
                ram=str(round(hw.memorySize/2**30,1)) if hw.memorySize else '',
                version=props.get('summary.config.product.fullName','')))
        elif isinstance(item.obj,vim.Datastore):
            accessible = props.get('summary.accessible')
            capacity = props.get('summary.capacity') if accessible else None
            free = props.get('summary.freeSpace') if accessible else None
            if free is not None and (not capacity or free < 0 or free > capacity):
                free = None
            stores.append(dict(name=props.get('name') or '—',accessible=accessible,
                capacity=capacity,free=free,freePct=percentage(free,capacity)))
        elif isinstance(item.obj,vim.VirtualMachine):
            config = props.get('summary.config')
            if getattr(config,'template',False):
                continue
            machines.append(dict(snapshots=snapshot_info(item,props),name=props.get('name') or '', uuid=(getattr(config,'instanceUuid',None) or getattr(config,'uuid',None) or '').lower(),
                cpu=getattr(config,'numCpu',None), ram=getattr(config,'memorySizeMB',None),
                power=str(props.get('summary.runtime.powerState') or ''), os=getattr(config,'guestFullName',''),
                ip=props.get('summary.guest.ipAddress')))
    if len(hosts)!=1:
        raise HostIdentityError()
    storage = sum(store['capacity'] or 0 for store in stores)
    return dict(hosts[0],vms=machines,datastores=stores,storage=f'{storage/2**30:.1f} GiB' if storage else '')


def collect(ip, username, password, expected):
    from pyVmomi import vim, SoapStubAdapter
    stub = SoapStubAdapter(host=ip,port=443,path='/sdk',sslContext=context(expected),httpConnectionTimeout=15)
    session = None
    try:
        content = vim.ServiceInstance('ServiceInstance',stub).RetrieveContent()
        if content.about.apiType != 'HostAgent':
            raise HostIdentityError()
        content.sessionManager.Login(username,password,None)
        session = content.sessionManager
        return read_inventory(content)
    finally:
        try:
            if session:
                session.Logout()
        finally:
            stub.DropConnections()


def install_routes(app,current,fail):
    from backend.store import audit, db, mutation_lock
    @app.post('/api/companies/{company}/hosts/{id}/esxi/{action}')
    async def sync(company:str,id:str,action:str,request:Request):
        user = current(request,'write',company)
        if 'vault' not in user['permissions']:
            fail()
        if action not in ('certificate','sync'):
            fail(404)
        with db() as conn:
            record = conn.execute("SELECT data FROM records WHERE kind='hosts' AND company_id=? AND id=?",(company,id)).fetchone()
        if not record:
            fail(404)
        host = json.loads(record[0])
        if 'esx' not in host.get('platform','').lower():
            fail(422,'پلتفرم هاست باید ESXi باشد / Select ESXi')
        try:
            ip,_ = target(host.get('ip',''),443)
        except ValueError:
            fail(422,'آدرس مدیریت هاست معتبر نیست / Invalid management IP')
        saved = host.get('_sync',{}).get('fingerprint')
        if action=='certificate':
            try:
                fingerprint = await run_in_threadpool(probe,ip)
            except Exception:
                fail(422,'دسترسی HTTPS به هاست برقرار نشد / Check VPN and TCP 443')
            return dict(fingerprint=fingerprint,trusted=saved==fingerprint,changed=bool(saved and saved!=fingerprint),ip=ip)
        body = await request.json()
        expected = body.get('fingerprint','')
        username,password = body.get('username'),body.get('password')
        if not all(isinstance(value,str) and 0<len(value)<=256 for value in (username,password,expected)) or not re.fullmatch('[a-f0-9]{64}',expected):
            fail(422,'Check credentials and fingerprint')
        if saved and saved!=expected:
            fail(409,'گواهی تغییر کرده است / Certificate changed')
        try:
            inventory = await run_in_threadpool(collect,ip,username,password,expected)
        except HostIdentityError:
            fail(409,'هویت یا نوع هاست تأیید نشد / Verify ESXi identity, certificate and host visibility')
        except Exception:
            fail(422,'دریافت ناموفق بود. دسترسی خواندن، رمز و API هاست را بررسی کنید / Check ESXi login, read permission and API availability')
        # The ESXi session ran without the write lock; re-check the host before merging.
        async with mutation_lock:
            user = current(request,'write',company)
            if 'vault' not in user['permissions']:
                fail()
            with db() as conn:
                conn.execute('BEGIN IMMEDIATE')
                latest = conn.execute("SELECT data FROM records WHERE kind='hosts' AND company_id=? AND id=?",(company,id)).fetchone()
                if not latest:
                    fail(404)
                latest = json.loads(latest[0])
                if latest.get('ip','') != host.get('ip','') or latest.get('_sync',{}).get('fingerprint') != saved:
                    fail(409,'Host address or certificate changed during sync; try again')
                report = merge_host(conn,company,id,inventory,expected)
                audit(conn,user['id'],'esxi.sync',id,company)
            return report
