"""SQLite persistence and authenticated encryption. Never return vault blobs to clients."""
import os, sqlite3, secrets, json, base64, hashlib, asyncio
from pathlib import Path
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

ROOT = Path(os.environ.get('ROOJA_DATA', Path(__file__).resolve().parents[1] / '.local'))
ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
os.chmod(ROOT, 0o700)

def private_file(name, default):
    p = ROOT / name
    if not p.exists():
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, 'w') as f: f.write(default)
    return p.read_text().strip()

KEY = bytes.fromhex(private_file('vault.key', secrets.token_hex(32)))
BOOTSTRAP = private_file('bootstrap.txt', secrets.token_urlsafe(32))

# Serialises API writes. Handlers that wait on the network (SSH, ESXi) take it
# only around their database work, so sign-in and edits are not blocked meanwhile.
mutation_lock = asyncio.Lock()

def db():
    c = sqlite3.connect(ROOT / 'rooja.db')
    c.row_factory = sqlite3.Row
    c.execute('PRAGMA foreign_keys=ON')
    return c

def init():
    with db() as c:
        c.executescript('''
        CREATE TABLE IF NOT EXISTS companies(id TEXT PRIMARY KEY, name TEXT NOT NULL, industry TEXT NOT NULL DEFAULT '', color TEXT NOT NULL DEFAULT '#327e68');
        CREATE TABLE IF NOT EXISTS roles(id TEXT PRIMARY KEY,name TEXT UNIQUE NOT NULL,permissions TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS users(id TEXT PRIMARY KEY,username TEXT UNIQUE NOT NULL,name TEXT NOT NULL,password TEXT NOT NULL,role_id TEXT NOT NULL REFERENCES roles(id),companies TEXT NOT NULL,admin INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,user_id TEXT NOT NULL REFERENCES users(id),csrf TEXT NOT NULL,expires INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,company_id TEXT NOT NULL REFERENCES companies(id),kind TEXT NOT NULL,data TEXT NOT NULL,secret TEXT, UNIQUE(company_id,kind,id));
        CREATE TABLE IF NOT EXISTS import_runs(id TEXT PRIMARY KEY,company_id TEXT NOT NULL REFERENCES companies(id),site_id TEXT NOT NULL,user_id TEXT NOT NULL,filename TEXT NOT NULL,created TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')),report TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS audit(id INTEGER PRIMARY KEY AUTOINCREMENT,company_id TEXT,user_id TEXT NOT NULL,action TEXT NOT NULL,target TEXT NOT NULL,created TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ','now')));
        ''')
        for id,name,perms in [('admin','Administrator',['read','write','vault','users']),('engineer','Engineer',['read','write','vault']),('viewer','Viewer',['read'])]:
            c.execute('INSERT OR IGNORE INTO roles VALUES(?,?,?)',(id,name,json.dumps(perms)))
    os.chmod(ROOT/'rooja.db',0o600)

def encrypt(value, context):
    nonce=secrets.token_bytes(12)
    return base64.b64encode(nonce+AESGCM(KEY).encrypt(nonce,json.dumps(value,ensure_ascii=False).encode(),context.encode())).decode()

def decrypt(value, context):
    raw=base64.b64decode(value)
    return json.loads(AESGCM(KEY).decrypt(raw[:12],raw[12:],context.encode()))

def hash_password(password):
    salt=secrets.token_bytes(16)
    digest=hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1)
    return salt.hex()+':'+digest.hex()

def verify_password(password, encoded):
    salt,digest=encoded.split(':')
    return secrets.compare_digest(hashlib.scrypt(password.encode(),salt=bytes.fromhex(salt),n=16384,r=8,p=1).hex(),digest)

def audit(c,user,action,target,company=None):
    c.execute('INSERT INTO audit(company_id,user_id,action,target) VALUES(?,?,?,?)',(company,user,action,target))

init()
from backend.migrations import migrate
migrate(ROOT)
