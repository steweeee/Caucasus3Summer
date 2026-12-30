"""Проверка точного набора источников и выборочная распаковка базы и Сочи."""
from pathlib import Path
import sys
import hashlib
import subprocess
sys.path.insert(0,str(Path(__file__).resolve().parent))
from Paths import root,seven


def verify():
    hashes=Path(__file__).with_name('inputs.sha256').read_text('ascii').splitlines()
    if len(hashes)!=14:
        raise ValueError('Ожидается 14 архивных файлов')
    for line in hashes:
        expected,name=line.split()
        path=root/'input'/name
        if not path.is_file() or path.resolve()!=path or path.parent!=root/'input':
            raise FileNotFoundError(name)
        with path.open('rb') as f:
            if hashlib.file_digest(f,'sha256').hexdigest()!=expected:
                raise ValueError(name)
        print('SHA-256 OK',name,flush=True)


def extract():
    folder=root/'source'
    if folder.exists():
        raise FileExistsError('Для сборки нужна пустая рабочая область без source')
    base=['Airports/*.c3d','Autogen/*.c3d','Autogen/Textures/*.dds',
          'HeightMaps/*.tr3','ForestMaps/*.for','Caucasus3-24bit.bmp']
    base+=['Caucasus3.'+ext for ext in ('aha','apt','fha','oha','tha','tm3','trn')]
    sochi=[f't{x:03}{y:03}.dds' for x in (121,122) for y in (37,38)]
    for name,target,keep in [('Caucasus3-base-q33.7z',folder,['Caucasus3/'+s for s in base]),
                             ('Caucasus3-URSS-0.7mpp.7z',folder/'Sochi',sochi)]:
        subprocess.run([seven,'x','-aos','-o'+str(target),root/'input'/name,*keep],check=True)
    for name in sochi:
        if (folder/'Sochi'/name).stat().st_size!=44739384:
            raise ValueError(name)


if __name__=='__main__':
    verify()
    if sys.argv[1:]!=['--check']:
        extract()
