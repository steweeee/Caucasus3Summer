"""Потоковое извлечение конкретного комплекта DDS 251227 по мере загрузки томов."""
import hashlib
import lzma
from pathlib import Path
import re
import struct
import time
import zlib

import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from Paths import root
prefix = 'Caucasus3-Textures-ArcGIS.Imagery-z17-2K-2.8mpp-pcs.7z.'
folder = root/'source/Textures'
size = 2796344
volume = 1047527424


def parts(pos, length):
    latest = time.monotonic()
    while length:
        n,offset = divmod(pos,volume)
        path = root/'input'/(prefix+f'{n+1:03}')
        try:
            with (path if path.exists() else path.with_suffix(path.suffix+'.download')).open('rb') as f:
                f.seek(offset)
                data = f.read(min(length,volume-offset,1<<20))
        except FileNotFoundError:
            data = b''
        if not data:
            if time.monotonic()-latest>1800:
                raise TimeoutError(path)
            time.sleep(2)
            continue
        latest = time.monotonic()
        yield data
        length -= len(data)
        pos += len(data)


def unpack():
    # Смещения, параметры LZMA и размер файлов применимы только к этой версии.
    tail = (root/'input'/(prefix+'012')).read_bytes()
    filters = [dict(id=lzma.FILTER_LZMA1,dict_size=1<<19)]
    header = lzma.LZMADecompressor(format=lzma.FORMAT_RAW,filters=filters).decompress(
        tail[-40-0xf9d3:-40],max_length=450046)
    if hashlib.sha256(header).hexdigest()!='614f316a5ca9878770bbb9eeb157c89cc46bc106508aaa7f79cabd0b931262cc':
        raise ValueError('Другая версия комплекта. Проверьте оглавление.')
    names = [s.decode('utf-16le') for s in re.findall(rb'(?:[\x20-\x7e]\x00){5,}',header)][1:]
    expected = {f'Textures/t{i:02}{j:02}.dds' for i in range(128) for j in range(60)}
    if len(names)!=7680 or set(names)!=expected:
        raise ValueError('Состав DDS')
    checksums = struct.unpack_from('<7680I',header,30944)
    packed = [int.from_bytes(header[i+1:i+5],'little') for i in range(6,56,5)] + [0x118c7f7]
    pos = 32
    folder.mkdir(exist_ok=True,parents=True)
    if folder.resolve()!=folder:
        raise ValueError(folder)
    for k,length in enumerate(packed):
        start,end = 767*k,min(767*(k+1),len(names))
        if all((folder/Path(names[i]).name).is_file() and
               zlib.crc32((folder/Path(names[i]).name).read_bytes())==checksums[i]
               for i in range(start,end)):
            pos += length
            print('Повторная проверка',end,flush=True)
            continue
        i = start
        dec = lzma.LZMADecompressor(format=lzma.FORMAT_RAW,
                                    filters=[dict(id=lzma.FILTER_LZMA1,dict_size=1<<24)])
        buf = bytearray()
        # Поток LZMA1 без маркера конца. Размер задан числом DDS в блоке.
        for data in parts(pos,length):
            while (data or not dec.needs_input) and i<end:
                limit = min(4<<20,(end-i)*size-len(buf))
                buf.extend(dec.decompress(data,max_length=limit))
                data = b''
                while len(buf)>=size:
                    binary = buf[:size]
                    del buf[:size]
                    if (i>=end or zlib.crc32(binary)!=checksums[i] or
                            binary[:4]!=b'DDS ' or binary[84:88]!=b'DXT1' or
                            struct.unpack_from('<II',binary,12)!=(2048,2048)):
                        raise ValueError(('CRC или формат DDS',i))
                    f = folder/Path(names[i]).name
                    if f.exists():
                        if f.read_bytes()!=binary:
                            raise ValueError(('Изменённый исходник',f))
                    else:
                        temp = f.with_suffix('.partial')
                        if temp.is_symlink():
                            raise ValueError(temp)
                        temp.write_bytes(binary)
                        temp.rename(f)
                    i+=1
                if dec.eof:
                    break
        if buf or i!=end:
            raise ValueError((k,i,len(buf)))
        print('Проверено и извлечено',end,flush=True)
        pos+=length


if __name__=='__main__':
    unpack()
