"""Восстановление освещения Фишта с защитой светов и леса."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevCaucasus import *
draft=root/'Version012'
draft.mkdir(exist_ok=True)
stage=draft/'Prepared'
prev=draft/'Previous'
from RevMountains import field,zones
def build():
    stage.mkdir(exist_ok=True)
    f=base/'Fisht-012.tif'
    original=Image.open(f)
    left=(original.tag_v2[33922][3]-56333)/90
    top=(4948564-original.tag_v2[33922][4])/90
    n=original.width
    assert n==3840 and original.height==n
    zones['fisht']=[]
    s2,_,a,b=field('fisht')
    s2=s2.resize(original.size,Image.Resampling.BICUBIC,box=((left-a)*9,(top-b)*9,(left+60-a)*9,(top+60-b)*9))
    # Северо-западная стена, чаша ледника и юго-восточный цирк.
    mask=Image.new('L',original.size)
    dr=ImageDraw.Draw(mask)
    for ring in [[(360,737),(367,734.6),(375,736),(380,745),(377,756),(372,760),(369,758),(364,751)],
                 [(366,754),(384,748),(398,755),(397,763),(391,772),(379,769),(373,764)],
                 [(386,773),(395,767),(403,770),(404,776),(388,782),(384,777)],
                 [(363,771),(369,770),(373,773),(368,778),(362,775)]]:
        dr.polygon([((x-left)*64,(y-top)*64) for x,y in ring],fill=255)
    mask=mask.filter(ImageFilter.GaussianBlur(69))
    ice=Image.new('L',original.size)
    m=ImageDraw.Draw(ice)
    for polygon in [[(371,757),(381,759),(395,760),(388,772),(379,769),(374,764)],
                    [(363,740),(372,736),(380,742),(373,753),(362,751)],
                    [(388,774),(393,769),(401,768),(405,777),(395,776),(388,780)]]:
        m.polygon([((x-left)*64,(y-top)*64) for x,y in polygon],fill=255)
    ice=ice.filter(ImageFilter.GaussianBlur(57))
    low=original.filter(ImageFilter.GaussianBlur(4.5))
    result=original.copy()
    for y in range(0,n,240):
        box=(0,y,n,y+240)
        rgb=np.asarray(original.crop(box),'f')
        broad=np.asarray(low.crop(box),'f')
        a=np.asarray(s2.crop(box),'f')
        r,g,b=broad.transpose(2,0,1)
        lum=.30*r+.59*g+.11*b
        ref=.30*a[:,:,0]+.59*a[:,:,1]+.11*a[:,:,2]
        cold=smooth((b-r+10)/21)*smooth((b-g+13)/18)
        neutral=1-smooth((g-b-3)/26)
        dif=smooth((ref-lum+6)/70)
        weight=np.asarray(mask.crop(box),'f')/255
        keep=(1-smooth((lum-122)/74))*smooth((lum+7)/40)
        w=weight*keep*(.22+.78*np.maximum(cold,neutral*dif))*(.55+.45*dif)
        target=np.minimum(194,np.maximum(lum,ref*.87+32))
        recovery=(target-lum)*.81+smooth((112-lum)/92)*8
        diffuse=rgb+recovery[:,:,None]+(lum[:,:,None]-broad)*.53
        # Мелкий контраст берём с исходной стены. Второй снимок задаёт только свет.
        diffuse+=(rgb-broad)*.13
        lit=blend(rgb,diffuse,w)
        zone=np.asarray(ice.crop(box),'f')/255
        lift=zone*weight*smooth((b-r+9)/13)*smooth((b-g+13)/12)
        lift*=smooth((lum-23)/55)*(1-smooth((lum-127)/66))
        projected=.30*lit[:,:,0]+.59*lit[:,:,1]+.11*lit[:,:,2]
        lit+=(lift*np.maximum(0,(163+.2*lum)-projected)*.78)[:,:,None]
        result.paste(asimage(lit),box)
    from PIL.TiffImagePlugin import ImageFileDirectory_v2
    tags=ImageFileDirectory_v2()
    for key in (33550,33922,34735):
        tags.tagtype[key]=original.tag_v2.tagtype[key]
        tags[key]=original.tag_v2[key]
    result.save(draft/'Fisht-0.12.tif',tiffinfo=tags,compression='tiff_lzw')
    write(result.resize((680,680)),'sunny')
    x0=round(left*64);y0=round(top*64)
    (stage/'Textures').mkdir(exist_ok=True)
    for i in [5,6]:
        for j in [11,12]:
            key=rel(i,j)
            photo=Image.open(new/key).convert('RGB')
            photo.paste(result,(x0-i*4096,y0-j*4096))
            changed=Image.new('L',photo.size)
            changed.paste(mask,(x0-i*4096,y0-j*4096))
            # Сохранить исходные блоки по внешнему контуру.
            import RevCaucasus
            def emit(p,data):
                check(p.parent==stage/'Textures' and p.resolve()==p and (not p.exists() or p.stat().st_nlink==1),p)
                put(p,data)
            RevCaucasus.save=emit
            patch_dds(new/key,stage/key,photo,changed)
    plan=Image.open(new/(name+'.bmp')).convert('RGB')
    for i in [5,6]:
        for j in [11,12]:
            plan.paste(Image.fromarray(mip(stage/rel(i,j))),(64*i,64*j))
    plan.save(stage/(name+'.bmp'))
if __name__=='__main__':build()
