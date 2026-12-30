"""Локальная замена облачных зон и коррекция цветопередачи в 0.12."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevSatellite import *
# Полигоны в сетке навигационной карты с шагом 90 м, захватывают также тени.
zones={
'oset':[
[(4216,2192),(4233,2188),(4236,2202),(4222,2206)],
[(4241,2197),(4258,2200),(4259,2212),(4250,2224),(4237,2220)],
[(4283,2215),(4303,2206),(4310,2225),(4293,2232)],
[(4219,2246),(4226,2228),(4255,2219),(4277,2212),(4309,2198),(4314,2209),(4276,2226),(4273,2239),(4262,2249),(4246,2243),(4230,2253)],
[(4262,2224),(4287,2224),(4291,2244),(4271,2250)],
[(4224,2260),(4238,2264),(4237,2277),(4225,2276)],
[(4365,2214),(4384,2211),(4398,2221),(4396,2239),(4386,2249),(4367,2242)],
[(4347,2244),(4365,2247),(4368,2264),(4356,2264),(4348,2255)],
[(4333,2296),(4355,2293),(4360,2318),(4340,2324)]],
'west':[
[(2509,1547),(2523,1540),(2541,1557),(2540,1576),(2519,1579)],
[(2552,1537),(2608,1549),(2605,1570),(2575,1579),(2554,1564)],
[(2610,1482),(2626,1484),(2624,1498),(2613,1499)],
[(2454,1517),(2467,1491),(2508,1498),(2558,1512),(2598,1531),(2620,1526),(2626,1542),(2609,1560),(2575,1562),(2539,1547),(2517,1533)],
[(2496,1639),(2554,1637),(2562,1650),(2536,1664),(2495,1655)],
[(2610,1565),(2657,1578),(2694,1572),(2705,1599),(2704,1622),(2660,1638),(2647,1617),(2612,1601)],
[(2704,1572),(2733,1572),(2745,1603),(2743,1666),(2710,1658),(2692,1625)],
[(2660,1661),(2687,1659),(2702,1681),(2660,1694)],
[(2764,1685),(2784,1683),(2787,1697),(2766,1699)],
[(2461,1572),(2494,1567),(2507,1594),(2496,1618),(2465,1617)],
[(2413,1536),(2456,1556),(2467,1587),(2440,1599),(2412,1571)]
]}
def field(k):
    _,_,l,t,r,b=sources[k]
    im=Image.open(cache/(k+'.png'))
    im.load()
    red=np.asarray(Image.open(cache/(k+'-red.tif')))
    a=np.asarray(im,'f')
    # Восстанавливаем контраст выбеленных склонов по отражению в красном канале.
    br=.30*a[:,:,0]+.59*a[:,:,1]+.11*a[:,:,2]
    lum=np.interp(red,[0,160,400,850,1600,2400,3700,6200,10200,16000],
                  [21,31,55,86,121,147,172,198,229,242]).astype('f')
    y=np.interp(br,[0,20,60,130,200,255],[24,36,65,112,148,174]).astype('f')
    y+=(lum-y)*(.17+.83*smooth((br-150)/100))
    corr=y[:,:,None]+(a-br[:,:,None])*.66
    img=asimage(corr).filter(ImageFilter.UnsharpMask(radius=1.5,percent=51,threshold=3))
    mask=Image.new('L',im.size)
    dr=ImageDraw.Draw(mask)
    for poly in zones[k]:
        dr.polygon([((x-l)*9,(y1-t)*9) for x,y1 in poly],fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(24 if k=='oset' else 40))
    write(img.resize(((r-l)*2,(b-t)*2)),k+'-corr')
    return img,mask,l,t
def crop(img,i,j,l,t,n):
    x,y=(i*64-l)*9,(j*64-t)*9
    return img.crop((x,y,x+576,y+576)).resize((n,n),Image.Resampling.BICUBIC)
def rectify(k,i,j,ref,n=2048):
    key=rel(i,j)
    if ref:
        im,mask,l,t=ref
        wim=crop(mask,i,j,l,t,n)
        if not wim.getbbox() and k=='west':return 0
    x,y=coordgrid(i,j,n)
    orig=Image.open(out/key)
    check(orig.size==(2048,2048),key)
    before=np.asarray(orig.convert('RGB').resize((n,n)),'f')
    if ref:
        w=smooth((np.asarray(wim,'f')-3)/246)
        im2=np.asarray(crop(im,i,j,l,t,n),'f')
        if k=='west':
            alt=surface(i,j,n)
            w*=1-.88*smooth((alt-4230)/500)
        pix=blend(before,im2,w)
    else:pix=before
    if k=='oset':
        # Бережём низкие долины и лес. На открытом камне уменьшаем насыщенность.
        alt=surface(i,j,n)
        f=np.fromfile(out/f'ForestMaps/{code(127-i,59-j)}.for','u1').reshape(512,512).T[::-1,::-1]
        forest=np.asarray(Image.fromarray((f>0).astype('u1')*255).filter(ImageFilter.GaussianBlur(2.2)).resize((n,n)),'f')/255
        region=smooth((x-4120)/85)*smooth((4720-x)/85)*smooth((y-2112)/57)*smooth((2342-y)/56)
        high=smooth((alt-1050)/950)
        slope=np.hypot(*np.gradient(alt,5760/n))
        rock=smooth((slope-.42)/.55)*smooth((alt-1500)/600)
        a,b,c=pix.transpose(2,0,1)
        lum=.30*a+.58*b+.12*c
        meadow=smooth((b-a+14)/23)*smooth((b-c)/21)
        cover=region*high*(1-.91*forest)
        grey=lum[:,:,None]
        dry=grey+(pix-grey)*.27
        dry+=np.array([.146,.016,-.207],'f')*grey
        stone=grey+(pix-grey)*.18+np.array([.042,.011,-.059],'f')*grey
        pix=blend(pix,dry,cover*meadow*.94)
        pix=blend(pix,stone,cover*rock*.91)
    if k=='village':
        a,b,c=pix.transpose(2,0,1)
        lum=.30*a+.58*b+.12*c
        excess=smooth((b-a+1)/25)
        region=smooth((x-2220)/68)*smooth((2490-x)/48)*smooth((y-1145)/65)*smooth((1467-y)/65)
        green=region*excess
        grey=(lum*.96+4)[:,:,None]
        goal=grey+(pix-lum[:,:,None])*.26+np.array([.038,.052,-.15],'f')*grey
        pix=blend(pix,goal,green*.92)
    result=asimage(pix)
    active=(np.asarray(result)!=before).any(2)
    if active.any() and n==2048:patch_dds(out/key,new/key,result,Image.fromarray(active.astype('u1')*255))
    if n!=2048:return result
    return int(active.sum())
def main(k):
    start()
    l,t,w,h1={'oset':(64,33,10,4),'west':(37,22,7,6),'village':(34,17,5,6)}[k]
    ref=None if k=='village' else field(k)
    with cf.ThreadPoolExecutor(2) as pool:
        counts=list(pool.map(lambda p:rectify(k,*p,ref),[(i,j) for i in range(l,l+w) for j in range(t,t+h1)]))
    print(k,sum(c>0 for c in counts),sum(counts),flush=True)
    im=gridpic(l,t,w,h1,128,path=new)
    im.thumbnail((910,670));write(im,k+'-new')
if __name__=='__main__':
    for k in sys.argv[1:]:main(k)
