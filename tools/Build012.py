"""Свести подготовленные изменения только в отдельной рабочей копии внутри CAUCASUS_WORK."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from SummerCover import *
from GizelFlight import route,make as plan_bytes,plan
from Paths import PROJECT
from datetime import date

def inputs():
    start()
    for k in ('black','cas','fort'):
        p=PROJECT/'tools/geodata'/(k+'.json')
        if not (base/p.name).exists():shutil.copyfile(p,base/p.name)
        check(sha(base/p.name)==sha(p),k)
    check(plan.read_bytes()==plan_bytes(route()),'Маршрут')
    check(len(read_airports(output('apt').read_bytes()))==81,'Площадки')

def planner():
    inputs()
    from SummerFisht import build as correct
    from SummerMaps import build as maps
    im=Image.open(output('bmp')).convert('RGB')
    for p in (new/'Textures').glob('t*.dds'):
        x,y=int(p.stem[1:4]),int(p.stem[4:])
        im.paste(Image.fromarray(mip(p)),((127-x)*64,(59-y)*64))
    im.save(new/(name+'.bmp'))
    correct()
    maps()
    make(lambda key:(stage if (stage/key).is_file() else out)/key,stage/'Images/1.jpg')

def merge():
    inputs()
    check(stage.resolve()==stage and new.resolve()==new and original.resolve()==original,'Пути')
    check(not original.exists(),'Резервная папка занята')
    files=json.loads(control.read_bytes())
    for k in ('Images/1.jpg',name+'.bmp',name+'_Roads.bmp',name+'_Relief.bmp'):
        check((stage/k).is_file(),k)
    check(all((new/(name+'.'+ext)).is_file() for ext in ('oha','tm3')),'Предыдущие стадии не закончены')
    changed={}
    for folder in (new,stage):
        for p in folder.rglob('*'):
            if not p.is_file():continue
            k=p.relative_to(folder).as_posix()
            check(p.resolve()==p and (out/k).resolve()==out/k and p.stat().st_nlink==1,p)
            check(k in files or k in {name+'_Roads.bmp',name+'_Relief.bmp','Images/1.jpg','Autogen/Textures/NarynStone.dds'},k)
            check(sha(out/k)==files[k] if k in files else not (out/k).exists(),k)
            if sha(p)!=files.get(k):changed[k]=p
    check((root/'SHA256.json').resolve()==root/'SHA256.json','Ведомость')
    moved=[]
    try:
        for k,p in changed.items():
            dest=out/k
            if dest.exists():
                (original/k).parent.mkdir(exist_ok=True,parents=True)
                dest.rename(original/k)
                moved.append((dest,original/k))
            dest.parent.mkdir(exist_ok=True,parents=True)
            p.rename(dest);moved.append((p,dest))
            files[k]=sha(dest)
        put(root/'SHA256.json',json.dumps(files,indent=1).encode('ascii'))
    except BaseException:
        for a,b in reversed(moved):b.rename(a)
        shutil.copyfile(control,root/'SHA256.json')
        raise
    print('Сведено',len(changed))
if __name__=='__main__':
    {'inputs':inputs,'planner':planner,'merge':merge}[sys.argv[1]]()
