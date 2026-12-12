from pathlib import Path
import hashlib
import struct
import sys,os
if not __debug__:
    raise SystemExit("Do not disable Python validation")

steam = Path(os.environ.get('HOI4_STEAM',Path.home()/'Library/Application Support/Steam'))
content = Path(os.environ.get('HOI4_CONTENT',steam/'Steam.AppBundle/Steam/Contents/MacOS/steamapps/content/app_394360'))
manifests = {'394364':'3186166981238772206', '394361':'9076471027266462385'}

def varint(buf, index):
    value = 0
    shift = 0
    while True:
        octet = buf[index]
        index += 1
        value |= (octet & 127) << shift
        if octet < 128:
            return value, index
        shift += 7

def fields(buf):
    index = 0
    while index < len(buf):
        key,index = varint(buf,index)
        field,kind = divmod(key,8)
        if kind == 0:
            value,index = varint(buf,index)
        elif kind == 2:
            length,index = varint(buf,index)
            value = buf[index:index+length]
            index += length
        else:
            raise ValueError(kind)
        yield field,value

def entries(depot):
    file = steam/'depotcache'/f'{depot}_{manifests[depot]}.manifest'
    buf = file.read_bytes()
    magic,size = struct.unpack_from('<II',buf)
    assert magic == 0x71f617d0
    for field,value in fields(buf[8:8+size]):
        assert field == 1
        record = dict(fields(value))
        if record.get(3,0) & 64:
            continue
        path = Path(record[1].decode().replace(chr(92),'/'))
        assert not path.is_absolute() and '..' not in path.parts
        yield path,record.get(2,0),record.get(5,b'')

def verify(depot):
    folder = content/f'depot_{depot}'
    count = 0
    total = 0
    for relative,size,digest in entries(depot):
        path = folder/relative
        assert path.is_file() and path.stat().st_size == size,relative
        if size or digest.strip(bytes(1)):
            h = hashlib.sha1()
            with path.open('rb') as f:
                for chunk in iter(lambda:f.read(1048576), b''):
                    h.update(chunk)
            assert h.digest() == digest,relative
        total += size
        count += 1
    print('SHA1 verified',depot,count,'files',total,'bytes')

if __name__=='__main__':
    for depot in sys.argv[1:] or manifests:
        verify(depot)
