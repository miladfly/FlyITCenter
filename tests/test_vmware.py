"""ESXi wire-format smoke test on an isolated local TLS server."""
import ssl
import subprocess
import tempfile
import threading
import unittest
import xml.etree.ElementTree as ET
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch
from pyVmomi import SoapStubAdapter
from backend import esxi

SERVICE = """<returnval>
<rootFolder type="Folder">group</rootFolder>
<propertyCollector type="PropertyCollector">prop</propertyCollector>
<viewManager type="ViewManager">view</viewManager>
<about><apiType>HostAgent</apiType></about>
<sessionManager type="SessionManager">session</sessionManager></returnval>"""
PROPS = """
<returnval><obj type="HostSystem">host</obj>
<propSet><name>name</name><val xsi:type="xsd:string">test.local</val></propSet>
<propSet><name>summary.hardware</name><val xsi:type="HostHardwareSummary">
<vendor>Test</vendor><model>Host</model><uuid>host-id</uuid><memorySize>8589934592</memorySize>
<cpuMhz>2000</cpuMhz><cpuModel>CPU</cpuModel><numCpuCores>4</numCpuCores></val></propSet>
<propSet><name>summary.quickStats</name><val xsi:type="HostListSummaryQuickStats"><overallCpuUsage>7400</overallCpuUsage><overallMemoryUsage>4096</overallMemoryUsage></val></propSet>
<propSet><name>summary.config.product.fullName</name><val xsi:type="xsd:string">VMware ESXi 7</val></propSet></returnval>
<returnval><obj type="Datastore">ds</obj>
<propSet><name>name</name><val xsi:type="xsd:string">Local</val></propSet>
<propSet><name>summary.capacity</name><val xsi:type="xsd:long">1000</val></propSet>
<propSet><name>summary.freeSpace</name><val xsi:type="xsd:long">120</val></propSet>
<propSet><name>summary.accessible</name><val xsi:type="xsd:boolean">true</val></propSet></returnval>
<returnval><obj type="VirtualMachine">vm</obj>
<propSet><name>name</name><val xsi:type="xsd:string">Finance</val></propSet>
<propSet><name>summary.config</name><val xsi:type="VirtualMachineConfigSummary">
<uuid>vm-id</uuid><memorySizeMB>2048</memorySizeMB><numCpu>2</numCpu></val></propSet>
<propSet><name>summary.runtime.powerState</name><val xsi:type="VirtualMachinePowerState">poweredOn</val></propSet></returnval>"""


class Handler(BaseHTTPRequestHandler):
    def handle(self):
        try:
            super().handle()
        except (BrokenPipeError,ConnectionResetError):
            pass

    def log_message(self,*args):
        pass

    def do_POST(self):
        message = ET.fromstring(self.rfile.read(int(self.headers['content-length'])))
        method = message.find('{*}Body')[0].tag.split('}')[-1]
        self.server.calls.append(method)
        payload = {'RetrieveServiceContent':SERVICE,'Login':'<returnval><userName>test</userName></returnval>',
                   'CreateContainerView':'<returnval type="ContainerView">view-1</returnval>',
                   'RetrieveProperties':PROPS,'DestroyView':'','Logout':''}[method]
        result = f"""<soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/"
          xmlns:xsd="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
          <soapenv:Body><{method}Response xmlns="urn:vim25">{payload}</{method}Response></soapenv:Body></soapenv:Envelope>""".encode()
        self.send_response(200)
        self.send_header('Content-Type','text/xml')
        self.send_header('Content-Length',str(len(result)))
        self.end_headers()
        self.wfile.write(result)


class VmwareTransport(unittest.TestCase):
    def test_https_inventory_and_wrong_certificate(self):
        with tempfile.TemporaryDirectory() as folder:
            cert, key = Path(folder)/'cert.pem', Path(folder)/'key.pem'
            subprocess.run(['openssl','req','-x509','-newkey','rsa:2048','-nodes','-keyout',key,'-out',cert,'-days','1','-subj','/CN=test'],check=True,capture_output=True)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert,key)
            with HTTPServer(('127.0.0.1',0), Handler) as server:
                server.calls=[]
                server.socket=ctx.wrap_socket(server.socket,server_side=True)
                threading.Thread(target=server.serve_forever,daemon=True).start()
                try:
                    import hashlib
                    fingerprint=hashlib.sha256(ssl.PEM_cert_to_DER_cert(cert.read_text())).hexdigest()
                    def stub(**kwargs):
                        kwargs['port']=server.server_port
                        return SoapStubAdapter(**kwargs)
                    with patch('pyVmomi.SoapStubAdapter',stub):
                        with self.assertRaises(esxi.HostIdentityError):
                            esxi.collect('127.0.0.1','test','example','0'*64)
                        self.assertEqual(server.calls,[])
                        inventory=esxi.collect('127.0.0.1','test','example',fingerprint)
                    self.assertEqual(inventory['datastores'][0]['freePct'],12)
                    self.assertEqual(inventory['cpuPct'],92.5)
                    self.assertEqual(inventory['ramPct'],50)
                    self.assertEqual(inventory['uuid'],'host-id')
                    self.assertEqual(inventory['vms'][0]['uuid'],'vm-id')
                    self.assertEqual(server.calls,['RetrieveServiceContent','Login','CreateContainerView','RetrieveProperties','DestroyView','Logout'])
                finally:
                    server.shutdown()
