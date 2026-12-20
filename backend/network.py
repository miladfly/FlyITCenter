"""Resolve spreadsheet endpoints without inventing undocumented equipment."""
import json,re
from backend.domain import tenant_records

def resolve_import_links(c,company,site):
    records=tenant_records(c,company)
    devices={r['name']:r for r in records.values() if r['kind']=='devices' and r.get('siteId','')==site}
    for row in records.values():
        if row['kind']!='links' or row.get('siteId','')!=site:continue
        if row.get('source') in devices:row['sourceId']=devices[row['source']]['id']
        raw=row.get('target','')
        match=re.fullmatch(r'(.+?)\(([^()]+)\)',raw)
        if match and match[2] in devices:
            row.update(target=match[2],targetId=devices[match[2]]['id'],targetPort=match[1].strip())
        elif raw in devices:row['targetId']=devices[raw]['id']
        row.setdefault('medium','ethernet');row.setdefault('purpose','uplink')
        payload={k:v for k,v in row.items() if k not in ('id','kind')}
        c.execute('UPDATE records SET data=? WHERE id=?',(json.dumps(payload,ensure_ascii=False),row['id']))
