"""Пятна облаков на обзорном круге. Команды prepare, apply, check и restore."""
import hashlib
import io
import json
from pathlib import Path
import shutil
import sys
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0,str(Path(__file__).resolve().parent))
from Caucasus3Build import out,root,name,code,check,dds_image
from Caucasus3Surface import donor,mip

work=root/'GizelFix'
before=work/'Original'
after=work/'Corrected'
# Единая маска в координатах мозаики 15 м/пиксель. x растёт на восток, y на юг.
# Облака и смещённые к северу тени обводятся вместе. Долину и застройку сохраняем.
polygons=[
 [(673,555),(771,457),(825,432),(989,424),(1045,484),(1144,483),
  (1197,537),(1186,649),(1103,687),(1062,772),(945,803),(806,787),
  (743,744),(667,698)],
 [(1187,369),(1254,328),(1371,362),(1396,499),(1372,586),
  (1294,613),(1188,552),(1176,478)],
 [(568,851),(632,805),(671,716),(743,696),(753,801),(717,900),(579,919)]
]


def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def masks():
    mask=Image.new('L',(1536,1152))
    draw=ImageDraw.Draw(mask)
    for poly in polygons:
        draw.polygon(poly,fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(12))
    for x in range(57,61):
        for y in range(25,28):
            i,j=384*(60-x),384*(27-y)
            # Интерполяция с соседними значениями, включая переходы через швы.
            rect=mask.crop((i-3,j-3,i+387,j+387))
            if rect.getbbox():
                part=rect.resize((2080,2080),Image.Resampling.BILINEAR).crop((16,16,2064,2064))
                if part.getbbox():
                    yield x,y,part


def patch(data,replacement,mask):
    check(data[84:88]==replacement[84:88]==b'DXT1' and len(data)==len(replacement)==2796344,'DDS')
    # Вне зоны с ненулевой маской блоки BC1 остаются побайтно прежними.
    dest=bytearray(data)
    pos=128
    weights=np.asarray(mask)
    for level in range(12):
        n=max(1,512>>level)
        keep=weights.reshape(n,weights.shape[0]//n,n,weights.shape[1]//n).max((1,3))>0
        a=np.frombuffer(dest,'<u8',n*n,offset=pos)
        b=np.frombuffer(replacement,'<u8',n*n,offset=pos)
        a[keep.ravel()]=b[keep.ravel()]
        pos+=8*n*n
        weights=keep
    check(pos==len(data),'Уровни DDS')
    return dest


def prepare():
    check(not (work/'changes.json').exists(),'Пакет уже подготовлен')
    manifest=json.loads((root/'SHA256.json').read_text('utf8'))
    changes={}
    bmp=name+'.bmp'
    im=Image.open(out/bmp).convert('RGBA')
    def remember(rel,data):
        check(sha(out/rel)==manifest[rel],rel)
        dst=after/rel
        dst.parent.mkdir(exist_ok=True,parents=True)
        dst.write_bytes(data)
        changes[rel]=[manifest[rel],sha(dst)]
    stats=np.zeros((2,2),dtype=np.int64)
    for x,y,mask in masks():
        rel='Textures/t'+code(x,y)+'.dds'
        data=(out/rel).read_bytes()
        original=Image.open(io.BytesIO(data)).convert('RGB')
        # Вторая съёмка ярче и желтее лесов 0.1. Коррекция только внутри контура.
        alt=np.asarray(donor(x,y),dtype=np.float32)
        light=alt.mean(2,keepdims=True)
        shade=12*np.clip((55-light)/40,0,1)
        highlight=.20*np.maximum(0,light-140)
        alt=np.clip(alt*[.87,.94,.89]+[3,4,10]+shade-highlight,0,255).astype('u1')
        mixed=Image.composite(Image.fromarray(alt),original,mask)
        remember(rel,patch(data,dds_image(mixed),mask))
        new=Image.open(after/rel).convert('RGB')
        roi=np.asarray(mask)>192
        for k,raster in enumerate([original,new]):
            p=np.asarray(raster)[roi]
            stats[k,0]+=np.count_nonzero(p.min(1)>165)
            stats[k,1]+=np.count_nonzero(p.max(1)<25)
        im.paste(Image.fromarray(mip(after/rel)),((127-x)*64,(59-y)*64))
        print(rel,mask.getbbox())
    print('Светлые и тёмные пиксели',stats.tolist())
    check(stats[1,0]<stats[0,0]*.1 and stats[1,1]<stats[0,1]*.4,'Проверить маску')
    buf=io.BytesIO()
    im.save(buf,'BMP')
    remember(bmp,buf.getvalue())
    ini=name+'.ini'
    check((out/ini).read_text('ascii').splitlines()==['[General]','Version=0.1','RealtimeShading=1'],ini)
    remember(ini,b'[General]\r\nVersion=0.11\r\nRealtimeShading=1\r\n')
    (work/'changes.json').write_text(json.dumps(changes,indent=2),'ascii')
    print('Подготовлено',len(changes))


def review(stage):
    im=Image.new('RGB',(1536,1152))
    for x in range(57,61):
        for y in range(25,28):
            rel='Textures/t'+code(x,y)+'.dds'
            f=stage/rel
            if not f.exists():
                f=out/rel
            with Image.open(f) as tile:
                im.paste(tile.convert('RGB').resize((384,384)),((60-x)*384,(27-y)*384))
    label='Original' if stage==out else stage.name
    im.crop((490,285,1490,945)).save(work/(label+'.jpg'),quality=96)


def switch(revert):
    changes=json.loads((work/'changes.json').read_text('ascii'))
    keys={f'Textures/t{code(x,y)}.dds' for x,y,_ in masks()} | {name+'.bmp',name+'.ini'}
    check(set(changes)==keys,'Состав замены')
    manifest=root/'SHA256.json'
    values=json.loads(manifest.read_text('utf8'))
    src,save=(before,after) if revert else (after,before)
    for rel,(a,b) in changes.items():
        prev,new=(b,a) if revert else (a,b)
        target=out/rel
        check(target.resolve()==target and target.stat().st_nlink==1 and sha(target)==values[rel]==prev,target)
        check((src/rel).resolve()==src/rel and sha(src/rel)==new,rel)
        check((save/rel).resolve()==save/rel and not (save/rel).exists(),rel)
        values[rel]=new
    temp=work/'next.json'
    temp.write_text(json.dumps(values,indent=1),'utf8')
    moved=[]
    try:
        for rel in changes:
            (save/rel).parent.mkdir(exist_ok=True,parents=True)
            for a,b in [(out/rel,save/rel),(src/rel,out/rel)]:
                a.rename(b)
                moved.append((a,b))
            check(sha(out/rel)==values[rel],rel)
        os.replace(temp,manifest)
    except BaseException:
        for a,b in reversed(moved):
            b.rename(a)
        raise
    print('Заменено с резервной копией',len(changes))


if __name__=='__main__':
    check(work.resolve()==work and out.resolve()==out,'Путь')
    work.mkdir(exist_ok=True)
    action=sys.argv[1]
    if action=='prepare':
        prepare()
        review(after)
        review(out)
    elif action in ['apply','restore']:
        check(shutil.which('tasklist.exe'),'Проверка процессов')
        import subprocess
        procs=subprocess.check_output(['tasklist.exe','/fo','csv','/nh']).lower()
        check(all(b'"'+n+b'.exe"' not in procs for n in [b'condor',b'condordedicated',b'landscapeeditor']),'Condor открыт')
        switch(action=='restore')
    elif action=='check':
        for rel,(a,b) in json.loads((work/'changes.json').read_text('ascii')).items():
            check(sha(out/rel)==b and sha(before/rel)==a,rel)
        print('Сборка и резерв проверены')
    else:
        raise ValueError(action)
