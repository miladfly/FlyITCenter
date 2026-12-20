import os,tempfile,unittest,io
os.environ['ROOJA_DATA']=tempfile.mkdtemp(prefix='rooja-test-')
os.environ['ROOJA_COOKIE_SECURE']='0'
from fastapi.testclient import TestClient
from backend.app import app
from backend.store import BOOTSTRAP,db,ROOT
from backend.importer import parse
import openpyxl

class SecurityTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.admin=TestClient(app)
  assert cls.admin.post('/api/setup',json={'token':BOOTSTRAP,'username':'admin','password':'Strong-Admin-Pass-123','name':'Test admin'}).status_code==200
  cls.admin.post('/api/login',json={'username':'admin','password':'Strong-Admin-Pass-123'})
  cls.admin.headers['x-csrf-token']=cls.admin.get('/api/me').json()['csrf']
  cls.a=cls.admin.post('/api/companies',json={'name':'Company A'}).json()['id']
  cls.b=cls.admin.post('/api/companies',json={'name':'Company B'}).json()['id']
  cls.admin.post('/api/users',json={'username':'viewer','name':'Viewer','password':'Viewer-Password-123','role_id':'viewer','companies':[cls.a]})
  cls.viewer=TestClient(app);cls.viewer.post('/api/login',json={'username':'viewer','password':'Viewer-Password-123'})
  cls.viewer.headers['x-csrf-token']=cls.viewer.get('/api/me').json()['csrf']

 def test_01_bootstrap_requires_key_and_cannot_repeat(self):
  self.assertEqual(TestClient(app).post('/api/setup',json={'token':'bad'}).status_code,403)
  self.assertEqual(self.admin.post('/api/setup',json={'token':BOOTSTRAP,'username':'x','password':'Long-password-123'}).status_code,409)

 def test_02_auth_and_csrf(self):
  self.assertEqual(TestClient(app).get('/api/companies').status_code,401)
  client=TestClient(app);client.cookies.update(self.admin.cookies)
  self.assertEqual(client.post('/api/companies',json={'name':'CSRF'}).status_code,403)
  self.assertEqual(self.admin.post('/api/companies',headers={'origin':'https://evil.example'},json={'name':'evil'}).status_code,403)

 def test_03_company_isolation_and_readonly(self):
  self.assertEqual([x['id'] for x in self.viewer.get('/api/companies').json()],[self.a])
  self.assertEqual(self.viewer.get(f'/api/companies/{self.b}/records').status_code,403)
  self.assertEqual(self.viewer.post(f'/api/companies/{self.a}/records/clients',json={'name':'blocked'}).status_code,403)
  self.assertEqual(self.viewer.post('/api/users',json={}).status_code,403)

 def test_04_encryption_and_reveal(self):
  secret='SENSITIVE-SECRET-test-9134'
  id=self.admin.post(f'/api/companies/{self.a}/records/vault',json={'name':'Database','username':'root','password':secret,'notes':'private'}).json()['id']
  self.assertNotIn(secret,self.admin.get(f'/api/companies/{self.a}/records').text)
  self.assertFalse(any(x['kind']=='vault' for x in self.viewer.get(f'/api/companies/{self.a}/records').json()))
  self.assertEqual(self.viewer.post(f'/api/companies/{self.a}/vault/{id}/reveal',json={'password':'Viewer-Password-123'}).status_code,403)
  self.assertEqual(self.admin.post(f'/api/companies/{self.a}/vault/{id}/reveal',json={'password':'wrong'}).status_code,401)
  self.assertEqual(self.admin.post(f'/api/companies/{self.a}/vault/{id}/reveal',json={'password':'Strong-Admin-Pass-123'}).json()['password'],secret)
  self.assertNotIn(secret.encode(),(ROOT/'rooja.db').read_bytes())
  events=self.admin.get('/api/audit').json()
  self.assertTrue(any(x['action']=='vault.reveal' for x in events))
  self.assertNotIn(secret,str(events))
  self.assertEqual(self.admin.post(f'/api/companies/{self.b}/records/vault',json={'id':id,'name':'hijack'}).status_code,403)

 def test_04b_secret_rotation(self):
  id=self.admin.post(f'/api/companies/{self.a}/records/vault',json={'name':'Rotate test','password':'old-secret','notes':'preserve me'}).json()['id']
  path=f'/api/companies/{self.a}/vault/{id}'
  self.assertEqual(self.admin.post(path+'/rotate',json={'accountPassword':'wrong','password':'new-secret'}).status_code,401)
  self.assertEqual(self.admin.post(path+'/rotate',json={'accountPassword':'Strong-Admin-Pass-123','password':'new-secret'}).status_code,200)
  revealed=self.admin.post(path+'/reveal',json={'password':'Strong-Admin-Pass-123'}).json()
  self.assertEqual(revealed,{'password':'new-secret','notes':'preserve me'})

 def test_05_validation(self):
  for body in [{'name':'bad VLAN','vid':4095},{'name':'bad VLAN','vid':17,'subnet':'garbage'}]:
   self.assertEqual(self.admin.post(f'/api/companies/{self.a}/records/vlans',json=body).status_code,422)
  self.assertEqual(self.admin.post(f'/api/companies/{self.a}/records/clients',json={'name':'bad IP','ip':'999.1.1.1'}).status_code,422)

 def test_06_scoped_user_manager_cannot_escalate(self):
  self.admin.post('/api/roles',json={'name':'Scoped manager','permissions':['read','users']})
  role=next(r for r in self.admin.get('/api/access').json()['roles'] if r['name']=='Scoped manager')
  self.admin.post('/api/users',json={'username':'manager','password':'Manager-Pass-1234','role_id':role['id'],'companies':[self.a]})
  client=TestClient(app);client.post('/api/login',json={'username':'manager','password':'Manager-Pass-1234'})
  client.headers['x-csrf-token']=client.get('/api/me').json()['csrf']
  for role_id,companies in [('admin',[self.a]),('viewer',[self.b])]:
   self.assertEqual(client.post('/api/users',json={'username':'escalate','password':'Escalated-Pass-123','role_id':role_id,'companies':companies}).status_code,403)
  self.assertEqual(client.post('/api/users',json={'username':'team-member','password':'Team-Member-1234','role_id':'viewer','companies':[self.a]}).status_code,200)

 def test_07_import_preview_commit_and_idempotence(self):
  w=openpyxl.Workbook();s=w.active;s.title='VLAN';s.append(['ردیف','Interface','Zone','Vlan','IP Address']);s.append([1,1,'Finance',17,'192.168.17.253/30'])
  secret=w.create_sheet('Finance');secret.append(['ردیف','ComputerName','IPAddress','Username','Password','توضیحات']);secret.append([1,'finance-vm','192.168.17.254','admin','Imported-private-123','Sensitive note'])
  stream=io.BytesIO();w.save(stream);raw=stream.getvalue();path=f'/api/companies/{self.b}/import'
  site=self.admin.post(f'/api/companies/{self.b}/records/sites',json={'name':'HQ'}).json()['id']
  preview=self.admin.post(path,files={'file':('sample.xlsx',raw)},data={'commit':'false','siteId':site})
  self.assertEqual(preview.json()['counts'],{'vlans':1,'servers':1,'vault':1})
  self.assertNotIn('Imported-private',preview.text)
  self.assertEqual(len(self.admin.get(f'/api/companies/{self.b}/records').json()),1)
  for _ in range(2):self.assertEqual(self.admin.post(path,files={'file':('sample.xlsx',raw)},data={'commit':'true','siteId':site}).status_code,200)
  self.assertEqual(len(self.admin.get(f'/api/companies/{self.b}/records').json()),4)

 def test_08_switch_access_table_is_not_a_device(self):
  w=openpyxl.Workbook();s=w.active
  s.append(['Name','Model','Floor','ISO Image','Uplink Port','Uplink To','VLANs Allowed']);s.append(['Core','Cisco 48','HQ','','Gig 1/0/48','Sophos','17'])
  s.append(['Name','Access Port','Device']);s.append(['Core','Gig 1/0/35,36','ILO-ESX_ILO-Sophos'])
  out=io.BytesIO();w.save(out);items,warnings=parse(out.getvalue())
  self.assertEqual(len([i for i in items if i['kind']=='devices']),1)
  self.assertEqual(len([i for i in items if i['kind']=='links']),2)
  self.assertEqual(len(warnings),1)

 def test_09_deleted_user_sessions_revoked(self):
  u=next(u for u in self.admin.get('/api/access').json()['users'] if u['username']=='viewer')
  self.assertEqual(self.admin.delete('/api/users/'+u['id']).status_code,200)
  self.assertEqual(self.viewer.get('/api/me').status_code,401)

if __name__=='__main__':unittest.main(verbosity=2)
