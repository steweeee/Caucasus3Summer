"""Общие операции для последовательных локальных правок 0.12."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from Caucasus3Build import *
from PIL import ImageDraw,ImageFilter,ImageFont
import json
base=root/'Revision012'
base.mkdir(exist_ok=True)
def uv(lat,lon):
 x,y=coords({'lat':lat,'lon':lon})
 return (737280-x)/90,(345600-y)/90
def ll(u,v):
 return tf.transform(56333+90*u,4948564-90*v,direction='INVERSE')[::-1]
def write(im,k):
 im.save(base/(k+'.jpg'),quality=94)
from Caucasus3Surface import mip
def gridpic(left,top,w,h,res=256,layer='active',path=None):
 image=Image.new('RGB',(res*w,res*h))
 for i in range(w):
  for j in range(h):
   x=127-left-i;y=59-top-j
   rel='Textures/t'+code(x,y)+'.dds'
   f=out/rel
   if path and (path/rel).is_file():f=path/rel
   if layer=='original':f=root/f'source/Textures/t{x:02}{y:02}.dds'
   image.paste(Image.fromarray(mip(f,res)),(res*i,res*j))
 return image

from GizelClouds import sha
import os
import concurrent.futures as cf
original=base/'Original'
new=base/'New'
cache=base/'Cache'
control=base/'original.json'
def rel(i,j):
    return 'Textures/t'+code(127-i,59-j)+'.dds'
def start():
    check(base.resolve()==base and out.resolve()==out and new.resolve()==new,'Пути')
    check(not (base/'installed').exists() and not (base/'changes.json').exists(),'Пакет уже зафиксирован')
    if not control.exists():
        check('Version=0.12' in output('ini').read_text('ascii'),'0.12')
        shutil.copyfile(root/'SHA256.json',control)
    check(sha(root/'SHA256.json')==sha(control),'Изменена исходная карта')
    new.mkdir(exist_ok=True)
    cache.mkdir(exist_ok=True)
def save(p,data):
    check(not (base/'changes.json').exists() and not (base/'installed').exists(),'Пакет зафиксирован')
    check(p.resolve()==p and p.is_relative_to(base) and (not p.exists() or p.stat().st_nlink==1),p)
    put(p,data)
def original_texture(i,j):
    x,y=127-i,59-j
    if 121<=x<=122 and 37<=y<=38:
        return root/'source/Sochi'/('t'+code(x,y)+'.dds')
    return root/f'source/Textures/t{x:02}{y:02}.dds'
def smooth(t):
    k=np.clip(t,0,1)
    return k*k*(3-2*k)
def blend(a,b,w):
    return a+(b-a)*w[:,:,None]
def asimage(ar):
    return Image.fromarray(np.rint(ar.clip(0,255)).astype('u1'))
def surface(i,j,n=2048):
    # Интерполяция сетки высот Condor в координатах снимка.
    val=h(127-i,59-j).T[::-1,::-1].astype('f')
    im=Image.fromarray(val)
    return np.asarray(im.resize((n,n),Image.Resampling.BILINEAR,box=(.5,.5,192.5,192.5)))
def coordgrid(i,j,n):
    t=(np.arange(n,dtype='f')+.5)*64/n
    return i*64+t[None,:],j*64+t[:,None]
def patch_dds(source,dest,im,mask):
    # На каждом уровне сохраняем целиком все блоки BC1 вне маски.
    check(source!=dest and im.width==im.height and im.size==mask.size,source)
    active=np.asarray(mask)>0
    data=bytearray(source.read_bytes())
    check(data[84:88]==b'DXT1' and struct.unpack_from('<I',data,12)[0]==im.width,source)
    offset=128
    for level in range(im.width.bit_length()):
        count=max(1,im.width//4)
        active=active.reshape(count,len(active)//count,count,len(active)//count).any((1,3))
        buf=io.BytesIO()
        im.save(buf,'DDS',pixel_format='DXT1')
        a=np.frombuffer(data,'<u8',count*count,offset=offset)
        b=np.frombuffer(buf.getbuffer(),'<u8',count*count,offset=128)
        a[active.ravel()]=b[active.ravel()]
        offset+=8*count**2
        if im.width>1:im=im.resize((im.width//2,im.width//2),Image.Resampling.BOX)
    check(offset==len(data),source)
    save(dest,data)
def part(title,points,faces,color,tex=''):
    return dict(name=title,vertices=points,indices=faces,color=(*color,1),texture=tex,params=(.85,.1,0))
def quad(points,faces,corners,uvs=None):
    k=len(points)
    p=np.asarray(corners)
    normal=np.cross(p[1]-p[0],p[2]-p[0])
    normal=normal/max(np.linalg.norm(normal),1e-8)
    for vertex,st in zip(corners,uvs or [(0,1),(1,1),(1,0),(0,0)]):
        points.append([*vertex,*normal,*st])
    faces.extend([k,k+1,k+2,k,k+2,k+3])
