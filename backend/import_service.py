"""Partial, transactional import with a value-free persistent report."""
import collections
import hashlib
import hmac
import json
import secrets
from fastapi import HTTPException
from backend.domain import clean,tenant_records
from backend.importer import archive_item
from backend.store import encrypt,decrypt,audit,KEY


def record_id(company,data,kind):
    return hashlib.sha256((company+kind+json.dumps(data,sort_keys=True)).encode()).hexdigest()[:24]


def import_records(c,parsed,company,site,user,filename,commit=False):
    if commit:c.execute('BEGIN IMMEDIATE')
    inventory=tenant_records(c,company)
    existing_raw={r['id']:r for r in c.execute('SELECT id,data,secret FROM records WHERE company_id=?',(company,))}
    vlans={str(r.get('vid')):r['id'] for r in inventory.values() if r['kind']=='vlans' and r.get('siteId','')==site}
    report={'filename':filename,'companyId':company,'siteId':site,'committed':commit,'details':list(parsed['events']),'sheets':parsed['sheets'],'warnings':parsed['warnings'],'counts':{},'summary':{}}
    planned={};archived_rows=set();candidates=list(parsed['items']);fallbacks=[]
    def detail(item,status,reason='',field=None,id=None):
        source=item.get('source',{})
        entry={'sheet':source.get('sheet',''),'row':source.get('row'),'endRow':source.get('endRow'),'kind':item['kind'],'status':status,'reason':reason,'column':source.get('columns',{}).get(field,'') if field else ''}
        if id:entry['recordId']=id
        # No raw cells, usernames, passwords or notes are copied into reports.
        report['details'].append(entry)
    def preserve_rejected(item):
        source=item.get('source',{});key=(source.get('sheet'),source.get('row'))
        raw=item.get('raw_notes','')
        if not raw or key in archived_rows:return
        archived_rows.add(key)
        for number,start in enumerate(range(0,len(raw),16000),1):
            fallback=archive_item(key[0],key[1],key[1],raw[start:start+16000],filename,'invalid_record')
            fallback['data']['name']+=f' / invalid part {number}'
            fallbacks.append(fallback)
    def consider(item):
        data=dict(item['data'],siteId=site);kind=item['kind']
        try:clean(kind,data)
        except HTTPException as error:
            detail(item,'rejected','invalid_'+str(getattr(error,'field',None) or 'record'),getattr(error,'field',None));preserve_rejected(item);return
        id=record_id(company,data,kind)
        if item.get('archived'):
            id=hmac.new(KEY,(id+json.dumps(item.get('secret'),sort_keys=True)).encode(),hashlib.sha256).hexdigest()[:24]
            for previous_id,previous in existing_raw.items():
                if previous['secret'] and json.loads(previous['data'])==data and decrypt(previous['secret'],company+':'+previous_id)==item.get('secret'):
                    id=previous_id;break
        if item.get('legacy_server_data'):
            old_id=record_id(company,dict(item['legacy_server_data'],siteId=site),'servers')
            if old_id in existing_raw:
                previous_kind=inventory[old_id]['kind']
                detail(item,'duplicate' if previous_kind==kind else 'conflict','already_exists' if previous_kind==kind else 'existing_asset_needs_reclassification',id=old_id)
                return
        if id in planned:
            if item.get('secret')!=planned[id].get('secret'):
                detail(item,'conflict','different_secret_same_identity');preserve_rejected(item)
            else:detail(item,'duplicate','duplicate_in_file',id=id)
            return
        if id in existing_raw:
            old=existing_raw[id]
            if item.get('secret') is not None and (not old['secret'] or decrypt(old['secret'],company+':'+id)!=item['secret']):
                detail(item,'conflict','existing_secret_differs',id=id);preserve_rejected(item)
            else:detail(item,'duplicate','already_exists',id=id)
            return
        if kind=='vlans' and str(data['vid']) in vlans:
            detail(item,'conflict','vlan_exists_at_location','vid',vlans[str(data['vid'])]);preserve_rejected(item);return
        if kind=='vlans':vlans[str(data['vid'])]=id
        planned[id]=dict(item,data=data)
        status=('archived' if item.get('archived') else 'imported') if commit else ('archive_ready' if item.get('archived') else 'ready')
        detail(item,status,item.get('archive_reason',''),id=id)
    for item in candidates:consider(item)
    for fallback in fallbacks:consider(fallback)
    if commit:
        for id,item in planned.items():
            cipher=encrypt(item['secret'],company+':'+id) if item.get('secret') is not None else None
            c.execute('INSERT INTO records VALUES(?,?,?,?,?)',(id,company,item['kind'],json.dumps(item['data'],ensure_ascii=False),cipher))
        from backend.network import resolve_import_links
        resolve_import_links(c,company,site)
        # Associate explicitly identified VM VLANs only when the exact VLAN exists in this location.
        for id,item in planned.items():
            hint=str(item.get('vlan_hint',''))
            if item['kind']=='servers' and hint and hint in vlans:
                payload=dict(item['data'],vlanId=vlans[hint])
                c.execute('UPDATE records SET data=? WHERE id=?',(json.dumps(payload,ensure_ascii=False),id))
        report['id']=secrets.token_hex(12)
    summary=collections.Counter(entry['status'] for entry in report['details'])
    report['summary']=dict(summary)
    report['counts']=dict(collections.Counter(item['kind'] for item in planned.values()))
    report['new']=len(planned)
    report['existing']=summary['duplicate']
    if commit:
        c.execute('INSERT INTO import_runs(id,company_id,site_id,user_id,filename,report) VALUES(?,?,?,?,?,?)',(report['id'],company,site,user,filename,json.dumps(report,ensure_ascii=False)))
        audit(c,user,'workbook.import',filename,company)
    return report
