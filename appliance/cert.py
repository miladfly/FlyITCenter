from pathlib import Path
import subprocess
import time

root = Path('/var/lib/fly')
network=Path('/etc/systemd/network/10-fly.network').read_text()
marker=root/'network.txt'
if not marker.exists() or marker.read_text()!=network or not all((root / name).is_file() for name in ('tls.crt', 'tls.key')):
    for _ in range(25):
        addresses=subprocess.check_output(['hostname','-I'],text=True).split()
        address=next((ip for ip in addresses if '.' in ip and ':' not in ip),None)
        if address:
            break
        time.sleep(1)
    else:
        address = '127.0.0.1'
    subprocess.run(['openssl','req','-x509','-newkey','ec','-pkeyopt','ec_paramgen_curve:prime256v1',
                    '-noenc','-keyout',root/'tls.key','-out',root/'tls.crt','-days','825',
                    '-subj','/CN=fly-it','-addext',f'subjectAltName=DNS:fly-it,IP:{address}'],check=True)

    marker.write_text(network)
