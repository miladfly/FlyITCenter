import json,secrets,time,os,ipaddress,collections,re
from pathlib import Path
from fastapi import FastAPI,Request,HTTPException,UploadFile,File,Form
from fastapi.responses import JSONResponse,FileResponse
from fastapi.staticfiles import StaticFiles
from backend.store import db,BOOTSTRAP,hash_password,verify_password,encrypt,decrypt,audit,mutation_lock
from backend.importer import parse

app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
PERMISSIONS={'read','delete','write','vault','users'}
from backend.domain import KINDS,FIELDS,clean,validate_relations,tenant_records,REFERENCE_KINDS,renewal_alerts
attempts=collections.defaultdict(list)
# Endpoints that wait on a remote device lock only around their own database writes.
NETWORK_BOUND=re.compile(r'^/api/companies/[^/]+/(?:devices/[^/]+/(?:discovery|ssh-key)|hosts/[^/]+/esxi/[^/]+)$')

def fail(code=403,message='Access denied'): raise HTTPException(code,message)
def ident(): return secrets.token_hex(12)
def digest(token):
 import hashlib
 return hashlib.sha256(token.encode()).hexdigest()

def current(request,permission=None,company=None):
    token=request.cookies.get('rooja_session','')
    with db() as c:
        row=c.execute('SELECT u.*,r.permissions,s.csrf FROM sessions s JOIN users u ON u.id=s.user_id JOIN roles r ON r.id=u.role_id WHERE s.token=? AND s.expires>?',(digest(token),int(time.time()))).fetchone()
    if not row: fail(401,'Please sign in')
    u=dict(row);u['permissions']=json.loads(u['permissions']);u['companies']=json.loads(u['companies'])
    if u['role_id']=='admin' and 'delete' not in u['permissions']:u['permissions'].append('delete')
    if request.method not in ['GET','HEAD'] and not secrets.compare_digest(request.headers.get('x-csrf-token',''),u['csrf']): fail()
    if permission and permission not in u['permissions']: fail()
    if company and not u['admin'] and company not in u['companies']: fail()
    return u

def public_user(u): return {k:u[k] for k in ['id','username','name','role_id','companies','admin','permissions','csrf'] if k in u}
@app.middleware('http')
async def protection(request,call_next):
    if request.method not in ['GET','HEAD']:
        origin=request.headers.get('origin')
        if origin:
            from urllib.parse import urlparse
            if urlparse(origin).netloc!=request.headers.get('host'): return JSONResponse({'detail':'Origin rejected'},403)
        limit=65_000_000 if request.url.path=='/api/backup/restore' else 8_000_000
        length=request.headers.get('content-length')
        if length is None:
            # A body without a declared length (chunked) could bypass the size limit.
            if request.headers.get('transfer-encoding'): return JSONResponse({'detail':'Content-Length required'},411)
        elif not length.isdigit(): return JSONResponse({'detail':'Invalid Content-Length'},400)
        elif int(length)>limit: return JSONResponse({'detail':'File too large'},413)
    if request.method not in ['GET','HEAD'] and request.url.path.startswith('/api') and not NETWORK_BOUND.match(request.url.path):
        async with mutation_lock:r=await call_next(request)
    else:r=await call_next(request)
    r.headers['X-Content-Type-Options']='nosniff'
    r.headers['X-Frame-Options']='DENY'
    r.headers['Referrer-Policy']='no-referrer'
    r.headers['Content-Security-Policy']="default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; script-src 'self'; connect-src 'self'; frame-ancestors 'none'"
    if request.url.path.startswith('/api'): r.headers['Cache-Control']='no-store'
    return r

@app.get('/api/status')
def status():
    with db() as c: return {'setup':c.execute('SELECT COUNT(*) FROM users').fetchone()[0]==0}

@app.post('/api/setup')
async def setup(request:Request):
    b=await request.json()
    if not secrets.compare_digest(str(b.get('token','')),BOOTSTRAP): fail()
    password=b.get('password',''); username=b.get('username','').strip()
    if len(password)<12 or len(password)>256 or not username: fail(422,'Use a username and password of at least 12 characters')
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        if c.execute('SELECT COUNT(*) FROM users').fetchone()[0]: fail(409,'Setup already completed')
        c.execute('INSERT INTO users VALUES(?,?,?,?,?,?,1)',(ident(),username,b.get('name') or username,hash_password(password),'admin','[]'))
    return {'ok':True}

@app.post('/api/login')
async def login(request:Request):
    b=await request.json(); key=request.client.host
    attempts[key]=[t for t in attempts[key] if t>time.time()-900]
    if len(attempts[key])>=10: fail(429,'Too many attempts. Try again in 15 minutes.')
    attempts[key].append(time.time())
    with db() as c:
        u=c.execute('SELECT * FROM users WHERE username=?',(str(b.get('username',''))[:100],)).fetchone()
        if not u or not verify_password(str(b.get('password',''))[:256],u['password']): fail(401,'Invalid username or password')
        token=secrets.token_urlsafe(32);csrf=secrets.token_urlsafe(32)
        c.execute('DELETE FROM sessions WHERE expires<?',(int(time.time()),))
        c.execute('INSERT INTO sessions VALUES(?,?,?,?)',(digest(token),u['id'],csrf,int(time.time())+28800))
        audit(c,u['id'],'login',u['username'])
    attempts[key]=[]
    response=JSONResponse({'ok':True})
    response.set_cookie('rooja_session',token,httponly=True,samesite='strict',secure=os.environ.get('ROOJA_COOKIE_SECURE','1')=='1',max_age=28800)
    return response

@app.post('/api/logout')
def logout(request:Request):
    current(request)
    with db() as c: c.execute('DELETE FROM sessions WHERE token=?',(digest(request.cookies.get('rooja_session','')),))
    r=JSONResponse({'ok':True});r.delete_cookie('rooja_session');return r

@app.get('/api/me')
def me(request:Request): return public_user(current(request))

def valid_password(value):
    return isinstance(value,str) and 12<=len(value)<=256

@app.post('/api/me/password')
async def change_password(request:Request):
    u=current(request);b=await request.json()
    key='password:'+u['id']
    attempts[key]=[t for t in attempts[key] if t>time.time()-900]
    if len(attempts[key])>=10: fail(429,'Too many attempts. Try again in 15 minutes.')
    attempts[key].append(time.time())
    if not verify_password(str(b.get('currentPassword',''))[:256],u['password']): fail(401,'Current password is incorrect / رمز فعلی اشتباه است')
    attempts[key]=[]
    if not valid_password(b.get('newPassword')): fail(422,'Password must be at least 12 characters')
    with db() as c:
        c.execute('UPDATE users SET password=? WHERE id=?',(hash_password(b['newPassword']),u['id']))
        # Sign out every other session; keep this one.
        c.execute('DELETE FROM sessions WHERE user_id=? AND token<>?',(u['id'],digest(request.cookies.get('rooja_session',''))))
        audit(c,u['id'],'user.password.change',u['username'])
    return {'ok':True}

@app.get('/api/companies')
def companies(request:Request):
    u=current(request,'read')
    with db() as c:
        rows=[dict(r) for r in c.execute('SELECT * FROM companies') if u['admin'] or r['id'] in u['companies']]
        for r in rows: r['counts']={x['kind']:x['n'] for x in c.execute('SELECT kind,COUNT(*) n FROM records WHERE company_id=? GROUP BY kind',(r['id'],))}
        return rows

@app.post('/api/companies')
async def create_company(request:Request):
    u=current(request,'write')
    if not u['admin']: fail()
    b=await request.json()
    if not str(b.get('name','')).strip(): fail(422,'Name is required')
    id=ident()
    with db() as c:
        c.execute('INSERT INTO companies(id,name,industry) VALUES(?,?,?)',(id,str(b['name'])[:200],str(b.get('industry',''))[:200]))
        audit(c,u['id'],'company.create',b['name'],id)
    return {'id':id}

@app.get('/api/companies/{company}/records')
def records(company:str,request:Request):
    u=current(request,'read',company)
    with db() as c:
        return [dict(id=r['id'],kind=r['kind'],**json.loads(r['data'])) for r in c.execute('SELECT * FROM records WHERE company_id=?',(company,)) if r['kind']!='vault' or 'vault' in u['permissions']]

@app.post('/api/companies/{company}/records/{kind}')
async def save_record(company:str,kind:str,request:Request):
    u=current(request,'write',company)
    if kind=='vault' and 'vault' not in u['permissions']:fail()
    if kind not in KINDS: fail(404)
    b=await request.json();data=clean(kind,b);id=b.get('id') or ident()
    with db() as c:
        old=c.execute('SELECT * FROM records WHERE id=?',(id,)).fetchone()
        if b.get('id') and not old:fail(404,'Record no longer exists')
        if old and (old['company_id']!=company or old['kind']!=kind): fail()
        if old and '_sync' in (stored:=json.loads(old['data'])):
            data['_sync']=stored['_sync']
        validate_relations(c,company,kind,data,id)
        secret=old['secret'] if old else None
        if kind=='clients':
            previous=json.loads(old['data']) if old else {}
            if previous.get('emailVaultId') and not data.get('email'):
                # Email removed: its stored password must not stay behind in the vault.
                if 'vault' not in u['permissions']: fail(403,'Vault permission required to remove this linked email')
                c.execute("DELETE FROM records WHERE id=? AND company_id=? AND kind='vault'",(previous['emailVaultId'],company))
                audit(c,u['id'],'email.secret.delete',data['name'],company)
            data['emailVaultId']=previous.get('emailVaultId','') if data.get('email') else ''
            if b.get('emailPassword'):
                if 'vault' not in u['permissions']: fail()
                if not data.get('email') or len(str(b['emailPassword']))>10000: fail(422,'Email and a valid password are required')
                vault_id=data['emailVaultId'] or ('mail-'+id)
                payload={'name':data['name']+' — email','username':data['email'],'category':'Corporate email','siteId':data.get('siteId','')}
                cipher=encrypt({'password':b['emailPassword'],'notes':''},company+':'+vault_id)
                c.execute('INSERT INTO records VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data,secret=excluded.secret',(vault_id,company,'vault',json.dumps(payload,ensure_ascii=False),cipher))
                data['emailVaultId']=vault_id
                audit(c,u['id'],'email.secret.save',data['name'],company)
            elif data['emailVaultId'] and (data['email']!=previous.get('email') or data.get('siteId')!=previous.get('siteId')):
                if 'vault' not in u['permissions']: fail(403,'Vault permission required to change this linked email')
                vault=c.execute('SELECT data FROM records WHERE id=? AND company_id=?',(data['emailVaultId'],company)).fetchone()
                if vault:
                    payload=json.loads(vault['data']);payload.update(username=data['email'],siteId=data.get('siteId',''))
                    c.execute('UPDATE records SET data=? WHERE id=?',(json.dumps(payload,ensure_ascii=False),data['emailVaultId']))
        if kind=='vault' and ('password' in b or 'notes' in b):
            if len(str(b.get('password','')))>10000 or len(str(b.get('notes','')))>20000: fail(422)
            secret=encrypt({'password':b.get('password',''),'notes':b.get('notes','')},company+':'+id)
        c.execute('INSERT INTO records VALUES(?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET data=excluded.data,secret=excluded.secret',(id,company,kind,json.dumps(data,ensure_ascii=False),secret))
        if kind in ['devices','hosts']:
            for link in tenant_records(c,company).values():
                if link['kind']!='links': continue
                changed=False
                if link.get('sourceId')==id: link['source']=data['name'];link['siteId']=data.get('siteId','');changed=True
                if link.get('targetId')==id: link['target']=data['name'];changed=True
                if changed:
                    payload={k:v for k,v in link.items() if k not in ('id','kind')}
                    c.execute('UPDATE records SET data=? WHERE id=?',(json.dumps(payload,ensure_ascii=False),link['id']))
        audit(c,u['id'],'record.save',data['name'],company)
    return {'id':id}

@app.delete('/api/companies/{company}/records/{id}')
def delete_record(company:str,id:str,request:Request):
    u=current(request,'delete',company)
    with db() as c:
        r=c.execute('SELECT * FROM records WHERE id=? AND company_id=?',(id,company)).fetchone()
        if not r: fail(404)
        if r['kind']=='vault' and 'vault' not in u['permissions']: fail()
        for other in tenant_records(c,company).values():
            if other['id']!=id and any(other.get(field)==id for field in REFERENCE_KINDS): fail(409,'ابتدا وابستگی را ویرایش یا حذف کنید / Reassign or remove dependency first: '+('Vault' if other['kind']=='vault' else other['name']))
        linked=json.loads(r['data']).get('emailVaultId') if r['kind']=='clients' else ''
        if linked:
            if 'vault' not in u['permissions']: fail(403,'Vault permission required to delete a client with a stored email password')
            c.execute("DELETE FROM records WHERE id=? AND company_id=? AND kind='vault'",(linked,company))
            audit(c,u['id'],'email.secret.delete',json.loads(r['data'])['name'],company)
        if r['kind']=='devices':
            c.execute('DELETE FROM discovery_runs WHERE company_id=? AND device_id=?',(company,id))
            c.execute('DELETE FROM ssh_pins WHERE company_id=? AND device_id=?',(company,id))
        c.execute('DELETE FROM records WHERE id=?',(id,));audit(c,u['id'],'record.delete',json.loads(r['data'])['name'],company)
    return {'ok':True}

@app.post('/api/companies/{company}/records/{id}/reclassify')
async def reclassify(company:str,id:str,request:Request):
    u=current(request,'write',company)
    if 'vault' not in u['permissions']:fail()
    b=await request.json();kind=b.get('kind')
    if kind not in ['clients','servers','devices']:fail(422,'Invalid asset type')
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        old=c.execute('SELECT * FROM records WHERE id=? AND company_id=?',(id,company)).fetchone()
        if not old or old['kind'] not in ['clients','servers','devices']:fail(404)
        if old['kind']==kind:return {'id':id,'kind':kind}
        if c.execute('SELECT 1 FROM ssh_pins WHERE company_id=? AND device_id=?',(company,id)).fetchone():fail(409,'Device has a trusted SSH key')
        if c.execute('SELECT 1 FROM discovery_runs WHERE company_id=? AND device_id=?',(company,id)).fetchone():fail(409,'This device has discovery history; keep its device type')
        inventory=tenant_records(c,company)
        if any(other['id']!=id and any(other.get(field)==id for field in REFERENCE_KINDS) for other in inventory.values()):fail(409,'This asset has references; reassign its links before changing type / ابتدا ارتباط‌های تجهیز را اصلاح کنید')
        data=json.loads(old['data']);converted={k:v for k,v in data.items() if k in FIELDS[kind]}
        if kind=='clients':converted.update(hostname=data.get('hostname') or data['name'])
        if kind=='devices':converted.update(type='switch',ports=data.get('ports') or 0,status='needs_review')
        if kind=='servers':converted.update(type='server')
        converted=clean(kind,converted);validate_relations(c,company,kind,converted,id)
        archive_id=ident();archive_data={'name':data['name']+' — original '+old['kind'],'username':'','category':'Classification history','siteId':data.get('siteId','')}
        secret=encrypt({'password':'','notes':json.dumps({'kind':old['kind'],'data':data},ensure_ascii=False)},company+':'+archive_id)
        c.execute('INSERT INTO records VALUES(?,?,?,?,?)',(archive_id,company,'vault',json.dumps(archive_data,ensure_ascii=False),secret))
        c.execute('UPDATE records SET kind=?,data=? WHERE id=?',(kind,json.dumps(converted,ensure_ascii=False),id))
        audit(c,u['id'],'asset.reclassify',old['kind']+' → '+kind,company)
    return {'id':id,'kind':kind}

@app.post('/api/companies/{company}/vault/{id}/reveal')
async def reveal(company:str,id:str,request:Request):
    u=current(request,'vault',company);b=await request.json()
    return read_secret(u,company,id,b.get('password',''))

def read_secret(u,company,id,password):
    key='vault:'+u['id']
    attempts[key]=[t for t in attempts[key] if t>time.time()-900]
    if len(attempts[key])>=10: fail(429,'Too many attempts. Try again in 15 minutes.')
    attempts[key].append(time.time())
    if not verify_password(str(password)[:256],u['password']): fail(401,'Confirm your account password')
    attempts[key]=[]
    with db() as c:
        r=c.execute("SELECT * FROM records WHERE id=? AND company_id=? AND kind='vault'",(id,company)).fetchone()
        if not r: fail(404)
        audit(c,u['id'],'vault.reveal',json.loads(r['data'])['name'],company)
        return decrypt(r['secret'],company+':'+id) if r['secret'] else {'password':'','notes':''}

@app.post('/api/companies/{company}/vault/{id}/rotate')
async def rotate_secret(company:str,id:str,request:Request):
    current(request,'write',company)
    u=current(request,'vault',company);b=await request.json()
    key='vault:'+u['id']
    attempts[key]=[t for t in attempts[key] if t>time.time()-900]
    if len(attempts[key])>=10: fail(429,'Too many attempts. Try again in 15 minutes.')
    attempts[key].append(time.time())
    if not verify_password(str(b.get('accountPassword',''))[:256],u['password']): fail(401,'Confirm your account password')
    attempts[key]=[]
    if not b.get('password') or len(str(b['password']))>10000 or len(str(b.get('notes','')))>20000: fail(422,'Enter a new secret')
    with db() as c:
        r=c.execute("SELECT * FROM records WHERE id=? AND company_id=? AND kind='vault'",(id,company)).fetchone()
        if not r: fail(404)
        old=decrypt(r['secret'],company+':'+id) if r['secret'] else {}
        secret=encrypt({'password':b['password'],'notes':b.get('notes',old.get('notes',''))},company+':'+id)
        c.execute('UPDATE records SET secret=? WHERE id=?',(secret,id))
        audit(c,u['id'],'vault.rotate',json.loads(r['data'])['name'],company)
    return {'ok':True}

@app.post('/api/companies/{company}/import')
async def import_workbook(company:str,request:Request,file:UploadFile=File(...),commit:bool=Form(False),siteId:str=Form(...),sheetTypes:str=Form('{}')):
    u=current(request,'write',company)
    if 'vault' not in u['permissions']: fail()
    with db() as c:
        site=c.execute("SELECT id FROM records WHERE id=? AND company_id=? AND kind='sites'",(siteId,company)).fetchone()
        if not site: fail(422,'Select a company location before importing')
    raw=await file.read(8_000_001)
    if len(raw)>8_000_000: fail(413)
    from backend.importer import parse_detailed
    from backend.import_service import import_records
    try:
        overrides=json.loads(sheetTypes)
        if not isinstance(overrides,dict) or any(v not in ['auto','clients','servers','devices'] for v in overrides.values()):fail(422,'Invalid sheet types')
        parsed=parse_detailed(raw,file.filename or 'Workbook',overrides)
    except Exception: fail(422,'Invalid or oversized XLSX workbook / فایل اکسل نامعتبر یا بیش از حد بزرگ است')
    with db() as c:
        return import_records(c,parsed,company,siteId,u['id'],file.filename or 'Workbook',commit)

@app.get('/api/companies/{company}/imports')
def import_history(company:str,request:Request):
    current(request,'read',company)
    with db() as c:
        result=[]
        for row in c.execute('SELECT id,filename,created,report FROM import_runs WHERE company_id=? ORDER BY created DESC,rowid DESC LIMIT 50',(company,)):
            report=json.loads(row['report'])
            result.append({'id':row['id'],'filename':row['filename'],'created':row['created'],'siteId':report['siteId'],'summary':report['summary'],'counts':report['counts']})
        return result

@app.get('/api/companies/{company}/imports/{id}')
def import_report(company:str,id:str,request:Request):
    current(request,'read',company)
    with db() as c:
        row=c.execute('SELECT report FROM import_runs WHERE id=? AND company_id=?',(id,company)).fetchone()
        if not row: fail(404)
        return json.loads(row['report'])

@app.get('/api/access')
def access(request:Request):
    u=current(request,'users')
    with db() as c:
        roles=[dict(id=r['id'],name=r['name'],permissions=json.loads(r['permissions'])) for r in c.execute('SELECT * FROM roles')]
        next(r for r in roles if r['id']=='admin')['permissions']=sorted(PERMISSIONS)
        users=[public_user(dict(r,companies=json.loads(r['companies']))) for r in c.execute('SELECT * FROM users') if u['admin'] or (not r['admin'] and set(json.loads(r['companies'])).issubset(u['companies']))]
    return {'users':users,'roles':roles}

@app.post('/api/roles')
async def create_role(request:Request):
    u=current(request,'users')
    if not u['admin']: fail()
    b=await request.json();perms=b.get('permissions',[])
    if not isinstance(perms,list) or not b.get('name') or not set(perms)<=PERMISSIONS or 'read' not in perms: fail(422)
    with db() as c:
        if b.get('id'):
            role=b['id']
            if role in ('admin','viewer'):fail()
            if not c.execute('SELECT 1 FROM roles WHERE id=?',(role,)).fetchone():fail(404)
            if c.execute('SELECT 1 FROM roles WHERE name=? AND id<>?',(b['name'],role)).fetchone():fail(409,'Role name exists')
            c.execute('UPDATE roles SET name=?, permissions=? WHERE id=?',(b['name'],json.dumps(perms),role))
            c.execute('DELETE FROM sessions WHERE user_id IN (SELECT id FROM users WHERE role_id=?)',(role,))
            audit(c,u['id'],'role.update',b['name'])
            return {'ok':True}
        try: c.execute('INSERT INTO roles VALUES(?,?,?)',(ident(),b['name'],json.dumps(perms)))
        except Exception: fail(409,'Role name exists')
        audit(c,u['id'],'role.create',b['name'])
    return {'ok':True}

@app.delete('/api/roles/{id}')
def delete_role(id:str,request:Request):
    u=current(request,'delete')
    if not u['admin'] or id in ('admin','viewer','engineer'):fail()
    with db() as c:
        if c.execute('SELECT 1 FROM users WHERE role_id=?',(id,)).fetchone():fail(409,'نقش به کاربر اختصاص دارد / Role in use')
        if not c.execute('DELETE FROM roles WHERE id=?',(id,)).rowcount:fail(404)
        audit(c,u['id'],'role.delete',id)
    return {'ok':True}

@app.delete('/api/companies/{company}')
def delete_company(company:str,request:Request):
    u=current(request,'delete',company)
    if not u['admin']:fail()
    with db() as c:
        if any(c.execute('SELECT 1 FROM '+table+' WHERE company_id=?',(company,)).fetchone() for table in ('records','discovery_runs','import_runs')) or any(company in json.loads(row[0]) for row in c.execute('SELECT companies FROM users')):
            fail(409,'فقط شرکت خالی و بدون کاربر یا سابقهٔ ورود قابل حذف است / Company has data, imports or users')
        if not c.execute('DELETE FROM companies WHERE id=?',(company,)).rowcount:fail(404)
        audit(c,u['id'],'company.delete',company)
    return {'ok':True}

@app.post('/api/users')
async def create_user(request:Request):
    u=current(request,'users');b=await request.json()
    if not b.get('username') or len(b.get('password',''))<12 or len(b['password'])>256: fail(422,'Password must be at least 12 characters')
    scope=b.get('companies',[])
    with db() as c:
        role=c.execute('SELECT * FROM roles WHERE id=?',(b.get('role_id'),)).fetchone()
        valid={r['id'] for r in c.execute('SELECT id FROM companies')}
        if not role or not isinstance(scope,list) or not scope or not set(scope)<=valid: fail(422,'Select valid companies and role')
        if not u['admin'] and b['role_id']=='admin':fail()
        if not u['admin'] and (not set(scope)<=set(u['companies']) or not set(json.loads(role['permissions']))<=set(u['permissions'])): fail()
        try: c.execute('INSERT INTO users VALUES(?,?,?,?,?,?,0)',(ident(),b['username'],b.get('name') or b['username'],hash_password(b['password']),b['role_id'],json.dumps(scope)))
        except Exception: fail(409,'Username exists')
        audit(c,u['id'],'user.create',b['username'])
    return {'ok':True}

@app.delete('/api/users/{id}')
def remove_user(id:str,request:Request):
    current(request,'delete')
    u=current(request,'users')
    with db() as c:
        r=c.execute('SELECT * FROM users WHERE id=?',(id,)).fetchone()
        if not r: fail(404)
        target_permissions=json.loads(c.execute('SELECT permissions FROM roles WHERE id=?',(r['role_id'],)).fetchone()[0])
        if not u['admin'] and r['role_id']=='admin':fail()
        if not u['admin'] and not set(target_permissions)<=set(u['permissions']):fail()
        if r['admin'] or id==u['id'] or (not u['admin'] and not set(json.loads(r['companies']))<=set(u['companies'])): fail()
        c.execute('DELETE FROM sessions WHERE user_id=?',(id,));c.execute('DELETE FROM users WHERE id=?',(id,));audit(c,u['id'],'user.delete',r['username'])
    return {'ok':True}

@app.post('/api/users/{id}/password')
async def reset_password(id:str,request:Request):
    u=current(request,'users');b=await request.json()
    if not valid_password(b.get('password')): fail(422,'Password must be at least 12 characters')
    with db() as c:
        r=c.execute('SELECT * FROM users WHERE id=?',(id,)).fetchone()
        if not r: fail(404)
        # Same scope rules as removing a user; the main administrator changes their own password in their account.
        if r['admin'] or id==u['id']: fail()
        target_permissions=json.loads(c.execute('SELECT permissions FROM roles WHERE id=?',(r['role_id'],)).fetchone()[0])
        if not u['admin'] and (r['role_id']=='admin' or not set(target_permissions)<=set(u['permissions']) or not set(json.loads(r['companies']))<=set(u['companies'])): fail()
        c.execute('UPDATE users SET password=? WHERE id=?',(hash_password(b['password']),id))
        c.execute('DELETE FROM sessions WHERE user_id=?',(id,))
        audit(c,u['id'],'user.password.reset',r['username'])
    return {'ok':True}

@app.get('/api/audit')
def history(request:Request):
    u=current(request,'read')
    with db() as c:
        return [dict(r) for r in c.execute('SELECT a.*,COALESCE(u.name,a.user_id) actor FROM audit a LEFT JOIN users u ON a.user_id=u.id ORDER BY a.id DESC LIMIT 1000') if u['admin'] or r['company_id'] in u['companies']][:100]

@app.get('/api/renewal-alerts')
def alerts(request:Request):
    from datetime import datetime,timezone,timedelta
    u=current(request,'read');result=[]
    today=datetime.now(timezone(timedelta(hours=3,minutes=30))).date()
    with db() as c:
        for company in c.execute('SELECT id,name FROM companies'):
            if u['admin'] or company['id'] in u['companies']:
                for alert in renewal_alerts(tenant_records(c,company['id']),today):
                    result.append(dict(alert,companyId=company['id'],companyName=company['name']))
    return sorted(result,key=lambda r:r['daysRemaining'])

from backend.discovery import install_routes as install_discovery
install_discovery(app,current,fail,read_secret)
from backend.esxi import install_routes as install_esxi
install_esxi(app,current,fail)

from backend.backup import install_routes
install_routes(app,current,fail,attempts)

DIST=Path(__file__).resolve().parents[1]/'dist'
if DIST.exists():
    app.mount('/assets',StaticFiles(directory=DIST/'assets'),name='assets')
    @app.get('/{path:path}')
    def spa(path:str):
        if path.startswith('api/'): fail(404)
        return FileResponse(DIST/'index.html')
