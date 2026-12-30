"""Проба TIFF вдоль круга Гизели для летней карты 0.1.1. Подготовка отдельно от установки."""
from pathlib import Path
import sys
import io
import json
import os
import subprocess
import numpy as np
from PIL import Image,ImageDraw,ImageFilter

sys.path.insert(0,str(Path(__file__).resolve().parent))
from Caucasus3Build import root,out,name,code,h,check,dds_image
from Caucasus3Surface import mip
from GizelFlight import route,plan,make,land
from GizelClouds import sha,masks

work=root/'GizelTrial'
staged=work/'Candidate'
saved=work/'Baseline'
ledger=work/'trial.json'
manifest=root/'SHA256.json'
step=2.8125
radius=2000
tiff={'ArcGIS':'2190d51d203ffb33064e2657d65b18b8718b253cc89b46eee630312e2d80de72',
      'Bing':'a25ab343c9027fd1fb0dec2bb0cbc5119b2f48726d219b3cccc275aa795225e3'}
# Пиксели снимка 1406, начало координат на северо-западе.
zones=[
    [(4130,1960),(4400,1830),(4700,1825),(5120,1940),(5220,2220),(5150,2410),
     (5360,2630),(5360,3140),(5180,3350),(4860,3440),(4480,3230),(4210,3110),
     (4140,2910),(3920,2740),(4020,2470),(4310,2310)],
    [(3550,2540),(3840,2380),(4050,2450),(4260,2760),(4380,3180),
     (4220,3420),(3960,3520),(3640,3410),(3420,3190),(3420,2900)],
    [(6360,3480),(6630,3470),(6970,3470),(7220,3500),(7480,3450),
     (7510,3540),(7310,3650),(7070,3690),(6830,3680),(6610,3650),(6390,3620)]
]
windows=[(3152,1616,5600,3792),(6144,3200,7744,3968)]
tiles=[(58,26),(57,27),(57,26),(56,26)]


def tex(x,y):
    return 'Textures/t'+code(x,y)+'.dds'


def trace():
    pts=route()
    check(make(pts)==plan.read_bytes(),'Маршрут изменился')
    return [((345600-p[1])/step,(161280-p[2])/step) for p in pts]


def distance(x,y,pts):
    result=np.full(np.broadcast_shapes(x.shape,y.shape),1e16,dtype='f')
    for (u,v),(s,t) in zip(pts,pts[1:]):
        dx,dy=s-u,t-v
        w=np.clip(((x-u)*dx+(y-v)*dy)/(dx*dx+dy*dy),0,1)
        np.minimum(result,(x-u-w*dx)**2+(y-v-w*dy)**2,out=result)
    return np.sqrt(result)*step


def ease(x):
    a=x.clip(0,1)
    return a*a*(3-2*a)


def area(rect,pts):
    l,t,r,b=rect
    y,x=np.ogrid[t:b,l:r]
    canvas=Image.new('L',(r-l,b-t))
    draw=ImageDraw.Draw(canvas)
    for poly in zones:
        draw.polygon([(x-l,y-t) for x,y in poly],fill=255)
    w=np.asarray(canvas.filter(ImageFilter.GaussianBlur(52 if l<6000 else 24)),'f')/255
    w*=ease((radius-24-distance(x.astype('f')+.5,y.astype('f')+.5,pts))/315)
    # Отсечь внешнюю кайму и не задеть соседние тайлы едва заметным вкладом.
    if l<6000:
        w*=ease(np.maximum((x-4104)/86,(y-2056)/86))
    return ease((w-.025)/.965)


def terrain(x,y):
    # Интерполяция TR3 по координатам текущей карты. Ось x Condor направлена на запад.
    u=(345600-x*step)/30
    v=(161280-y*step)/30
    i,j=np.floor(u).astype('i'),np.floor(v).astype('i')
    result=np.zeros(np.broadcast_shapes(x.shape,y.shape),'f')
    for p in (0,1):
        for q in (0,1):
            a,c=i+p,j+q
            for tx in np.unique(a//192):
                for ty in np.unique(c//192):
                    use=(a//192==tx)&(c//192==ty)
                    ia=np.broadcast_to(a,use.shape)[use]
                    ic=np.broadcast_to(c,use.shape)[use]
                    result[use]+=h(int(tx),int(ty))[ia%192,ic%192]*((1-abs(a-u))*(1-abs(c-v)))[use]
    return result


def base(rect,stage,previous=False):
    l,t,r,b=rect
    im=Image.new('L' if previous else 'RGB',(r-l,b-t))
    old={(x,y):mask for x,y,mask in masks()} if previous else {}
    for i in range(l//2048,(r-1)//2048+1):
        for j in range(t//2048,(b-1)//2048+1):
            xy=59-i,27-j
            if previous:
                if xy not in old:continue
                tile=old[xy]
            else:
                rel=tex(*xy)
                f=stage/rel if (stage/rel).is_file() else out/rel
                with Image.open(f) as raw:
                    tile=raw.convert('RGB')
            im.paste(tile,(i*2048-l,j*2048-t))
    return im


def register(rect,a,b,z,grid):
    # Смещение Bing относительно ArcGIS по локальным деталям, с меньшим весом соседнего склона.
    l,t,r,bottom=rect
    def highpass(image):
        g=image.convert('L')
        return (np.asarray(g,'f')-np.asarray(g.filter(ImageFilter.GaussianBlur(2.5)),'f')).clip(-25,25)
    first,second=map(highpass,(a,b))
    n=224
    win=np.hanning(n).astype('f')
    weight=win[:,None]*win[None,:]
    anchors=[]
    for j in range(0,bottom-t-n+1,96):
        for i in range(0,r-l-n+1,96):
            s1,s2=[v[j:j+n,i:i+n]*weight for v in (first,second)]
            fft=np.fft.fft2
            corr=np.fft.fftshift(np.fft.ifft2(fft(s1).conj()*fft(s2)).real)
            cut=corr[104:121,104:121]/(np.linalg.norm(s1)*np.linalg.norm(s2)+1e-5)
            v,u=np.unravel_index(cut.argmax(),cut.shape)
            score=float(cut[v,u])
            if score<.105 or max(abs(v-8),abs(u-8))>6:continue
            anchors.append((i+112,j+112,float(z[(j+112)//grid,(i+112)//grid]),u-8,v-8,score))
    check(len(anchors)>35,'Недостаточно точек привязки')
    x,y,height,dx,dy,confidence=np.float32(anchors).T
    # Узлы сетки 32 пикселя. Соседние ячейки используют одинаковые вершины.
    displ=[]
    for j,line in enumerate(z):
        i=np.arange(len(line))[:,None]*grid
        w=confidence**2*np.exp(-.5*(((x-i)/94)**2+((y-j*grid)/94)**2+((height-line[:,None])/100)**2))
        w=w/(w.sum(1,keepdims=True)+1e-7)
        displ.append(np.stack([w@dx,w@dy],axis=1))
    v=np.asarray(displ)
    print('Опоры',len(anchors),'сдвиг',v.min((0,1)).round(2),v.max((0,1)).round(2),flush=True)
    mesh=[]
    for j in range(z.shape[0]-1):
        for i in range(z.shape[1]-1):
            quad=[]
            for x1,y1 in [(i,j),(i,j+1),(i+1,j+1),(i+1,j)]:
                quad.extend((grid*x1+float(v[y1,x1,0]),grid*y1+float(v[y1,x1,1])))
            mesh.append(((i*grid,j*grid,(i+1)*grid,(j+1)*grid),tuple(quad)))
    return b.transform(a.size,Image.Transform.MESH,mesh,resample=Image.Resampling.BICUBIC)


def blur(values,radius):
    im=Image.fromarray(np.rint(values.clip(0,255)).astype('u1'))
    return np.asarray(im.filter(ImageFilter.GaussianBlur(radius)),'f')


def lum(rgb):
    return rgb[:,:,0]*.299+rgb[:,:,1]*.587+rgb[:,:,2]*.114


def blend(x,y,w):
    return x+(y-x)*w[:,:,None]


def composite(rect,arc,bing,pts):
    l,t,r,b=rect
    grid=32
    z=terrain(np.arange(l,r+1,grid)[None,:],np.arange(t,b+1,grid)[:,None])
    a=arc.crop(rect)
    aligned=register(rect,a,bing.crop(rect),z,grid)
    active=area(rect,pts)
    check(not any(edge.any() for edge in (active[0],active[-1],active[:,0],active[:,-1])),'Край окна')
    current=np.asarray(base(rect,out),'f')
    ar=np.asarray(a,'f')
    bn=np.asarray(aligned,'f')
    ref=lum(current)
    raw=lum(ar)
    light=lum(bn)
    # Для чистых мест используем исходную летнюю палитру и детали TIFF до сжатия BC1.
    # Не возвращаем снимок ArcGIS там, где уже удаляли облака.
    old=np.asarray(base(rect,out,True),'f')/255
    clear=1-ease(old*8)
    clean=ar+blur(current-ar+128,4)-128
    clean=blend(current,clean,clear)
    if l>6000:
        # Фетхуз. Сохраняем зелёную траву и контуры леса. Добавляем детали каменистой бровки.
        local=blur(light,10)
        grass=ease((blur(raw,5)-55)/25)*ease((local-41)/26)
        edge=(light-local).clip(-36,70)
        steel=ease((light-108)/70)*grass
        detail=(.55*edge+.25*(light-blur(light,2)))*grass
        target=clean+detail[:,:,None]
        target=blend(target,np.repeat(lum(target)[:,:,None],3,axis=2),steel*.65)
        w=active*ease(grass*2)
    else:
        # Согласуем общую яркость леса с чистыми соседями на близких высотах.
        alt=np.asarray(Image.fromarray(z).resize((r-l,b-t),Image.Resampling.BILINEAR))
        valid=(clear>.98)&(ref>27)&(ref<92)&(current[:,:,1]>current[:,:,0]+6)
        levels=np.arange(700,1701,200)
        means=[]
        for level in levels:
            select=valid&(np.abs(alt-level)<135)
            means.append(np.median(current[select],axis=0) if select.sum()>1000 else np.median(current[valid],axis=0))
        print('Лес по высотам',np.rint(means).astype(int).tolist(),flush=True)
        forest=np.stack([np.interp(alt,levels,v) for v in np.asarray(means).T],axis=-1).astype('f')
        # Вторая съёмка заметно темнее и теплее, используем её светотень и фактуру.
        # Поляны и известняк сохраняют цвет и светлые кромки из действующей сборки.
        mid=blur(light,12)
        large=blur(light,85)
        coarse=blur(ref,15)
        rock=ease((coarse-78)/38)
        meadow=ease((mid-58)/35)
        cover=np.maximum(rock,meadow)
        shade=ease((56-coarse)/29)
        gain=(1.17+(45-mid).clip(-17,25)*.008)
        texture=(light-mid)*gain-.13*(light-blur(light,1.2))
        hillside=(mid-large)*.65+(large-43).clip(-24,22)*.39
        diffuse=texture.clip(-45,64)+hillside
        # Уменьшаем остаточные скачки экспозиции, не добавляя искусственную тень к TR3.
        palette=blend(forest,blur(current,12),.20+.57*cover)
        donor=palette+diffuse[:,:,None]*[.90,1.00,.84]
        donor=donor.astype('f')
        donor+=((np.maximum(0,24-lum(donor))*.52)[:,:,None])
        donor=blend(donor,current,cover*.70)
        # Высокочастотный слой берём преимущественно из одной съёмки.
        u,v=np.meshgrid(np.arange(l,r,dtype='f'),np.arange(t,b,dtype='f'))
        north=ease((v-1770)/250)*ease((3330-v)/320)*ease((u-4130)/290)*ease((5350-u)/320)
        west=ease((u-3380)/300)*ease((4400-u)/320)*ease((v-2280)/340)*ease((3560-v)/280)
        fill=np.maximum(north,west)
        strength=(.16+.75*fill+.15*shade).clip(0,1)*(1-.73*rock)
        # Полупрозрачные остатки облаков на восточной стороне лесного склона.
        haze=np.zeros_like(active)
        for cx,cy,rx,ry in [(5460,3057,49,41),(5260,3116,31,43),
                            (5295,3265,39,35),(5338,3294,24,24)]:
            d=np.hypot((u-cx)/rx,(v-cy)/ry)
            np.maximum(haze,ease((1.95-d)/1.12),out=haze)
        haze*=ease((radius-24-distance(u,v,pts))/315)
        restored=forest+diffuse[:,:,None]*np.float32([.90,1,.84])
        donor=blend(donor,restored,haze)
        target=blend(clean,donor,np.maximum(strength,haze))
        w=np.maximum(active,haze)
    w=np.where(w>.025,w,0).astype('f')
    img=np.rint(blend(current,target,w).clip(0,255)).astype('u1')
    print('Маска',int((w>0).sum()),'пикселей',flush=True)
    return Image.fromarray(img),Image.fromarray(np.rint(255*w).astype('u1'))


def level(raw,size):
    head=bytearray(raw[:128])
    start=128
    side=2048
    while side>size:
        start+=max(4,side)**2//2
        side//=2
    import struct
    struct.pack_into('<II',head,12,size,size)
    struct.pack_into('<I',head,28,1)
    return np.asarray(Image.open(io.BytesIO(head+raw[start:start+max(4,size)**2//2])).convert('RGB'))


def encode(raw,desired,mask):
    # Для каждого блока оставляем исходный BC1, если перекодирование даёт бо́льшую ошибку.
    candidate=dds_image(desired)
    check(len(candidate)==len(raw)==2796344 and candidate[84:88]==raw[84:88]==b'DXT1','DXT1')
    data=bytearray(raw)
    select=np.asarray(mask)>0
    pos=128
    counts=[]
    for i in range(12):
        side=2048>>i
        n=max(1,side//4)
        weight=select.reshape(n,len(select)//n,n,len(select)//n).any((1,3))
        goal=np.asarray(desired,dtype='f')
        def error(blob):
            residual=(level(blob,side)-goal)**2
            return residual.reshape(n,side//n,n,side//n,3).sum((1,3,4))
        choose=weight&(error(candidate)<error(raw)*.99)
        a=np.frombuffer(data,'<u8',n*n,offset=pos)
        b=np.frombuffer(candidate,'<u8',n*n,offset=pos)
        a[choose.ravel()]=b[choose.ravel()]
        counts.append(int(choose.sum()))
        pos+=8*n*n
        select=weight
        if side>1:desired=desired.resize((side//2,side//2),Image.Resampling.BOX)
    check(pos==len(data),'Размер')
    print('Заменено по уровням',counts)
    return data


def prepare():
    check(not (saved/'Textures').exists(),'Проба уже подключена')
    pts=trace()
    files=json.loads(manifest.read_text('utf8'))
    changes={}
    def write(rel,data):
        dest=staged/rel
        check(dest.resolve()==dest and (out/rel).resolve()==out/rel,rel)
        check(sha(out/rel)==files[rel] and (not dest.exists() or dest.stat().st_nlink==1),rel)
        dest.parent.mkdir(exist_ok=True,parents=True)
        dest.write_bytes(data)
        changes[rel]=[files[rel],sha(dest)]
    sources=[]
    for key,value in tiff.items():
        f=root/'TiffReview'/(key+'-z17-1406.tif')
        check(sha(f)==value,key)
        sources.append(Image.open(f))
    patches=[composite(rect,*sources,pts) for rect in windows]
    bmp=name+'.bmp'
    im=Image.open(out/bmp).convert('RGBA')
    for x,y in tiles:
        rel=tex(x,y)
        tile=Image.open(out/rel).convert('RGB')
        mask=Image.new('L',tile.size)
        for rect,(target,alpha) in zip(windows,patches):
            offset=rect[0]-(59-x)*2048,rect[1]-(27-y)*2048
            tile.paste(target,offset)
            mask.paste(alpha,offset)
        print(rel,mask.getbbox(),flush=True)
        check(mask.getbbox() is not None,rel)
        mask.save(work/(code(x,y)+'.png'))
        write(rel,encode((out/rel).read_bytes(),tile,mask))
        im.paste(Image.fromarray(mip(staged/rel)),((127-x)*64,(59-y)*64))
    buf=io.BytesIO()
    im.save(buf,'BMP')
    write(bmp,buf.getvalue())
    ini=name+'.ini'
    check((out/ini).read_text('ascii').splitlines()==['[General]','Version=0.11','RealtimeShading=1'],ini)
    write(ini,b'[General]\r\nVersion=0.12\r\nRealtimeShading=1\r\n')
    ledger.write_text(json.dumps(changes,indent=2),'ascii')


def validate(installed):
    files=json.loads(manifest.read_text('utf8'))
    changes=json.loads(ledger.read_text('ascii'))
    check(set(changes)=={tex(*xy) for xy in tiles}|{name+'.ini',name+'.bmp'},'Список')
    old,new=(saved,out) if installed else (out,staged)
    pts=trace()
    for rel,(a,b) in changes.items():
        check(sha(old/rel)==a and sha(new/rel)==b and a!=b and files[rel]==changes[rel][int(installed)],rel)
    before=np.asarray(Image.open(old/(name+'.bmp')).convert('RGB'))
    after=np.asarray(Image.open(new/(name+'.bmp')).convert('RGB'))
    allowed=np.zeros(before.shape[:2],bool)
    total=0
    greatest=0
    for x,y in tiles:
        rel=tex(x,y)
        a,b=[(folder/rel).read_bytes() for folder in (old,new)]
        check(a[:128]==b[:128] and len(a)==len(b)==2796344,rel)
        check(sha(out/f'HeightMaps/h{code(x,y)}.tr3')==files[f'HeightMaps/h{code(x,y)}.tr3'],'TR3')
        i,j=(127-x)*64,(59-y)*64
        allowed[j:j+64,i:i+64]=True
        check(np.array_equal(after[j:j+64,i:i+64],mip(new/rel)),rel)
        active=np.asarray(Image.open(work/(code(x,y)+'.png')))>0
        pos=128
        for lv in range(12):
            n=max(1,512>>lv)
            active=active.reshape(n,len(active)//n,n,len(active)//n).any((1,3))
            bits=[np.frombuffer(blob,'<u8',n*n,offset=pos).reshape(n,n) for blob in (a,b)]
            changed=bits[0]!=bits[1]
            check(not (changed&~active).any(),('Вне маски',rel,lv))
            if lv==0:
                v,u=np.nonzero(changed)
                px=(59-x)*2048+u*4+2
                py=(27-y)*2048+v*4+2
                dist=distance(px,py,pts)
                maxdist=float(dist.max())+step*2.83
                check(maxdist<=radius,('Коридор',rel,maxdist))
                greatest=max(greatest,maxdist)
                total+=int(changed.sum())*16
            pos+=8*n*n
        check(pos==len(a),rel)
    check(not np.any(before[~allowed]!=after[~allowed]),'Обзор')
    print('Затронуто пикселей по блокам',total,'км²',round(total*step**2/1e6,3),'предел, м',round(greatest,2))


def switch(restore):
    validate(restore)
    changes=json.loads(ledger.read_text('ascii'))
    check(land.samefile(out) and out.resolve()==out,'Подключение карты')
    values=json.loads(manifest.read_text('utf8'))
    source,reserve=(saved,staged) if restore else (staged,saved)
    for rel,pair in changes.items():
        for path in (source/rel,out/rel):
            check(path.resolve()==path and path.stat().st_nlink==1,path)
        check((reserve/rel).resolve()==reserve/rel and not (reserve/rel).exists(),rel)
        values[rel]=pair[int(not restore)]
    tmp=work/'next.json'
    check(tmp.resolve()==tmp and manifest.resolve()==manifest and not tmp.exists(),'Ведомость')
    tmp.write_text(json.dumps(values,indent=1),'utf8')
    moved=[]
    try:
        procs=subprocess.check_output(['tasklist.exe','/fo','csv','/nh']).lower()
        check(all(b'"'+n+b'.exe"' not in procs for n in [b'condor',b'condordedicated',b'landscapeeditor']),'Condor открыт')
        for rel in changes:
            (reserve/rel).parent.mkdir(exist_ok=True,parents=True)
            for a,b in [(out/rel,reserve/rel),(source/rel,out/rel)]:
                a.rename(b)
                moved.append((a,b))
            check(sha(out/rel)==values[rel],rel)
        os.replace(tmp,manifest)
    except BaseException:
        for a,b in reversed(moved):
            b.rename(a)
        if tmp.exists():tmp.unlink()
        raise
    validate(not restore)


def review():
    from base64 import b64encode
    from PIL import ImageFont
    installed=(saved/'Textures').is_dir() and (saved/tex(*tiles[0])).exists()
    validate(installed)
    first,second=(saved,out) if installed else (out,staged)
    pts=trace()
    data=[]
    for key,label,description,rect,width in [
        ('route','Маршрут','Южная часть круга из Гизели. Жёлтая линия показывает путь, бирюзовый цвет справа отмечает участки правок.',(2700,900,8300,4100),1680),
        ('slopes','Склоны','От Верхнего Тагузбарза до гребня. Сравните тёмные треугольники и прямые границы освещения в лесу.',(3290,1650,5650,3640),1420),
        ('pass','Пастбищный','Открытая поляна и светлая скальная кромка под точкой разворота. Оцените переход от скал к лесу.',(3380,2780,4360,3500),980),
        ('sakin','Сакинбарз','Лесной склон к северу от гребня. Сравните тени и границы съёмок.',(4300,2450,5290,3190),990),
        ('haze','Остатки облаков','Мелкие светлые пятна в лесу по пути от Сакинбарза к реке.',(5030,2910,5610,3430),580),
        ('fet','Фетхуз','Кромка луга на гребне. Выделяются каменные выходы и более мелкая фактура травы.',(6260,3310,7590,3940),1330)]:
        row=dict(key=key,label=label,description=description)
        for side,source in [('before',first),('after',second)]:
            img=base(rect,source)
            l,t,r,b=rect
            if key=='route' and side=='after':
                mask=Image.new('L',img.size)
                for x,y in tiles:
                    layer=Image.open(work/(code(x,y)+'.png'))
                    mask.paste(layer,((59-x)*2048-l,(27-y)*2048-t))
                img=Image.composite(Image.new('RGB',img.size,(48,209,204)),img,mask.point(lambda p:min(108,p*2)))
            if width!=img.width:
                img=img.resize((width,round(width*img.height/img.width)),Image.Resampling.LANCZOS)
            if key=='route':
                draw=ImageDraw.Draw(img)
                line=[(round((x-l)*width/(r-l)),round((y-t)*width/(r-l))) for x,y in pts]
                draw.line(line,fill='#10221c',width=8,joint='curve')
                draw.line(line,fill='#ffeb72',width=4,joint='curve')
                font=ImageFont.truetype('arial.ttf',26)
                for idx,title,off in [(2,'Верхний Тагузбарз',(-260,-48)),(3,'Пастбищный',(-110,38)),
                                      (4,'Сакинбарз',(-60,29)),(5,'Фетхуз',(-55,35)),(6,'Лысая',(-102,-48))]:
                    x,y=line[idx]
                    draw.ellipse((x-9,y-9,x+9,y+9),fill='#ffd03d',outline='#112219',width=3)
                    draw.text((x+off[0],y+off[1]),title,fill='white',font=font,stroke_width=3,stroke_fill='#13232b')
            buf=io.BytesIO()
            if key in ['route','slopes']:
                img.save(buf,'JPEG',quality=95,subsampling=0)
                fmt='jpeg'
            else:
                img.save(buf,'PNG')
                fmt='png'
            row[side]='data:image/'+fmt+';base64,'+b64encode(buf.getvalue()).decode('ascii')
        data.append(row)
    page=(Path(__file__).with_name('viewer.html')).read_text('utf8')
    page=page.replace('Кавказ · Сравнение фотоландшафта Condor 3','Гизель · Проба TIFF')
    page=page.replace('Кавказ · Летняя карта','Гизель · Проба TIFF').replace('/ &nbsp; 0.1.1','/ &nbsp; 0.1.1 → 0.12')
    page=page.replace("item.key==='gizel'?'До · 0.1':'До · исходник'","'До · 0.1.1'").replace('После · 0.1.1','Проба · 0.12')
    page=page.replace('Текстуры земли без трёхмерных объектов.','30.12.2026 · Текстуры DDS без трёхмерных объектов. На схеме отмечены зоны смешивания. В остальных видах показана поверхность без разметки.')
    check('/*DATA*/[]' in page,'Шаблон')
    (work/'Gizel-Flight.html').write_text(page.replace('/*DATA*/[]',json.dumps(data,ensure_ascii=False)),'utf8')


if __name__=='__main__':
    check(work.resolve()==work and out.resolve()==out,'Путь')
    work.mkdir(exist_ok=True)
    action=sys.argv[1]
    if action=='prepare':
        prepare()
        validate(False)
    elif action in ('apply','restore'):
        switch(action=='restore')
    elif action=='review':
        review()
    elif action=='check':
        validate(True)
    else:
        raise ValueError(action)
