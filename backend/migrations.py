"""Versioned, additive migrations; preserve record IDs and vault ciphertext."""
import json,sqlite3
from datetime import datetime,timezone

def migrate(root):
    path=root/'rooja.db'
    with sqlite3.connect(path) as c:
        c.row_factory=sqlite3.Row
        c.execute('CREATE TABLE IF NOT EXISTS schema_migrations(version INTEGER PRIMARY KEY, applied TEXT NOT NULL)')
        if c.execute('SELECT 1 FROM schema_migrations WHERE version=2').fetchone():return
        if c.execute('SELECT COUNT(*) FROM records').fetchone()[0]:
            backups=root/'backups';backups.mkdir(mode=0o700,exist_ok=True)
            backup=backups/('before-v2-'+datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%f')+'.db')
            with sqlite3.connect(backup) as target:c.backup(target)
            backup.chmod(0o600)
        c.execute('BEGIN IMMEDIATE')
        for id,kind,raw in c.execute('SELECT id,kind,data FROM records').fetchall():
            data=json.loads(raw);data.setdefault('siteId','')
            if kind=='clients':
                for key in ['email','extension','emailVaultId']:data.setdefault(key,'')
            if kind=='servers':data.setdefault('hostId','');data.setdefault('vlanId','')
            c.execute('UPDATE records SET data=? WHERE id=?',(json.dumps(data,ensure_ascii=False),id))
        from backend.network import resolve_import_links
        for company in c.execute('SELECT id FROM companies').fetchall(): resolve_import_links(c,company['id'],'')
        c.execute('INSERT INTO schema_migrations VALUES(2,?)',(datetime.now(timezone.utc).isoformat(),))
