"""Коррекция поверхности, совмещение снимков и построение обзора из готовых DDS."""
import concurrent.futures as cf
import threading
import time
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from Caucasus3Build import root,out,src,old,put,check,output,dds_image
from PIL import Image,ImageDraw,ImageFilter
import numpy as np
import struct
import io
import subprocess

source = root/'source/Textures'
dest = out/'Textures'
local = threading.local()
workers = []

# Контуры проблемных фрагментов в пикселях планировщика (запад, север вверху слева).
zones = [
    [(1490,1240),(1720,1225),(1830,1330),(1680,1450),(1540,1410)],
    [(1320,1480),(1450,1460),(1450,1570),(1325,1570)],
    [(2300,1170),(2500,1140),(2670,1420),(2650,1520),(2410,1510),(2280,1380)],
    [(2920,1340),(3190,1325),(3470,1430),(3560,1570),(3700,1640),
     (3720,2040),(3380,2050),(3120,1890),(3040,1660),(2900,1560)],
    [(4040,2630),(4180,2650),(4220,2790),(4350,2840),(4375,2920),
     (4090,2920),(4050,2850)],
    [(4290,2680),(4410,2670),(4410,2760),(4310,2760)],
    [(4600,2650),(4740,2630),(4760,2910),(4600,2910)]
]


def masks():
    rgb = np.asarray(Image.open(src/'Caucasus3-24bit.bmp')).astype('i2')
    h = np.fromfile(src/'Caucasus3.trn','<u2',offset=36).reshape(8192,3840).T[::-1,::-1]
    y,x = np.ogrid[:3840,:8192]
    r,g,b = rgb.transpose(2,0,1)
    # Буфер от берега. Не считаем всю Прикаспийскую низменность морем.
    west = (x<2240)&(y>900)&(((b>r+9)&(g>r+5)&(r<55))|
                              ((x<1550)&(y>2600))|((x<1725)&(y>2550)&(y<2700)))
    east = ((x>6100)&(b>r+13)&(g>r+10)&(r<35))|((x>7360)&(y<740))|(
            (x>7450)&(y<2000))|((x>7580)&(y<2190))
    sea = (h==0)&(west|east)
    water = Image.fromarray(sea.astype('u1')*255).filter(ImageFilter.MinFilter(7)).filter(ImageFilter.GaussianBlur(2.2))
    put(root/'water.raw',water.tobytes())
    cloud = Image.new('L',water.size)
    draw = ImageDraw.Draw(cloud)
    for poly in zones:
        draw.polygon(poly,fill=255)
    cloud = cloud.filter(ImageFilter.GaussianBlur(11))
    cloud.save(root/'repair.png')
    t = np.fromfile(src/'Caucasus3.tm3','u1').reshape(3840,8192,3)
    ocean = np.asarray(water)[::-1,::-1]==255
    print('TM3',ocean.sum(),np.count_nonzero(t[:,:,0][ocean]))
    t[:,:,0][ocean] = 0
    put(output('tm3'),t.tobytes())
    return cloud


def donor(x,y):
    # Две сетки UTM 38N, шаг 2.8125 м. Разность западных и северных границ.
    dx = round((737280-185527-529920)/2.8125)
    dy = round((345600-79003-230400)/2.8125)
    ix,px = divmod((127-x)*2048-dx,2048)
    iy,py = divmod((59-y)*2048-dy,2048)
    tile = Image.new('RGB',(2048,2048))
    for j in (0,1):
        for i in (0,1):
            u,v = 91-ix-i,39-iy-j
            if v<0:
                # На крайней полосе пересечения за южной границей маска равна нулю.
                check((59-y)*64+j*64-py/32 >= 2955,(x,y))
                continue
            check(0<=u<92 and v<40,(x,y,u,v))
            f = old/f'Textures/t{u:02}{v:02}.dds'
            with Image.open(f) as im:
                tile.paste(im.convert('RGB'),(i*2048-px,j*2048-py))
    return tile


def process(item):
    x,y,f,mask = item
    final = dest/f.name
    tmp = final.with_suffix('.tmp')
    if not hasattr(local,'proc'):
        proc = subprocess.Popen([root/'Color.exe',root/'water.raw'],stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE,text=True,creationflags=subprocess.CREATE_NO_WINDOW)
        workers.append(proc)
        local.proc = proc
    proc = local.proc
    if mask:
        patch = donor(x,y)
        with Image.open(f) as im:
            cover = mask.resize((2048,2048),Image.Resampling.BILINEAR)
            merged = Image.composite(patch,im.convert('RGB'),cover)
        f = root/'mix'/f.name
        put(f,dds_image(merged))
    proc.stdin.write(f'{x} {y} {f}\n{tmp}\n')
    proc.stdin.flush()
    check(proc.stdout.readline().strip()=='ok',f)
    check(f.stat().st_size==tmp.stat().st_size,final)
    tmp.replace(final)
    return int(mask is not None)


def batch(watch):
    check(dest.resolve()==dest and root.resolve()==root, 'Путь текстур')
    check(not (dest/'t000000.dds').exists(),'Карта уже собрана')
    dest.mkdir(parents=True,exist_ok=True)
    mask = masks()
    jobs = {}
    for x in range(128):
        for y in range(60):
            f = source/f't{x:02}{y:02}.dds'
            if (dest/f.name).exists() and '--redo' not in sys.argv:
                continue
            i,j = (127-x)*64,(59-y)*64
            rect = mask.crop((i,j,i+64,j+64))
            jobs[x,y] = x,y,f,(rect if rect.getbbox() else None)
    print('К обработке',len(jobs),'в том числе совмещение',sum(bool(v[3]) for v in jobs.values()),flush=True)
    try:
        with cf.ThreadPoolExecutor(5) as pool:
            latest = time.monotonic()
            while jobs:
                ready = [v for v in jobs.values() if v[2].is_file()]
                if not ready:
                    if not watch:
                        return
                    if time.monotonic()-latest>2400:
                        raise TimeoutError('Нет входящих DDS')
                    time.sleep(8)
                    continue
                count = sum(pool.map(process,ready))
                for x,y,_,_ in ready:
                    del jobs[x,y]
                print('Всего готово',7680-len(jobs),'совмещено за шаг',count,flush=True)
                latest = time.monotonic()
    finally:
        for p in workers:
            p.stdin.close()
            check(p.wait()==0,'Обработчик палитр')


def mip(f,side=64):
    with f.open('rb') as stream:
        head=bytearray(stream.read(128))
        n=struct.unpack_from('<I',head,12)[0]
        ratio=2 if head[84:88]==b'DXT1' else 1
        offset=128
        while n>side:
            offset+=n*n//ratio
            n//=2
        stream.seek(offset)
        struct.pack_into('<II',head,12,n,n)
        struct.pack_into('<I',head,28,1)
        return np.asarray(Image.open(io.BytesIO(head+stream.read(n*n//ratio))).convert('RGB'))


if __name__=='__main__':
    batch('--watch' in sys.argv)
