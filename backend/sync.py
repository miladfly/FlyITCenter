"""Merge observations into scoped inventory. Only nonempty fields are authoritative."""
import collections
import ipaddress
import json
import re
import secrets
from datetime import datetime, timezone
from fastapi import HTTPException
from backend.domain import tenant_records, clean, validate_relations


def now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def save(conn, company, row):
    body = {key: value for key, value in row.items() if key not in ('id', 'kind')}
    conn.execute('''INSERT INTO records(id,company_id,kind,data) VALUES(?,?,?,?)
                    ON CONFLICT(id) DO UPDATE SET data=excluded.data
                    WHERE records.company_id=excluded.company_id AND records.kind=excluded.kind''',
                 (row['id'], company, row['kind'], json.dumps(body, ensure_ascii=False)))


def match_neighbors(conn, company, rows, device, snapshot, physical, report):
    neighbors = collections.defaultdict(list)
    for peer in snapshot.get('neighbors', []):
        neighbors[peer['localPort']].append(peer)
    for local, peers in neighbors.items():
        number = re.search(r'(\d+)$',local)
        ports = physical.get(int(number[1]),[]) if number else []
        if len(peers)!=1 or len(ports)!=1 or local!=ports[0]['name']:
            report['skipped'] += 1
            continue
        peer = peers[0]
        candidates = [r for r in rows.values() if r['kind']=='devices' and r['id']!=device['id']
                      and r.get('siteId','')==device.get('siteId','')
                      and r['name'].casefold()==peer['name'].casefold()]
        if len(candidates)!=1 or not re.fullmatch(r'(?:Gi|Te|Fa|Eth)(?:\d+/)*\d+',peer['remotePort'],re.I):
            report['skipped'] += 1
            continue
        remote = candidates[0]
        links = [(row,side) for row in rows.values() if row['kind']=='links'
                 for side in ('source','target') if row.get(side+'Id')==device['id']
                 and (suffix:=re.search(r'(\d+)$',str(row.get(side+'Port','')))) and suffix[1]==number[1]]
        if len(links)>1:
            report['skipped'] += 1
            continue
        if links:
            original,side = links[0]
            link = original.copy()
            label = str(link[side+'Port'])
            if ',' in label or ('/' in label and re.sub('[^0-9/]','',label)!=re.sub('[^0-9/]','',local)):
                report['skipped'] += 1
                continue
        else:
            side='source'
            link=dict(id=secrets.token_hex(12),kind='links',sourceId=device['id'],sourcePort=local,medium='ethernet',purpose='uplink')
        other='target' if side=='source' else 'source'
        link[other+'Id']=remote['id']
        link[other+'Port']=peer['remotePort']
        link['name']=device['name']+' / '+local+' ↔ '+remote['name']+' / '+peer['remotePort']
        try:
            validate_relations(conn,company,'links',link,link['id'])
        except HTTPException:
            report['skipped'] += 1
            continue
        rows[link['id']]=link
        save(conn,company,link)


def merge_switch(conn, company, device_id, snapshot):
    rows = tenant_records(conn, company)
    device = rows[device_id]
    site = device.get('siteId', '')
    stamp = now()
    report = dict(at=stamp, links=0, vlans=0, skipped=0)
    identity = snapshot['identity']
    for field in ('serial', 'model'):
        if identity.get(field):
            device[field] = identity[field]
    device['vendor'] = 'Cisco'
    previous = device.get('_sync', {})
    ports = previous.get('ports', {})
    physical = collections.defaultdict(list)
    for port in snapshot['ports']:
        match = re.fullmatch(r'(?:Gi|Te|Fa|Eth)(?:\d+/)*(\d+)', port['name'], re.I)
        if match and 1 <= int(match[1]) <= 96:
            physical[int(match[1])].append(port)
    for number, matches in physical.items():
        key = str(number)
        if len(matches) != 1:
            ports.pop(key, None)
            report['skipped'] += 1
            continue
        observed = matches[0]
        old = ports.get(key, {})
        if old.get('name') != observed['name'] or (observed.get('mode') and observed.get('mode') != old.get('mode')):
            old = {}
        ports[key] = {**old, **observed, 'seen': stamp}
    if physical:
        device['ports'] = max(int(device.get('ports') or 0), max(physical))
        device['status'] = 'documented'
    device['_sync'] = dict(at=stamp, ports=ports, version=identity.get('version') or previous.get('version'))
    save(conn, company, device)
    match_neighbors(conn,company,rows,device,snapshot,physical,report)
    for link in rows.values():
        if link['kind'] != 'links':
            continue
        side = next((s for s in ('source','target') if link.get(s+'Id') == device_id), None)
        if not side:
            continue
        label = str(link.get(side+'Port','')).strip()
        match = re.fullmatch(r'(?:[a-zA-Z]+\s*)?(?:\d+/)*(\d+)', label)
        if not match or len(physical.get(int(match[1]), [])) != 1:
            report['skipped'] += 1
            continue
        port = physical[int(match[1])][0]
        if '/' in label and re.search(r'\d+(?:/\d+)+$', label)[0] != re.search(r'\d+(?:/\d+)*$', port['name'])[0]:
            report['skipped'] += 1
            continue
        mode = port.get('mode')
        vlan = port.get('allowedVlans') if mode == 'trunk' else port.get('accessVlan') if mode == 'access' else None
        if vlan:
            link['vlans'] = str(vlan)
        if mode in ('access','trunk'):
            link['purpose'] = mode
        link['_sync'] = dict(at=stamp, port=port['name'], mode=mode)
        save(conn, company, link)
        report['links'] += 1
    existing = {str(r['vid']):r for r in rows.values() if r['kind']=='vlans' and r.get('siteId','')==site}
    for vlan in snapshot['vlans']:
        vid = vlan['vid']
        if not site or not 1 <= vid <= 4094 or vid in (1002,1003,1004,1005):
            continue
        row = existing.get(str(vid))
        if not row:
            row = dict(id=secrets.token_hex(12), kind='vlans', siteId=site, vid=vid)
            existing[str(vid)] = row
        if not row.get('name') or not re.fullmatch(r'(default|VLAN0*\d+)',vlan['name'],re.I):
            row['name'] = vlan['name']
        row['_sync'] = dict(at=stamp, state=vlan['state'], deviceId=device_id)
        save(conn, company, row)
        report['vlans'] += 1
    return report


def merge_host(conn, company, host_id, inventory, fingerprint):
    records = tenant_records(conn, company)
    host = records[host_id]
    site = host.get('siteId','')
    previous = host.get('_sync',{})
    uuid = inventory['uuid']
    if not uuid or previous.get('uuid', uuid) != uuid or any(
        item['kind']=='hosts' and item['id']!=host_id and item.get('_sync',{}).get('uuid')==uuid
        for item in records.values()
    ):
        raise HTTPException(409,'شناسه هاست نامعتبر یا تکراری است / Host UUID missing, changed or already assigned')
    stamp = now()
    for field in ('model','cpu','ram','storage'):
        if inventory.get(field):
            host[field] = inventory[field]
    host['platform'] = 'ESXi'
    host['_sync'] = dict(at=stamp, uuid=uuid, fingerprint=fingerprint,
                         version=inventory['version'], hostname=inventory['hostname'],
                         cpuPct=inventory.get('cpuPct'),ramPct=inventory.get('ramPct'),
                         datastores=inventory.get('datastores',[]))
    save(conn, company, host)
    servers = [row for row in records.values() if row['kind']=='servers']
    machines = inventory['vms']
    counts = collections.Counter(vm['uuid'] for vm in machines)
    names = collections.Counter(vm['name'].casefold() for vm in machines)
    report = dict(at=stamp, created=0, updated=0, skipped=[], unseen=[])
    observed = set()
    for vm in machines:
        key, name = vm['uuid'], vm['name']
        matches = [r for r in servers if key and r.get('_sync',{}).get('uuid')==key]
        if not matches:
            matches = [r for r in servers if r.get('siteId','')==site and r['name'].casefold()==name.casefold()]
            if matches and (names[name.casefold()]!=1 or any(r.get('_sync',{}).get('uuid') for r in matches)):
                report['skipped'].append(name)
                continue
        if not key or not name or counts[key]!=1 or len(matches)>1:
            report['skipped'].append(name or '—')
            continue
        row = dict(matches[0]) if matches else dict(id=secrets.token_hex(12),kind='servers')
        if (row.get('hostId') and row['hostId']!=host_id) or row.get('siteId',site)!=site:
            report['skipped'].append(name)
            continue
        if matches and not row.get('_sync',{}).get('uuid') and not row.get('hostId') and (
            not vm.get('ip') or vm['ip']!=row.get('ip')
        ):
            report['skipped'].append(name)
            continue
        row.update(name=name, hostId=host_id, siteId=site, type='VM')
        if vm.get('os'):
            row['os'] = vm['os']
        if vm.get('ip'):
            try:
                address = ipaddress.ip_address(vm['ip'])
            except ValueError:
                address = ipaddress.ip_address("0.0.0.0")
            if not (address.is_loopback or address.is_link_local or address.is_unspecified):
                row['ip'] = str(address)
        metadata=row.get('_sync',{})
        row['_sync'] = dict(metadata, at=stamp, uuid=key)
        row['_sync']['snapshots']=vm.get('snapshots')
        for field in ('power','cpu','ram'):
            if vm.get(field):
                row['_sync'][field]=vm[field]
        clean('servers',row)
        save(conn,company,row)
        observed.add(row['id'])
        report['updated' if matches else 'created'] += 1
    report['unseen'] = [r['name'] for r in servers if r.get('hostId')==host_id and r['id'] not in observed]
    return report
