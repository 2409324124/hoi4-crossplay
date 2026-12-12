from depot_check import *
from datetime import datetime
def measure(depot):
    file=steam/'depotcache'/f'{depot}_{manifests[depot]}.manifest'
    raw=file.read_bytes()
    size=struct.unpack_from('<I',raw,4)[0]
    chunks={}
    for _,v in fields(raw[8:8+size]):
        for k,data in fields(v):
            if k==6:
                parts=dict(fields_chunk(data))
                chunks[parts[1]]=parts[5]
    patch=content/f'state_394360_{depot}.patch'
    if not patch.exists():
        raise SystemExit(f'No progress file for {depot}. Check Steam console and run depot_check.py instead.')
    b=patch.read_bytes()
    assert struct.unpack_from('<Q',b,8)[0]==int(manifests[depot])
    ok={b[i:i+20] for i in range(24,len(b)-23,24)}
    print(depot,len(ok),'records',len(ok & chunks.keys()),'matched',len(chunks),'chunks')
    return sum(chunks[x] for x in ok & chunks.keys()),sum(chunks.values())
def fields_chunk(b):
    index=0
    while index<len(b):
        key,index=varint(b,index)
        k,t=divmod(key,8)
        if t==2:
            n,index=varint(b,index)
            v=b[index:index+n]
            index+=n
        elif t==5:
            v=struct.unpack_from('<I',b,index)[0]
            index+=4
        elif t==0:
            v,index=varint(b,index)
        else: raise ValueError(t)
        yield k,v
if __name__=='__main__':
    print(datetime.now().strftime('%H:%M:%S'))
    results=[measure(d) for d in manifests]
    for a,b in results+[tuple(map(sum,zip(*results)))]:print('%.1f / %.1f MiB (%.1f%%)'%(a/1048576,b/1048576,100*a/b))
