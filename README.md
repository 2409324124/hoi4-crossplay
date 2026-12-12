# 《钢铁雄心四》跨平台联机适配

**在同一局域网里，Windows 玩家开房，Mac 玩家从游戏原生多人列表点「加入」，直接进入选国界面。** 房间号由联机组件动态发现，换房主、改房名或重建房间都不需要改配置。

本项目提供中文 Codex Skill 和 Mac 端构建指南。实测组合为 Apple Silicon Mac、Windows 房主、**Operation Postern v1.20.0.0.8873（0c4f）**、零 Mod、零 DLC。两端必须使用兼容的局域网大厅协议。如果双方使用官方 Steam 多人模式，请保留官方客户端。

**[从头构建 Mac 副本](skills/hoi4-crossplay/references/mac-lan.md)** · **[查看原生列表修复源码](skills/hoi4-crossplay/references/lobby-browser.md)** · **[按症状排查](skills/hoi4-crossplay/references/diagnosis.md)** · **[安装与使用 Skill](#安装为-codex-skill)**

## 我们怎样实现本地联机

游戏仍然调用原来的 Steamworks 接口。我们在 Mac 的独立游戏副本中加载与游戏架构匹配的 `libsteam_api.dylib`，由它在局域网内完成设备发现、维护大厅缓存、转交加入请求和传输游戏数据。Windows 端使用能读写同一协议的联机组件。**房主维护大厅成员，每台设备维护自己的本地缓存**，无需在路由器或第三台电脑上搭建大厅服务器。

基础协议、回调和网络收发来自 [Goldberg macOS 分支](https://github.com/inflation/goldberg_emulator/tree/a2c565eb6dc216dce7534ddbc9e437a5292d7e02)。本项目解决了两处实测故障，分别是 Mac 没有枚举到可用的广播接口，以及服务器记录与大厅记录同时出现时，游戏原生列表无法正常加入。

```mermaid
flowchart TB
    subgraph Mac["Mac · 独立游戏副本"]
        UI["HOI4 原生多人列表与游戏逻辑"]
        MM["大厅与服务器查询<br/>关联记录、返回可加入的大厅"]
        P2P["游戏数据接口<br/>按远端 ID 和频道收发"]
        NET["局域网组件<br/>设备表、TCP 连接、UDP 端点"]
        UI <-->|"搜索、加入、回调"| MM
        UI <-->|"读写游戏包"| P2P
        MM <--> NET
        P2P <--> NET
    end
    subgraph Win["Windows · 房主"]
        PEER["兼容的局域网组件"]
        HOST["HOI4 房主<br/>维护大厅与游戏会话"]
        PEER <--> HOST
    end
    NET <-->|"UDP 发现与应答"| PEER
    NET <-->|"TCP 大厅消息和可靠数据"| PEER
    NET <-->|"UDP 可用时传输适合的非可靠数据"| PEER
```

### 1. 让 Mac 游戏加载本地联机组件

这版 Mac 游戏的主程序是 x86_64，动态库也要编译成 x86_64，即使电脑使用 Apple Silicon。我们用 [prepare.py](skills/hoi4-crossplay/scripts/prepare.py) 在 Steam 安装目录之外创建独立副本，放入本地编译的动态库，使用游戏 App ID `394360`，并为局域网身份和游戏存档分别建立 `lan_profile` 与 `user-data`。每位玩家使用各自的身份文件。Windows 的 DLL 无法直接装入 Mac 进程。

### 2. 找到同网段的设备

测试机上，原实现枚举到的广播接口数量为零。改用 macOS 的 `getifaddrs()` 后，组件遍历已启用、支持广播的 IPv4 非回环接口，读取每个接口的地址、掩码和定向广播地址。这样从 Wi-Fi 切换到有线网络时，无需把网卡名或朋友的 IP 写进代码。实现见 [build_lan.py](skills/hoi4-crossplay/scripts/build_lan.py)。

组件用 UDP 发送 `Announce` 消息，默认发现端口为 `47584`。对端回应后，双方可以把用户和游戏服务器的 ID 关联到当前网络端点，并建立 TCP 连接。默认发现端口和进程实际监听端口可能不同。这个过程依赖广播可达，访客网络隔离、跨子网或只支持单播的组网环境都可能影响发现。

### 3. 把网络消息变成游戏可以浏览的房间

发现设备后，房主通过可靠连接发送大厅快照。快照包含大厅 ID、房主 ID、成员、关联的游戏服务器以及房名、版本、校验码、状态等信息。Mac 将这些记录缓存在本机。消息结构见 [net.proto](https://github.com/inflation/goldberg_emulator/blob/a2c565eb6dc216dce7534ddbc9e437a5292d7e02/dll/net.proto)。

游戏刷新时调用 `RequestLobbyList()`，组件筛选本地缓存，通过 `LobbyMatchList_t` 返回数量。游戏再用 `GetLobbyByIndex()` 和 `GetLobbyData()` 读取每一行。这个版本的默认广播和周期性大厅公告间隔各约 5 秒，一次列表查询的常规等待窗口约 200 毫秒。刚启动时第一次刷新可能早于第一份快照，等一轮再刷新有助于区分冷启动和持续收不到公告。

### 4. 从列表点击加入，直到收到第一个游戏包

```mermaid
sequenceDiagram
    participant G as Mac 游戏
    participant L as Mac 联机库
    participant W as Windows 房主端
    L->>W: UDP 发现请求
    W-->>L: 设备 ID 和连接端点
    W-->>L: TCP 大厅快照和关联服务器信息
    G->>L: 同时查询服务器与大厅
    L-->>G: 过滤已被大厅覆盖的服务器记录，返回大厅 L
    G->>L: 玩家点击加入，JoinLobby(L)
    L->>W: 向大厅所有者发送 JOIN
    W-->>L: 更新后的成员列表包含该玩家
    L-->>G: LobbyEnter_t 成功
    G->>L: GetLobbyGameServer(L)
    L-->>G: 返回游戏服务器 S
    G->>L: SendP2PPacket(S)
    L->>W: 发送游戏握手数据
    W-->>L: 游戏回复
    L-->>G: ReadP2PPacket 读到回包
```

大厅登记和游戏握手分别验证。客户端从成员快照确认自己已加入后，才继续找游戏服务器。底层按远端 ID 选择连接，可靠消息、过大的消息或尚未确认 UDP 可用时走 TCP，其余适合的非可靠包可以用 UDP。Protobuf 负责消息序列化，游戏仍负责版本检查和进入选国界面。参见上游 [大厅实现](https://github.com/inflation/goldberg_emulator/blob/a2c565eb6dc216dce7534ddbc9e437a5292d7e02/dll/steam_matchmaking.h) 和 [网络收发](https://github.com/inflation/goldberg_emulator/blob/a2c565eb6dc216dce7534ddbc9e437a5292d7e02/dll/network.cpp)。

## 为什么只看到一行，点加入却超时

同一个 Windows 房间可以被两个接口报告。**大厅 ID 用来报名加入，游戏服务器 ID 用来传输游戏数据。** 下表用字母代替真实编号。

| 查询 | 返回的记录 | 用途 |
| --- | --- | --- |
| `RequestInternetServerList()` | 游戏服务器 `S` | 服务器详情。在这个局域网实现中，该接口转到本地服务器列表 |
| `RequestLobbyList()` | 大厅 `L`，关联服务器 `S` | 玩家点击加入时要调用 `JoinLobby(L)` |
| `GetLobbyGameServer(L)` | 游戏服务器 `S` | 大厅登记后找到游戏连接目标 |

实测中服务器详情先到，约 200 毫秒后游戏又读到了有效的大厅及其版本、校验码。界面只有一行。点击后游戏超时，联机库收到的 `JoinLobby` 调用为 **0 次**。同一进程手动输入大厅 ID 却能加入，说明这次失败发生在发出加入请求之前。

**修复位置在服务器列表回调之前。** 两类查询并行时，组件从可加入的缓存大厅中收集关联的完整 64 位服务器 ID。如果某条服务器结果的 ID 在集合中，就跳过那条服务器结果，保留大厅。没有对应大厅的服务器仍然保留。比较依据是 `大厅关联的服务器 ID == 服务器记录的 ID`，不能直接比较 `L == S`，也不能按房名合并。

| 对照试验 | 大厅结果数 | 对应的独立服务器结果数 |
| --- | ---: | ---: |
| 原逻辑 | 1 | 1 |
| 开启过滤 | 1 | 0 |
| 恢复原逻辑 | 1 | 1 |

修复后的完整游戏中，列表返回的大厅 ID 与点击后传给 `JoinLobby` 的 ID 一致。自调用起约 **71 毫秒**收到房主确认，约 **580 毫秒**读到首个游戏回包。玩家确认通过原生列表进入选国界面。这是一次实测时序。外部插桩可以验证冲突和修复效果，无法直接观察游戏内部如何把两条记录合成一行。

> **复现修复时请按[构建指南第 3 节](skills/hoi4-crossplay/references/mac-lan.md)完整执行。** `build_lan.py` 负责 Mac 广播适配。列表去重与加入队列修复在[源码差异](skills/hoi4-crossplay/references/lobby-browser.md)中，需在编译前应用。日常游玩只需启动一份游戏，刷新列表并点加入，无需外置查房程序。

## 与官方 Steam 联机有什么区别

Steam 模式中，[Steam 大厅服务](https://partner.steamgames.com/doc/features/multiplayer/matchmaking)配合 Steam 身份认证，管理大厅检索、成员与元数据。[服务器浏览器](https://partner.steamgames.com/doc/api/ISteamMatchmakingServers)另有服务器查询接口。玩家加入大厅后，游戏可以通过 [GetLobbyGameServer](https://partner.steamgames.com/doc/api/ISteamMatchmaking#GetLobbyGameServer) 获取连接目标。

**集中式大厅服务不代表所有游戏数据都经过同一台中心服务器。** Steam 的[旧版 P2P 接口](https://partner.steamgames.com/doc/api/ISteamNetworking#AllowP2PPacketRelay)支持直连或借助 NAT 穿透建立连接，无法直连时可以使用 Steam 中继。本项目没有对每个官方对局的实际路由作测量。Paradox 另有 [Nakama 跨商店模式](https://store.steampowered.com/news/posts/?appids=394360&enddate=1661950211&feed=steam_community_announcements)，本文只讨论 Steam 接口及局域网实现。

在本项目里，同网段设备发现和房主发来的大厅快照承担找房、入房所需的工作。Mac 与 Windows 端的联机组件直接交换消息。这个结论只覆盖局域网联机路径，不代表 Steam 下载、账号服务和其他游戏功能都可以离线使用。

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
- 带插桩的修复版已由玩家实测从原生列表进入 Windows 选国界面。按本文公开构建步骤从干净源码生成的库，在本机测试中连续三轮完成了加入、可靠与非可靠数据往返、退房。未用这份重新构建的库重跑完整的 Mac 与 Windows 联机。没有验证长时间同步或其他版本。

## 文件与来源

本仓库不含游戏、已编译的联机库、Windows 补丁、DLC、存档或账号数据。使用者需自行取得有权使用的游戏文件和兼容的 Windows 端环境。工具仅针对独立副本，下载代理调整是可选的手动排查项。

源码构建使用 [Goldberg macOS 分支](https://github.com/inflation/goldberg_emulator/tree/a2c565eb6dc216dce7534ddbc9e437a5292d7e02) 及 [Protobuf 21.7](https://github.com/protocolbuffers/protobuf/releases/tag/v21.7)。版本、文件摘要与上游许可链接见操作指南。本项目为玩家整理的非官方工具。
