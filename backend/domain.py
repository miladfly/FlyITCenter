"""Inventory schema, tenant-scoped relationships and renewal calculations."""
import json,re,ipaddress
from datetime import date
from fastapi import HTTPException

FIELDS={
 'sites':['name','parentId','siteType','address','description'],
 'vlans':['name','vid','subnet','gateway','zone','interface','description','siteId'],
 'clients':['name','username','hostname','ip','voip','network','email','extension','siteId'],
 'servers':['name','ip','network','type','description','siteId','hostId','vlanId','os'],
 'hosts':['name','platform','model','ip','cpu','ram','storage','siteId','description'],
 'devices':['name','model','location','type','ports','ip','status','siteId','vendor','serial'],
 'links':['name','source','sourcePort','target','targetPort','vlans','sourceId','targetId','medium','purpose','siteId','description'],
 'circuits':['name','fromSiteId','toSiteId','medium','protocol','sourceDeviceId','targetDeviceId','localVlanId','remoteVlanId','bandwidth','description'],
 'renewals':['name','category','provider','expiresOn','warningDays','siteId','description'],
 'vault':['name','username','category','siteId']}
KINDS=set(FIELDS)
REFERENCE_KINDS={'siteId':'sites','parentId':'sites','fromSiteId':'sites','toSiteId':'sites','hostId':'hosts','vlanId':'vlans','localVlanId':'vlans','remoteVlanId':'vlans','sourceId':'devices','targetId':('devices','hosts'),'sourceDeviceId':'devices','targetDeviceId':'devices','emailVaultId':'vault'}

def invalid(message,field=None):
    error=HTTPException(422,message)
    error.field=field
    raise error

def clean(kind,body):
    data={key:body.get(key,'') for key in FIELDS[kind]}
    if not isinstance(data['name'],str) or not data['name'].strip(): invalid('Name is required','name')
    for value in data.values():
        if isinstance(value,bool) or not isinstance(value,(str,int)) or len(str(value))>2000: invalid('Invalid field')
    if kind=='vlans':
        try:
            data['vid']=int(data['vid'])
            if not 1<=data['vid']<=4094: raise ValueError()
        except (ValueError,TypeError): invalid('VLAN ID must be between 1 and 4094','vid')
        if data['subnet']:
            try: data['subnet']=str(ipaddress.ip_network(data['subnet'],strict=False))
            except ValueError: invalid('Invalid subnet / بازه شبکه معتبر نیست','subnet')
        if data['gateway']:
            try: ipaddress.ip_interface(data['gateway'])
            except ValueError: invalid('Invalid gateway IP / آدرس دروازه معتبر نیست','gateway')
    if kind=='devices':
        try:
            data['ports']=int(data['ports'] or 0)
            if not 0<=data['ports']<=96: raise ValueError()
        except (ValueError,TypeError): invalid('Port count must be between 0 and 96','ports')
        data['status']='documented' if data['ports'] else 'needs_review'
    if kind=='renewals':
        try: date.fromisoformat(data['expiresOn'])
        except (ValueError,TypeError): invalid('Invalid expiry date / تاریخ انقضا معتبر نیست','expiresOn')
        try:
            data['warningDays']=int(data['warningDays'] if data['warningDays']!='' else 14)
            if not 0<=data['warningDays']<=365: raise ValueError()
        except (ValueError,TypeError): invalid('Alert days must be between 0 and 365','warningDays')
    for key in ['ip','voip']:
        if data.get(key):
            try: ipaddress.ip_address(data[key])
            except ValueError: invalid('Invalid IP address / آدرس IP معتبر نیست',key)
    if data.get('email') and not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',data['email']): invalid('Invalid email address','email')
    return data

def tenant_records(c,company):
    return {r['id']:dict(id=r['id'],kind=r['kind'],**json.loads(r['data'])) for r in c.execute('SELECT * FROM records WHERE company_id=?',(company,))}

def descendants(records,site):
    result={site}
    while True:
        added={r['id'] for r in records.values() if r['kind']=='sites' and r.get('parentId') in result}
        if added<=result:return result
        result|=added

def validate_relations(c,company,kind,data,id):
    if not c.execute('SELECT 1 FROM companies WHERE id=?',(company,)).fetchone(): invalid('Company does not exist')
    records=tenant_records(c,company)
    for field,expected in REFERENCE_KINDS.items():
        ref=data.get(field)
        if ref and (ref not in records or records[ref]['kind'] not in (expected if isinstance(expected,tuple) else (expected,))): invalid('Invalid company-scoped reference: '+field)
    if kind=='sites':
        if data.get('parentId') in descendants(records,id): invalid('Location hierarchy cannot contain a cycle')
    if kind=='servers' and data.get('hostId'):
        if data.get('siteId','')!=records[data['hostId']].get('siteId',''): invalid('VM and hypervisor must be in the same location')
    if kind=='servers' and data.get('vlanId'):
        if data.get('siteId','')!=records[data['vlanId']].get('siteId',''): invalid('VM and VLAN must be in the same location')
    if kind=='vlans':
        if any(r['id']!=id and r['kind']=='vlans' and r.get('siteId','')==data.get('siteId','') and r.get('vid')==data['vid'] for r in records.values()): invalid('VLAN ID already exists in this location')
    if kind=='circuits':
        if not data['fromSiteId'] or not data['toSiteId'] or data['fromSiteId']==data['toSiteId']: invalid('Choose two different locations')
        if data['medium'] not in ['fiber','radio','tunnel','ethernet']: invalid('Choose a connection medium')
        if data['medium']=='tunnel' and not data['protocol']: invalid('Specify the tunnel protocol')
        for field,sitefield in [('sourceDeviceId','fromSiteId'),('localVlanId','fromSiteId'),('targetDeviceId','toSiteId'),('remoteVlanId','toSiteId')]:
            if data.get(field) and records[data[field]].get('siteId') not in descendants(records,data[sitefield]): invalid('Endpoint belongs to a different location: '+field)
    if kind=='links':
        if not data.get('sourceId'): invalid('Select the source device')
        if not data.get('targetId') and not data.get('target'): invalid('Select a target device or enter an external destination')
        for field,label,port in [('sourceId','source','sourcePort'),('targetId','target','targetPort')]:
            if data.get(field):
                device=records[data[field]];data[label]=device['name']
                if not data.get(port): invalid('Specify both device ports')
                # Imported labels like Gig 1/0/48 remain valid; new grouped ports must be split.
                match=re.search(r'(\d+)$',str(data[port]))
                if not match or ',' in str(data[port]): invalid('Use one physical port per connection')
                number=int(match.group(1))
                if number<1 or (device.get('ports') and number>int(device['ports'])): invalid('Port is outside the device port range')
        if data.get('sourceId')==data.get('targetId') and re.search(r'(\d+)$',str(data.get('sourcePort',''))).group(1)==re.search(r'(\d+)$',str(data.get('targetPort',''))).group(1): invalid('A port cannot connect to itself')
        def port_numbers(value):
            return {int(m.group(1)) for part in str(value or '').split(',') if (m:=re.search(r'(\d+)$',part))}
        for side,peer in [('source','target'),('target','source')]:
            device_id=data.get(side+'Id')
            if not device_id: continue
            for row in records.values():
                if row['id']==id or row['kind']!='links': continue
                for old_side,old_peer in [('source','target'),('target','source')]:
                    if row.get(old_side+'Id')==device_id and port_numbers(data.get(side+'Port')) & port_numbers(row.get(old_side+'Port')):
                        same_peer=(row.get(old_peer+'Id') or row.get(old_peer))==(data.get(peer+'Id') or data.get(peer)) and port_numbers(row.get(old_peer+'Port'))==port_numbers(data.get(peer+'Port'))
                        if not same_peer: invalid('This physical port already has a different connection')
        data['siteId']=records[data['sourceId']].get('siteId','')
    if kind=='hosts' and any(r['kind']=='servers' and r.get('hostId')==id and r.get('siteId','')!=data.get('siteId','') for r in records.values()): invalid('Reassign the VMs before moving their hypervisor to another location')
    if kind in ['devices','hosts','vlans'] and id in records and records[id].get('siteId','')!=data.get('siteId',''):
        for r in records.values():
            if r['kind']=='circuits' and any(r.get(k)==id for k in ['sourceDeviceId','targetDeviceId','localVlanId','remoteVlanId']): invalid('Update the site connection before moving its endpoint')
    if kind=='devices' and data.get('ports'):
        for row in records.values():
            if row['kind']!='links':continue
            for ref,port in [('sourceId','sourcePort'),('targetId','targetPort')]:
                if row.get(ref)==id:
                    match=re.search(r'(\d+)$',str(row.get(port,'')))
                    if match and int(match.group(1))>data['ports']: invalid('Existing connections use ports outside the new port count')
    return records

def renewal_alerts(records,today):
    result=[]
    for row in records.values():
        if row['kind']!='renewals':continue
        try: remaining=(date.fromisoformat(row['expiresOn'])-today).days
        except (ValueError,KeyError):continue
        if remaining<=int(row.get('warningDays',14)):
            result.append(dict(row,daysRemaining=remaining,status='expired' if remaining<0 else 'due',siteName=records.get(row.get('siteId'),{}).get('name','')))
    return sorted(result,key=lambda r:r['daysRemaining'])
