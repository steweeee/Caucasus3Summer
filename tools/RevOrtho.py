"""Перепроецирование локальных фрагментов Esri World Imagery в сетку Condor."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevCaucasus import *
import requests,threading,time
local=threading.local()
def pixel(u,v,z):
    lat,lon=ll(u,v)
    k=2**z*256
    return (lon+180)/360*k,(1-math.asinh(math.tan(math.radians(lat)))/math.pi)/2*k
def fetch(t):
    x,y,z=t
    f=cache/f'world-{z}-{x}-{y}.jpg'
    if not f.exists():
        if not hasattr(local,'session'):local.session=requests.Session()
        for attempt in range(4):
            try:
                url=f'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}'
                r=local.session.get(url,timeout=(8,24))
                r.raise_for_status()
                im=Image.open(io.BytesIO(r.content))
                check(im.size==(256,256) and im.format=='JPEG' and im.mode=='RGB',t)
                im.load()
                check(np.std(np.asarray(im))>1.3,t)
                save(f,r.content)
                time.sleep(.17)
                break
            except Exception:
                if attempt==3:raise
                time.sleep(2**attempt)
    return x,y,f
def patch(cx,cy,width,n,z,key):
    points=[pixel(cx+x*width/2,cy+y*width/2,z) for x in [-1,1] for y in [-1,1]]
    xs,ys=zip(*points)
    l,r=int((min(xs)-4)//256),int((max(xs)+4)//256)
    t,b=int((min(ys)-4)//256),int((max(ys)+4)//256)
    jobs=[(x,y,z) for x in range(l,r+1) for y in range(t,b+1)]
    check(len(jobs)<820,len(jobs))
    print(key,len(jobs),flush=True)
    im=Image.new('RGB',(256*(r-l+1),256*(b-t+1)))
    with cf.ThreadPoolExecutor(4) as pool:
        for i,(x,y,f) in enumerate(pool.map(fetch,jobs)):
            im.paste(Image.open(f),((x-l)*256,(y-t)*256))
            if i%100==99:print(i+1,flush=True)
    mesh=[]
    for i in range(0,n,128):
        for j in range(0,n,128):
            q=[]
            for a,c in [(i,j),(i,j+128),(i+128,j+128),(i+128,j)]:
                x,y=pixel(cx+width*(a/n-.5),cy+width*(c/n-.5),z)
                q.extend((x-l*256,y-t*256))
            mesh.append(((i,j,i+128,j+128),q))
    photo=im.transform((n,n),Image.Transform.MESH,mesh,Image.Resampling.BICUBIC)
    photo.save(cache/(key+'.tif'))
    photo.thumbnail((620,620));write(photo,key)
if __name__=='__main__':
    start()
    patch(385,764,60,6144,17,'fisht17')
    patch(7940.3,3196.8,5,1536,18,'naryn')
