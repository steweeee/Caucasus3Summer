"""Внеигровой рендер одной и той же сцены из DDS, C3D и TR3."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from RevFort import *
import moderngl as gl
ctx=gl.create_standalone_context(require=330)
width,height=2400,1620
fb=ctx.simple_framebuffer((width,height))
fb.use()
ctx.enable(gl.DEPTH_TEST)
shader=ctx.program(vertex_shader="""#version 330
in vec3 p,n;
in vec2 uv;
out vec3 normal;
out vec2 st;
out vec3 world;
uniform mat4 view;
void main(){
    normal=n;st=uv;world=p;
    gl_Position=view*vec4(p,1.);
}""",fragment_shader="""#version 330
in vec3 normal;
in vec2 st;
in vec3 world;
out vec4 outColor;
uniform vec3 tint;
uniform sampler2D img;
uniform sampler2DShadow depth;
uniform mat4 sunlight;
uniform int shade;
void main(){
    vec4 c=texture(img,st);
    if(c.a<.45)discard;
    vec3 n=normalize(normal);
    vec3 v=normalize(vec3(.44,-.67,.88));
    float l=max(0.,dot(n,v));
    vec3 pos=(sunlight*vec4(world,1.)).xyz*.5+.5;
    float s=0.;
    if(shade!=0){
        for(int i=-1;i<=1;i++)for(int j=-1;j<=1;j++){
            s+=texture(depth,vec3(pos.xy+vec2(i,j)/2500.,pos.z-.00055))/9.;
        }
    }
    outColor=vec4(c.rgb*tint*(.61+max(n.z,0.)*.125+.64*l*s),1.);
}""")
def camera(v,w,h):
    v=np.array(v)/np.linalg.norm(v)
    side=np.cross([0,0,1],v);side/=-np.linalg.norm(side)
    m=np.eye(4);m[:3,:3]=np.stack([side/w,np.cross(side,v)/h,-v/500])
    m[:3,3]=-m[:3,:3]@[-27,20,168]
    return m.T.astype('f').tobytes()
sun=camera([.44,-.67,.88],330,330)
shadow=ctx.depth_texture((3072,3072))
light=ctx.framebuffer(depth_attachment=shadow)
shader['img']=0;shader['depth']=1
shader['sunlight'].write(sun)
def render(after):
    def file(key):
        if after and (new/key).exists():return new/key
        return out/key
    batches=[]
    def add(texture,v,ix,col):
        if not len(ix):return
        tex=ctx.texture(texture.size,4,texture.convert('RGBA').tobytes())
        tex.build_mipmaps();tex.anisotropy=8
        vao=ctx.vertex_array(shader,[(ctx.buffer(v.astype('f').tobytes()),'3f 3f 2f','p','n','uv')],ctx.buffer(ix.astype('u4').tobytes()))
        batches.append((vao,tex,col))
    # Для технического вида берём соседние DDS вплоть до края местного квадрата.
    size=2048
    for i,j in [(124,49),(124,50),(123,49),(123,50)]:
        path1=file(rel(i,j))
        n=Image.open(path1).width
        a,b=(7940-64*i)*n/64,(3197-64*j)*n/64
        x1,y1=max(0,int(a-n/13)),max(0,int(b-n/13))
        x2,y2=min(n,int(a+n/13)),min(n,int(b+n/13))
        tex=Image.open(path1).crop((x1,y1,x2,y2))
        v=[];ix=[]
        for x in range(193):
            for y in range(193):
                z=h(127-i,59-j)[x,y]
                u,w=1-x/192,1-y/192
                v.append([(a-u*n)*5760/n,(b-w*n)*5760/n,z,0,0,1,(u*n-x1)/(x2-x1),(w*n-y1)/(y2-y1)])
                if x*y:
                    k=len(v)-1
                    ix.extend([k-194,k-1,k,k-194,k,k-193])
        add(tex,np.array(v),np.array(ix),(1,1,1))
    obj=c3d.parse(file(path).read_bytes())
    vertices=obj['vertices'].copy()
    vertices[:,:3]-=center
    for item in obj['objects']:
        i=item['first_index'];n=item['index_count']
        tri=obj['indices'][i:i+n].reshape(-1,3)
        tri=tri[np.linalg.norm(vertices[tri[:,0],:2],axis=1)<436]
        if len(tri):
            ids,idx=np.unique(tri.ravel(),return_inverse=True)
            pic=Image.open(file("Autogen/"+item['texture'].replace('\\','/'))) if item['texture'] else Image.new('RGB',(4,4),'white')
            add(pic,vertices[ids],idx,item['color'][:3])
    for k,target in enumerate([light,fb]):
        target.use()
        target.clear(.25,.32,.38,1,depth=1)
        shader['view'].write(camera([-.85,-.37,.96],239,239*height/width) if k else sun)
        shader['shade']=k
        if k:shadow.use(1)
        for vao,tex,col in batches:
            tex.use(0);shader['tint']=col;vao.render()
    im=Image.frombytes('RGB',(width,height),fb.read(components=3)).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    title='castle'+str(int(after))
    write(im.resize((1600,1080),Image.Resampling.LANCZOS),title)
    write(im.resize((680,459),Image.Resampling.LANCZOS),title+'s')
    for vao,tex,col in batches:vao.release();tex.release()
if __name__=='__main__':
    render(False);render(True)
