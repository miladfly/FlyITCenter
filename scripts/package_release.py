"""Package distributable source and prebuilt UI, never private user data."""
from pathlib import Path
import zipfile
ROOT=Path(__file__).resolve().parents[1]
TARGET=ROOT.parent/'Fly-IT-Center-v2.6.0-Windows.zip'
FILES=['PATCH-2.6.0.md','PATCH-2.5.0.md','PATCH-2.4.0.md','PATCH-2.3.0.md','PATCH-2.2.0.md','SWITCH-DISCOVERY.md','PATCH-2.1.0.md','DISCOVERY-DESIGN.md','PATCH-2.0.1.md','README.md','LOCALHOST.md','UPGRADE-WINDOWS.md','run_local.py','Start-3002.bat','Start-Fly-IT-Center.bat','requirements.txt','package.json','package-lock.json','index.html','tsconfig.json','vite.config.ts','.gitignore','.env.example']
with zipfile.ZipFile(TARGET,'w',zipfile.ZIP_DEFLATED) as archive:
    for name in FILES:
        archive.write(ROOT/name,'Fly-IT-Center/'+name)
    for folder in ['src','backend','dist','tests','scripts','appliance']:
        for path in sorted((ROOT/folder).rglob('*')):
            if path.is_file() and '__pycache__' not in path.parts and path.suffix!='.pyc':
                archive.write(path,'Fly-IT-Center/'+str(path.relative_to(ROOT)))
with zipfile.ZipFile(TARGET) as archive:
    assert archive.testzip() is None
    assert not any('/.local/' in name or name.endswith(('.db','.xlsx','.key')) for name in archive.namelist())
    assert '<title>Fly IT Center</title>' in archive.read('Fly-IT-Center/dist/index.html').decode()
    print(f'Verified {len(archive.namelist())} files; {TARGET.stat().st_size:,} bytes; no private data.')

UPDATE=ROOT.parent/'Fly-IT-Center-2.6.0-Update.zip'
with zipfile.ZipFile(TARGET) as full, zipfile.ZipFile(UPDATE,'w',zipfile.ZIP_DEFLATED) as patch:
    for name in full.namelist():
        relative=name.split('/',1)[1]
        if relative.startswith(('backend/','dist/')) or relative in ['requirements.txt','Start-3002.bat','Start-Fly-IT-Center.bat','run_local.py','PATCH-2.6.0.md','PATCH-2.5.0.md','SWITCH-DISCOVERY.md']:
            patch.writestr(relative,full.read(name))
import hashlib
for archive in (TARGET,UPDATE):
    archive.with_suffix('.zip.sha256').write_text(hashlib.sha256(archive.read_bytes()).hexdigest()+'  '+archive.name+'\n')

# Linux server package: the program plus the nginx/systemd installer, no Windows launchers.
SERVER=ROOT.parent/'Fly-IT-Center-2.6.0-Server.zip'
with zipfile.ZipFile(TARGET) as full, zipfile.ZipFile(SERVER,'w',zipfile.ZIP_DEFLATED) as server:
    for name in full.namelist():
        relative=name.split('/',1)[1]
        if relative.startswith(('backend/','dist/')) or relative in ['requirements.txt','PATCH-2.6.0.md']:
            server.writestr(name,full.read(name))
    for path in sorted((ROOT/'deploy').rglob('*')):
        if path.is_file():
            info=zipfile.ZipInfo('Fly-IT-Center/'+str(path.relative_to(ROOT)),date_time=(2026,12,29,0,0,0))
            info.external_attr=(0o755 if path.suffix=='.sh' else 0o644)<<16
            server.writestr(info,path.read_bytes(),zipfile.ZIP_DEFLATED)
    server.write(ROOT/'DEPLOY-SERVER.md','Fly-IT-Center/DEPLOY-SERVER.md')
SERVER.with_suffix('.zip.sha256').write_text(hashlib.sha256(SERVER.read_bytes()).hexdigest()+'  '+SERVER.name+'\n')
print(f'Server package: {SERVER.stat().st_size:,} bytes')
