import io,json,sqlite3,tempfile,unittest,secrets
from pathlib import Path
from datetime import date,timedelta
import openpyxl
# Both suites use the same isolated test process; no production data is loaded.
from test_security import app,BOOTSTRAP,ROOT,db
from fastapi.testclient import TestClient
from backend.domain import renewal_alerts
from backend.migrations import migrate

class InventoryV2Tests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.api=TestClient(app)
  if cls.api.get('/api/status').json()['setup']:
   cls.api.post('/api/setup',json={'token':BOOTSTRAP,'username':'admin','password':'Strong-Admin-Pass-123'})
  cls.api.post('/api/login',json={'username':'admin','password':'Strong-Admin-Pass-123'})
  cls.api.headers['x-csrf-token']=cls.api.get('/api/me').json()['csrf']
 def setUp(self):
  self.company=self.api.post('/api/companies',json={'name':'Inventory '+secrets.token_hex(3)}).json()['id']
  self.other=self.api.post('/api/companies',json={'name':'Other'}).json()['id']
  self.hq=self.save('sites',name='HQ')['id'];self.factory=self.save('sites',name='Factory')['id'];self.hall=self.save('sites',name='Hall 3',parentId=self.factory)['id']
 def save(self,kind,company=None,code=200,**body):
  r=self.api.post(f'/api/companies/{company or self.company}/records/{kind}',json=body)
  self.assertEqual(r.status_code,code,r.text)
  return r.json()
 def records(self):return self.api.get(f'/api/companies/{self.company}/records').json()
 def row(self,id):return next(r for r in self.records() if r['id']==id)
 def test_location_cycles_cross_company_and_delete_guard(self):
  self.save('sites',id=self.factory,name='Factory',parentId=self.hall,code=422)
  self.save('sites',name='Foreign parent',parentId=self.hq,company=self.other,code=422)
  self.assertEqual(self.api.delete(f'/api/companies/{self.company}/records/{self.factory}').status_code,409)
 def test_vlan_ids_are_local_to_sites(self):
  self.save('vlans',name='HQ clients',siteId=self.hq,vid=20,subnet='10.20.0.0/24')
  self.save('vlans',name='Factory clients',siteId=self.factory,vid=20,subnet='10.30.0.0/24')
  self.save('vlans',name='Duplicate',siteId=self.hq,vid=20,code=422)
 def test_tunnel_different_vlan_ids_and_endpoint_scope(self):
  a=self.save('vlans',name='HQ clients',siteId=self.hq,vid=20)['id']
  b=self.save('vlans',name='Factory clients',siteId=self.factory,vid=30)['id']
  link=self.save('circuits',name='Tehran to factory',fromSiteId=self.hq,toSiteId=self.factory,medium='tunnel',protocol='IPsec',localVlanId=a,remoteVlanId=b)['id']
  self.assertEqual(self.row(link)['remoteVlanId'],b)
  self.save('circuits',name='Wrong side',fromSiteId=self.hq,toSiteId=self.factory,medium='tunnel',protocol='IPsec',localVlanId=b,code=422)
  self.save('circuits',name='Missing protocol',fromSiteId=self.hq,toSiteId=self.factory,medium='tunnel',code=422)
 def test_host_vm_relation_and_delete_guard(self):
  host=self.save('hosts',name='ESXi1',siteId=self.hq,platform='ESXi')['id']
  self.save('servers',name='Finance VM',siteId=self.hq,hostId=host,ip='10.0.0.10')
  self.save('hosts',id=host,name='Moved host',siteId=self.factory,code=422)
  self.save('servers',name='Wrong site VM',siteId=self.factory,hostId=host,code=422)
  self.save('servers',company=self.other,name='Foreign host VM',hostId=host,code=422)
  self.assertEqual(self.api.delete(f'/api/companies/{self.company}/records/{host}').status_code,409)
 def test_port_bounds_and_destination_persistence(self):
  a=self.save('devices',name='Core',siteId=self.hq,model='2960S',ports=48)['id']
  b=self.save('devices',name='Sophos',siteId=self.hq,ports=8)['id']
  link=self.save('links',name='Core to Sophos',sourceId=a,sourcePort='48',targetId=b,targetPort='1',medium='ethernet',purpose='uplink')['id']
  self.assertEqual(self.row(link)['target'],'Sophos')
  self.save('links',name='Occupied port',sourceId=a,sourcePort='48',targetId=b,targetPort='2',code=422)
  self.save('links',name='Loop',sourceId=a,sourcePort='Gig 1/0/10',targetId=a,targetPort='10',code=422)
  self.save('links',name='Invalid port',sourceId=a,sourcePort='49',targetId=b,targetPort='2',code=422)
  self.save('devices',id=a,name='Core',siteId=self.hq,ports=24,code=422)
 def test_email_password_encrypted_and_hidden_from_readers(self):
  client=self.save('clients',name='Test Person',siteId=self.hq,email='person@example.test',emailPassword='MAIL-SECRET-ONLY-V2',extension='201',voip='10.0.1.20')['id']
  record=self.row(client);vault=record['emailVaultId']
  self.assertNotIn('MAIL-SECRET-ONLY-V2',json.dumps(self.records()))
  self.assertNotIn(b'MAIL-SECRET-ONLY-V2',(ROOT/'rooja.db').read_bytes())
  revealed=self.api.post(f'/api/companies/{self.company}/vault/{vault}/reveal',json={'password':'Strong-Admin-Pass-123'}).json()
  self.assertEqual(revealed['password'],'MAIL-SECRET-ONLY-V2')
  self.save('clients',id=client,name='Test Person',siteId=self.hq,email='person@example.test',extension='202')
  self.assertEqual(self.row(client)['emailVaultId'],vault)
  username='readonly-'+secrets.token_hex(4)
  self.api.post('/api/users',json={'username':username,'password':'ReadOnly-Password-123','role_id':'viewer','companies':[self.company]})
  viewer=TestClient(app);viewer.post('/api/login',json={'username':username,'password':'ReadOnly-Password-123'})
  self.assertFalse(any(r['kind']=='vault' for r in viewer.get(f'/api/companies/{self.company}/records').json()))
 def test_import_requires_company_owned_site_and_is_site_specific(self):
  w=openpyxl.Workbook();s=w.active;s.title='VLAN';s.append(['ردیف','Interface','Zone','Vlan','IP Address']);s.append([1,1,'Clients',20,'10.20.0.254/24'])
  stream=io.BytesIO();w.save(stream);raw=stream.getvalue();path=f'/api/companies/{self.company}/import'
  def imp(site,commit=True,url=path):return self.api.post(url,files={'file':('sample.xlsx',raw)},data={'siteId':site,'commit':str(commit).lower()})
  self.assertEqual(imp('').status_code,422)
  self.assertEqual(imp(self.hq,url=f'/api/companies/{self.other}/import').status_code,422)
  self.assertEqual(imp(self.hq,False).status_code,200)
  self.assertFalse(any(r['kind']=='vlans' for r in self.records()))
  for site in [self.hq,self.hq,self.factory]:self.assertEqual(imp(site).status_code,200)
  vlans=[r for r in self.records() if r['kind']=='vlans'];self.assertEqual(len(vlans),2);self.assertEqual({r['siteId'] for r in vlans},{self.hq,self.factory})
  s.cell(2,3).value='Conflicting name';stream=io.BytesIO();w.save(stream);raw=stream.getvalue()
  result=imp(self.hq);self.assertEqual(result.status_code,200);self.assertEqual(result.json()['summary']['conflict'],1);self.assertEqual(result.json()['summary']['archived'],1)
  self.assertEqual(len([r for r in self.records() if r['kind']=='vlans']),2)
 def test_import_error_identifies_cell_without_echoing_its_value(self):
  w=openpyxl.Workbook();s=w.active;s.title='Clients';s.append(['ردیف','نام و نام خانوادگی','Username','Computer Name','IP Address','Description']);s.append([1,'Person','user','PC','synthetic-sensitive-value','private description'])
  stream=io.BytesIO();w.save(stream)
  r=self.api.post(f'/api/companies/{self.company}/import',files={'file':('test.xlsx',stream.getvalue())},data={'siteId':self.hq,'commit':'false'})
  self.assertEqual(r.status_code,200)
  entry=next(d for d in r.json()['details'] if d['status']=='rejected')
  self.assertEqual((entry['sheet'],entry['row'],entry['column']),('Clients',2,'E'))
  self.assertEqual(r.json()['summary']['archive_ready'],1)
  self.assertNotIn('synthetic-sensitive-value',r.text);self.assertNotIn('private description',r.text)

 def test_expiry_boundary_and_zero_day_warning(self):
  today=date(2026,12,11)
  records={str(n):{'id':str(n),'kind':'renewals','name':str(n),'expiresOn':str(today+timedelta(days=n)),'warningDays':14} for n in [-1,0,14,15]}
  alerts=renewal_alerts(records,today);self.assertEqual([a['daysRemaining'] for a in alerts],[-1,0,14])
  records['14']['warningDays']=0
  self.assertEqual([a['daysRemaining'] for a in renewal_alerts(records,today)],[-1,0])
  self.save('renewals',name='Invalid',expiresOn='2026-99-99',code=422)
 def test_migration_preserves_ciphertext_ids_and_is_idempotent(self):
  root=Path(tempfile.mkdtemp(prefix='fly-v1-migration-'))
  with sqlite3.connect(root/'rooja.db') as c:
   c.executescript('CREATE TABLE companies(id TEXT PRIMARY KEY,name TEXT);CREATE TABLE records(id TEXT PRIMARY KEY,company_id TEXT,kind TEXT,data TEXT,secret TEXT);')
   c.execute('INSERT INTO companies VALUES(?,?)',('a','Old company'))
   c.execute('INSERT INTO records VALUES(?,?,?,?,?)',('old-vault','a','vault',json.dumps({'name':'Existing'}),'opaque-v1-ciphertext'))
   c.execute('INSERT INTO records VALUES(?,?,?,?,?)',('old-client','a','clients',json.dumps({'name':'Existing person','ip':'10.0.0.2'}),None))
  migrate(root);migrate(root)
  with sqlite3.connect(root/'rooja.db') as c:
   self.assertEqual(c.execute("SELECT secret FROM records WHERE id='old-vault'").fetchone()[0],'opaque-v1-ciphertext')
   self.assertEqual(json.loads(c.execute("SELECT data FROM records WHERE id='old-client'").fetchone()[0])['siteId'],'')
   self.assertEqual(c.execute('SELECT COUNT(*) FROM schema_migrations').fetchone()[0],1)
  self.assertEqual(len(list((root/'backups').glob('*.db'))),1)


 def test_partial_import_report_history_and_changed_archive(self):
  from backend.store import decrypt
  w=openpyxl.Workbook();s=w.active;s.title='Clients'
  s.append(['Name','Last name','Computer Name','Client IP','Phone IP','Extention'])
  s.append(['Test','Person','PC','10.0.0.5','10.0.2.5',123])
  s.append(['Bad','Address','PC2','private-invalid-value','',''])
  free=w.create_sheet('Free form');free.append(['private-archive-value'])
  def imp():
   stream=io.BytesIO();w.save(stream)
   r=self.api.post(f'/api/companies/{self.company}/import',files={'file':('mixed.xlsx',stream.getvalue())},data={'siteId':self.hq,'commit':'true'})
   self.assertEqual(r.status_code,200,r.text);return r
  r=imp();report=r.json()
  self.assertEqual(report['summary']['imported'],1);self.assertEqual(report['summary']['rejected'],1);self.assertEqual(report['summary']['archived'],2)
  self.assertNotIn('private-',r.text)
  client=next(r for r in self.records() if r['kind']=='clients')
  self.assertEqual((client['name'],client['extension'],client['voip']),('Test Person','123','10.0.2.5'))
  with db() as c:
   rows=c.execute('SELECT * FROM records WHERE company_id=? AND kind=?',(self.company,'vault')).fetchall()
   self.assertTrue(all('private-' not in row['data'] and 'private-' not in row['secret'] for row in rows))
   notes=' '.join(decrypt(row['secret'],self.company+':'+row['id'])['notes'] for row in rows)
   self.assertIn('private-invalid-value',notes);self.assertIn('private-archive-value',notes)
  self.assertEqual(imp().json()['new'],0)
  free.cell(1,1).value='private-updated-archive'
  self.assertEqual(imp().json()['summary']['archived'],1)
  history=self.api.get(f'/api/companies/{self.company}/imports').json();self.assertEqual(len(history),3)
  self.assertEqual(self.api.get(f'/api/companies/{self.company}/imports/{report['id']}').json(),report)
  self.assertEqual(self.api.get(f'/api/companies/{self.other}/imports/{report['id']}').status_code,404)

 def test_backup_encryption_restore_and_authorization(self):
  from backend.backup import unpack,seal
  from backend.store import ROOT
  admin='Strong-Admin-Pass-123';password='Synthetic-Backup-Pass-123'
  vault=self.save('vault',name='Backup test',password='Synthetic-Vault-Secret-123',notes='Synthetic-private-note')['id']
  endpoint='/api/backup/export';body={'accountPassword':admin,'backupPassword':password}
  self.assertEqual(self.api.post(endpoint,json=dict(body,accountPassword='wrong')).status_code,403)
  self.assertEqual(self.api.post(endpoint,json=dict(body,backupPassword='short')).status_code,422)
  csrf=self.api.headers.pop('x-csrf-token');self.assertEqual(self.api.post(endpoint,json=body).status_code,403);self.api.headers['x-csrf-token']=csrf
  role_name='Backup viewer '+secrets.token_hex(4)
  self.api.post('/api/roles',json={'name':role_name,'permissions':['read','users']})
  viewer_role=next(r['id'] for r in self.api.get('/api/access').json()['roles'] if r['name']==role_name)
  self.api.post('/api/users',json={'username':'backup-viewer-'+self.company,'name':'Viewer','password':admin,'role_id':viewer_role,'companies':[self.company]})
  viewer=TestClient(app);viewer.post('/api/login',json={'username':'backup-viewer-'+self.company,'password':admin});viewer.headers['x-csrf-token']=viewer.get('/api/me').json()['csrf']
  self.assertEqual(viewer.post(endpoint,json=body).status_code,403)
  response=self.api.post(endpoint,json=body);self.assertEqual(response.status_code,200);blob=response.content
  self.assertNotIn(b'Synthetic-Vault-Secret',blob);self.assertNotIn(b'Synthetic-private-note',blob)
  self.save('clients',name='Created after backup',siteId=self.hq,ip='10.1.1.4')
  before=len(self.records())
  def restore(raw=blob,pw=password,**extra):return self.api.post('/api/backup/restore',files={'file':('test.flybackup',raw)},data=dict(accountPassword=admin,backupPassword=pw,**extra))
  self.assertEqual(restore(pw='Incorrect-Backup-Password').status_code,422)
  self.assertEqual(restore(raw=blob[:-1]+bytes([blob[-1]^1])).status_code,422)
  self.assertEqual(len(self.records()),before)
  preview=restore();self.assertEqual(preview.status_code,200);self.assertNotIn('Synthetic-private',preview.text)
  self.assertEqual(restore(confirm='RESTORE',fingerprint='wrong').status_code,409)
  self.assertEqual(viewer.post('/api/backup/restore',files={'file':('test.flybackup',blob)},data={'accountPassword':admin,'backupPassword':password}).status_code,403)
  restored=restore(confirm='RESTORE',fingerprint=preview.json()['fingerprint']);self.assertEqual(restored.status_code,200,restored.text)
  self.assertEqual(self.api.get('/api/me').status_code,401);self.assertEqual(viewer.get('/api/me').status_code,401)
  self.api.post('/api/login',json={'username':'admin','password':admin});self.api.headers['x-csrf-token']=self.api.get('/api/me').json()['csrf']
  self.assertFalse(any(r['name']=='Created after backup' for r in self.records()))
  revealed=self.api.post(f'/api/companies/{self.company}/vault/{vault}/reveal',json={'password':admin});self.assertEqual(revealed.json()['password'],'Synthetic-Vault-Secret-123')
  safety=(ROOT/'backups'/restored.json()['safetyCopy']).read_bytes();payload=unpack(safety,password)
  self.assertTrue(any('Created after backup' in r['data'] for r in payload['tables']['records']))
  # Portability: decrypt ciphertext written using a different installation key.
  import base64
  from cryptography.hazmat.primitives.ciphers.aead import AESGCM
  from backend.store import decrypt
  oldkey=secrets.token_bytes(32);payload=unpack(blob,password);payload['vaultKey']=oldkey.hex()
  for row in payload['tables']['records']:
   if row['secret']:
    context=row['company_id']+':'+row['id'];plain=decrypt(row['secret'],context);nonce=secrets.token_bytes(12)
    row['secret']=base64.b64encode(nonce+AESGCM(oldkey).encrypt(nonce,json.dumps(plain).encode(),context.encode())).decode()
  portable=unpack(seal(payload,password),password)
  item=next(r for r in portable['tables']['records'] if r['id']==vault)
  self.assertEqual(decrypt(item['secret'],self.company+':'+vault)['password'],'Synthetic-Vault-Secret-123')
  previous_format=unpack(blob,password);previous_format['tables'].pop('discovery_runs')
  self.assertEqual(unpack(seal(previous_format,password),password)['tables']['discovery_runs'],[])

 def test_reclassification_preserves_identity_and_legacy_import_deduplicates(self):
  from backend.import_service import record_id
  from backend.store import decrypt
  old={'name':'ACC-NEW','ip':'','network':'Sheet1','type':'server','description':'','siteId':self.hq}
  id=record_id(self.company,old,'servers')
  with db() as c:c.execute('INSERT INTO records VALUES(?,?,?,?,?)',(id,self.company,'servers',json.dumps(old),None))
  path=f'/api/companies/{self.company}/records/{id}/reclassify'
  self.assertEqual(self.api.post(path,json={'kind':'clients'}).status_code,200)
  row=self.row(id);self.assertEqual(row['kind'],'clients');self.assertEqual(row['hostname'],'ACC-NEW');self.assertEqual(row['siteId'],self.hq)
  with db() as c:
   saved=c.execute("SELECT * FROM records WHERE company_id=? AND kind='vault'",(self.company,)).fetchone()
   self.assertIn('server',decrypt(saved['secret'],self.company+':'+saved['id'])['notes'])
  w=openpyxl.Workbook();s=w.active;s.title='Sheet1';s.append(['ComputerName','IP Address']);s.append(['ACC-NEW','']);out=io.BytesIO();w.save(out)
  r=self.api.post(f'/api/companies/{self.company}/import',files={'file':('test.xlsx',out.getvalue())},data={'siteId':self.hq,'commit':'true'})
  self.assertEqual(r.status_code,200);self.assertEqual(r.json()['new'],0)
  self.assertEqual(self.api.post(f'/api/companies/{self.other}/records/{id}/reclassify',json={'kind':'servers'}).status_code,404)

 def test_discovery_preview_accept_and_scope(self):
  from test_cisco import OUTPUTS
  device=self.save('devices',name='Core',ip='192.0.2.10',siteId=self.hq,ports=48,serial='TESTSERIAL123')['id'];path=f'/api/companies/{self.company}/devices/{device}/discovery'
  before=self.row(device)
  r=self.api.post(path+'/text',json={'outputs':OUTPUTS});self.assertEqual(r.status_code,200,r.text);snapshot=r.json();self.assertEqual(snapshot['state'],'pending')
  self.assertEqual(self.row(device),before)
  self.assertEqual(self.api.post(path+'/'+snapshot['id']+'/accept').status_code,200)
  self.assertEqual(self.row(device)['model'],'WS-C2960S-48TS-L')
  self.assertEqual(self.row(device)['_sync']['ports']['48']['mode'],'trunk')
  history=self.api.get(path).json();self.assertEqual(history[0]['state'],'accepted')
  other=f'/api/companies/{self.other}/devices/{device}/discovery'
  self.assertEqual(self.api.get(other).status_code,404);self.assertEqual(self.api.post(other+'/'+snapshot['id']+'/accept').status_code,404)
  bad=dict(OUTPUTS);bad['show version']=bad['show version'].replace('TESTSERIAL123','OTHER-SERIAL')
  self.assertEqual(self.api.post(path+'/text',json={'outputs':bad}).status_code,409)
  self.assertEqual(self.api.post(path+'/text',json={'outputs':{'show running-config':'secret'}}).status_code,422)
  changed=dict(OUTPUTS);changed['show interfaces switchport']=changed['show interfaces switchport'].replace('20 (Finance)','30 (Factory)')
  r=self.api.post(path+'/text',json={'outputs':changed});self.assertEqual(r.status_code,200);self.assertTrue(r.json()['changes']['changed'])
  self.save('devices',id=device,name='Core',ip='192.0.2.11',siteId=self.hq,ports=48,serial='TESTSERIAL123')
  self.assertEqual(self.api.post(path+'/'+r.json()['id']+'/accept').status_code,409)

 def test_discovery_viewer_cannot_collect_or_accept(self):
  from test_cisco import OUTPUTS
  device=self.save('devices',name='Read scope switch',ip='192.0.2.10',siteId=self.hq,ports=48)['id']
  path=f'/api/companies/{self.company}/devices/{device}/discovery'
  snapshot=self.api.post(path+'/text',json={'outputs':OUTPUTS}).json()
  username='discovery-viewer-'+secrets.token_hex(4)
  self.api.post('/api/users',json={'username':username,'name':'Viewer','password':'Synthetic-Viewer-123','role_id':'viewer','companies':[self.company]})
  viewer=TestClient(app);viewer.post('/api/login',json={'username':username,'password':'Synthetic-Viewer-123'});viewer.headers['x-csrf-token']=viewer.get('/api/me').json()['csrf']
  self.assertEqual(viewer.get(path).status_code,200)
  self.assertEqual(viewer.post(path+'/text',json={'outputs':OUTPUTS}).status_code,403)
  self.assertEqual(viewer.post(path+'/'+snapshot['id']+'/accept').status_code,403)
  self.assertEqual(viewer.get(f'/api/companies/{self.other}/devices/{device}/discovery').status_code,403)

 def role_client(self,permissions):
  name='role-'+secrets.token_hex(5)
  self.assertEqual(self.api.post('/api/roles',json={'name':name,'permissions':permissions}).status_code,200)
  role=next(r for r in self.api.get('/api/access').json()['roles'] if r['name']==name)
  login={'username':name,'password':'Test-Account-Pass-123'}
  self.assertEqual(self.api.post('/api/users',json={**login,'role_id':role['id'],'companies':[self.company]}).status_code,200)
  client=TestClient(app)
  client.post('/api/login',json=login)
  client.headers['x-csrf-token']=client.get('/api/me').json()['csrf']
  return client,role

 def test_delete_is_independent_and_company_scoped(self):
  base=f'/api/companies/{self.company}/records/'
  device=self.save('devices',name='Temporary',ports=24)['id']
  for perms in (['read'],['read','write','vault'],['read','vault']):
   client,role=self.role_client(perms)
   self.assertEqual(client.delete(base+device).status_code,403)
   if 'write' not in perms:
    self.assertEqual(client.post(base+'vault',json={'name':'blocked'}).status_code,403)
    self.assertEqual(client.post(base+'clients',json={'name':'blocked'}).status_code,403)
  client,role=self.role_client(['read','delete'])
  self.assertEqual(client.delete(f'/api/companies/{self.other}/records/'+device).status_code,403)
  self.assertEqual(client.post(base+'devices',json={'name':'blocked'}).status_code,403)
  self.assertEqual(client.delete(base+self.save('vault',name='secret')['id']).status_code,403)
  self.assertEqual(client.delete(base+device).status_code,200)
  self.assertEqual(self.api.delete('/api/roles/'+role['id']).status_code,409)
  self.assertEqual(self.api.post('/api/roles',json={**role,'permissions':['read']}).status_code,200)
  self.assertEqual(client.get('/api/me').status_code,401)
  self.assertEqual(self.api.delete('/api/companies/'+self.company).status_code,409)
  self.assertEqual(self.api.delete('/api/companies/'+self.other).status_code,200)

 def test_switch_trust_and_deletion(self):
  from unittest.mock import patch
  from test_cisco import OUTPUTS
  device=self.save('devices',name='Fixture',ip='192.0.2.1',ports=48)['id']
  base=f'/api/companies/{self.company}/devices/{device}'
  fingerprint='SHA256:'+'A'*43
  body={'username':'operator','password':'Synthetic','fingerprint':fingerprint,'testOnly':True}
  with patch('backend.cisco.probe',return_value=fingerprint),patch('backend.cisco.collect',return_value=OUTPUTS) as collect:
   self.assertFalse(self.api.post(base+'/ssh-key',json={}).json()['trusted'])
   self.assertEqual(self.api.post(base+'/discovery',json=body).status_code,200)
   self.assertTrue(self.api.post(base+'/ssh-key',json={}).json()['trusted'])
   self.assertEqual(self.api.get(base+'/discovery').json(),[])
   self.assertEqual(self.api.post(base+'/discovery',json={**body,'fingerprint':'SHA256:'+'B'*43}).status_code,409)
   self.assertEqual(collect.call_count,1)
   vault=self.save('vault',name='SW',password='Test-SSH')['id']
   body.update(testOnly=False,password='',vaultId=vault,accountPassword='Strong-Admin-Pass-123')
   self.assertEqual(self.api.post(base+'/discovery',json=body).status_code,200)
   self.assertEqual(collect.call_args.args[3],'Test-SSH')
  self.assertEqual(self.api.delete(f'/api/companies/{self.company}/records/'+device).status_code,200)
  with db() as conn:
   for table in ('ssh_pins','discovery_runs'):
    self.assertIsNone(conn.execute('SELECT 1 FROM '+table+' WHERE device_id=?',(device,)).fetchone())

 def test_switch_updates_existing_links_and_vlan_only_at_same_site(self):
  from test_cisco import OUTPUTS
  from unittest.mock import patch
  device=self.save('devices',name='main',model='Excel',ports=48,siteId=self.hq,ip='192.0.2.3')['id']
  peer=self.save('devices',name='Core-02',ports=48,siteId=self.hq)['id']
  link=self.save('links',name='old',sourceId=device,sourcePort='48',target='Old',vlans='2')['id']
  vlan=self.save('vlans',siteId=self.hq,vid=20,name='Old',subnet='192.0.2.0/24')['id']
  other=self.save('vlans',siteId=self.factory,vid=20,name='Other')['id']
  path=f'/api/companies/{self.company}/devices/{device}/discovery'
  with patch('backend.cisco.collect',return_value=OUTPUTS):
   for cycle in range(2):
    response=self.api.post(path,json={'username':'test','password':'demo','fingerprint':'SHA256:'+'A'*43})
    self.assertEqual(response.status_code,200,response.text)
    self.assertEqual(response.json()['state'],'accepted')
  self.assertEqual(self.row(device)['model'],'WS-C2960S-48TS-L')
  self.assertEqual(self.row(link)['targetId'],peer)
  self.assertEqual(self.row(link)['vlans'],'20,30,99')
  self.assertEqual(self.row(vlan)['name'],'Finance')
  self.assertEqual(self.row(vlan)['subnet'],'192.0.2.0/24')
  self.assertEqual(self.row(other)['name'],'Other')
  self.assertEqual(len([r for r in self.records() if r['kind']=='links']),1)

 def test_vmware_sync_idempotent_scoped_and_pinned(self):
  from unittest.mock import patch
  host=self.save('hosts',name='Test',siteId=self.hq,ip='192.0.2.25',platform='ESXi')['id']
  vm=self.save('servers',name='Finance',ip='192.0.2.50',siteId=self.hq,description='keep')['id']
  machine=dict(uuid='vm-1',name='Finance',ip='192.0.2.50',os='Linux',cpu=4,ram=8192,power='poweredOn')
  inventory=dict(uuid='host-1',hostname='test',version='7',model='New',vms=[machine,dict(machine,name='DB',uuid='vm-2',ip=None)])
  base=f'/api/companies/{self.company}/hosts/{host}/esxi/'
  credentials=dict(fingerprint='a'*64,username='test',password='demo')
  viewer,_=self.role_client(['read'])
  self.assertEqual(viewer.post(base+'certificate').status_code,403)
  self.assertEqual(viewer.post(base+'sync',json=credentials).status_code,403)
  with patch('backend.esxi.collect',return_value=inventory) as collector:
   result=self.api.post(base+'sync',json=credentials)
   self.assertEqual(result.status_code,200,result.text)
   self.assertEqual(result.json()['created'],1)
   self.assertEqual(self.row(vm)['hostId'],host)
   self.assertEqual(self.row(vm)['description'],'keep')
   self.assertEqual(self.api.post(base+'sync',json=dict(credentials,fingerprint='b'*64)).status_code,409)
   self.assertEqual(collector.call_count,1)
   machine.update(name='Renamed',ip=None)
   inventory['vms']=[machine]
   result=self.api.post(base+'sync',json=credentials)
   self.assertEqual(result.json()['unseen'],['DB'])
   self.assertEqual(self.row(vm)['name'],'Renamed')
   self.assertEqual(self.row(vm)['ip'],'192.0.2.50')
   inventory.update(uuid='other',model='Different')
   self.assertEqual(self.api.post(base+'sync',json=credentials).status_code,409)
   self.assertEqual(self.row(host)['model'],'New')
