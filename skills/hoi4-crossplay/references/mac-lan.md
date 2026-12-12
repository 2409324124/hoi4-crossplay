# Mac 与 Windows 局域网联机操作指南

本例在 Apple Silicon Mac 上使用 x86_64 版《钢铁雄心四》，与同一局域网内运行兼容大厅协议的 Windows 主机联机。记录的版本为 **Operation Postern v1.20.0.0.8873 (0c4f)**。双方都有自己的游戏文件。仓库只提供 Mac 端工具，不提供 Windows 补丁、游戏内容、DLC 或账号。

如果双方都在用官方 Steam 多人模式，先用各自的原版游戏和相同的 Mod 组合测试。以下构建仅用于第三方局域网大厅。它会在新目录里放置自行编译的第三方库，需信任并检查上游源码。请勿将它放入原版目录。

## 1. 安装前核对

- Windows 房主打开多人大厅，提供房间名、完整版本和括号内的校验码。先禁用 Mod，并确认两端使用兼容的大厅实现。不要将 Windows DLL 复制到 Mac。
- Mac 需有 Steam 下载权限、Python 3.9 或更高版本、Xcode 命令行工具和可执行 x86_64 程序的环境。Apple Silicon 可用 `arch -x86_64 /usr/bin/true` 测试转译环境。这一步不运行游戏。
- 下载内容解压后约 7 GB，独立副本还需额外空间。应保留足够的构建空间并避开 Steam 受管目录。
- 以下终端命令从 Skill 目录执行，当前目录下应能看到 `SKILL.md` 和 `scripts`。使用同一个终端窗口保留变量。

## 2. 获取固定版本

在 Steam 已登录且拥有游戏的前提下，打开 `steam://open/console`，在 Steam 控制台分别运行以下两行。它们属于此历史版本，受账号权限和 Steam 后续可用性限制。

```text
download_depot 394360 394364 3186166981238772206
download_depot 394360 394361 9076471027266462385
```

第一份包含 Mac 程序，第二份是共用内容。两份都要等到 `Depot download complete`。可用下面的命令估算进度和验证最终文件。

```sh
python3 -B scripts/percent.py
python3 -B scripts/depot_check.py
```

默认读取 `~/Library/Application Support/Steam/depotcache` 中对应的 manifest 和 `Steam.AppBundle/Steam/Contents/MacOS/steamapps/content/app_394360` 中的两个 depot。若路径不同，设置 `HOI4_STEAM` 为包含 depotcache 的目录，`HOI4_CONTENT` 为包含两个 depot 文件夹的 app_394360 目录。无需移动原始文件。预期两个包分别有 22 和 45,866 个文件。遇到加密、无法解析或缺失的清单应停止，先核对 Steam 下载记录。

## 3. 在独立临时目录编译

上游为 [Goldberg 的 macOS 分支](https://github.com/inflation/goldberg_emulator/tree/a2c565eb6dc216dce7534ddbc9e437a5292d7e02) 和 [Protobuf 21.7](https://github.com/protocolbuffers/protobuf/releases/tag/v21.7)。以下命令只取源码和通用版 protoc。先核对下载内容，再解压和构建。若上游重新打包导致摘要变化，请重新审查来源。

```sh
SKILL="$PWD"
BUILD="$(mktemp -d)"
(
  set -eu
  cd "$BUILD"
  curl -fLsS https://codeload.github.com/inflation/goldberg_emulator/tar.gz/a2c565e -o lan.tar.gz
  curl -fLsS https://codeload.github.com/protocolbuffers/protobuf/tar.gz/refs/tags/v21.7 -o protobuf.tar.gz
  curl -fLsS https://github.com/protocolbuffers/protobuf/releases/download/v21.7/protoc-21.7-osx-universal_binary.zip -o protoc.zip
  shasum -a 256 -c - <<'SUMS'
9f8b4a057bee19e5a7064b7c489f413262d2456ba7ce1afa527a559379fa4a4f  lan.tar.gz
75be42bd736f4df6d702a0e4e4d30de9ee40eac024c4b845d17ae4cc831fe4ae  protobuf.tar.gz
92859cb926f46cee73196ffa576101e76c4b191b79a948320460e90708d74ae2  protoc.zip
SUMS
  tar xzf lan.tar.gz
  tar xzf protobuf.tar.gz
  unzip -q protoc.zip -d protoc
  # 先给临时源码应用大厅列表修复，再由构建脚本完成广播适配。
  awk '/^```diff$/{copy=1; next} /^```$/{copy=0} copy' "$SKILL/references/lobby-browser.md" > lobby-browser.diff
  git -C goldberg_emulator-a2c565e apply --check "$BUILD/lobby-browser.diff"
  git -C goldberg_emulator-a2c565e apply "$BUILD/lobby-browser.diff"
  python3 -B "$SKILL/scripts/build_lan.py" "$BUILD"
)
```

`awk` 从[列表修复说明](lobby-browser.md)提取唯一的 diff 代码块。`git apply --check` 检查上下文，成功后只改临时目录内解压的四个上游文件。接着 `build_lan.py` 在 `build` 下生成适配广播的网络源码和 x86_64 的 `libsteam_api.dylib`。单独运行构建脚本会漏掉列表修复。失败时查看 build 里的编译日志，重试时使用新的临时目录。分发衍生作品时请查阅 [上游许可](https://github.com/inflation/goldberg_emulator/blob/a2c565eb6dc216dce7534ddbc9e437a5292d7e02/LICENSE) 和 [Protobuf 许可](https://github.com/protocolbuffers/protobuf/blob/v21.7/LICENSE)。

如果此前已经生成过副本，请为新版选择另一个空闲的安装路径，保留旧副本用于回退。只更新文档或重新编译不会改变已安装的联机库。

## 4. 准备副本和桌面入口

```sh
SESSION="$HOME/Games/HOI4-LAN-1.20.0"
python3 -B "$SKILL/scripts/prepare.py" "$SESSION" "$BUILD/build/libsteam_api.dylib"
```

脚本拒绝覆盖现有目录，逐文件验证 SHA-1，复制程序和共用内容，写入本地联机设置、简体中文、空 DLC 列表和零 Mod 配置。`lan_profile` 保存本机局域网身份，`user-data` 用于设置与存档。不要向其他玩家复制身份文件。它会创建本机专用的 `lan.sha256`，只检查程序和联机库是否变化，无法代替主菜单校验码。

以下命令仅检查并创建快捷方式，不启动游戏。已有同名入口时先核对其目标。

```sh
SHORTCUT="$HOME/Desktop/钢铁雄心4 局域网 1.20.0 (0c4f).command"
"$SESSION/launch.command" --check && ln -s "$SESSION/launch.command" "$SHORTCUT"
```

需要联机时双击桌面入口。第一次进入主菜单核对 `0c4f`，在独立的 `user-data/logs/system.log` 核对版本、Mod 和 DLC。如果日志写入默认目录，按 [故障排查](diagnosis.md) 处理。进入“多人游戏”刷新房间，选择房主指定的大厅。请房主核对玩家列表。不要让测试脚本代替游戏进房。

## 5. 保持版本与回退

- 这个独立目录不在 Steam 更新范围内。保留原版，正常的原版入口继续使用原有联机方式。移动副本后需更新 `userdir.txt` 中的绝对路径和快捷方式。
- 升级时另建目录，重新验证新主程序、共用内容、库架构与主菜单校验码。此处的脚本只接受所列版本。
- 回退时退出游戏，保留 `user-data` 与 `lan_profile`，移走自己创建的桌面链接并从原版启动。确认已备份存档后再自行决定是否移除独立副本。
