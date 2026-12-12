# 让原生列表使用大厅 ID

适用上游为 [Goldberg macOS 分支 a2c565e](https://github.com/inflation/goldberg_emulator/tree/a2c565eb6dc216dce7534ddbc9e437a5292d7e02)。下方是本项目针对该版本的源码差异，沿用上游的 [LGPL-3.0-or-later 许可](https://github.com/inflation/goldberg_emulator/blob/a2c565eb6dc216dce7534ddbc9e437a5292d7e02/LICENSE)。应用方法见 [Mac 构建指南](mac-lan.md)。只在临时构建目录对该版本源码应用一次。

## 改动范围

- `steam_client.cpp` 在一次回调处理中，先接收网络消息，再把可加入大厅关联的服务器 ID 交给服务器列表处理函数。
- `steam_matchmaking.h` 在大厅搜索进行时，从已缓存、可加入、未删除、类型允许且拥有有效大厅标识的记录中提取非零服务器 ID。这个集合只供本次回调使用。
- `steam_matchmaking_servers.h` 和 `steam_matchmaking_servers.cpp` 为内部函数增加集合参数。按 App ID 筛选后，跳过已在集合中的服务器记录。对游戏公开的 Steamworks 接口签名保持原样。
- 另修复一处加入请求队列的状态错误。原实现先复制请求进队列，再给局部变量的 `message_sent` 赋值。现在先初始化，记录首次发送结果，再入队。尚未找到大厅时释放未交给消息对象的请求。列表故障发生在调用 `JoinLobby` 之前，因此不能用这项重试修复解释那次超时。

## 适用边界

这项修改利用的是缓存中已有的大厅关联。只查询服务器、未收到大厅公告、服务器没有对应大厅时，仍保留服务器结果。它不按名称去重，也不改房主发来的 ID。缓存里的可加入大厅还可能被额外的游戏搜索条件过滤。实测时没有额外过滤条件。若将来遇到缓存过期、先收到服务器但尚无大厅、带条件搜索时漏房，需要分别核对两路回调的先后和过滤条件。

## 源码差异

```diff
--- a/dll/steam_client.cpp
+++ b/dll/steam_client.cpp
@@ -1688,7 +1688,7 @@

     network->Run();
     PRINT_DEBUG("Steam_Client::RunCallbacks steam_matchmaking_servers\n");
-    steam_matchmaking_servers->RunCallbacks();
+    steam_matchmaking_servers->RunCallbacks(steam_matchmaking->browser_lobby_servers());
     run_every_runcb->run();

     steam_gameserver->RunCallbacks();
--- a/dll/steam_matchmaking.h
+++ b/dll/steam_matchmaking.h
@@ -190,6 +190,7 @@
     Lobby *lobby = get_lobby(lobby_id);

     if (!lobby) {
+        delete message;
         return false;
     }

@@ -287,6 +288,20 @@
 }

 public:
+// For simultaneous browser queries, identify game servers already represented
+// by joinable Steam lobbies. Use the advertised 64-bit server identity only.
+std::set<uint64> browser_lobby_servers() const {
+    std::set<uint64> targets;
+    if (!searching) return targets;
+    for (const auto &l : lobbies) {
+        if (l.deleted() || !l.joinable() || !l.gameserver().id()) continue;
+        if (l.type()!=k_ELobbyTypePublic && l.type()!=k_ELobbyTypeInvisible && l.type()!=k_ELobbyTypeFriendsOnly) continue;
+        if (!CSteamID((uint64)l.room_id()).IsLobby()) continue;
+        targets.insert((uint64)l.gameserver().id());
+    }
+    return targets;
+}
+
 static void steam_matchmaking_callback(void *object, Common_Message *msg)
 {
     PRINT_DEBUG("steam_matchmaking_callback\n");
@@ -660,15 +675,15 @@
     auto pj = std::find_if(pending_joins.begin(), pending_joins.end(), [&steamIDLobby](Pending_Joins const& item) {return item.lobby_id == steamIDLobby;});
     if (pj != pending_joins.end()) return pj->api_id;

-    Pending_Joins pending_join;
+    Pending_Joins pending_join{};
     pending_join.api_id = callback_results->reserveCallResult();
     pending_join.lobby_id = steamIDLobby;
     pending_join.joined = std::chrono::high_resolution_clock::now();
-    pending_joins.push_back(pending_join);

     Lobby_Messages *message = new Lobby_Messages();
     message->set_type(Lobby_Messages::JOIN);
     pending_join.message_sent = send_owner_packet(steamIDLobby, message);
+    pending_joins.push_back(pending_join);

     return pending_join.api_id;
 }
--- a/dll/steam_matchmaking_servers.cpp
+++ b/dll/steam_matchmaking_servers.cpp
@@ -453,7 +453,7 @@
     direct_ip_requests.erase(r);
 }

-void Steam_Matchmaking_Servers::RunCallbacks()
+void Steam_Matchmaking_Servers::RunCallbacks(const std::set<uint64> &lobby_servers)
 {
     PRINT_DEBUG("Steam_Matchmaking_Servers::RunCallbacks\n");

@@ -479,6 +479,7 @@
             PRINT_DEBUG("game_server_check %u %u\n", g.server.appid(), r.appid);
             if (g.server.appid() == r.appid) {
                 PRINT_DEBUG("REQUESTS server found\n");
+                if (lobby_servers.count((uint64)g.server.id())) continue;
                 r.gameservers_filtered.push_back(g);
             }
         }
--- a/dll/steam_matchmaking_servers.h
+++ b/dll/steam_matchmaking_servers.h
@@ -220,6 +220,6 @@

     //
-    void RunCallbacks();
+    void RunCallbacks(const std::set<uint64> &lobby_servers);
     void Callback(Common_Message *msg);
     void server_details(Gameserver *g, gameserveritem_t *server);
 };
```
