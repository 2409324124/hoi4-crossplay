from pathlib import Path
import re, subprocess, concurrent.futures
import sys,hashlib
if len(sys.argv)!=2:
    raise SystemExit('Usage: python3 build_lan.py BUILD_DIRECTORY')
base=Path(sys.argv[1]).resolve()
src=base/'goldberg_emulator-a2c565e'
build=base/'build'
build.mkdir()
proto=base/'protobuf-21.7'
network=src/'dll/network.cpp'
original=network.read_text()
if hashlib.sha256(network.read_bytes()).hexdigest()!='0fbf554c6c423fe831e3ea6c88db01f5fd413b8c99cf6eafac0839a0349c3077':
    raise SystemExit('Expected an unmodified network.cpp at commit a2c565e')
start=original.index('#elif defined(__linux__) || defined(__APPLE__)\n\nstatic void get_broadcast_info')
mac=r'''#elif defined(__APPLE__)
#include <ifaddrs.h>
#include <net/if.h>

static void get_broadcast_info(uint16 port)
{
    number_broadcasts = 0;
    ifaddrs *interfaces = nullptr;
    if (getifaddrs(&interfaces) != 0) return;
    for (auto *it = interfaces; it && number_broadcasts < MAX_BROADCASTS; it = it->ifa_next) {
        if (!it->ifa_addr || it->ifa_addr->sa_family != AF_INET || !it->ifa_broadaddr || !it->ifa_netmask)
            continue;
        if (!(it->ifa_flags & IFF_UP) || !(it->ifa_flags & IFF_BROADCAST) || (it->ifa_flags & IFF_LOOPBACK))
            continue;
        auto *addr = reinterpret_cast<sockaddr_in *>(it->ifa_addr);
        auto *mask = reinterpret_cast<sockaddr_in *>(it->ifa_netmask);
        auto *target = reinterpret_cast<sockaddr_in *>(it->ifa_broadaddr);
        if (!target->sin_addr.s_addr) continue;
        int index = number_broadcasts++;
        broadcasts[index].ip = target->sin_addr.s_addr;
        broadcasts[index].port = port;
        lower_range_ips[index] = addr->sin_addr.s_addr & mask->sin_addr.s_addr;
        upper_range_ips[index] = target->sin_addr.s_addr;
    }
    freeifaddrs(interfaces);
}
'''
patched=original[:start]+mac+original[start:].replace('#elif defined(__linux__) || defined(__APPLE__)','#elif defined(__linux__)',1)
patched=patched.replace('    if (!number_broadcasts)\n        return false;','')
# Compile our adaptation from the build directory, leaving upstream untouched.
(build/'network.cpp').write_text(patched)
protoc=base/'protoc/bin/protoc'
if not (build/'net.pb.cc').exists():
    subprocess.run([str(protoc),'-I',str(src/'dll'),'--cpp_out='+str(build),str(src/'dll/net.proto')],check=True)
sources=[proto/'src'/s for s in re.findall(r'/src/(google/[^\s]+\.cc)',(proto/'cmake/libprotobuf-lite.cmake').read_text())]
sources += [build/'net.pb.cc']+sorted((src/'dll').glob('*.cpp'))
def compile_one(source):
    if source==network: source=build/'network.cpp'
    obj=build/(source.name+'.o')
    if obj.exists() and obj.stat().st_mtime>=source.stat().st_mtime:return obj
    args=['clang++','-arch','x86_64','-std=c++14','-O1','-w','-fPIC','-DEMU_RELEASE_BUILD','-DNDEBUG','-I',str(src/'dll'),'-I',str(proto/'src'),'-I',str(build),'-I',str(src/'ImGui'),'-I',str(src/'glew/include'),'-c',str(source),'-o',str(obj)]
    with (build/(source.name+'.log')).open('w') as log:
        result=subprocess.run(args,stderr=log)
    if result.returncode:
        print('Failed:',source.name,flush=True)
        return None
    return obj
with concurrent.futures.ThreadPoolExecutor(max_workers=5) as pool:
    objects=list(pool.map(compile_one,sources))
if None in objects:raise SystemExit('Compilation errors')
subprocess.run(['clang++','-arch','x86_64','-dynamiclib','-install_name','@rpath/libsteam_api.dylib','-compatibility_version','1.0','-current_version','1.0','-o',str(build/'libsteam_api.dylib'),*map(str,objects),'-framework','CoreFoundation','-lz'],check=True)
print('Library built')
