"""Вырезки Copernicus Sentinel-2 L2A, чтение блоков GeoTIFF по HTTP Range."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevCaucasus import *
import requests,zlib,time
sources={'oset':('38TMN','20250831',4180,2170,4450,2330),
         'west':('37TGJ','20250823',2390,1450,2810,1750),
         'fisht':('37TEJ','20250829',340,713,430,810)}
def fetch(url,first,size):
    for attempt in range(3):
        try:
            with requests.get(url,headers={'Range':f'bytes={first}-{first+size-1}'},timeout=(12,45),stream=True) as resp:
                check(resp.status_code==206 and resp.headers['Content-Range'].startswith(f'bytes {first}-{first+size-1}/'),'Диапазон')
                check(len(resp.content)==size,'Блок')
                return resp.content
        except Exception:
            if attempt==2:raise
            time.sleep(2**attempt)
def build(k,band='TCI'):
    mg,date,l,t,r,b=sources[k]
    platform={'20250823':'S2A','20250829':'S2B'}.get(date,'S2C')
    url=f'https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs/{mg[:2]}/{mg[2]}/{mg[3:]}/{date[:4]}/{int(date[4:6])}/{platform}_{mg}_{date}_0_L2A/{band}.tif'
    mono=band=='B04'
    if mono:k+='-red'
    m=Image.open(io.BytesIO(fetch(url,0,65536)))
    tg=m.tag_v2
    assert m.size==(10980,10980) and m.mode==('I;16' if mono else 'RGB') and [tg[i] for i in [259,317,322,323]]==[8,2,1024,1024] and tg[33550][:2]==(10,10)
    x,y=tg[33922][3:5]
    import pyproj
    tr=pyproj.Transformer.from_crs(32638,32600+int(mg[:2]),always_xy=True)
    def pos(u,v,x=x,y=y):
        east,north=tr.transform(56333+90*u,4948564-90*v)
        return (east-x)/10,(y-north)/10
    xx,yy=zip(*(pos(u,v) for u in (l,r) for v in (t,b)))
    a,c,d,e=math.floor(min(xx))-2,math.floor(min(yy))-2,math.ceil(max(xx))+2,math.ceil(max(yy))+2
    print(k,x,y,a,c,d,e,flush=True)
    check(a>=0 and c>=0 and d<10980 and e<10980,'Границы')
    im=Image.new('F' if mono else 'RGB',(d-a,e-c))
    def block(ij):
        i,j=ij;idx=j*11+i
        f=cache/f'{mg}{date}-{idx}{band if mono else ""}.deflate'
        if not f.exists():save(f,fetch(url,tg[324][idx],tg[325][idx]))
        if mono:
            z=np.frombuffer(zlib.decompress(f.read_bytes()),'<u2').reshape(1024,1024)
            return i,j,Image.fromarray(np.cumsum(z,axis=1,dtype='<u2').astype('f'))
        z=np.frombuffer(zlib.decompress(f.read_bytes()),'u1').reshape(1024,1024,3)
        return i,j,Image.fromarray(np.cumsum(z,axis=1,dtype='u1'))
    with cf.ThreadPoolExecutor(4) as pool:
        for i,j,p in pool.map(block,[(i,j) for i in range(a//1024,(d-1)//1024+1) for j in range(c//1024,(e-1)//1024+1)]):
            im.paste(p,(i*1024-a,j*1024-c))
    geom=[]
    for u in range(l,r,10):
        for v in range(t,b,10):
            q=[]
            for w,h1 in [(0,0),(0,10),(10,10),(10,0)]:
                x,y=pos(u+w,v+h1)
                q.extend((x-a,y-c))
            x=(u-l)*9;y=(v-t)*9
            geom.append(((x,y,x+90,y+90),q))
    im=im.transform(((r-l)*9,(b-t)*9),Image.Transform.MESH,geom,Image.Resampling.BICUBIC)
    if mono:
        print(k,np.percentile(np.asarray(im),[0,10,50,80,95,99,100]),flush=True)
        im.save(cache/(k+'.tif'))
        return
    print('Пусто',float((np.asarray(im).max(2)==0).mean()))
    im.save(cache/(k+'.png'))
    im.thumbnail((720,520));write(im,k)
if __name__=='__main__':
    start()
    for k in sources:
        build(k)
        build(k,'B04')
