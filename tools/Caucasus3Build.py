"""Локальная сборка Caucasus3Summer. Ничего не устанавливает в Condor."""
import collections
import csv
import functools
import hashlib
import io
import math
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys

import numpy as np
from PIL import Image
from pyproj import Transformer

sys.path.insert(0,str(Path(__file__).resolve().parent))
import MapFormats as c3d
from MapFormats import airports as read_airports, dds_header
from Paths import root, old, seven
src = root/'source/Caucasus3'
name = 'Caucasus3Summer'
out = root/'Landscapes'/name
virtual = {'Terskol_Virt', 'Chegem (no runway)', 'Vdhr.'}
tf = Transformer.from_crs(4326, 32638, always_xy=True)


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def put(p, data):
    check(p.resolve().is_relative_to(root.resolve()) and not p.is_symlink(), p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('wb') as f:
        f.write(data)


def output(ext):
    return out/(name+'.'+ext)


def rows():
    raw = (src/'Caucasus3.apt').read_bytes()
    check(len(raw)==84*72, 'APT')
    for i, a in enumerate(read_airports(raw)):
        k = a['name']
        check(Path(k).name==k and '..' not in k and ':' not in k, k)
        yield a, raw[i*72:i*72+72]


def coords(a):
    e,n = tf.transform(a['lon'], a['lat'])
    return 793613-e, n-4602964


def direction(a):
    d = a['_rawdir'] if a['_rawdir']<100000 else a['direction']
    return math.sin(math.radians(d)), math.cos(math.radians(d))


def code(x, y):
    return f'{x:03}{y:03}'


@functools.lru_cache(maxsize=256)
def h(x, y):
    return np.fromfile(src/f'HeightMaps/h{code(x,y)}.tr3','<u2').reshape(193,193)


def tile_sum(data, i):
    seed = ((i+0x14A68F2)*0x41C64E6D+1)&0xffffffff
    return round((int(np.frombuffer(data,'u1').sum())+len(data))*float(np.float32(seed/2**32)))


def nearby(a):
    x,y = coords(a)
    r = (a['length']+a['width'])/2+400
    for i in range(int((x-r)//5760),int((x+r)//5760)+1):
        for j in range(int((y-r)//5760),int((y+r)//5760)+1):
            yield i,j


def runway(a):
    # Все узлы ячеек, пересекающих модель, должны быть на высоте APT.
    x,y = coords(a)
    s,c = direction(a)
    w,l = a['width']/2, a['length']/2
    r = l+w+60
    i,j = np.meshgrid(np.arange(int((x-r)/30),int((x+r)/30)+1),
                      np.arange(int((y-r)/30),int((y+r)/30)+1))
    u,v = i*30-x,j*30-y
    pad = 30*(abs(s)+abs(c))
    pick = (abs(u*c+v*s)<=w+pad)&(abs(v*c-u*s)<=l+pad)
    z = np.array([h(tx//192,ty//192)[tx%192,ty%192] for tx,ty in zip(i[pick],j[pick])])
    u,v = u[pick][z!=a['elev']],v[pick][z!=a['elev']]
    def flat(width,length):
        return not np.any((abs(u*c+v*s)<=width+pad)&(abs(v*c-u*s)<=length+pad)&
                          (abs(u)<=width*abs(c)+length*abs(s)+30)&
                          (abs(v)<=width*abs(s)+length*abs(c)+30))
    if not flat(w,l):
        candidates = []
        for width in np.arange(w,4,-.5):
            if not flat(width,40):
                continue
            lo,hi = 80,int(2*l)+1
            while hi-lo>1:
                mid = (lo+hi)//2
                if flat(width,mid/2):
                    lo=mid
                else:
                    hi=mid
            candidates.append((lo**2*width,width,lo/2))
        check(candidates,a['name'])
        _,w,l = max(candidates)
        print('Контур',a['name'],w*2,l*2)
    check(flat(w,l),a['name'])
    kind = 'Asphalt' if a['asphalt'] else 'Grass'
    def part(label,rects,color):
        vert,idx = [],[]
        for left,right,bottom,top in rects:
            k = len(vert)
            for x0,y0 in [(left,bottom),(right,bottom),(right,top),(left,top)]:
                vert.append([x0,y0,0,0,0,1,(x0+w)/(2*w),(y0+l)/(2*l)])
            idx.extend([k,k+1,k+2,k,k+2,k+3])
        return dict(name=label,vertices=vert,indices=idx,color=(*color,1),params=(0.8,0.2,0))
    paint=[]
    for sign in [-1,1]:
        for y0 in np.linspace(-l+8,l-8,math.ceil((2*l-16)/65)+1):
            p = (w-1.1)*sign
            paint.append((p-.35,p+.35,y0-2.8,y0+2.8))
        t = sign*(l-4)
        paint.append((-w+1,w-1,t-.55,t+.55))
        if a['asphalt']:
            for p in np.linspace(-w*.76,w*.76,max(4,2*int(w/4))):
                t = sign*(l-14)
                paint.append((p-.6,p+.6,t-7,t+7))
    if a['asphalt']:
        paint.extend([(-.32,.32,p-9,p+9) for p in np.arange(0,l-36,36) for p in ([p,-p] if p else [0])])
    return c3d.build([part(kind+'paint',paint,(.94,.94,.88)),
                      part(kind,[(-w,w,-l,l)],(.8,.8,.8))])


def mirny(a, model):
    # Внутреннюю стоянку и ВПП оставляем плоскими, наружный край привязываем к новой TR3.
    m = model['vertices'].astype(float)
    u,v = m[:,:2].T
    s,c = direction(a)
    x,y = coords(a)
    i,j = (x+c*u-s*v)/30,(y+s*u+c*v)/30
    z = np.zeros(len(u))
    for di in (0,1):
        for dj in (0,1):
            p,q = i.astype(int)+di,j.astype(int)+dj
            for tx in np.unique(p//192):
                for ty in np.unique(q//192):
                    sel = (p//192==tx)&(q//192==ty)
                    z[sel] += h(tx,ty)[p[sel]%192,q[sel]%192]*(1-abs(i[sel]-p[sel]))*(1-abs(j[sel]-q[sel]))
    # Исходная сетка Мирного построена билинейной интерполяцией h5132.
    oldz = np.fromfile(old/'HeightMaps/h5132.tr3','<u2').reshape(193,193)
    i,j = (4781.526+c*u-s*v)/30,(2618.979+s*u+c*v)/30
    check(min(i.min(),j.min())>=0 and max(i.max(),j.max())<192,'Мирный')
    for di in (0,1):
        for dj in (0,1):
            p,q = i.astype(int)+di,j.astype(int)+dj
            z -= oldz[p,q]*(1-abs(i-p))*(1-abs(j-q))
    edge = np.maximum.reduce([(abs(u)-125)/75,(-v-800)/80,(v-620)/75])
    blend = edge.clip(0,1)
    m[:,2] += z*blend*blend*(3-2*blend)
    model['vertices'] = m


def airports():
    records = bytearray()
    prev = {a['name']:a for a in read_airports((old/'CaucasusUltra.apt').read_bytes())}
    for a, raw in rows():
        k = a['name']
        if k in virtual:
            continue
        records.extend(raw)
        if k in prev:
            check(all(prev[k][key]==a[key] for key in ('lat','lon','_rawdir','elev','width','length')),k)
        for tag in 'GO':
            rel = Path('Airports')/(k+tag+'.c3d')
            if k=='Kislovodsk':
                model = c3d.parse((old/rel).read_bytes())
                mirny(a,model)
            elif tag=='G':
                model = runway(a)
            else:
                f = old/rel if k in prev and (old/rel).is_file() else src/rel
                if k=='Ulyanovskoye':
                    f = src/'Airports/UlyanovskoyeeO.c3d'
                model = c3d.parse(f.read_bytes())
            for obj in model['objects']:
                if obj['texture']:
                    tex = Path(obj['texture'])
                    check(not tex.anchor and '..' not in tex.parts and tex.parts[0]=='Textures',tex)
                    f = old/'Airports'/tex
                    put(out/'Airports'/tex,f.read_bytes())
            put(out/rel,c3d.write(model))
    put(output('apt'),records)


def dds_image(im):
    stream = io.BytesIO()
    stream.write(dds_header(*im.size,b'DXT1',im.width.bit_length()))
    while True:
        buf = io.BytesIO()
        im.save(buf,'DDS',pixel_format='DXT1')
        stream.write(buf.getbuffer()[128:])
        if im.width==1:
            return stream.getvalue()
        im = im.resize((im.width//2,im.height//2),Image.Resampling.BOX)


def buildings():
    dest = out/'Autogen'
    shutil.copytree(src/'Autogen',dest,dirs_exist_ok=True)
    made = set()
    for f in dest.glob('*.c3d'):
        m = c3d.parse(f.read_bytes())
        for obj in m['objects']:
            if not obj['texture']:
                continue
            rel = Path(obj['texture'])
            check(not rel.anchor and '..' not in rel.parts and rel.parts[0]=='Textures',rel)
            if (dest/rel).exists():
                continue
            match = re.fullmatch(r'baked_([0-9a-f]{6})_(brick|metal|plaster|roof_tiles|concrete)\.dds',rel.name)
            check(match,rel)
            color,material = match.groups()
            orig = dest/'Textures'/f'baked_ffffff_{material}.dds'
            rgb = np.asarray(Image.open(orig).convert('RGB'),np.float32)
            tint = np.array(list(bytes.fromhex(color)))/255
            gray = rgb@np.array([.299,.587,.114])
            layer = (.3*rgb+.7*gray[:,:,None])*(.19+.81*tint)
            put(dest/rel,dds_image(Image.fromarray(layer.clip(0,255).astype('u1'))))
            made.add(rel)
    print('Восстановлено материалов',len(made))


def forest():
    # FOR индексируется сначала на запад, затем на север, шаг 11,25 м.
    jobs = collections.defaultdict(list)
    for a,_ in rows():
        if a['name'] not in virtual:
            for xy in nearby(a):
                jobs[xy].append(a)
    lines = (src/'Caucasus3.fha').read_text('ascii').splitlines()
    shutil.copytree(src/'ForestMaps',out/'ForestMaps',dirs_exist_ok=True)
    total = changed = 0
    for (i,j),fields in jobs.items():
        key = code(i,j)
        f = out/f'ForestMaps/{key}.for'
        b = np.fromfile(f,'u1').reshape(512,512)
        ix,iy = np.nonzero(b)
        for a in fields:
            x,y = coords(a)
            s,c = direction(a)
            u,v = (ix+.5)*11.25+i*5760-x, (iy+.5)*11.25+j*5760-y
            p,q = u*c+v*s,v*c-u*s
            mask = (abs(p)<a['width']/2+12)&(abs(q)<a['length']/2+15)
            if a['name']=='Kislovodsk':
                mask |= (abs(p)<205)&(q>-895)&(q<700)
            b[ix[mask],iy[mask]]=0
        count = len(ix)-np.count_nonzero(b)
        if count:
            total += count
            changed += 1
            data = b.tobytes()
            put(f,data)
            idx = i*60+j
            lines[idx] = f'{key} {tile_sum(data,idx)}'
    put(output('fha'),('\r\n'.join(lines)+'\r\n').encode('ascii'))
    print('Лес, убрано ячеек и изменено участков',total,changed)


def points():
    raw = subprocess.check_output([seven,'x','-so',
                                   root/'input/Caucasus3-base-q33.7z','Caucasus3/Caucasus3.cup'])
    # Только поля географических точек. Не переносим комментарии и частоты.
    records = csv.reader(io.StringIO(raw.decode('utf-8-sig',errors='replace')))
    text = io.StringIO()
    w = csv.writer(text)
    w.writerow(next(records)[:11])
    def coord(v,digits):
        return f'{int(v):0{digits}d}{(v%1)*60:06.3f}'
    seen=set()
    for a,_ in rows():
        if a['name'] in virtual:
            w.writerow([a['name'],'VIRT'+str(len(seen)+1),'',coord(a['lat'],2)+'N',coord(a['lon'],3)+'E',
                        f"{a['elev']:.0f}m",1,'','','',''])
            seen.add(a['name'])
    for row in records:
        if len(row)<7 or not re.fullmatch(r'\d{4}\.\d+N',row[3]) or not re.fullmatch(r'\d{5}\.\d+E',row[4]):
            continue
        lat,lon = [int(x[:n])+float(x[n:-1])/60 for x,n in zip(row[3:5],[2,3])]
        x,y = coords(dict(lon=lon,lat=lat))
        if not (0<x<737280 and 0<y<345600):
            continue
        if row[0] in seen or not re.fullmatch(r"[a-zA-Z0-9._ '()+-]{1,60}",row[0]):
            continue
        seen.add(row[0])
        w.writerow([row[0],f'P{len(seen):04}', '',row[3],row[4],row[5],'1','','','',''])
    print('Точек',len(seen))
    put(output('cup'),text.getvalue().encode('ascii'))


def terrain():
    for ext in ['trn','oha','tha','aha']:
        put(output(ext),(src/f'Caucasus3.{ext}').read_bytes())
    for ext in ['air','obj']:
        put(output(ext),b'')
    put(output('ini'),b'[General]\r\nVersion=0.1\r\nRealtimeShading=1\r\n')
    shutil.copytree(src/'HeightMaps',out/'HeightMaps',dirs_exist_ok=True)
    put(output('tm3'),(src/'Caucasus3.tm3').read_bytes())
    im = Image.open(src/'Caucasus3-24bit.bmp').convert('RGBA')
    im.save(output('bmp'))
    forest()


def clear_airports(verify=False):
    # Проверяем треугольники по двум осям полосы. Удаляем связные части
    # с совпадающими плановыми координатами вершин стен и крыши.
    jobs = collections.defaultdict(list)
    for a,_ in rows():
        if a['name'] not in virtual:
            for xy in nearby(a):
                jobs[xy].append(a)
    hashes = output('oha').read_text('ascii').splitlines()
    for (i,j),fields in jobs.items():
        key = code(i,j)
        f = out/f'Autogen/o{key}.c3d'
        if not f.exists():
            continue
        model = c3d.parse(f.read_bytes())
        v = model['vertices']
        faces = model['indices'].reshape(-1,3)
        remove = np.zeros(len(faces),bool)
        for a in fields:
            x,y = coords(a)
            s,c = direction(a)
            u,t = v[:,0].astype(float)+(i+.5)*5760-x, v[:,1].astype(float)+(j+.5)*5760-y
            p,q = u*c+t*s,t*c-u*s
            w,l = a['width']/2+3,a['length']/2+3
            if a['name']=='Kislovodsk':
                w,l,q = 205,797.5,q+97.5
            near = (abs(p)<w+400)&(abs(q)<l+400)
            sel = np.nonzero(near[faces].any(axis=1))[0]
            a1,b1 = p[faces[sel]],q[faces[sel]]
            mask = (a1.min(1)<w)&(a1.max(1)>-w)&(b1.min(1)<l)&(b1.max(1)>-l)
            remove[sel[mask]] = True
        if not remove.any():
            continue
        check(not verify,('Пересечение автогена',key))
        xy = np.rint(v[:,:2]*100).astype(np.int64)
        ids = xy[:,0]*1000000+xy[:,1]
        while True:
            adjacent = np.isin(ids,ids[faces[remove]].ravel())[faces].any(axis=1)
            if np.array_equal(adjacent,remove):
                break
            remove = adjacent
        check(remove.mean()<.5,('Слишком много объектов',key))
        chunks = []
        for obj in model['objects']:
            start,n = obj['first_index']//3,obj['index_count']//3
            ix = faces[start:start+n][~remove[start:start+n]]
            if len(ix):
                verts,indices = np.unique(ix.ravel(),return_inverse=True)
                chunks.append(dict(obj,vertices=v[verts],indices=indices.ravel()))
        binary = c3d.write(c3d.build(chunks))
        put(f,binary)
        hashes[i*60+j] = key+' '+hashlib.md5(binary).hexdigest()
        print('Убрано треугольников',key,int(remove.sum()))
    if not verify:
        put(output('oha'),('\r\n'.join(hashes)+'\r\n').encode('ascii'))


def materials():
    table = output('oha').read_text('ascii').splitlines()
    count = 0
    for f in (out/'Autogen').glob('*.c3d'):
        m = c3d.parse(f.read_bytes())
        changed = False
        for obj in m['objects']:
            if obj['texture']=='Textures\\':
                obj['texture'] = r'Textures\baked_dddddd_concrete.dds'
                changed = True
                count += 1
        if changed:
            data = c3d.write(m)
            key = f.stem[1:]
            idx = int(key[:3])*60+int(key[3:])
            put(f,data)
            table[idx] = key+' '+hashlib.md5(data).hexdigest()
    put(output('oha'),('\r\n'.join(table)+'\r\n').encode('ascii'))
    print('Ссылки на каталог вместо DDS',count)


def main():
    check(root.resolve()==root and out.resolve()==out,'Путь сборки')
    check(not (out/'Textures/t000000.dds').exists(),'Карта уже собрана')
    for action in sys.argv[1:]:
        print(action,flush=True)
        {'terrain':terrain,'airports':airports,'points':points,'buildings':buildings,
         'clear':clear_airports,'materials':materials}[action]()


if __name__=='__main__':
    main()
