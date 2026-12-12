#!/bin/zsh
set -eu
session_dir="${0:A:h}"
game_dir="$session_dir/Hearts of Iron IV LAN 1.20.0"
executable="$game_dir/hoi4.app/Contents/MacOS/hoi4"
expected='Operation Postern v1.20.0.0.8873 (0c4f)'
fail() { print -u2 -- "$1"; exit 1; }
[[ -x "$executable" && -d "$session_dir/user-data" ]] || fail '找不到独立版本或用户目录。'
cd "$game_dir"
version="$(/usr/bin/plutil -extract version raw -o - launcher-settings.json)"
[[ "$version" == "$expected" ]] || fail "版本不符，停止启动。检测到 $version"
[[ "$(cat userdir.txt)" == "$session_dir/user-data" ]] || fail '独立用户目录路径已变化，请检查 userdir.txt。'
[[ -f steam_settings/DLC.txt && ! -s steam_settings/DLC.txt ]] || fail '当前副本的 DLC 配置与测试基线不符。'
[[ -r "$session_dir/lan.sha256" ]] || fail '缺少本地校验清单。'
/usr/bin/shasum -a 256 -c "$session_dir/lan.sha256" || fail '主程序或联机组件已变化，请先检查。'
print -- "$version"
if /usr/sbin/lsof -nP -a -c hoi4 -d txt -t "$executable" 2>/dev/null | /usr/bin/grep -q '^[0-9]'; then
    print '该版本的游戏已在运行，请切换到游戏窗口。'
    exit 0
fi
[[ "${1:-}" == '--check' ]] && { print '检查通过，未启动游戏。'; exit 0; }
[[ $# == 0 ]] || fail '只支持无参数启动或 --check 检查。'
exec "$executable" "-userdir=$session_dir/user-data"
