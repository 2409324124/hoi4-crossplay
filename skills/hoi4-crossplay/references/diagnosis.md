# 从下载到进房，怎样判断哪一步出了问题

| 现象 | 下一项检查 |
| --- | --- |
| Steam 控制台没有百分比 | `percent.py` 用已记录的压缩块大小估算进度。稀疏文件和预分配空间会让目录体积失真，最后几块也可能久等。两条下载完成记录与 `depot_check.py` 的 SHA-1 验证才是完成依据。 |
| 看到 Steam 的其他房间 | 核对实际游戏路径和进程加载的 `libsteam_api.dylib`。官方大厅与第三方局域网大厅使用不同的发现方式。 |
| 同一 Wi-Fi 看不到房间 | 确认同一可互访子网、未启用访客隔离、macOS 允许游戏访问本地网络。不要关闭整个防火墙。检查网卡广播和双方大厅协议。 |
| 房间可见但无法加入 | 对照主菜单版本与校验码、启用的 Mod 和顺序、主机是否已开始、密码与席位。先用无 Mod 的相同版本测试。 |
| 回调成功但房主没看见玩家 | 大厅登记和游戏握手是不同阶段。需要真实客户端进入选国界面，并由房主核对玩家列表。 |
| 入口报告已运行 | 检查占用可执行文件的进程名与用途。macOS 的 tccd 可能只是在读取文件。不要结束它。 |

## 本次 macOS 改动

1. 目标程序是 x86_64 Mach-O，经 `otool -L` 可见它相对自身加载游戏根目录下的 `libsteam_api.dylib`。即使主机是 Apple Silicon，库的架构也要与程序匹配。
2. 旧网络接口枚举在测试机上得到零个广播接口。全网广播也失败，但当前网卡的子网广播可用。`build_lan.py` 在 Apple 分支以 `getifaddrs` 枚举启用广播的 IPv4 非回环接口，读取子网掩码与定向广播地址，并保留无自动接口时处理自定义广播目标的路径。不硬编码网卡名或局域网地址。
3. `prepare.py` 只处理独立副本。放入本地编译库，写入 App ID 394360，并使用独立的本地身份和空 DLC 设置。没有解锁 DLC。测试实例还给菜单加过版本标签，公开脚本保留原始本地化文件。
4. 历史版本可从现有安装复用文件，但复用前必须逐个对照目标清单，不能按文件名或大小推断一致。公开脚本直接从两个校验通过的历史 depot 复制，便于复现。
5. 测试时曾使用带 `+connect_lobby` 的一次性启动。该次日志落到默认文档目录。之后加了 `userdir.txt` 作为后备，并将常规启动限制为固定版本、固定用户目录，不保存任何房间号。第一次真正运行时仍须确认日志位置。

## 只读检查

将 `SESSION` 设为含有 `launch.command`、`user-data` 和游戏目录的父目录。

```sh
GAME="$SESSION/Hearts of Iron IV LAN 1.20.0"
BIN="$GAME/hoi4.app/Contents/MacOS/hoi4"
"$SESSION/launch.command" --check
file "$BIN" "$GAME/libsteam_api.dylib"
otool -L "$BIN" | grep libsteam_api
/usr/sbin/lsof -nP -a -c hoi4 -d txt "$BIN"
grep -E 'Version: Operation|Active (DLC|Mod) Count' "$SESSION/user-data/logs/system.log"
```

- 无正在运行的程序时，lsof 返回空属正常。需要检查后台残留时先核对 `ps -p PID -o pid,etime,stat,comm` 的完整路径和 `lsof -nP -a -p PID -i`。不要按名称批量结束进程。清理前确保获得用户授权并排除未保存对局。
- 默认目录为 `~/Documents/Paradox Interactive/Hearts of Iron IV`。按时间戳区分日志。若仍落到默认目录，退出后检查 `userdir.txt`、`-userdir` 与目录权限，避免覆盖原版存档。Mod 可从相应用户目录的 `mod` 和 `dlc_load.json` 开始排查。
- 本地代理地址只说明进入了本地代理软件。若用户要求仅让 Steam 游戏缓存直连，可在当前规则模式中把 `DOMAIN-REGEX,^cache[0-9]+-[a-z0-9-]+\.steamcontent\.com$,DIRECT` 放在兜底规则前面。仅匹配这类缓存域名，不覆盖其他下载域名。用实际连接的出站链验证，保留其余路由、系统代理和登录设置。回退只移除新增的这一条。此项不影响局域网适配本身。
- 本例已验证 Mac 端进入 Windows 大厅。开局后长期同步、任意第三方 Mod 和其他游戏版本仍需单独测试。
