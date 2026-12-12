"""Create a fresh 1.20.0 session from the user's own downloaded macOS depots."""
from pathlib import Path
import hashlib, json, shutil, subprocess, sys
from depot_check import entries, manifests, content, verify

if len(sys.argv) != 3:
    raise SystemExit("Usage: python3 prepare.py NEW_SESSION BUILD_DIR/build/libsteam_api.dylib")
session, library = (Path(p).expanduser().resolve() for p in sys.argv[1:])
if session.exists() or session == content or content in session.parents:
    raise SystemExit("Choose a new directory outside the depot tree")
if library.name != 'libsteam_api.dylib' or not library.is_file():
    raise SystemExit("Supply your locally built library")
subprocess.run(['lipo','-verify_arch','x86_64',str(library)],check=True)
for depot in manifests:
    verify(depot)
session.mkdir(parents=True,exist_ok=False)
game = session/'Hearts of Iron IV LAN 1.20.0'
for depot in manifests:
    for path,size,sha in entries(depot):
        dest=game/path
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(content/f'depot_{depot}'/path,dest)
        if dest.stat().st_size != size or ((size or sha.strip(bytes(1))) and hashlib.sha1(dest.read_bytes()).digest()!=sha):
            raise SystemExit(f'Copy verification failed: {path}')
if json.loads((game/'launcher-settings.json').read_text())['version'] != 'Operation Postern v1.20.0.0.8873 (0c4f)':
    raise SystemExit('Unexpected version')
binary=game/'hoi4.app/Contents/MacOS/hoi4'
binary.chmod(0o755)
profile=game/'lan_profile/settings'
profile.mkdir(parents=True)
(profile/'account_name.txt').write_text('Mac-LAN')
(profile/'language.txt').write_text('schinese')
for folder in (game,binary.parent):
    settings=folder/'steam_settings'
    settings.mkdir(exist_ok=True)
    (settings/'DLC.txt').write_bytes(b'')
    (settings/'force_language.txt').write_text('schinese')
    (folder/'local_save.txt').write_text('lan_profile')
    (folder/'steam_appid.txt').write_text('394360\n')
(game/'dlc').mkdir(exist_ok=True)
lib=game/library.name
shutil.copy2(library,lib)
data=session/'user-data'
data.mkdir()
(game/'userdir.txt').write_text(str(data))
(data/'dlc_load.json').write_text(json.dumps(dict(enabled_mods=[],disabled_dlcs=[])))
(data/'settings.txt').write_text('language="l_simp_chinese"\nlastplayer="Mac-LAN"\n')
(data/'pdx_settings.txt').write_text('"System"={\n "language"={\n  value="l_simp_chinese"\n  version=0\n }\n}\n')
(session/'lan.sha256').write_text(''.join(
    f'{hashlib.sha256(p.read_bytes()).hexdigest()}  {p.relative_to(game)}\n' for p in (binary,lib)))
launcher=session/'launch.command'
shutil.copy2(Path(__file__).with_name('launch.command'),launcher)
launcher.chmod(0o755)
subprocess.run([str(launcher),'--check'],check=True)
print('Prepared',launcher)
