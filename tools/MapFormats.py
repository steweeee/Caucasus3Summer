"""Чтение полей APT и работа с геометрией C3D, нужной для этой карты."""
from io import BytesIO
from struct import iter_unpack, pack, unpack
import numpy as np


def airports(binary):
    records=[]
    for raw,lat,lon,height,course,length,width,surface in iter_unpack('<36sfffiiiB11x',binary):
        if raw[0]>35:
            raise ValueError('Название ВПП')
        records.append(dict(name=raw[1:1+raw[0]].decode('latin1'),lat=lat,lon=lon,
                            elev=height,_rawdir=course,direction=course/100-1000,
                            length=length,width=width,asphalt=bool(surface)))
    return records


def dds_header(w,h,fmt,mips):
    if fmt!=b'DXT1':
        raise ValueError(fmt)
    words=[124,0xa1007,h,w,max(1,h//4)*max(1,w//4)*8,0,mips]+[0]*11
    words.extend([32,4,int.from_bytes(fmt,'little'),0,0,0,0,0,0x401008,0,0,0,0])
    return pack('<4s31I',b'DDS ',*words)


def parse(binary):
    stream=BytesIO(binary)
    if stream.read(3)!=b'C3D':
        raise ValueError('Ожидался файл C3D')

    def number():
        return unpack('<I',stream.read(4))[0]

    def text():
        return stream.read(stream.read(1)[0]).decode('latin1')

    groups=[unpack('<II',stream.read(8)) for _ in range(number())]
    items=[]
    for _ in range(number()):
        label=text()
        v,n,i,size=unpack('<4I',stream.read(16))
        tex=text()
        material=unpack('<7f',stream.read(28))
        items.append(dict(name=label,texture=tex,first_vertex=v,vertex_count=n,
                          first_index=i,index_count=size,color=material[:4],params=material[4:]))
    nv=number()
    vertices=np.frombuffer(stream.read(32*nv),'<f4').reshape(nv,8)
    ni=number()
    indices=np.frombuffer(stream.read(4*ni),'<u4').reshape(ni)
    if stream.read(1):
        raise ValueError('Хвост C3D')
    return dict(groups=groups,objects=items,vertices=vertices,indices=indices)


def write(model):
    binary=BytesIO()
    def string(value):
        data=value.encode('latin1')
        binary.write(pack('B',len(data))+data)

    groups=model['groups']
    binary.write(pack('<3sI',b'C3D',len(groups)))
    for group in groups:
        binary.write(pack('<II',*group))
    binary.write(pack('<I',len(model['objects'])))
    for item in model['objects']:
        string(item['name'])
        binary.write(pack('<4I',item['first_vertex'],item['vertex_count'],
                          item['first_index'],item['index_count']))
        string(item.get('texture',''))
        binary.write(pack('<7f',*item['color'],*item['params']))
    for key,dtype in [('vertices','<f4'),('indices','<u4')]:
        array=np.asarray(model[key],dtype=dtype)
        binary.write(pack('<I',len(array)))
        binary.write(array.tobytes())
    return binary.getvalue()


def build(parts):
    vertices,indices,items=[],[],[]
    nv=ni=0
    for part in parts:
        v=np.asarray(part['vertices'],dtype='<f4').reshape(-1,8)
        i=np.asarray(part['indices'],dtype='<u4').ravel()
        if len(i)%3 or len(i) and i.max()>=len(v):
            raise ValueError(part['name'])
        vertices.append(v)
        indices.append(i+nv)
        items.append(dict(name=part['name'],texture=part.get('texture',''),
                          color=part.get('color',(1,1,1,1)),params=part.get('params',(0,0,0)),
                          first_vertex=nv,vertex_count=len(v),first_index=ni,index_count=len(i)))
        nv+=len(v)
        ni+=len(i)
    return dict(groups=[(0,len(items))],objects=items,
                vertices=np.vstack(vertices),indices=np.concatenate(indices))
