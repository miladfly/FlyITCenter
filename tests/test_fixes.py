import os,tempfile,threading,unittest
os.environ['ROOJA_DATA']=tempfile.mkdtemp(prefix='rooja-test-')
os.environ['ROOJA_COOKIE_SECURE']='0'
from fastapi.testclient import TestClient
from backend.app import app
from backend.store import BOOTSTRAP,db
from backend import cisco

ADMIN='Strong-Admin-Pass-123'
FINGERPRINT='SHA256:'+'A'*43

def login(client,username,password):
    r=client.post('/api/login',json={'username':username,'password':password})
    if r.status_code==200:client.headers['x-csrf-token']=client.get('/api/me').json()['csrf']
    return r

class FixTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx=TestClient(app);cls.admin=cls.ctx.__enter__()
        assert cls.admin.post('/api/setup',json={'token':BOOTSTRAP,'username':'admin','password':ADMIN}).status_code==200
        login(cls.admin,'admin',ADMIN)
        cls.company=cls.admin.post('/api/companies',json={'name':'A'}).json()['id']
        for name in ('viewer','engineer'):
            assert cls.admin.post('/api/users',json={'username':name,'password':name.title()+'-Password-1','role_id':name,'companies':[cls.company]}).status_code==200

    @classmethod
    def tearDownClass(cls):cls.ctx.__exit__(None,None,None)

    def test_content_length_is_validated(self):
        r=self.admin.post('/api/companies',content=b'{}',headers={'content-length':'abc','content-type':'application/json'})
        self.assertEqual(r.status_code,400)
        def chunks():yield b'{"name":"x"}'
        r=self.admin.post('/api/companies',content=chunks(),headers={'content-type':'application/json'})
        self.assertEqual(r.status_code,411)

    def test_change_own_password(self):
        user=TestClient(app);other=TestClient(app)
        login(user,'viewer','Viewer-Password-1');login(other,'viewer','Viewer-Password-1')
        self.assertEqual(user.post('/api/me/password',json={'currentPassword':'wrong','newPassword':'New-Viewer-Pass-1'}).status_code,401)
        self.assertEqual(user.post('/api/me/password',json={'currentPassword':'Viewer-Password-1','newPassword':'short'}).status_code,422)
        self.assertEqual(user.post('/api/me/password',json={'currentPassword':'Viewer-Password-1','newPassword':'New-Viewer-Pass-1'}).status_code,200)
        self.assertEqual(user.get('/api/me').status_code,200)
        self.assertEqual(other.get('/api/me').status_code,401)
        self.assertEqual(login(TestClient(app),'viewer','Viewer-Password-1').status_code,401)
        self.assertEqual(login(TestClient(app),'viewer','New-Viewer-Pass-1').status_code,200)

    def test_reset_user_password(self):
        users={u['username']:u['id'] for u in self.admin.get('/api/access').json()['users']}
        engineer=TestClient(app);login(engineer,'engineer','Engineer-Password-1')
        # No 'users' permission, the main administrator and oneself are refused.
        self.assertEqual(engineer.post(f"/api/users/{users['viewer']}/password",json={'password':'Reset-Password-12'}).status_code,403)
        self.assertEqual(self.admin.post(f"/api/users/{users['admin']}/password",json={'password':'Reset-Password-12'}).status_code,403)
        self.assertEqual(self.admin.post(f"/api/users/{users['engineer']}/password",json={'password':'short'}).status_code,422)
        self.assertEqual(self.admin.post(f"/api/users/{users['engineer']}/password",json={'password':'Reset-Password-12'}).status_code,200)
        self.assertEqual(engineer.get('/api/me').status_code,401)
        self.assertEqual(login(TestClient(app),'engineer','Reset-Password-12').status_code,200)

    def vault_ids(self):
        return {r['id'] for r in self.admin.get(f'/api/companies/{self.company}/records').json() if r['kind']=='vault'}

    def test_email_secret_removed_with_email_or_client(self):
        base=f'/api/companies/{self.company}/records'
        client=self.admin.post(base+'/clients',json={'name':'Sara','email':'sara@example.com','emailPassword':'mail-secret'}).json()['id']
        linked={r['emailVaultId'] for r in self.admin.get(base).json() if r['id']==client}.pop()
        self.assertIn(linked,self.vault_ids())
        self.assertEqual(self.admin.post(base+'/clients',json={'id':client,'name':'Sara','email':''}).status_code,200)
        self.assertNotIn(linked,self.vault_ids())
        client=self.admin.post(base+'/clients',json={'name':'Reza','email':'reza@example.com','emailPassword':'mail-secret'}).json()['id']
        linked={r['emailVaultId'] for r in self.admin.get(base).json() if r['id']==client}.pop()
        self.assertEqual(self.admin.delete(f'{base}/{client}').status_code,200)
        self.assertNotIn(linked,self.vault_ids())

    def test_email_secret_removed_without_vault_permission(self):
        # A role that can edit and delete, but not open the vault, still clears emails and deletes clients.
        self.admin.post('/api/roles',json={'name':'Editor','permissions':['read','write','delete']})
        role=next(r['id'] for r in self.admin.get('/api/access').json()['roles'] if r['name']=='Editor')
        self.admin.post('/api/users',json={'username':'editor','password':'Editor-Password-1','role_id':role,'companies':[self.company]})
        editor=TestClient(app);login(editor,'editor','Editor-Password-1')
        base=f'/api/companies/{self.company}/records'
        for action in ('clear','delete'):
            client=self.admin.post(base+'/clients',json={'name':'Neda '+action,'email':'neda@example.com','emailPassword':'mail-secret'}).json()['id']
            linked={r['emailVaultId'] for r in self.admin.get(base).json() if r['id']==client}.pop()
            if action=='clear':r=editor.post(base+'/clients',json={'id':client,'name':'Neda '+action,'email':''})
            else:r=editor.delete(f'{base}/{client}')
            self.assertEqual(r.status_code,200,r.text)
            self.assertNotIn(linked,self.vault_ids())

    def test_sign_in_is_not_blocked_by_ssh_collection(self):
        device=self.admin.post(f'/api/companies/{self.company}/records/devices',json={'name':'sw1','ip':'10.0.0.2','ports':24}).json()['id']
        started=threading.Event();release=threading.Event();original=cisco.collect
        def slow(*args):
            started.set();release.wait(10);return {}
        cisco.collect=slow;result={}
        try:
            worker=threading.Thread(target=lambda:result.update(r=self.admin.post(f'/api/companies/{self.company}/devices/{device}/discovery',json={'username':'u','password':'p','fingerprint':FINGERPRINT,'testOnly':True})))
            worker.start();self.assertTrue(started.wait(5))
            signin=threading.Thread(target=lambda:result.update(login=TestClient(app).post('/api/login',json={'username':'admin','password':ADMIN})))
            signin.start();signin.join(3)
            # Sign-in must finish while the SSH session is still open.
            self.assertFalse(signin.is_alive(),'sign-in waited for the SSH collection')
            self.assertEqual(result['login'].status_code,200)
        finally:
            release.set();worker.join(10);cisco.collect=original
        self.assertEqual(result['r'].status_code,200)
        with db() as c:self.assertEqual(c.execute('SELECT fingerprint FROM ssh_pins WHERE device_id=?',(device,)).fetchone()[0],FINGERPRINT)

if __name__=='__main__':unittest.main()
