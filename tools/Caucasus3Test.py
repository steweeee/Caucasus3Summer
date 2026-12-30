"""Проверка отдельной сборки и обзор по фактическим mip-уровням."""
from pathlib import Path
import collections
import hashlib
import io
import struct
import sys
import json

import numpy as np
from PIL import Image

sys.path.insert(0,str(Path(__file__).resolve().parent))
from Caucasus3Build import (out,root,src,rows,virtual,output,check,tile_sum,code,c3d,clear_airports,
                           runway,coords,read_airports,tf,old)
from Caucasus3Surface import dest,source,mip


def models():
    seen=set()
    counts=collections.Counter()
    for f in out.rglob('*.c3d'):
        m=c3d.parse(f.read_bytes())
        v,ix=m['vertices'],m['indices']
        check(len(ix)%3==0 and len(v)>0 and np.isfinite(v).all() and ix.max()<len(v),f)
        for obj in m['objects']:
            check(obj['first_vertex']+obj['vertex_count']<=len(v) and
                  obj['first_index']+obj['index_count']<=len(ix),f)
            if obj['texture']:
                p=(f.parent/obj['texture']).resolve()
                check(p.is_relative_to(out) and p.is_file(),(f,p))
                if p not in seen:
                    with Image.open(p) as im:
                        im.load()
                    seen.add(p)
        counts[f.parent.name]+=1
        counts['triangles']+=len(ix)//3
    print('Модели',counts,'материалы DDS',len(seen))
    check(counts['Autogen']==4435 and counts['Airports']==162,counts)
    clear_airports(True)


def fields():
    check(output('apt').read_bytes()==b''.join(b for a,b in rows() if a['name'] not in virtual),'APT')
    for a in read_airports(output('apt').read_bytes()):
        k=a['name']
        g=out/'Airports'/(k+'G.c3d')
        check((out/'Airports'/(k+'O.c3d')).exists(),k)
        x,y=coords(a)
        check(0<x<737280 and 0<y<345600,k)
        if k!='Kislovodsk':
            check(g.read_bytes()==c3d.write(runway(a)),k)
        else:
            m=c3d.parse(g.read_bytes())
            u,v,z=m['vertices'][:,:3].T
            check(np.abs(z[(abs(u)<35)&(abs(v)<600)]).max()<.01,k)
    print('Площадки',81)


def layers():
    check(output('trn').read_bytes()==(src/'Caucasus3.trn').read_bytes(),'TRN')
    original=np.fromfile(src/'Caucasus3.tm3','u1').reshape(3840,8192,3)
    current=np.fromfile(output('tm3'),'u1').reshape(3840,8192,3)
    water=np.fromfile(root/'water.raw','u1').reshape(3840,8192)[::-1,::-1]==255
    original[:,:,0][water]=0
    check(np.array_equal(original,current),'TM3')
    for ext in ['oha','tha','fha']:
        lines=output(ext).read_text('ascii').splitlines()
        check(len(lines)==7680,ext)
        for idx,row in enumerate(lines):
            key=code(*divmod(idx,60))
            if ext=='oha':
                f=out/f'Autogen/o{key}.c3d'
                value=' '+hashlib.md5(f.read_bytes()).hexdigest() if f.exists() else ''
                check(row==key+value,f)
            else:
                f=out/(f'HeightMaps/h{key}.tr3' if ext=='tha' else f'ForestMaps/{key}.for')
                data=f.read_bytes()
                check(len(data)==(74498 if ext=='tha' else 262144) and
                      row==key+' '+str(tile_sum(data,idx)),f)
        print(ext,len(lines))
    check(output('aha').is_file() and output('obj').is_file() and output('air').is_file(),'Слои')


def textures():
    counts=collections.Counter()
    before=np.empty((3840,8192,3),'u1')
    after=np.empty_like(before)
    for x in range(128):
        for y in range(60):
            f=dest/f't{code(x,y)}.dds'
            check(f.is_file(),f)
            with f.open('rb') as stream:
                header=stream.read(128)
            n,w=struct.unpack_from('<II',header,12)
            fmt=header[84:88]
            levels=struct.unpack_from('<I',header,28)[0]
            check(header[:4]==b'DDS ' and n==w and w in (2048,4096,8192)
                  and levels==w.bit_length() and fmt in (b'DXT1',b'DXT3',b'DXT5'),f)
            expected=128+sum(max(4,n>>k)**2 for k in range(levels))//(2 if fmt==b'DXT1' else 1)
            check(f.stat().st_size==expected,f)
            counts[n,fmt]+=1
            r=np.s_[(59-y)*64:(60-y)*64,(127-x)*64:(128-x)*64]
            before[r]=mip(source/f't{x:02}{y:02}.dds')
            after[r]=mip(f)
    print('DDS',counts)
    for label,im in [('Before',before),('Summer',after)]:
        image=Image.fromarray(im)
        image.save(root/(label+'.jpg'),quality=94,subsampling=0)
        image.resize((1536,720),Image.Resampling.LANCZOS).save(root/(label+'-small.jpg'),quality=95)
        if label=='Summer':
            image.convert('RGBA').save(output('bmp'))
    print('Яркость до и после',before.mean((0,1)),after.mean((0,1)))
    print('Ячейки обзора с изменениями',np.any(before!=after,axis=2).sum())
    check(Image.open(output('bmp')).size==(8192,3840),'BMP')


def manifest():
    items={}
    total=0
    for p in sorted(out.rglob('*')):
        check(p.resolve()==p and not p.is_symlink() and not p.is_junction(),p)
        if p.is_file():
            check(p.suffix.lower() in {'.apt','.air','.tm3','.fha','.tha','.oha','.aha','.obj',
                                        '.trn','.ini','.bmp','.dds','.tr3','.for','.cup','.c3d'},p)
            with p.open('rb') as stream:
                items[p.relative_to(out).as_posix()]=hashlib.file_digest(stream,'sha256').hexdigest()
            total+=p.stat().st_size
    (root/'SHA256.json').write_text(json.dumps(items,indent=1),encoding='utf-8')
    print('Файлов',len(items),'байт',total)


if __name__=='__main__':
    for action in sys.argv[1:] or ('fields','layers','models','textures','manifest'):
        {'fields':fields,'layers':layers,'models':models,'textures':textures,'manifest':manifest}[action]()
