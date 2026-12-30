"""Подготовка выпуска, полного и разностного архивов по проверенной ведомости."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevCaucasus import *
draft=root/'Version012'
draft.mkdir(exist_ok=True)
stage=draft/'Prepared'
prev=draft/'Previous'
from SummerCover import version,make
from GizelFlight import plan
manifest=root/'SHA256.json'
import os
v=version()
release=root/('Release-7z-'+v)
seven=os.environ.get('SEVEN_ZIP','7z')
prefix=name+'-'+v
delta=prefix+'-from-0.1.1'
def selected():
    from GizelFlight import make as make_plan,route
    check(make_plan(route())==plan.read_bytes(),'Маршрут')
    files=json.loads(manifest.read_bytes())
    cover=out/'Images/1.jpg'
    check(cover.resolve()==cover and cover.stat().st_nlink==1 and files['Images/1.jpg']==sha(cover),'Заставка')
    make(lambda key:out/key,stage/'Images/1.jpg')
    shutil.copyfile(stage/'Images/1.jpg',cover)
    files['Images/1.jpg']=sha(cover)
    manifest.write_text(json.dumps(files,indent=1),'utf8')
    check(set(files)=={p.relative_to(out).as_posix() for p in out.rglob('*') if p.is_file()},'Состав')
    def validate(k):
        f=out/k
        check(f.resolve()==f and f.is_relative_to(out) and all(c not in k for c in '\r\n*?:"'),k)
        check(f.suffix.lower() in {'.apt','.air','.tm3','.fha','.tha','.oha','.aha','.obj','.trn','.ini','.bmp','.dds','.tr3','.for','.cup','.c3d','.jpg'},k)
        check(sha(f)==files[k],k)
    with cf.ThreadPoolExecutor(5) as pool:list(pool.map(validate,files))
    print('Проверено',len(files),flush=True)
    before=json.loads(control.read_bytes())
    for k,(a,b) in json.loads((root/'GizelTrial/trial.json').read_bytes()).items():
        check(before[k]==b,k)
        before[k]=a
    check(not (set(before)-set(files)),'Выпуск требует удаления файлов')
    changed=[k for k in sorted(files) if before.get(k)!=files[k]]
    print('Обновлено',len(changed),'Новых',len(set(files)-set(before)),flush=True)
    (draft/'diff.json').write_text(json.dumps({k:[before.get(k),files[k]] for k in changed},indent=1),'utf8')
    return sorted(files),changed
def create(ks,title,partial):
    paths=[(out/k).relative_to(root).as_posix() for k in ks]
    if not partial:
        f=root/'FlightPlans'/plan.name
        f.parent.mkdir(exist_ok=True)
        if not f.exists():shutil.copyfile(plan,f)
        check(f.read_bytes()==plan.read_bytes(),'Маршрут')
        paths.append(f.relative_to(root).as_posix())
    listing=draft/(title+'.txt')
    listing.write_text('\n'.join(paths)+'\n','utf8')
    args=[seven,'a','-t7z','-mx=5','-m0=LZMA2:d=32m','-mmt=12','-ms=2g','-mtc=off','-mta=off','-mtm=off','-scsUTF-8','-spd','-bso0']
    archive=release/(title+'.7z')
    if not partial:args.append('-v2047m')
    subprocess.run(args+[str(archive),'@'+str(listing)],cwd=root,check=True)
    print('Собран',title,flush=True)
    volumes=[archive] if partial else sorted(release.glob(title+'.7z.???'))
    check(all(0<p.stat().st_size<2**31 for p in volumes),'Размер')
    check(all(p.stat().st_size==2047*1024**2 for p in volumes[:-1]),'Промежуточный том')
    subprocess.run([seven,'t','-bso0',str(volumes[0])],check=True)
    summ=''.join(sha(f)+'  '+f.name+'\n' for f in volumes)
    (release/('UPDATE-SHA256.txt' if partial else 'SHA256SUMS.txt')).write_bytes(summ.encode('ascii'))
    print('Проверен',title,len(volumes),sum(f.stat().st_size for f in volumes),flush=True)
if __name__=='__main__':
    check(not release.exists() and release.resolve()==release,'Папка занята')
    allfiles,changes=selected()
    release.mkdir()
    create(changes,delta,True)
    create(allfiles,prefix,False)
