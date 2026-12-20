from pathlib import Path
import hashlib
import json
import ssl
import subprocess
import ipaddress
import select
import sys
import urllib.request

root = Path('/var/lib/fly')
def address(text):
    value = ipaddress.IPv4Address(text)
    if value.is_multicast or value.is_unspecified or value.is_loopback or value.is_reserved:
        raise ValueError('Choose a usable IPv4 address')
    return value


def configure(choice):
    config = '[Match]\nName=en* eth*\n[Network]\n'
    if choice == '1':
        ip = address(input('IPv4 address (example 192.168.10.50): ').strip())
        prefix = input('Prefix length (example 24): ').strip()
        interface = ipaddress.IPv4Interface(f'{ip}/{prefix}')
        net = interface.network
        if not 1<=net.prefixlen<=30 or ip in (net.network_address,net.broadcast_address):
            raise ValueError('Invalid host address or prefix')
        config += f'Address={interface}\n'
        gateway = input('Gateway (Enter to skip): ').strip()
        if gateway:
            router = address(gateway)
            if router not in net or router in (ip,net.network_address,net.broadcast_address):
                raise ValueError('Gateway must be another address in this subnet')
            config += f'Gateway={router}\n'
        dns = input('DNS server (Enter to skip): ').strip()
        if dns:
            config += f'DNS={address(dns)}\n'
    else:
        config += 'DHCP=ipv4\n'
    config += 'IPv6AcceptRA=no\n'
    print(config)
    if input('Apply and reboot? Type YES to confirm: ').strip().upper()=='YES':
        path=Path('/etc/systemd/network/10-fly.network')
        temp=path.with_suffix('.tmp')
        temp.write_text(config)
        temp.chmod(0o644)
        temp.replace(path)
        subprocess.run(['systemctl','reboot'],check=True)


last = ''
while True:
    ips = subprocess.check_output(['hostname','-I'],text=True).split()
    ip = next((address for address in ips if '.' in address), 'Waiting for DHCP')
    config = Path('/etc/systemd/network/10-fly.network').read_text()
    mode = 'DHCP' if 'DHCP=ipv4' in config else 'Static IPv4'
    lines = ['Fly IT Center 2.5.0  |  '+mode, 'Management address: https://' + ip + ':8443' if '.' in ip else 'No IPv4 address. Check the port group or use option 1.']
    try:
        pem = (root/'tls.crt').read_text()
        ctx = ssl.create_default_context(cadata=pem)
        ctx.check_hostname = False
        with urllib.request.urlopen('https://127.0.0.1:8443/api/status', context=ctx, timeout=3) as response:
            setup = json.load(response)['setup']
        lines.extend(['HTTPS certificate SHA-256:',hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest()])
        if setup:
            lines.append('First setup key: ' + (root/'bootstrap.txt').read_text().strip())
        else:
            lines.append('Ready. Sign in with your Fly IT Center account.')
    except Exception:
        lines.append('Starting HTTPS service ...')
    lines.append('1 + Enter: Set static IPv4    2 + Enter: Restore DHCP')
    status = '\n\n'.join(lines)
    if status != last:
        print('\033[2J\033[H'+status,flush=True)
        last = status
    if select.select([sys.stdin],[],[],5)[0]:
        choice = input().strip()
        if choice in ('1','2'):
            try:
                configure(choice)
            except (ValueError,OSError,subprocess.CalledProcessError) as error:
                print(error)
                input('Press Enter to return')
        last = ''
