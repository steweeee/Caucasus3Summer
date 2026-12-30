"""Заставка из фактической геометрии и фотоматериала выбранного выпуска."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevCaucasus import *
draft=root/'Version012'
draft.mkdir(exist_ok=True)
stage=draft/'Prepared'
prev=draft/'Previous'
import moderngl as gl
import re,hashlib
def version():
    return re.search(r'(?im)^Version=([0-9.]+)',output('ini').read_text('ascii'))[1]
def view(get,angle=0):
    ctx=gl.create_standalone_context(require=330)
    W,H=3840,2160
    fb=ctx.simple_framebuffer((W,H))
    fb.use()
    fb.clear(.77,.85,.89,1)
    ctx.enable(gl.DEPTH_TEST)
    shader=ctx.program(vertex_shader="""#version 330
in vec3 v;
in vec2 uv;
out vec2 st;
out vec3 world;
uniform mat4 matrix;
void main(){
    gl_Position=matrix*vec4(v,1.);
    world=v;st=uv;
}""",fragment_shader="""#version 330
in vec2 st;
in vec3 world;
uniform sampler2D img;
uniform vec3 eye;
out vec4 outColor;
void main(){
    vec3 n=normalize(cross(dFdx(world),dFdy(world)));
    float light=max(0.,dot(n,normalize(vec3(.58,-.59,.78))));
    vec3 c=texture(img,st).rgb;
    float dist=length(world-eye);
    float haze=1.-exp(-max(0.,dist-3400.)*.000071);
    vec3 tint=mix(vec3(.72,.86,1.),vec3(1.09,1.04,.94),light);
    c=c*tint*(.85+.36*light);
    outColor=vec4(mix(c,vec3(.76,.85,.9),haze),1.);
}""")
    eye=np.array([4920.,2050.,3640.])
    center=np.array([-50.,250.,2280.])
    rot=np.array([[math.cos(angle),-math.sin(angle)],[math.sin(angle),math.cos(angle)]])
    eye[:2]=rot@eye[:2]
    direction=center-eye;direction/=np.linalg.norm(direction)
    right=np.cross(direction,[0,0,1]);right/=np.linalg.norm(right)
    up=np.cross(right,direction)
    mat=np.eye(4);mat[:3,:3]=np.stack([right,up,-direction]);mat[:3,3]=-mat[:3,:3]@eye
    p=np.zeros((4,4));p[0,0]=1.41;p[1,1]=1.41*W/H
    p[2,2]=-1.001;p[2,3]=-50;p[3,2]=-1
    shader['matrix'].write((p@mat).T.astype('f').tobytes())
    shader['eye']=tuple(eye)
    y,x=np.mgrid[0:193,0:193]
    k=(y*193+x)[:-1,:-1].ravel()
    ix=np.stack([k,k+193,k+1,k+1,k+193,k+194],1).astype('u4')
    ib=ctx.buffer(ix.tobytes())
    for i in range(0,8):
        for j in range(9,18):
            if (i-5.5)**2+(j-11.5)**2>37:continue
            u,v=i*64+x/3,j*64+y/3
            z=h(127-i,59-j).T[::-1,::-1]
            verts=np.stack([(u-385.45)*90,(767.17-v)*90,z,x/192,y/192],2).astype('f')
            vb=ctx.buffer(verts.tobytes())
            vao=ctx.vertex_array(shader,[(vb,'3f 2f','v','uv')],ib)
            f=get(rel(i,j))
            if i in (5,6) and j in (11,12):im=Image.open(f).convert('RGB')
            else:im=Image.fromarray(mip(f,1024 if i>=4 and j<=13 else 512))
            tex=ctx.texture(im.size,3,im.tobytes());tex.repeat_x=tex.repeat_y=False
            tex.build_mipmaps();tex.anisotropy=8
            tex.use(0);vao.render()
            tex.release();vao.release();vb.release()
    result=Image.frombytes('RGB',(W,H),fb.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    pixels=np.array(result)
    sky=(pixels==pixels[0,0]).all(2)
    for row in range(H//2):
        c=smooth(row/(H*.355))
        pixels[row,sky[row]]=(1-c)*np.array([74,151,202])+c*np.array([203,224,233])
    return Image.fromarray(pixels).resize((2560,1440),Image.Resampling.LANCZOS)
def make(get,dest):
    v=version()
    angle=0 if v=='0.12' else (int(hashlib.sha256(v.encode()).hexdigest()[:4],16)/65535-.5)*.8
    im=view(get,angle)
    t=np.linspace(0,1,im.height,dtype='f')[:,None]
    x=np.linspace(0,1,im.width,dtype='f')[None,:]
    cov=(.12+.70*smooth((t-.45)/.55))*(1-.38*x)+.12*(1-x)
    im=asimage(blend(np.asarray(im,'f'),np.array([4,20,30],'f'),cov))
    draw=ImageDraw.Draw(im)
    def title(pos,caption,size,bold=True,color='#f7f8ed',anchor='ls'):
        draw.text(pos,caption,font=ImageFont.truetype('segoeuib.ttf' if bold else 'segoeui.ttf',size),fill=color,anchor=anchor)
    draw.rectangle((142,936,235,946),fill='#f9c974')
    title((258,954),'Ф И Ш Т    /    2 8 6 7   м',35)
    title((132,1145),'Кавказ',210)
    title((146,1235),'Caucasus3Summer      /      Летний ландшафт',48,False)
    title((2415,1140),v,148,True,'#f9ce85','rs')
    title((2410,1234),'C O N D O R   3',39,True,anchor='rs')
    title((147,1346),'Esri World Imagery    ·    Modified Copernicus Sentinel data 2025    ·    © OpenStreetMap contributors',25,False,'#c7d7de')
    dest.parent.mkdir(exist_ok=True,parents=True)
    im.save(dest,quality=95,subsampling=0)
    write(im.resize((848,477)),'cover012')
    (draft/'cover.json').write_text(json.dumps({'version':v,'sha256':sha(dest),'tiles':[sha(get(rel(i,j))) for i in [5,6] for j in [11,12]]}),'ascii')
if __name__=='__main__':make(lambda k:(stage if (stage/k).exists() else out)/k,stage/'Images/1.jpg')
