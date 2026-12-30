"""Восстановление берегов Каспия и Чёрного моря по линиям OSM и исходным DDS."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevCaucasus import *

def lines(key):
    seq=[a['points'] for a in json.loads((base/(key+'.json')).read_text())]
    rings=[]
    while seq:
        p=seq.pop()
        while p[0]!=p[-1]:
            for i,q in enumerate(seq):
                if p[-1]==q[0]: p+=q[1:]
                elif p[0]==q[-1]: p=q[:-1]+p
                elif p[0]==q[0]: p=q[:0:-1]+p
                elif p[-1]==q[-1]: p+=q[-2::-1]
                else:continue
                seq.pop(i)
                break
            else:break
        pts=[uv(*a) for a in p]
        if p[0]!=p[-1]:
            if pts[0][1]>pts[-1][1]:pts.reverse()
            if key=='cas':
                check(pts[0][1]<0 and pts[-1][0]>8192,'Каспий')
                pts.extend([(9000,4300),(9000,-1000)])
            else:
                check(pts[0][0]<0 and pts[-1][1]>3840,'Чёрное')
                pts.extend([(-500,4600),(-500,0)])
            rings.insert(0,pts)
        else:rings.append(pts)
    return rings

def shape(lines1,left,top,w,h,scale):
    result=Image.new('L',(w,h))
    draw=ImageDraw.Draw(result)
    for i,points in enumerate(lines1):
        coords=[(round((x-left)*scale-.5),round((y-top)*scale-.5)) for x,y in points]
        draw.polygon(coords,fill=0 if i else 255)
    return result

def sea():
    newsea=np.zeros((3840,8192),'u1')
    for key in ['black','cas']:
        rings=lines(key)
        newsea|=np.asarray(shape(rings,0,0,8192,3840,1))
    return newsea

def process(only_island):
    start()
    s=sea()
    prev=np.fromfile(root/'water.raw',dtype='u1').reshape(3840,8192)
    prevpad=np.pad(prev,1,mode='edge')
    thermal=np.fromfile(src/'Caucasus3.tm3','u1').reshape(3840,8192,3)
    # Не расширяем подавление подъёмной силы на сушу и береговые сооружения.
    original=np.asarray(Image.open(root/'Before.jpg'),'i2')
    land=(original[:,:,0]>original[:,:,2]+4)&(original[:,:,0]>43)
    deep=np.asarray(Image.fromarray(s).filter(ImageFilter.MinFilter(3)))==255
    terrain=np.fromfile(src/'Caucasus3.trn','<u2',offset=36).reshape(8192,3840).T[::-1,::-1]
    core=deep & (terrain==0) & ~land
    if not only_island:
        thermal[::-1,::-1,0][core]=0
        save(new/(name+'.tm3'),thermal.tobytes())
        print('TM3',core.sum(),np.sum((prev==255)&~core))
    jobs=[]
    # Полевой фильтр с общей рамкой вокруг каждого тайла.
    for key in ('cas','black'):
        if only_island and key!='cas':continue
        rings=lines(key)
        for i in (range(94,128) if key=='cas' else range(36)):
            for j in range(60):
                if only_island and not (112<=i<=117 and 11<=j<=15):continue
                l,t=i*64,j*64
                r=s[max(0,t-22):t+86,max(0,l-22):l+86]
                was=prevpad[t:t+66,l:l+66]
                if (r.max()==0 and was.max()==0) or (r.min()==255 and was.min()==255):continue
                jobs.append((i,j,rings,was))
    print('Проверка побережья',len(jobs),flush=True)
    def one(job):
        i,j,rings,was=job
        mask=shape(rings,i*64-24,j*64-24,896,896,8)
        roi=(192,192,704,704)
        def field(r):
            return np.asarray(mask.filter(ImageFilter.GaussianBlur(r)).crop(roi),'f')/255
        far=field(48)
        near=field(9 if i>75 else 5)
        edge=field(2)
        cover=smooth((near-.56)/.42)*smooth((edge-.48)/.42)
        tint=smooth((1.-far)*2.)*.86+smooth((1.-near)*2.)*.14
        key=rel(i,j)
        f=cache/('coast'+str(i)+'_'+str(j)+'.bin')
        save(f,np.rint(cover*255).astype('u1').tobytes()+np.rint(tint*255).astype('u1').tobytes()+was.tobytes())
        target=new/key
        target.parent.mkdir(exist_ok=True,parents=True)
        check(target.resolve()==target and (not target.exists() or target.stat().st_nlink==1),target)
        subprocess.run([base/'Shore.exe',original_texture(i,j),out/key,f,target,str(i),str(j)],check=True)
        check(target.stat().st_size==(out/key).stat().st_size,key)
        return int(sha(target)!=sha(out/key))
    with cf.ThreadPoolExecutor(5) as pool:
        print('Изменено',sum(pool.map(one,jobs)))
    balance()
    write(gridpic(113,12,5,4,256,path=new),'island-final')
    if not only_island:
        for i,j,w,h1,k in [(4,19,6,5,'sochi'),(10,23,6,5,'gagra')]:
            for n,path in [('old',None),('new',new)]:
                im=gridpic(i,j,w,h1,256,path=path)
                im.thumbnail((1000,760))
                write(im,k+n)
def balance():
    # Граница двух исходных фотополос на северном берегу. Компенсируем только
    # разницу экспозиции слева и справа от стыка с плавным спадом от линии.
    f=new/rel(115,12)
    sample=cache/'ChechenShore.dds'
    save(sample,f.read_bytes())
    rgb=np.asarray(Image.open(sample).convert('RGB'),'f')
    u,v=coordgrid(115,12,2048)
    d=np.arange(2048,dtype='f')[None,:]+.5-1016
    m=smooth((v-817)/3)*smooth((832-v)/3)
    diff=rgb[:,1022:1040].mean(1)-rgb[:,992:1010].mean(1)
    correction=np.stack([np.convolve(ch,np.ones(43)/43,'same') for ch in diff.T],axis=-1).clip(-38,38)
    w=m*smooth(1-abs(d)/307)*np.where(d<0,.5,-.5)
    result=asimage(rgb+w[:,:,None]*correction[:,None])
    patch_dds(sample,f,result,Image.fromarray((abs(w)>.007).astype('u1')*255))
if __name__=='__main__':process('island' in sys.argv)
