# WeChatLite 接口与协议契约 (`SPEC.md`)

> 本文档为前后端唯一对齐基准（Antigravity 与 Codex 共用）。

---

## 1. 服务端口与基础配置
* **HTTP + WebSocket 服务**：`http://127.0.0.1:8000`（局域网演示时绑定 `0.0.0.0:8000`）
* **UDP 局域网发现端口**：`UDP 37020`（客户端本地监听与广播）
* **数据库**：`wechat_project/server/wechat.db`（SQLite3）
* **文件上传目录**：`wechat_project/server/uploads/`，通过 `/uploads/<filename>` 静态访问
* **群人数上限**：`MAX_GROUP_MEMBERS = 500`

---

## 2. REST API 契约

所有需鉴权的接口在请求头携带：`Authorization: Bearer <jwt_token>`。  
统一错误返回：`{"detail": "错误原因"}`（HTTP 4xx/5xx）。

### 2.1 认证 (`auth`)
* `POST /api/auth/register`
  * 请求：`{"username": "alice", "password": "123", "nickname": "Alice"}`
  * 响应：`{"user": {"id": 1, "username": "alice", "nickname": "Alice", "avatar": "..."}, "token": "..."}`
* `POST /api/auth/login`
  * 请求：`{"username": "alice", "password": "123"}`
  * 响应：`{"user": {...}, "token": "..."}`
* `GET /api/auth/me`
  * 响应：`{"id": 1, "username": "alice", "nickname": "Alice", "avatar": "..."}`

### 2.2 搜账号加好友与通讯录 (`friends`)
* `GET /api/users/search?q=<keyword>`（按 `username` 精确/模糊或数字 `id` 搜索，排除自己）
  * 响应：`{"users": [{"id": 2, "username": "bob", "nickname": "Bob", "avatar": "...", "is_friend": false}]}`
* `POST /api/friends/request`
  * 请求：`{"to_user_id": 2, "message": "我是Alice"}`
  * 响应：`{"id": 10, "status": "pending"}`（若对方在线，服务端同时通过 WS 推送 `friend_notify`）
* `GET /api/friends/requests`（收到的待处理好友申请）
  * 响应：`{"requests": [{"id": 10, "from_user": {...}, "message": "...", "status": "pending", "created_at": "..."}]}`
* `POST /api/friends/requests/{request_id}/accept` -> `{"ok": true}`
* `POST /api/friends/requests/{request_id}/reject` -> `{"ok": true}`
* `GET /api/friends`（好友通讯录列表）
  * 响应：`{"friends": [{"id": 2, "username": "bob", "nickname": "Bob", "avatar": "...", "online": true}]}`

### 2.3 群聊 (`groups`)
* `POST /api/groups`
  * 请求：`{"name": "网络编程小组", "member_ids": [2, 3]}`
  * 响应：`{"group": {"id": 1, "name": "网络编程小组", "owner_id": 1, "max_members": 500, "member_count": 3}}`
* `GET /api/groups`（我加入的群列表）
  * 响应：`{"groups": [...]}`
* `GET /api/groups/{group_id}/members`
  * 响应：`{"members": [{"id": 1, "username": "alice", "nickname": "Alice", "role": "owner"}]}`
* `POST /api/groups/{group_id}/invite`
  * 请求：`{"user_ids": [4]}` -> `{"ok": true, "member_count": 4}`

### 2.4 消息历史与文件上传 (`messages`)
* `GET /api/messages?target_type=private|group&target_id=2&limit=50&before_id=0`
  * 响应：`{"messages": [{"id": 100, "sender_id": 1, "sender_nickname": "Alice", "target_type": "private", "target_id": 2, "msg_type": "text", "content": "hello", "created_at": "..."}]}`
* `GET /api/conversations`（会话列表：最近一条消息 + 未读数）
  * 响应：`{"conversations": [{"target_type": "private", "target_id": 2, "name": "Bob", "avatar": "...", "last_message": "...", "last_time": "...", "unread_count": 1}]}`
* `POST /api/messages/read`
  * 请求：`{"target_type": "private|group", "target_id": 2}` -> `{"ok": true}`
* `POST /api/upload`（`multipart/form-data` 上传图片/文件）
  * 响应：`{"url": "/uploads/xxx.png", "filename": "xxx.png"}`

### 2.5 朋友圈 (`moments`, P2)
* `POST /api/moments`：`{"content": "今天做完了网络编程大作业", "images": ["/uploads/a.png"]}` -> `{"moment": {...}}`
* `GET /api/moments`（自己 + 好友的朋友圈列表，含点赞和评论）-> `{"moments": [...]}`
* `POST /api/moments/{moment_id}/like` -> `{"liked": true, "like_count": 3}`
* `POST /api/moments/{moment_id}/comment`：`{"text": "牛！"}` -> `{"comment": {...}}`

---

## 3. WebSocket 实时协议 (`/ws?token=<jwt>`)

### 3.1 统一帧结构
```json
{
  "type": "ping | pong | chat | ack | friend_notify | rtc_signal | error",
  "seq": "可选客户端序号",
  "payload": {}
}
```

### 3.2 各消息类型说明
1. **心跳 (`ping` / `pong`)**：客户端每 15s 发 `{"type": "ping"}`，服务端回 `{"type": "pong"}`。
2. **发送聊天消息 (`chat`)**：
   * 客户端发送：`{"type": "chat", "seq": "c1", "payload": {"target_type": "private", "target_id": 2, "msg_type": "text", "content": "你好"}}`
   * 服务端入库后，回执发件人 `{"type": "ack", "seq": "c1", "payload": {"message": {...}}}`，并向接收方（或群内其他在线成员）推送 `{"type": "chat", "payload": {"message": {...}}}`。
3. **好友通知 (`friend_notify`)**：服务端主动推送 `{"type": "friend_notify", "payload": {"event": "new_request | accepted", "user": {...}}}`。
4. **WebRTC 通话信令 (`rtc_signal`)**：兼容 1v1 与 Mesh 多人小群
   ```json
   {
     "type": "rtc_signal",
     "payload": {
       "room_id": "call_1_2",
       "call_mode": "1v1",
       "media_type": "audio",
       "action": "invite | accept | reject | hangup | join_room | offer | answer | ice",
       "from_user_id": 1,
       "target_user_id": 2,
       "data": {}
     }
   }
   ```

---

## 4. UDP 局域网发现报文 (`UDP 37020`)
* 广播探针：`{"cmd": "DISCOVER_WHOAMI", "user_id": 1, "username": "alice", "nickname": "Alice"}`
* 单播应答：`{"cmd": "DISCOVER_HERE", "user_id": 2, "username": "bob", "nickname": "Bob"}`
