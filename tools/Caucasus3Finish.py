"""Финализация шестиразрядной сетки Condor 3 и подготовка локального сравнения."""
from pathlib import Path
import subprocess
import sys
import struct
import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parent))
from Caucasus3Build import root,out,code,check
from Caucasus3Surface import dest,source,mip

sochi = {(i,j) for i in [121,122] for j in [37,38]}


def highres():
    folder = root/'SochiSummer'
    folder.mkdir(exist_ok=True)
    for x,y in sorted(sochi):
        name = f't{code(x,y)}.dds'
        original = root/'source/Sochi'/name
        new = folder/name
        check(original.stat().st_size==44739384 and new.resolve()==new,name)
        task = f'{x} {y} {original}\n{new}\n'
        subprocess.run([root/'Color.exe',root/'water.raw'],input=task,text=True,check=True)
        check(new.stat().st_size==44739384,new)


def finish():
    check(dest.resolve()==dest,'Путь текстур')
    jobs=[]
    for x in range(128):
        for y in range(60):
            a=dest/f't{x:02}{y:02}.dds'
            b=dest/f't{code(x,y)}.dds'
            if b.is_file() and not a.exists():
                continue
            check(a.is_file() and a.resolve()==a and not b.exists(),a)
            if (x,y) in sochi:
                hi=root/'SochiSummer'/b.name
                check(hi.stat().st_size==44739384 and hi.resolve()==hi,hi)
                delta=np.abs(mip(hi).astype('i2')-mip(a))
                print('Сочи',b.name,delta.mean())
                check(delta.mean()<30,'Привязка Сочи')
                backup=root/'Sochi2K'/a.name
                backup.parent.mkdir(exist_ok=True)
                check(not backup.exists() and backup.resolve()==backup,backup)
                jobs.extend([(a,backup),(hi,b)])
            else:
                jobs.append((a,b))
    completed=[]
    try:
        for a,b in jobs:
            a.rename(b)
            completed.append((a,b))
    except BaseException:
        for a,b in reversed(completed):
            b.rename(a)
        raise
    print('Переименовано и перенесено',len(jobs))


def details():
    for label,x,y in [('Mirny',84,46),('Ridge',77,33),('Sochi',122,38)]:
        for title,f in [('Before',source/f't{x:02}{y:02}.dds'),('Summer',dest/f't{code(x,y)}.dds')]:
            with Image.open(f) as im:
                factor=im.width//2048
                if label=='Mirny':
                    # Кисловодск лежит рядом с восточной границей участка.
                    pair=Image.new('RGB',(4096,2048))
                    pair.paste(im.convert('RGB'))
                    neighbor=source/'t8346.dds' if title=='Before' else dest/'t083046.dds'
                    with Image.open(neighbor) as east:
                        pair.paste(east.convert('RGB'),(2048,0))
                    im=pair.crop((1290,1270,2640,2048))
                if label=='Sochi':
                    # Квадрат 1,44 км вокруг северной части полосы.
                    im=im.crop(tuple(i*factor for i in (1536,1456,2048,1968)))
                    if factor==1:
                        im=im.resize((2048,2048),Image.Resampling.BICUBIC)
                im.convert('RGB').save(root/f'{label}-{title}.jpg',quality=95,subsampling=0)


if __name__=='__main__':
    for action in sys.argv[1:]:
        {'highres':highres,'finish':finish,'details':details}[action]()
