"""Company-scoped, on-demand switch discovery with explicit snapshot acceptance."""
import json,secrets
from fastapi import Request
from starlette.concurrency import run_in_threadpool
from backend.store import db,audit,mutation_lock
from backend import cisco
from backend.sync import merge_switch

def install_routes(app,current,fail,read_secret):
    with db() as c:c.execute('''CREATE TABLE IF NOT EXISTS discovery_runs(id TEXT PRIMARY KEY,company_id TEXT NOT NULL REFERENCES companies(id),device_id TEXT NOT NULL,created TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),source TEXT NOT NULL,state TEXT NOT NULL,payload TEXT NOT NULL)''')
    with db() as c:
        c.execute('''CREATE TABLE IF NOT EXISTS ssh_pins(
            company_id TEXT NOT NULL, device_id TEXT PRIMARY KEY REFERENCES records(id) ON DELETE CASCADE,
            fingerprint TEXT NOT NULL)''')

    def pin(company,id):
        with db() as c:
            row=c.execute('SELECT fingerprint FROM ssh_pins WHERE company_id=? AND device_id=?',(company,id)).fetchone()
        return row[0] if row else None

    def device(request,company,id,write=False):
        u=current(request,'write' if write else 'read',company)
        if write and 'vault' not in u['permissions']:fail()
        with db() as c:r=c.execute("SELECT data FROM records WHERE id=? AND company_id=? AND kind='devices'",(id,company)).fetchone()
        if not r:fail(404)
        return u,json.loads(r['data'])
    def last(company,id):
        with db() as c:r=c.execute("SELECT payload FROM discovery_runs WHERE company_id=? AND device_id=? AND state='accepted' ORDER BY rowid DESC LIMIT 1",(company,id)).fetchone()
        return json.loads(r['payload']) if r else None
    def compare(result,previous):
        old={p['name']:p for p in (previous or {}).get('ports',[])};new={p['name']:p for p in result['ports']}
        return {'new':[n for n in new if n not in old],'changed':[{'port':n,'fields':[k for k in new[n] if new[n][k]!=old[n].get(k)]} for n in new if n in old and new[n]!=old[n]],'notObserved':[n for n in old if n not in new]}
    def save(company,id,u,data,outputs,source):
        result=cisco.parse(outputs);previous=last(company,id)
        expected=data.get('serial') or (previous or {}).get('identity',{}).get('serial')
        actual=result['identity'].get('serial')
        if expected and actual and str(expected).casefold()!=str(actual).casefold():fail(409,'Serial number differs from this device. Review the asset match / شماره سریال تجهیز متفاوت است')
        if expected and not actual:result['warnings'].append('Serial number not observed; verify device identity');result['complete']=False
        result['managementIp']=data.get('ip','');result['siteId']=data.get('siteId','')
        result['changes']=compare(result,previous);run=secrets.token_hex(12)
        state='accepted' if source=='ssh' else 'pending'
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            if source=='ssh':
                if expected and not actual:
                    fail(409,'سریال قبلی تأیید نشد / Missing serial, inventory unchanged')
                result['sync']=merge_switch(c,company,id,result)
                audit(c,u['id'],'switch.sync',id,company)
            c.execute('INSERT INTO discovery_runs(id,company_id,device_id,source,state,payload) VALUES(?,?,?,?,?,?)',(run,company,id,source,state,json.dumps(result,ensure_ascii=False)))
            audit(c,u['id'],'discovery.preview',id,company)
        return dict(result,id=run,state=state,source=source)
    @app.get('/api/companies/{company}/devices/{id}/discovery')
    def history(company:str,id:str,request:Request):
        device(request,company,id)
        with db() as c:return [dict(json.loads(r['payload']),id=r['id'],created=r['created'],source=r['source'],state=r['state']) for r in c.execute('SELECT * FROM discovery_runs WHERE company_id=? AND device_id=? ORDER BY rowid DESC LIMIT 20',(company,id))]
    @app.post('/api/companies/{company}/devices/{id}/ssh-key')
    async def key(company:str,id:str,request:Request):
        _,data=device(request,company,id,True);body=await request.json()
        try:
            observed=await run_in_threadpool(cisco.probe,data.get('ip',''),body.get('port',22))
            saved=pin(company,id)
            return {'fingerprint':observed,'trusted':saved==observed,'changed':bool(saved and saved!=observed)}
        except Exception:fail(422,'Unable to read SSH host key; check management IP, route and SSH port / دریافت اثرانگشت ناموفق بود')
    @app.post('/api/companies/{company}/devices/{id}/discovery')
    async def collect(company:str,id:str,request:Request):
        u,data=device(request,company,id,True);body=await request.json()
        username=str(body.get('username',''));password=str(body.get('password',''))
        if body.get('vaultId'):
            async with mutation_lock:  # read_secret records an audit entry
                password=read_secret(u,company,body['vaultId'],body.get('accountPassword','')).get('password','')
        if not username or not password or len(username)>128 or len(password)>256:fail(422,'Enter SSH credentials')
        saved=pin(company,id)
        expected=body.get('fingerprint','')
        if not isinstance(expected,str) or not expected:fail(422,'Confirm the SSH host key')
        if saved and saved!=expected:fail(409,'کلید SSH تغییر کرده است / SSH host key changed')
        enable=body.get('enable','')
        if not isinstance(enable,str) or len(enable)>256 or any(ord(char)<32 or ord(char)==127 for char in enable):fail(422,'Invalid Enable password')
        test_only=body.get('testOnly') is True
        try:
            outputs=await run_in_threadpool(cisco.collect,data.get('ip',''),body.get('port',22),username,password,expected,enable,test_only)
        except ValueError as e:fail(422,str(e))
        except Exception:fail(422,'SSH collection failed; check credentials, routing and read permissions. Previous data remains unchanged / دریافت SSH ناموفق بود؛ داده‌های قبلی حفظ شدند')
        # The SSH session ran without the write lock; re-check what may have changed meanwhile.
        async with mutation_lock:
            u,current_data=device(request,company,id,True)
            if current_data.get('ip','')!=data.get('ip','') or current_data.get('siteId','')!=data.get('siteId',''):fail(409,'Device IP/location changed; collect again')
            saved=pin(company,id)
            if saved and saved!=expected:fail(409,'کلید SSH تغییر کرده است / SSH host key changed')
            try:
                result={'ok':True} if test_only else save(company,id,u,current_data,outputs,'ssh')
                with db() as c:
                    if not saved:
                        c.execute('INSERT INTO ssh_pins VALUES(?,?,?)',(company,id,expected))
                        audit(c,u['id'],'ssh.trust',id,company)
                    if test_only:audit(c,u['id'],'ssh.test',id,company)
                return result
            except ValueError as e:fail(422,str(e))
    @app.post('/api/companies/{company}/devices/{id}/discovery/text')
    async def text_import(company:str,id:str,request:Request):
        u,data=device(request,company,id,True);body=await request.json();outputs=body.get('outputs')
        if not isinstance(outputs,dict) or set(outputs)-set(cisco.COMMANDS) or any(not isinstance(v,str) or len(v)>500000 for v in outputs.values()):fail(422,'Invalid command output')
        try:return save(company,id,u,data,outputs,'text')
        except ValueError as e:fail(422,str(e))
    @app.post('/api/companies/{company}/devices/{id}/discovery/{run}/accept')
    def accept(company:str,id:str,run:str,request:Request):
        u,data=device(request,company,id,True)
        with db() as c:
            c.execute('BEGIN IMMEDIATE')
            r=c.execute("SELECT * FROM discovery_runs WHERE id=? AND company_id=? AND device_id=?",(run,company,id)).fetchone()
            if not r:fail(404)
            if r['state']=='accepted' and json.loads(r['payload']).get('sync'):return {'ok':True}
            newer=c.execute("SELECT 1 FROM discovery_runs WHERE company_id=? AND device_id=? AND state='accepted' AND rowid>(SELECT rowid FROM discovery_runs WHERE id=?)",(company,id,run)).fetchone()
            if newer:fail(409,'A newer snapshot is already accepted; collect again')
            payload=json.loads(r['payload']);serial=payload.get('identity',{}).get('serial')
            if payload.get('managementIp','')!=data.get('ip','') or payload.get('siteId','')!=data.get('siteId',''):fail(409,'Device IP/location changed; collect again')
            if data.get('serial') and serial and str(data['serial']).casefold()!=str(serial).casefold():fail(409,'Device serial changed; collect again')
            if data.get('serial') and not serial:fail(409,'Serial not observed')
            payload['sync']=merge_switch(c,company,id,payload)
            c.execute("UPDATE discovery_runs SET state='accepted',payload=? WHERE id=?",(json.dumps(payload,ensure_ascii=False),run));audit(c,u['id'],'discovery.accept',id,company)
        return {'ok':True}
