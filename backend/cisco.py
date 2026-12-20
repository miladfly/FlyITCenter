"""Fixed read-only Cisco IOS collector and parsers. Never reads running-config."""
import base64,hashlib,ipaddress,re,socket,time

COMMANDS=('show version','show interfaces status','show interfaces switchport','show interfaces trunk','show vlan brief','show cdp neighbors detail')
PROMPT=re.compile(r'(?:^|\n)([\w.()/:-]+[>#])\s*$')

def fingerprint(key):return 'SHA256:'+base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip('=')

def target(ip,port):
    addr=ipaddress.ip_address(ip)
    if addr.is_loopback or addr.is_unspecified or addr.is_multicast or addr.is_link_local:raise ValueError('Use the switch management IP; loopback/link-local targets are not supported')
    port=int(port)
    if not 1<=port<=65535:raise ValueError('Invalid SSH port')
    return str(addr),port

def probe(ip,port):
    import paramiko
    ip,port=target(ip,port)
    with socket.create_connection((ip,port),timeout=8) as sock:
        transport=paramiko.Transport(sock)
        try:transport.start_client(timeout=8);return fingerprint(transport.get_remote_server_key())
        finally:transport.close()

def collect(ip,port,username,password,expected,enable="",test_only=False):
    import paramiko
    ip,port=target(ip,port)
    if not re.fullmatch(r'SHA256:[A-Za-z0-9+/]{43}',expected or ''):raise ValueError('Enter the verified SSH SHA256 fingerprint')
    class Pinned(paramiko.MissingHostKeyPolicy):
        def missing_host_key(self,client,hostname,key):
            if fingerprint(key)!=expected:raise ValueError('SSH host key mismatch; connection stopped before authentication')
    client=paramiko.SSHClient();client.set_missing_host_key_policy(Pinned())
    deadline=time.monotonic()+90
    try:
        try:client.connect(ip,port=port,username=username,password=password,timeout=8,banner_timeout=8,auth_timeout=8,allow_agent=False,look_for_keys=False,channel_timeout=8)
        except paramiko.AuthenticationException:raise ValueError("ورود SSH ناموفق بود / SSH authentication failed") from None
        channel=client.invoke_shell(width=240,height=1000);channel.settimeout(1)
        def read(allow_password=False):
            chunks=[];size=0;until=min(deadline,time.monotonic()+18)
            while time.monotonic()<until:
                try:block=channel.recv(65536)
                except socket.timeout:continue
                if not block:raise ValueError('SSH channel closed before command completion')
                size+=len(block)
                if size>2_000_000:raise ValueError('Switch output exceeds limit')
                chunks.append(block.decode('utf-8','replace'))
                output=''.join(chunks).replace('\r','')
                if PROMPT.search(output) or (allow_password and re.search(r'(?i)password:\s*$',output)):return output
            raise ValueError('Switch response timed out or prompt was not recognized')
        banner=read()
        if banner.rstrip().endswith('>'):
            if not enable:raise ValueError('رمز Enable را در تنظیمات پیشرفته وارد کنید / Enable password required')
            channel.sendall('enable\n')
            banner=read(True)
            if re.search(r'(?i)password:\s*$',banner):
                channel.sendall(enable+'\n')
                banner=read(True)
        if not banner.rstrip().endswith('#'):raise ValueError('دسترسی Enable تأیید نشد / Enable failed')
        if test_only:return {}
        channel.sendall('terminal length 0\n');read()
        output={}
        for command in COMMANDS:
            if time.monotonic()>deadline:raise ValueError('Collection timed out')
            channel.sendall(command+'\n');output[command]=read()
        return output
    finally:client.close()

def interface(value):
    value=value.strip()
    for long,short in [('TenGigabitEthernet','Te'),('GigabitEthernet','Gi'),('FastEthernet','Fa'),('Port-channel','Po'),('Ethernet','Eth')]:
        if value.lower().startswith(long.lower()):return short+value[len(long):]
    return value

def parse(outputs):
    ports={};warnings=[];vlans=[];neighbors=[]
    def port(name):
        name=interface(name);return ports.setdefault(name,{'name':name})
    for command in COMMANDS:
        raw=outputs.get(command,'')
        if not raw or re.search(r'%\s*(?:Invalid|Error|Ambiguous|Incomplete|Authorization)',raw,re.I):warnings.append(command+': unavailable or unauthorized')
    status=outputs.get('show interfaces status','')
    for line in status.splitlines():
        m=re.match(r'^\s*((?:Gi|Fa|Te|Eth|Po)\S+)\s+(.*?)\s+(connected|notconnect|disabled|err-disabled|inactive|sfpAbsent|monitoring)\s+(\S+)\s+(\S+)\s+(\S+)(?:\s+(.*))?$',line,re.I)
        if m:
            name,description,state,vlan,duplex,speed,media=m.groups();p=port(name);p.update(description=description.strip(),state=state,speed=speed,duplex=duplex,media=media or '')
            if vlan.isdigit():p['accessVlan']=int(vlan);p['mode']='access'
            elif vlan=='trunk':p['mode']='trunk'
            elif vlan=='routed':p['mode']='routed'
    current=None
    for line in outputs.get('show interfaces switchport','').splitlines():
        m=re.match(r'^\s*Name:\s*(\S+)',line)
        if m:current=port(m[1]);continue
        if current is None:continue
        for label,key in [('Administrative Mode','adminMode'),('Operational Mode','operMode'),('Access Mode VLAN','accessVlan'),('Trunking Native Mode VLAN','nativeVlan'),('Trunking VLANs Enabled','allowedVlans')]:
            m=re.match(r'\s*'+label+r':\s*(.*)',line)
            if m:
                value=m[1].strip()
                if key in ['accessVlan','nativeVlan']:
                    digit=re.match(r'\d+',value)
                    if digit:current[key]=int(digit[0])
                else:current[key]=value
        modes=' '.join(str(current.get(k,'')) for k in ['operMode','adminMode'])
        if 'trunk' in current.get('operMode',''):current['mode']='trunk'
        elif 'access' in modes:current['mode']='access'
        elif 'trunk' in modes:current['mode']='trunk'
    section=''
    for line in outputs.get('show interfaces trunk','').splitlines():
        if 'Vlans allowed on trunk' in line:section='allowed';continue
        if 'Native vlan' in line:section='native';continue
        if line.strip().startswith('Port '):section='';continue
        m=re.match(r'^\s*((?:Gi|Fa|Te|Eth|Po)\S+)\s+(.+)$',line)
        if not m:continue
        p=port(m[1]);p['mode']='trunk'
        if section=='allowed':p['allowedVlans']=m[2].strip()
        if section=='native':
            parts=m[2].split()
            if parts[-1].isdigit():p['nativeVlan']=int(parts[-1])
    for line in outputs.get('show vlan brief','').splitlines():
        m=re.match(r'^\s*(\d+)\s+(\S+)\s+(active|suspend|act/unsup)\b',line)
        if m:vlans.append({'vid':int(m[1]),'name':m[2],'state':m[3]})
    for block in re.split(r'Device ID:\s*',outputs.get('show cdp neighbors detail',''))[1:]:
        name=block.splitlines()[0].strip();m=re.search(r'Interface:\s*([^,\n]+),\s*Port ID \(outgoing port\):\s*([^\n]+)',block)
        if m:neighbors.append({'name':name,'localPort':interface(m[1]),'remotePort':interface(m[2])})
    version=outputs.get('show version','');identity={}
    for key,pattern in [('serial',r'(?:System serial number|Processor board ID)\s*:?\s*(\S+)'),('model',r'Model number\s*:\s*(\S+)'),('version',r'(?:Cisco IOS Software[^\n]*?Version|Cisco IOS XE Software, Version)\s+([^,\n]+)')]:
        m=re.search(pattern,version,re.I)
        if m:identity[key]=m[1]
    ordered=sorted(ports.values(),key=lambda p:[int(v) if v.isdigit() else v for v in re.split(r'(\d+)',p['name'])])
    if not ordered:raise ValueError('No switch ports recognized; no snapshot was saved / هیچ پورتی شناسایی نشد')
    return {'identity':identity,'ports':ordered,'vlans':vlans,'neighbors':neighbors,'warnings':warnings,'complete':not warnings}
