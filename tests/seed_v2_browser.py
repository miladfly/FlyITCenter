"""Synthetic browser fixture only. Never run this against the real data directory."""
import os,json,secrets
from pathlib import Path
from datetime import datetime,timedelta,timezone
os.environ['ROOJA_DATA']='/tmp/fly-v2-browser'
os.environ['ROOJA_COOKIE_SECURE']='0'
from backend.app import app
from backend.store import BOOTSTRAP
from fastapi.testclient import TestClient
root=Path(os.environ['ROOJA_DATA']);fixture=root/'fixture.json'
if fixture.exists():raise SystemExit('Fixture already exists; use the existing test database.')
c=TestClient(app)
c.post('/api/setup',json={'token':BOOTSTRAP,'username':'demo-admin','password':'Synthetic-Test-Password-123','name':'مدیر آزمایشی'})
c.post('/api/login',json={'username':'demo-admin','password':'Synthetic-Test-Password-123'})
c.headers['x-csrf-token']=c.get('/api/me').json()['csrf']
company=c.post('/api/companies',json={'name':'انزو | Enzo — Demo','industry':'دفتر مرکزی و مجموعه تولیدی'}).json()['id']
other=c.post('/api/companies',json={'name':'Test Company B'}).json()['id']
ids={'company':company,'other':other}
def add(key,kind,**data):
 r=c.post(f'/api/companies/{company}/records/{kind}',json=data)
 assert r.status_code==200,(kind,r.text)
 ids[key]=r.json()['id'];return ids[key]
hq=add('hq','sites',name='دفتر تهران',siteType='head-office',address='تهران — اطلاعات نمایشی')
factory=add('factory','sites',name='کارخانه',siteType='factory')
halls=[add('hall'+str(n),'sites',name='سالن '+str(n),siteType='hall',parentId=factory) for n in range(1,5)]
v20=add('v20','vlans',name='Tehran Clients',vid=20,subnet='10.20.0.0/24',siteId=hq)
v30=add('v30','vlans',name='Factory Clients',vid=30,subnet='10.30.0.0/24',siteId=factory)
core=add('core','devices',name='Tehran-Core',vendor='Cisco',model='Catalyst 2960S-48',ports=48,siteId=hq,ip='10.20.0.2',type='switch')
fw=add('fw','devices',name='Sophos-HQ',vendor='Sophos',ports=8,siteId=hq,type='firewall')
fc=add('fc','devices',name='Factory-Core',vendor='Cisco',model='2960S-48',ports=48,siteId=factory,type='switch')
switches=[add('sw'+str(i+1),'devices',name='Hall-'+str(i+1)+'-SW',vendor='Cisco',model='2960S-24',ports=24,siteId=site,type='switch') for i,site in enumerate(halls)]
add('uplink','links',name='Core Port 48 → Sophos Port 1',sourceId=core,sourcePort='48',targetId=fw,targetPort='1',medium='ethernet',purpose='uplink',vlans='20',siteId=hq)
add('fiber','links',name='Hall 1 uplink → Hall 3',sourceId=switches[0],sourcePort='24',targetId=switches[2],targetPort='23',medium='fiber',purpose='uplink',vlans='30')
add('radio','circuits',name='رادیو سالن ۲ به سالن ۳',fromSiteId=halls[1],toSiteId=halls[2],medium='radio',sourceDeviceId=switches[1],targetDeviceId=switches[2],bandwidth='300 Mbps')
add('hallfiber','circuits',name='فیبر سالن ۱ به سالن ۳',fromSiteId=halls[0],toSiteId=halls[2],medium='fiber',sourceDeviceId=switches[0],targetDeviceId=switches[2],bandwidth='10 Gbps')
add('halltunnel','circuits',name='تونل میکروتیک سالن ۴ به سالن ۳',fromSiteId=halls[3],toSiteId=halls[2],medium='tunnel',protocol='MikroTik / WireGuard')
add('tunnel','circuits',name='تهران ↔ کارخانه',fromSiteId=hq,toSiteId=factory,medium='tunnel',protocol='IPsec',sourceDeviceId=fw,targetDeviceId=fc,localVlanId=v20,remoteVlanId=v30,bandwidth='100 Mbps')
host=add('host','hosts',name='ESXi-HQ-01',platform='ESXi',model='HPE DL380',cpu='2 × Xeon',ram='128',storage='4 TB RAID',siteId=hq,ip='10.20.0.10')
add('hostlink','links',name='ESXi physical uplink',sourceId=core,sourcePort='12',targetId=host,targetPort='1',medium='ethernet',purpose='trunk',vlans='20')
add('vm','servers',name='Finance-VM',siteId=hq,hostId=host,vlanId=v20,type='VM',os='Windows Server',ip='10.20.0.17')
add('host2','hosts',name='HyperV-Factory-01',platform='Hyper-V',ram='64',siteId=factory)
add('client','clients',name='کاربر آزمایشی',siteId=hq,ip='10.20.0.21',hostname='DEMO-PC',email='demo@example.test',emailPassword='Synthetic-Email-Secret-123',extension='201',voip='10.100.0.21')
today=datetime.now(timezone(timedelta(hours=3,minutes=30))).date()
add('renewal','renewals',name='تمدید آنتی‌ویروس',siteId=hq,category='Antivirus',provider='Demo provider',expiresOn=str(today+timedelta(days=14)),warningDays=14)
add('expired','renewals',name='تمدید اینترنت کارخانه',siteId=factory,category='Internet',expiresOn=str(today-timedelta(days=1)),warningDays=14)
add('future','renewals',name='هاست ایمیل',siteId=hq,category='Email hosting',expiresOn=str(today+timedelta(days=40)),warningDays=14)
fixture.write_text(json.dumps(ids))
import openpyxl
w=openpyxl.Workbook();s=w.active;s.title='VLAN';s.append(['ردیف','Interface','Zone','Vlan','IP Address']);s.append([1,1,'Imported Clients',88,'10.88.0.254/24']);w.save(root/'import-test.xlsx')
print('Synthetic fixture ready:',len(ids),'identifiers. No real company secrets used.')
