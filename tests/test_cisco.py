import unittest,socket,threading,time
from unittest.mock import patch
from backend import cisco

OUTPUTS={
 'show version':'Cisco IOS Software, C2960S Software, Version 15.0(2)SE11, RELEASE SOFTWARE\nModel number : WS-C2960S-48TS-L\nSystem serial number : TESTSERIAL123',
 'show interfaces status':'Port Name Status Vlan Duplex Speed Type\nGi1/0/1 Finance PC connected 20 a-full a-1000 10/100/1000BaseTX\nGi1/0/2 Spare notconnect 20 auto auto 10/100/1000BaseTX\nGi1/0/48 Sophos connected trunk a-full a-1000 10/100/1000BaseTX',
 'show interfaces switchport':'Name: Gi1/0/1\nAdministrative Mode: static access\nOperational Mode: static access\nAccess Mode VLAN: 20 (Finance)\nTrunking Native Mode VLAN: 1 (default)\nName: Gi1/0/48\nAdministrative Mode: trunk\nOperational Mode: trunk\nAccess Mode VLAN: 1 (default)\nTrunking Native Mode VLAN: 99 (Management)\nTrunking VLANs Enabled: 20,30,99',
 'show interfaces trunk':'Port Mode Encapsulation Status Native vlan\nGi1/0/48 on 802.1q trunking 99\nPort Vlans allowed on trunk\nGi1/0/48 20,30,99\nPort Vlans allowed and active in management domain\nGi1/0/48 20,30,99',
 'show vlan brief':'1 default active\n20 Finance active\n30 Factory active\n99 Management active',
 'show cdp neighbors detail':'Device ID: Core-02\nInterface: GigabitEthernet1/0/48, Port ID (outgoing port): GigabitEthernet1/0/1\n',
}
class CiscoTests(unittest.TestCase):
 def test_ports_trunks_native_vlan_and_neighbor(self):
  result=cisco.parse(OUTPUTS);self.assertEqual(len(result['ports']),3)
  ports={p['name']:p for p in result['ports']};self.assertEqual(ports['Gi1/0/1']['mode'],'access');self.assertEqual(ports['Gi1/0/1']['accessVlan'],20)
  self.assertEqual(ports['Gi1/0/48']['nativeVlan'],99);self.assertEqual(ports['Gi1/0/48']['allowedVlans'],'20,30,99')
  self.assertEqual(result['identity']['serial'],'TESTSERIAL123');self.assertEqual(result['neighbors'][0]['remotePort'],'Gi1/0/1');self.assertTrue(result['complete'])
 def test_partial_output_is_labeled_and_empty_output_rejected(self):
  result=cisco.parse({'show interfaces status':OUTPUTS['show interfaces status']});self.assertFalse(result['complete']);self.assertTrue(result['warnings'])
  with self.assertRaises(ValueError):cisco.parse({'show interfaces status':'% Authorization failed'})
 def test_loopback_and_metadata_targets_rejected(self):
  for ip in ['127.0.0.1','169.254.169.254','::1','0.0.0.0']:
   with self.assertRaises(ValueError):cisco.target(ip,22)
 def ssh_server(self,enable=False):
  import paramiko
  key=paramiko.RSAKey.generate(2048);listener=socket.socket();listener.bind(('127.0.0.1',0));listener.listen(1);port=listener.getsockname()[1];seen=[];auth=[]
  class Server(paramiko.ServerInterface):
   def check_auth_password(self,username,password):auth.append(username);return paramiko.AUTH_SUCCESSFUL
   def get_allowed_auths(self,username):return 'password'
   def check_channel_request(self,kind,id):return paramiko.OPEN_SUCCEEDED
   def check_channel_pty_request(self,*args):return True
   def check_channel_shell_request(self,*args):return True
  def serve():
   transport=None
   try:
    sock,_=listener.accept();transport=paramiko.Transport(sock);transport.add_server_key(key);transport.start_server(server=Server());channel=transport.accept(4)
    if channel is None:return
    time.sleep(.15);channel.sendall('TestSwitch>' if enable else 'TestSwitch#');buffer=b''
    while True:
     block=channel.recv(1024)
     if not block:break
     buffer+=block
     while b'\n' in buffer:
      line,buffer=buffer.split(b'\n',1);command=line.decode().strip();seen.append(command)
      if command=='enable':
       channel.sendall('Password: ')
       continue
      channel.sendall(command+'\r\n'+OUTPUTS.get(command,'')+'\r\nTestSwitch#')
   except (EOFError,OSError):pass
   finally:
    if transport:transport.close()
    listener.close()
  thread=threading.Thread(target=serve,daemon=True);thread.start();return port,key,seen,auth,thread
 def test_real_ssh_transport_uses_only_fixed_commands(self):
  port,key,seen,auth,thread=self.ssh_server()
  with patch.object(cisco,'target',return_value=('127.0.0.1',port)):
   result=cisco.collect('192.0.2.1',port,'readonly','Synthetic-Ssh-Password',cisco.fingerprint(key))
  thread.join(5);self.assertEqual(seen,['terminal length 0',*cisco.COMMANDS]);self.assertEqual(auth,['readonly']);self.assertEqual(cisco.parse(result)['identity']['serial'],'TESTSERIAL123')
 def test_hostkey_mismatch_stops_before_credentials(self):
  port,key,seen,auth,thread=self.ssh_server()
  with patch.object(cisco,'target',return_value=('127.0.0.1',port)):
   with self.assertRaises(ValueError):cisco.collect('192.0.2.1',port,'readonly','Synthetic-Ssh-Password','SHA256:'+'A'*43)
  thread.join(5);self.assertFalse(auth);self.assertFalse(seen)

 def test_optional_enable_and_connection_only(self):
  port,key,seen,auth,thread=self.ssh_server(True)
  with patch.object(cisco,'target',return_value=('127.0.0.1',port)):
   result=cisco.collect('192.0.2.1',port,'readonly','Synthetic-Ssh-Password',cisco.fingerprint(key),'Synthetic-Enable',True)
  thread.join(5)
  self.assertEqual(result,{})
  self.assertEqual(seen,['enable','Synthetic-Enable'])
