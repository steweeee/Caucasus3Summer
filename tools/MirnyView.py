"""Диагностическая отрисовка C3D Мирного, без запуска симулятора."""
from pathlib import Path
import math
import sys
import moderngl as gl
import numpy as np
from PIL import Image
sys.path.insert(0,str(Path(__file__).resolve().parent))
import MapFormats as c3d
from Paths import root,PROJECT
src=root/'source/Caucasus3/Airports'
out=root/'Landscapes/Caucasus3Summer/Airports'
media=PROJECT/'media'
media.mkdir(exist_ok=True)
ctx=gl.create_standalone_context(require=330)
width,height=3000,1800
fb=ctx.simple_framebuffer((width,height))
fb.use()
ctx.enable(gl.DEPTH_TEST)
program=ctx.program(vertex_shader="""#version 330
in vec3 pos,nrm;
in vec2 uv;
uniform mat4 vp;
uniform bool shadow;
out vec2 st;
out vec3 normal,world;
void main(){
    st=uv; normal=nrm; world=pos;
    vec3 loc=pos;
    if(shadow) loc=vec3(pos.xy-vec2(.55,-.46)*pos.z,-.025);
    gl_Position=vp*vec4(loc,1.);
}""",fragment_shader="""#version 330
in vec2 st;
in vec3 normal,world;
uniform sampler2D img;
uniform vec3 tint;
uniform bool shadow;
uniform bool neutral;
uniform bool base;
out vec4 frag;
void main(){
    if(shadow){if(world.z<0. || texture(img,st).a<.44)discard;frag=vec4(.30,.39,.42,1.);return;}
    if(base){
        vec2 s=abs(fract(world.xy/10.-.5)-.5)/max(fwidth(world.xy/10.),vec2(.0001));
        float lines=1.-min(1.,min(s.x,s.y));
        frag=vec4(vec3(.71,.78,.79)-lines*.085,1.);return;
    }
    vec4 c=texture(img,st);
    if(c.a<.44)discard;
    vec3 n=normalize(normal);
    float diffuse=max(0.,dot(n,normalize(vec3(.55,-.46,1.))));
    vec3 color=neutral?vec3(.99,.96,.85):c.rgb*tint;
    frag=vec4(color*(.53+.55*diffuse+.10*n.z),1.);
}""")


def unit(v):
    return v/np.linalg.norm(v)


def render_model(m,folder=None,shadow=False,base=False,neutral=False):
    v=ctx.buffer(m['vertices'].tobytes())
    ix=ctx.buffer(m['indices'].tobytes())
    vao=ctx.vertex_array(program,[(v,'3f 3f 2f','pos','nrm','uv')],ix)
    program['shadow'].value=shadow
    program['base'].value=base
    program['neutral'].value=neutral
    for o in m['objects']:
        if not o['index_count']:
            continue
        if folder and o['texture']:
            path=(folder/o['texture']).resolve()
            if not path.is_relative_to(folder.resolve()):
                raise ValueError(path)
            with Image.open(path) as file:
                im=file.convert('RGBA')
            tx=ctx.texture(im.size,4,im.tobytes())
            tx.build_mipmaps()
            tx.anisotropy=8
        else:
            tx=ctx.texture((1,1),4,b'\xff'*4)
        tx.use()
        program['tint'].value=o['color'][:3]
        vao.render(vertices=o['index_count'],first=o['first_index'])
        tx.release()
    vao.release()
    v.release()
    ix.release()


def render(name,folder,eye,target,fov,neutral):
    forward=unit(np.array(target)-eye)
    right=unit(np.cross([0,0,1],forward))
    up=np.cross(forward,right)
    view=np.eye(4)
    view[:3,:3]=np.array([right,up,-forward])
    view[:3,3]=-view[:3,:3]@eye
    k=1/math.tan(math.radians(fov/2))
    proj=np.array([[k*height/width,0,0,0],[0,k,0,0],[0,0,-1.00005,-.2],[0,0,-1,0]])
    program['vp'].write(np.float32((proj@view).T).tobytes())
    fb.clear(.59,.74,.85)
    objects=c3d.parse((folder/'KislovodskO.c3d').read_bytes())
    print(name,len(objects['indices'])//3)
    if neutral:
        verts=[[x,y,-.20,0,0,1,0,0] for x,y in [(-900,-900),(-900,900),(900,900),(900,-900)]]
        render_model(c3d.build([dict(name='Ground',vertices=verts,indices=[0,1,2,0,2,3])]),base=True)
        details=folder if folder==out else None
        render_model(objects,details,shadow=True)
        render_model(objects,details,neutral=True)
    else:
        render_model(c3d.parse((folder/'KislovodskG.c3d').read_bytes()),folder)
        render_model(objects,folder)
    im=Image.frombytes('RGB',(width,height),fb.read()).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    im.resize((1500,900),Image.Resampling.LANCZOS).save(media/(name+'.jpg'),quality=92,subsampling=0)


if __name__=='__main__':
    for side,folder in [('before',src),('after',out)]:
        render('models-'+side,folder,[38,143,128],[-100,159,1],47,True)
    render('stand',out,[-19,152,83],[-87,157,1],40,False)
