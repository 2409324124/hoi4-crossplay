# 《钢铁雄心四》跨平台联机适配

一个面向 Codex 和玩家的中文 Skill。用于把 Mac 上的《钢铁雄心四》固定为匹配 Windows 房主的版本，并诊断局域网大厅。案例使用 **Operation Postern v1.20.0.0.8873（0c4f）**，同一局域网，零 Mod、零 DLC。

**[从头准备 Mac 副本](skills/hoi4-crossplay/references/mac-lan.md)** · **[排查房间和版本问题](skills/hoi4-crossplay/references/diagnosis.md)** · **[查看 Skill](skills/hoi4-crossplay/SKILL.md)**

## 哪种情况下适合用

| 你的情况 | 建议 |
| --- | --- |
| 双方使用官方 Steam 房间 | 先核对主菜单校验码和 Mod，保留官方客户端 |
| Windows 主机使用兼容的第三方局域网大厅 | 按操作指南准备 Mac 独立副本 |
| 已有独立副本，只想确定入口 | 在其父目录运行 `./launch.command --check`，不会启动游戏 |
| 版本不同或找不到房间 | 先阅读诊断记录，其他版本不能直接沿用示例清单 |

## 安装为 Codex Skill

```sh
git clone https://github.com/2409324124/hoi4-crossplay.git
cd hoi4-crossplay
DEST="${CODEX_HOME:-$HOME/.codex}/skills"
mkdir -p "$DEST"
test ! -e "$DEST/hoi4-crossplay" && cp -R skills/hoi4-crossplay "$DEST/"
```

新开 Codex 会话后可直接使用下面的提示。

> 请用 $hoi4-crossplay 检查 Mac 副本是否对应 Windows 房主的 1.20.0（0c4f）。只核对入口、日志和联机组件，不启动游戏。

也可以直接进入 `skills/hoi4-crossplay` 目录按指南操作，无需安装 Skill。

## 已验证范围

- 在 Apple Silicon Mac 上从源码构建 x86_64 局域网组件，修正 macOS 网卡广播枚举。原案例中，玩家已确认完整游戏可以加入 Windows 房间。
- 发布脚本已独立完成编译、两份 depot 共 45,888 个文件的验证、副本准备和不启动游戏的入口检查。另测试了版本不符和摘要不符时拒绝启动。
- 发布脚本生成的新副本尚未重新进行实机联机测试。没有验证长时间对局同步或其他版本。

## 文件与来源

本仓库不含游戏、已编译的联机库、Windows 补丁、DLC、存档或账号数据。使用者需自行取得有权使用的游戏文件和兼容的 Windows 端环境。工具仅针对独立副本，下载代理调整是可选的手动排查项。

源码构建使用 [Goldberg macOS 分支](https://github.com/inflation/goldberg_emulator/tree/a2c565eb6dc216dce7534ddbc9e437a5292d7e02) 及 [Protobuf 21.7](https://github.com/protocolbuffers/protobuf/releases/tag/v21.7)。版本、文件摘要与上游许可链接见操作指南。本项目为玩家整理的非官方工具。
