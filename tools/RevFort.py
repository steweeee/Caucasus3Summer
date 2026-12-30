"""Нарын-Кала. Локальные координаты запад, север, абсолютная высота в метрах."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevCaucasus import *
import hashlib
q=json.loads((base/'fort.json').read_bytes())
def line(idx):
    return (np.array([7940.,3197.])-np.array([uv(*a) for a in q[idx]['points']]))*90
def ground(p):
    x,y=(np.array([5400.,270.])+p)/30
    a,b=int(x),int(y)
    z=h(3,10)[a:a+2,b:b+2]
    return np.array([a+1-x,x-a])@z@np.array([b+1-y,y-b])
center=np.array([2520,-2610,0])
stone='Textures/NarynStone.dds'
path='Autogen/o003010.c3d'
ring=[3,767,757,692,717,766,765]
bound=np.vstack([line(k)[:-1] for k in ring])
def stone_texture():
    # Бесшовная кладка. Вариация положения и тона отдельных блоков.
    rng=np.random.default_rng(42)
    a=np.full((512,512),-38.,'f')
    for j in range(16):
        cuts=(np.arange(9)*64+rng.integers(-12,13,9)+j%2*32)
        cuts[-1]=cuts[0]+512
        for i in range(8):
            cols=np.arange(cuts[i],cuts[i+1]-1)%512
            slab=a[j*32:j*32+31]
            slab[:,cols]=rng.normal(0,10)
            slab[:2,cols]+=13
            slab[-2:,cols]-=12
            slab[:,cols[0]]+=9
    for s,w in [(32,8),(128,5),(512,9)]:
        a+=np.asarray(Image.fromarray(rng.normal(0,w,(s,s)).astype('f')).resize((512,512)))
    save(new/'Autogen'/stone,dds_image(asimage(a[:,:,None]+[189,162,122])))
parts={}
def face(k,pts,st=None):
    v,ix=parts.setdefault(k,([],[]))
    quad(v,ix,pts,st)
def wall(a,b,low1,low2,top1,top2,w,k='Stone',ends=True):
    d=b-a
    length=np.linalg.norm(d)
    if length<.03:return
    f=np.array([-d[1],d[0]])*(.5*w/length)
    for p,r,z1,z2,v1,v2 in [(a-f,b-f,low1,low2,top1,top2),(b+f,a+f,low2,low1,top2,top1)]:
        face(k,[(*p,z1),(*r,z2),(*r,v2),(*p,v1)],[(0,-z1/5),(length/5,-z2/5),(length/5,-v2/5),(0,-v1/5)])
    face('Coping' if k=='Stone' else k,[(*(a-f),top1),(*(b-f),top2),(*(b+f),top2),(*(a+f),top1)])
    if ends:
        for p,r,z,v in [(a+f,a-f,low1,top1),(b-f,b+f,low2,top2)]:
            face(k,[(*p,z),(*r,z),(*r,v),(*p,v)],[(0,0),(w/5,0),(w/5,(v-z)/5),(0,(v-z)/5)])
    else:face('Shadow',[(*(a+f),low1),(*(b+f),low2),(*(b-f),low2),(*(a-f),low1)])
def strip(a,b,part_id,idx):
    dist=np.linalg.norm(b-a)
    if dist<.1:return
    axis=(b-a)/dist
    flank=np.array([-axis[1],axis[0]])
    outer=part_id in ring
    width=3.2 if outer else 2.45
    def top(p):return ground(p)+(12.6 if outer else 8.8)
    gate=(part_id,idx) in [(717,4),(767,7)]
    if gate:
        m=(a+b)/2
        # Два сводчатых проезда, один из них в узком западном изломе.
        radius=min(2.15,dist*.46)
        for side in (-1,1):
            p=m+axis*radius*side
            endpoint=a if side<0 else b
            wall(endpoint,p,ground(endpoint)-4,ground(p)-4,top(endpoint),top(p)+1,4.7)
        for u,v in zip(np.linspace(-radius,radius,15),np.linspace(-radius,radius,15)[1:]):
            p,r=m+axis*u,m+axis*v
            arch=lambda z:ground(m)+3.6+math.sqrt(max(0,radius**2-z**2))
            wall(p,r,arch(u),arch(v),top(p)+1,top(r)+1,4.7,ends=False)
            wall(p,r,arch(u),arch(v),arch(u)+.42,arch(v)+.42,4.89,'Coping',False)
        return
    n=math.ceil(dist/5)
    for i in range(n):
        p=a+(b-a)*i/n;r=a+(b-a)*(i+1)/n
        z1,z2=top(p),top(r)
        wall(p-axis*.09,r+axis*.09,ground(p)-4,ground(r)-4,z1,z2,width)
        if outer:
            for side in (-1,1):
                off=side*flank*(width/2-.28)
                wall(p+off,r+off,z1-.07,z2-.07,z1+.57,z2+.57,.56,'Rampart')
    if not outer or dist<3.6:return
    for i in range(int(dist/2.2)):
        p=a+axis*(i+.48)*dist/int(dist/2.2)+flank*(width/2-.3)
        z=top(p-flank*(width/2-.3))
        wall(p-axis*.54,p+axis*.54,z+.27,z+.57-.3,z+1.4,z+1.4,.64,'Rampart')
def dome(p,r,h1):
    for i in range(12):
        def loc(k,l):
            a=math.pi*(i+k)/6;b=math.pi*l/10
            return (*(p+r*math.cos(b)*np.array([math.cos(a),math.sin(a)])),h1+r*.75*math.sin(b))
        for j in range(5):face('Dome',[loc(0,j),loc(1,j),loc(1,j+1),loc(0,j+1)])
def house(k,ht,roof):
    a=line(k)[:-1]
    m=a.mean(0)
    axis=a[1]-a[0];axis/=np.linalg.norm(axis)
    normal=np.array([-axis[1],axis[0]])
    along,across=(a-m)@axis,(a-m)@normal
    w,d=np.ptp(along),np.ptp(across)
    m+=axis*(along.max()+along.min())/2+normal*(across.max()+across.min())/2
    if w<d:axis,normal=normal,-axis;w,d=d,w
    z=max(map(ground,a))+ht
    wall(m-axis*w/2,m+axis*w/2,min(map(ground,a))-3,min(map(ground,a))-3,z,z,d)
    if roof:
        for side in (1,-1):
            p=m-side*normal*(d/2+.3)
            u=side*axis*(w/2+.22)
            face('Roof',[(*(p-u),z-.1),(*(p+u),z-.1),(*(m+u*.72),z+2),(*(m-u*.72),z+2)])
            b=m+u
            face('Roof',[(*(b-side*normal*(d/2+.3)),z-.1),(*(b+side*normal*(d/2+.3)),z-.1),(*(m+u*.72),z+2),(*(m+u*.72),z+2)])
            for delta in np.arange(-w/2+2,w/2-1,3):
                c=m+delta*axis-side*normal*d/2
                wall(c-axis*.55,c+axis*.55,z-3.1,z-3.1,z-1,z-1,.21,'Shadow')
    if k==9:
        for i in (-1,0,1):
            for j in (-1,1):dome(m+axis*(i*w*.285)+normal*j*d*.21,min(w*.12,d*.172),z)
def build():
    start()
    stone_texture()
    for k in ring+[687,689]:
        v=line(k)
        if k==767:v=np.delete(v,7,axis=0);v=np.insert(v,6,v[6],axis=0)
        for i,(p,r) in enumerate(zip(v,v[1:])):strip(p,r,k,i)
    # Расширения башен на выступах периметра
    for k,idx in [(3,5),(3,12),(3,15),(3,19),(767,3),(757,1),(692,2),(692,7),(692,13),(692,18),(692,22),(717,6),(766,2),(765,3)]:
        v=line(k);m=v[idx];d=v[idx+1]-v[idx-1];d/=np.linalg.norm(d)
        p,r=m-2.85*d,m+2.85*d
        z=max(ground(m),ground(p),ground(r))+14.1
        wall(p,r,z-22,z-22,z,z,5.75)
        wall(p-.17*d,r+.17*d,z-.32,z-.32,z+.19,z+.19,5.99,'Coping')
        for side in (-1,1):
            o=side*2.6*np.array([-d[1],d[0]])
            wall(p+o,r+o,z,z,z+1,z+1,.6,'Rampart')
    for k in (740,741,742,743,747,748,749,750,751,752,754,755,756,758):
        v=line(k)
        for a,b in zip(v,v[1:]):
            z1,z2=ground(a),ground(b)
            wall(a,b,z1-2,z2-2,z1+.9,z2+.9,.85)
    for k,height,roof in [(9,2,False),(10,5.5,True),(698,.7,False),(764,3.8,True),(753,2.4,True)]:
        house(k,height,roof)
    for k in [763,697,744,745,746,693]:
        v=line(k)
        for p,r in zip(v,v[1:]):
            z1,z2=ground(p),ground(r)
            wall(p,r,z1-2,z2-2,z1+1.6,z2+1.6,.89)
    colors={'Stone':(1,1,1),'Dome':(.8,.765,.69),'Coping':(.76,.67,.53),'Rampart':(.69,.57,.405),
            'Shadow':(.185,.14,.12),'Roof':(.39,.245,.17)}
    feat=[]
    for k,(v,ix) in parts.items():
        vertices=np.array(v)
        vertices[:,:3]+=center
        feat.append(part('Naryn'+k,vertices,ix,colors[k],stone.replace('/','\\') if k=='Stone' else ''))
    old=c3d.parse((out/path).read_bytes())
    check(old['groups']==[(0,len(old['objects']))],'Структура')
    items=[]
    cover=Image.new('L',(800,800))
    dr=ImageDraw.Draw(cover)
    coords=[tuple(x*2+400) for x in bound]
    dr.polygon(coords,fill=1)
    dr.line(coords+[coords[0]],width=55,fill=1,joint='curve')
    mesh=old['vertices']
    removed=0
    for obj in old['objects']:
        f=obj['first_index'];n=obj['index_count']
        tri=old['indices'][f:f+n].reshape(-1,3)
        xy=(mesh[tri,:2].mean(1)-center[:2])*2+400
        i,j=xy.astype(int).clip(0,799).T
        omit=np.asarray(cover)[j,i].astype(bool)
        # У старой модели часть стен имеет один уровень кровли. Удаляем остатки её фасада.
        points=mesh[tri,:3]-center
        near=(np.abs(points[:,:,:2].mean(1)-[-24,-65])<[100,90]).all(1)
        omit|=near & ((np.abs(points[:,:,2]-196.0825)<.01).any(1) | (obj['texture'].endswith('Office7.dds')))
        removed+=omit.sum()
        tri=tri[~omit]
        if len(tri):
            src,ix=np.unique(tri.ravel(),return_inverse=True)
            items.append(dict(obj,vertices=mesh[src],indices=ix))
    obj=c3d.build(items+feat)
    val=c3d.write(obj)
    check(c3d.write(c3d.parse(val))==val and np.isfinite(obj['vertices']).all(),'Проверка модели')
    save(new/path,val)
    table=output('oha').read_text('ascii').splitlines()
    check(table[190]=='003010 '+hashlib.md5((out/path).read_bytes()).hexdigest(),'OHA')
    table[190]='003010 '+hashlib.md5(val).hexdigest()
    save(new/(name+'.oha'),('\r\n'.join(table)+'\r\n').encode('ascii'))
    print('Периметр',sum(np.linalg.norm(np.diff(line(k),axis=0),axis=1).sum() for k in ring),
          'треугольников',sum(len(o['indices']) for o in feat)//3,'заменено',removed,len(val))
if __name__=='__main__':build()
