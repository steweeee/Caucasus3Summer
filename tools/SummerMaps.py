"""Две карты планировщика в сетке TRN. Все координаты берём из данных проекта и OSM."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevCaucasus import *
draft=root/'Version012'
draft.mkdir(exist_ok=True)
stage=draft/'Prepared'
prev=draft/'Previous'
from RevShore import sea
import csv
W,H=8192,3840
def roads(key):
    for typ,pts in json.loads((draft/(key+'.json')).read_text('utf8')):
        yield typ,[uv(*a) for a in pts]
def backgrounds():
    z=np.fromfile(output('trn'),'<u2',offset=36).reshape(W,H).T[::-1,::-1].astype('f')
    water=sea()>0
    photo=np.asarray(Image.open(stage/(name+'.bmp')).convert('RGB'),'i2')
    woods=np.clip((photo[:,:,1]-photo[:,:,0]-6)/12,0,1)*np.clip((126-photo[:,:,1])/63,0,1)
    woods=np.asarray(Image.fromarray((woods*255).astype('u1')).filter(ImageFilter.GaussianBlur(1.7)),'f')/255
    for topo in (False,True):
        im=Image.new('RGB',(W,H))
        for y in range(0,H,128):
            t=z[y:y+128];v,u=np.gradient(t,90.)
            light=np.clip((u*.71+v*.55)/np.sqrt(1+u*u+v*v),-.72,.7)
            forest=woods[y:y+128]
            if topo:
                levels=[0,350,850,1450,1900,2350,2900,3600,4450,5400]
                rgb=np.array([[213,231,195],[189,216,173],[161,201,158],[195,212,159],[226,216,157],[228,197,143],[198,158,121],[172,144,131],[223,216,203],[249,250,247]])
                cols=np.stack([np.interp(t,levels,c) for c in rgb.T],2)
                contour=1-smooth(np.abs(t/500-np.round(t/500))*500/np.clip(np.hypot(u,v)*49,5,50))
                cols+=(light*90-contour*smooth(t/500)*26)[:,:,None]
            else:
                cols=np.zeros((*t.shape,3),'f')+[244,240,225]
                cols+=forest[:,:,None]*[-43,-15,-40]
                cols+=light[:,:,None]*49
                cols+=smooth((t-1500)/1800)[:,:,None]*[-13,-18,-12]
            cols[water[y:y+128]]=[142,202,225] if topo else [169,215,232]
            im.paste(asimage(cols),(0,y))
        yield topo,im
def add_text(im,topo):
    dr=ImageDraw.Draw(im)
    heights={'Elbrus 5642':'Эльбрус 5642','Kazbek 5054':'Казбек 5054','Fisht 2867':'Фишт 2867',
             'Tbahoh':'Тбау','Arauhoh':'Араухох','Kariuhoh 3438':'Кариохох 3438','Fetuz':'Фетхуз'}
    labels=[]
    def deg(s):return int(s[:-7])+float(s[-7:-1])/60
    for r in csv.reader(output('cup').read_text('cp1251').splitlines()):
        if r and r[0] in heights:
            labels.append(('peak',heights[r[0]],*uv(deg(r[3]),deg(r[4]))))
    records=json.loads((draft/'places.json').read_text('utf8'))
    priority={'Гизель','Эльбрусский','Сочи','Владикавказ','Дербент','Адлер','Кисловодск','Терскол','Махачкала','Пятигорск','Грозный','Нальчик','Новороссийск'}
    for lat,lon,typ,title in sorted(records,key=lambda e:(e[3] not in priority,['city','town','village'].index(e[2]),e[3])):
        labels.append((typ,title,*uv(lat,lon)))
    used=Image.new('1',(W,H))
    occ=ImageDraw.Draw(used)
    for a in read_airports(output('apt').read_bytes()):
        x,y=uv(a['lat'],a['lon'])
        occ.rectangle((x-8,y-10,x+60,y+10),fill=1)
    sizes={'city':23,'town':17,'village':13,'peak':17}
    fonts={k:ImageFont.truetype('segoeui.ttf' if k=='village' else 'segoeuib.ttf',v) for k,v in sizes.items()}
    count=0
    for typ,title,x,y in labels:
        if not 3<x<W-3 or not 3<y<H-3:continue
        color='#694024' if typ=='peak' else '#263843'
        r={'city':5,'town':3,'village':1.6,'peak':4}[typ]
        if typ=='peak':dr.polygon([(x-5,y+3),(x+5,y+3),(x,y-6)],fill=color)
        else:dr.ellipse((x-r,y-r,x+r,y+r),fill=color,outline='#fffbe9' if r>2 else None)
        f=fonts[typ]
        for dx,dy,anchor in [(r+4,0,'lm'),(-r-4,0,'rm'),(0,-r-6,'mb'),(0,r+6,'mt')]:
            p=(x+dx,y+dy)
            l,t,r1,b=dr.textbbox(p,title,font=f,anchor=anchor)
            if l<2 or t<2 or r1>W-2 or b>H-2:continue
            if used.crop((l,t,r1,b)).getbbox():continue
            dr.text(p,title,fill=color,font=f,anchor=anchor,stroke_width=2,stroke_fill='#faf8ed')
            pad=(16 if topo else 6) if typ=='village' else 5
            occ.rectangle((l-pad,t-pad*.6,r1+pad,b+pad*.6),fill=1)
            count+=1
            break
    dr.text((18,H-17),'© OpenStreetMap contributors  ·  openstreetmap.org/copyright',fill='#33576b',font=fonts['town'],anchor='ls',stroke_width=1,stroke_fill='#f8fcff')
    print('Подписи',count,flush=True)
def build():
    for topo,im in backgrounds():
        dr=ImageDraw.Draw(im)
        for k,pts in roads('lake'):
            if pts[0]==pts[-1]:dr.polygon(pts,fill='#8ecde5')
        for k,pts in roads('rivers'):dr.line(pts,fill='#69afcf',width=1)
        if not topo:
            for k,pts in roads('rails'):dr.line(pts,fill='#8d8786',width=1)
        for f in ('minor','major'):
            lines=list(roads(f))
            for k,pts in lines:
                if not topo:dr.line(pts,fill='#c29872' if f=='major' else '#d1bdae',width=(4 if k in ['motorway','trunk'] else 3))
            for k,pts in lines:
                dr.line(pts,fill=('#ffefa7' if f=='major' else '#fffef7') if not topo else ('#b65239' if f=='major' else '#b58465'),width=1 if topo else (2 if k in ['motorway','trunk'] else 1))
        add_text(im,topo)
        key='Relief' if topo else 'Roads'
        im.save(stage/f'{name}_{key}.bmp')
        write(im.crop((4190,1840,4930,2300)),key)
if __name__=='__main__':build()
