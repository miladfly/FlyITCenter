from pathlib import Path
import hashlib, shutil, tarfile
base=Path(__file__).resolve().parent
parts=[base/f'Fly.ova.{i:03d}' for i in range(1,11)]
missing=[p.name for p in parts if not p.is_file()]
if missing:
    raise SystemExit("Missing files: "+", ".join(missing))
expected='819fcf79b84b2c5f5037fe1bd18fe4178f61e22885aacb11b7c49bdda6bf905a'
output=base/'Fly-IT-Center-2.5.0.ova'
if not output.exists():
    tmp=base/'Fly.ova.partial'
    with tmp.open('xb') as dest:
        for part in parts:
            print("Reading",part.name)
            with part.open('rb') as src: shutil.copyfileobj(src,dest)
    with tmp.open('rb') as src:
        if hashlib.file_digest(src,'sha256').hexdigest()!=expected:
            tmp.unlink()
            raise SystemExit("Checksum failed. Download the parts again.")
    tmp.rename(output)
with output.open('rb') as src:
    if hashlib.file_digest(src,'sha256').hexdigest()!=expected:
        raise SystemExit("Existing OVA differs. Use a new folder.")
print("OVA ready. SHA256 verified.")
if input('Also extract OVF, MF and VMDK? [Y/N] ').strip().lower()=='y':
    folder=base/'OVF'
    folder.mkdir()
    with tarfile.open(output,'r:') as archive:
        archive.extractall(folder,filter='data')
    print("OVF ready in the OVF folder.")
