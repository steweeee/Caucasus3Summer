"""Один архив 7z с томами 2047 МиБ, проверкой ведомости карты и SHA-256 томов."""
from pathlib import Path
import hashlib
import json
import os
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from Caucasus3Build import root,out,name,check
from GizelFlight import plan,make,route

seven=os.environ.get('SEVEN_ZIP','7z')
release=root/'Release-7z-0.1.1'
archive=release/'Caucasus3Summer-0.1.1.7z'
allowed={'.apt','.air','.tm3','.fha','.tha','.oha','.aha','.obj','.trn','.ini',
         '.bmp','.dds','.tr3','.for','.cup','.c3d'}


def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def files():
    manifest=json.loads((root/'SHA256.json').read_text('utf8'))
    check(len(manifest)==27834,'Число файлов карты')
    names=[]
    for rel,expected in sorted(manifest.items()):
        p=out/rel
        check(p.resolve()==p and p.is_relative_to(out) and '..' not in rel and p.suffix.lower() in allowed,p)
        check(all(c not in rel for c in '\r\n*?:"'),rel)
        check(digest(p)==expected,p)
        names.append(p.relative_to(root).as_posix())
    fpl=root/'FlightPlans'/plan.name
    check(plan.read_bytes().replace(b'\r\n',b'\n')==make(route()).replace(b'\r\n',b'\n'),'Маршрут')
    check(fpl.resolve()==fpl,'Каталог маршрута')
    fpl.parent.mkdir(exist_ok=True)
    if not fpl.exists():
        with fpl.open('xb') as f:
            f.write(plan.read_bytes())
    check(fpl.read_bytes()==plan.read_bytes(),fpl)
    names.append(fpl.relative_to(root).as_posix())
    listing=root/'ReleaseFiles.txt'
    listing.write_text('\n'.join(names)+'\n',encoding='utf8')
    return listing


def build():
    check(release.resolve()==release and not release.exists(),'Каталог выпуска уже занят')
    listing=files()
    release.mkdir()
    print('Проверено 27 835 файлов. Сжатие',flush=True)
    subprocess.run([seven,'a','-t7z','-mx=5','-m0=LZMA2:d=32m','-mmt=8','-ms=2g',
                    '-mtc=off','-mta=off','-mtm=off','-v2047m','-scsUTF-8','-spd',
                    str(archive),'@'+str(listing)],cwd=root,check=True)
    validate()


def validate():
    volumes=sorted(release.glob(archive.name+'.???'))
    check(volumes,'Нет томов')
    subprocess.run([seven,'t',str(volumes[0])],check=True)
    result=[]
    for idx,f in enumerate(volumes,1):
        check(f.name==archive.name+f'.{idx:03}' and 0<f.stat().st_size<2**31,f)
        if idx<len(volumes):
            check(f.stat().st_size==2047*1024**2,f)
        result.append(digest(f)+'  '+f.name)
        print(f.name,f.stat().st_size,flush=True)
    (release/'SHA256SUMS.txt').write_bytes(('\n'.join(result)+'\n').encode('ascii'))


if __name__=='__main__':
    if sys.argv[1:]==['--test']:
        validate()
    else:
        build()
