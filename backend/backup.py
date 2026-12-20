"""Portable encrypted logical snapshots. Restore only trusted table schemas, never SQL from uploads."""
import base64, hashlib, json, os, secrets, sqlite3
from datetime import datetime, timezone
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from backend.store import ROOT, KEY, db, encrypt, audit

MAGIC=b'FLYBACK1'
LIMIT=64_000_000
TABLES=('companies','roles','users','records','import_runs','audit','discovery_runs','ssh_pins')

def derive(password,salt):
    if not isinstance(password,str) or not 12<=len(password)<=256:raise ValueError('Backup password must contain 12–256 characters')
    return hashlib.scrypt(password.encode(),salt=salt,n=32768,r=8,p=1,dklen=32,maxmem=128*1024*1024)

def seal(payload,password):
    salt=secrets.token_bytes(16);nonce=secrets.token_bytes(12)
    raw=json.dumps(payload,ensure_ascii=False,separators=(',',':')).encode()
    if len(raw)>LIMIT-100:raise ValueError('Backup exceeds the 64 MB limit')
    return MAGIC+salt+nonce+AESGCM(derive(password,salt)).encrypt(nonce,raw,MAGIC)

def snapshot(c):
    return {'format':1,'createdAt':datetime.now(timezone.utc).isoformat(),'vaultKey':KEY.hex(),
            'tables':{table:[dict(r) for r in c.execute('SELECT * FROM '+table)] for table in TABLES}}

def export_backup(password,user):
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        blob=seal(snapshot(c),password)
        audit(c,user,'backup.export','Encrypted full backup')
        return blob

def unpack(blob,password):
    if len(blob)>LIMIT or not blob.startswith(MAGIC) or len(blob)<52:raise ValueError('Invalid backup')
    try:
        raw=AESGCM(derive(password,blob[8:24])).decrypt(blob[24:36],blob[36:],MAGIC)
        data=json.loads(raw)
        if data['format']!=1:raise ValueError()
        data['tables'].setdefault('discovery_runs',[])
        data['tables'].setdefault('ssh_pins',[])
        if set(data['tables'])!=set(TABLES):raise ValueError()
        oldkey=bytes.fromhex(data['vaultKey'])
        if len(oldkey)!=32:raise ValueError()
        # Re-encrypt into this installation's key. Never replace its key file.
        for row in data['tables']['records']:
            if row['secret']:
                value=base64.b64decode(row['secret'],validate=True);context=row['company_id']+':'+row['id']
                plain=json.loads(AESGCM(oldkey).decrypt(value[:12],value[12:],context.encode()))
                row['secret']=encrypt(plain,context)
        with db() as live, sqlite3.connect(':memory:') as check:
            check.execute('PRAGMA foreign_keys=ON')
            for table in TABLES:
                schema=live.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name=?",(table,)).fetchone()[0]
                check.execute(schema)
            insert_tables(check,data['tables'])
            if check.execute('PRAGMA foreign_key_check').fetchone():raise ValueError()
            admins=check.execute('SELECT r.permissions FROM users u JOIN roles r ON r.id=u.role_id WHERE u.admin=1').fetchall()
            if not any({'read','write','vault','users'}<=set(json.loads(r[0])) for r in admins):raise ValueError()
        return data
    except Exception as error:
        raise ValueError('Backup password is incorrect, or the file is damaged/incompatible / رمز بک‌آپ اشتباه است یا فایل معتبر نیست') from error

def insert_tables(c,tables):
    for table in TABLES:
        columns=[r[1] for r in c.execute('PRAGMA table_info('+table+')')]
        for row in tables[table]:
            if set(row)!=set(columns):raise ValueError('Incompatible backup schema')
            c.execute('INSERT INTO '+table+' ('+','.join(columns)+') VALUES ('+','.join('?' for _ in columns)+')',[row[k] for k in columns])

def summary(data,blob):
    return {'createdAt':data['createdAt'],'counts':{t:len(data['tables'][t]) for t in TABLES},'fingerprint':hashlib.sha256(blob).hexdigest()}

def restore_backup(data,password,user):
    # One DB transaction: failure rolls back every table. The private safety copy
    # is encrypted with the same backup password supplied for this restore.
    with db() as c:
        c.execute('BEGIN IMMEDIATE')
        before=seal(snapshot(c),password)
        folder=ROOT/'backups';folder.mkdir(mode=0o700,exist_ok=True)
        name='before-restore-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')+'.flybackup'
        fd=os.open(folder/name,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
        with os.fdopen(fd,'wb') as f:f.write(before);f.flush();os.fsync(f.fileno())
        c.execute('DELETE FROM sessions')
        for table in reversed(TABLES):c.execute('DELETE FROM '+table)
        insert_tables(c,data['tables'])
        audit(c,user,'backup.restore','Full restore; sessions revoked; safety copy '+name)
    return name


def install_routes(app,current,fail,attempts):
    import time
    from fastapi import Request, UploadFile, File, Form
    from fastapi.responses import Response
    from backend.store import verify_password
    def authorize(request,password):
        user=current(request)
        if not user['admin']:fail()
        key='backup:'+user['id'];attempts[key]=[t for t in attempts[key] if t>time.time()-900]
        if len(attempts[key])>=10:fail(429,'Too many attempts. Try again in 15 minutes.')
        attempts[key].append(time.time())
        if not verify_password(str(password)[:256],user['password']):fail(403,'Confirm your account password / رمز حساب مدیر را وارد کنید')
        attempts[key]=[]
        return user
    @app.post('/api/backup/export')
    async def download(request:Request):
        body=await request.json();user=authorize(request,body.get('accountPassword',''))
        try:blob=export_backup(body.get('backupPassword',''),user['id'])
        except ValueError as e:fail(422,str(e))
        name='Fly-IT-Center-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'.flybackup'
        return Response(blob,media_type='application/octet-stream',headers={'Content-Disposition':f'attachment; filename="{name}"'})
    @app.post('/api/backup/restore')
    async def restore(request:Request,file:UploadFile=File(...),accountPassword:str=Form(...),backupPassword:str=Form(...),fingerprint:str=Form(''),confirm:str=Form('')):
        user=authorize(request,accountPassword)
        blob=await file.read(LIMIT+1)
        if len(blob)>LIMIT:fail(413,'Backup too large')
        try:
            data=unpack(blob,backupPassword);report=summary(data,blob)
            if confirm:
                if confirm!='RESTORE' or fingerprint!=report['fingerprint']:fail(409,'Review this backup before restoring')
                report['safetyCopy']=restore_backup(data,backupPassword,user['id']);report['restored']=True
            return report
        except ValueError as e:fail(422,str(e))
