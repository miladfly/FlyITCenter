"""Import the supplied workbooks locally, without logging any credentials."""
import argparse,json,hashlib
from pathlib import Path
from collections import Counter
from backend.store import db,encrypt,audit
from backend.importer import parse

def seed(paths):
    summary=Counter();warnings=[]
    with db() as c:
        c.execute('INSERT OR IGNORE INTO companies VALUES(?,?,?,?)',('rooja','روجا | Rooja','خدمات و زیرساخت فناوری اطلاعات','#a99564'))
        for path in paths:
            items,notes=parse(Path(path).read_bytes());warnings.extend(notes)
            for item in items:
                id=hashlib.sha256(('rooja'+item['kind']+json.dumps(item['data'],sort_keys=True)).encode()).hexdigest()[:24]
                secret=encrypt(item['secret'],'rooja:'+id) if item['secret'] else None
                c.execute('INSERT OR IGNORE INTO records VALUES(?,?,?,?,?)',(id,'rooja',item['kind'],json.dumps(item['data'],ensure_ascii=False),secret))
                summary[item['kind']]+=1
            audit(c,'local-import','workbook.import',Path(path).name,'rooja')
    return dict(summary),warnings
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('paths',nargs='+');a=p.parse_args()
    summary,warnings=seed(a.paths)
    print(json.dumps({'counts':summary,'warnings':warnings},ensure_ascii=False))
