"""Совмещение детальной съёмки и летнего Sentinel-2 у Фишта. Подложка цитадели."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevMountains import *
def detail(fort=False):
    start()
    if fort:
        key,cx,cy,span,n='naryn',7940.3,3196.8,5,8192
    else:
        key,cx,cy,span,n='fisht17',385,764,60,4096
        zones['fisht']=[
            [(382,726),(397,728),(405,741),(400,753),(390,747),(384,746),(379,746),(379,739),(382,738)],
            [(376,783),(389,784),(406,777),(411,790),(403,802),(381,804)]]
        s2,mask,l,t=field('fisht')
    raw=Image.open(cache/(key+'.tif'))
    # Поправка по локальной корреляции для Фишта. У крепости оставляем привязку OSM.
    size=round(span*n/64)
    img=raw.resize((size,size),Image.Resampling.LANCZOS)
    px=round((cx-span/2)*n/64)+(0 if fort else 2)
    py=round((cy-span/2)*n/64)+(0 if fort else 2)
    if not fort:editor=Image.new('RGB',(size,size))
    for i,j in ([(124,49)] if fort else [(5,11),(5,12),(6,11),(6,12)]):
        path=rel(i,j)
        source=out/path
        if fort:
            source=cache/'DerbentCoast.dds'
            if Image.open(new/path).width==2048:save(source,(new/path).read_bytes())
            check(Image.open(source).width==2048,'Берег Каспия')
        scene=Image.open(source).convert('RGB').resize((n,n),Image.Resampling.BICUBIC)
        x0,y0=i*n-px,j*n-py
        a,b,d,e=max(0,-x0),max(0,-y0),min(n,size-x0),min(n,size-y0)
        box=(a,b,d,e)
        if not fort:
            base2=crop(s2,i,j,l,t,n)
            clouds=crop(mask,i,j,l,t,n)
            scene=Image.composite(base2,scene,clouds)
        region=scene.crop(box)
        hi=img.crop((x0+a,y0+b,x0+d,y0+e)).filter(ImageFilter.UnsharpMask(radius=1.3,percent=48,threshold=3))
        x=np.arange(a,d,dtype='f')[None,:]+x0
        y=np.arange(b,e,dtype='f')[:,None]+y0
        weight=smooth(np.minimum(np.minimum(x,size-x),np.minimum(y,size-y))/(size*(.115 if fort else .14)))
        rgb=np.asarray(hi,'f')
        if not fort:
            r,g,bl=rgb.transpose(2,0,1)
            grey=(.3*r+.58*g+.12*bl)
            cyan=smooth((g-r)/27)*smooth((bl-r)/35)
            snow=smooth((grey-140)/101)
            # Умерить сине-зелёные тени, сохранить границу снега.
            rgb=blend(rgb,grey[:,:,None]+np.array([-2,0,4],'f'),cyan*.77+snow*.17)
            rgb=rgb*.89+10
            w=np.asarray(clouds.crop(box),'f')/255
            weight*=1-w
        else:rgb=rgb*.96+6
        patch=asimage(blend(np.asarray(region,'f'),rgb,weight))
        scene.paste(patch,box)
        if not fort:editor.paste(patch,(x0+a,y0+b))
        save(new/path,dds_image(scene))
        print(path,n,flush=True)
    if not fort:
        write(gridpic(5,11,2,2,512,path=new).crop((217,207,790,780)),'fisht-final')
        from PIL.TiffImagePlugin import ImageFileDirectory_v2
        tags=ImageFileDirectory_v2()
        for tag,values in [(33550,(90/64,90/64,0.)),(33922,(0.,0.,0.,56333+px*90/64,4948564-py*90/64,0.)),
                           (34735,(1,1,0,3,1024,0,1,1,1025,0,1,1,3072,0,1,32638))]:
            tags.tagtype[tag]=3 if tag==34735 else 12
            tags[tag]=values
        editor.save(base/'Fisht-012.tif',tiffinfo=tags,compression='tiff_lzw')
if __name__=='__main__':detail('fort' in sys.argv)
