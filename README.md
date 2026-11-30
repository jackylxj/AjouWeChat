# WeChatLite（网络编程课程期末项目）

基于 **Electron + Vue 3** 桌面客户端（已打包独立 `WeChatLite.exe`）与 **Django + Channels (Daphne ASGI)** 多 App 后端实现的仿微信聊天社交软件。

## 一、 Django 多 App 后端架构 (`server_django/`)

```text
server_django/
├── manage.py
├── config/                 # settings.py / urls.py / asgi.py (ProtocolTypeRouter)
└── apps/
    ├── accounts/           # 用户模型、注册登录、JWT 鉴权
    ├── contacts/           # 搜账号/ID 加好友、好友申请审批、通讯录
    ├── groups/             # 群聊管理、成员上限 (500)
    ├── chat/               # 消息 ORM、未读游标、文件上传、Channels WebSocket & WebRTC 信令
    └── moments/            # 朋友圈图文动态、点赞、评论
```

> 后台可视化管理地址：`http://127.0.0.1:8000/admin/`（可执行 `python manage.py createsuperuser` 创建管理员账号用于汇报演示数据库表）。

---

## 二、 快速启动

### 1. 启动 Django + Channels 后端服务端
双击 `start_server.bat`，或在终端执行：
```powershell
cd d:\ajou\NetworkProgrammingProject\wechat_project\server_django
python -m daphne -b 0.0.0.0 -p 8000 config.asgi:application
```
* 运行全流程自动化测试（HTTP + Channels WebSocket）：
```powershell
python d:\ajou\NetworkProgrammingProject\wechat_project\server_django\manage.py test tests.test_django_backend -v 2
```

### 2. 启动桌面客户端（已打包免安装 `.exe`）
直接双击运行：`desktop_client/dist_electron/win-unpacked/WeChatLite.exe`
* 登录后，点击左下角 **「多开」** 按钮可再弹出独立窗口，单台电脑即可演示双人/多人私聊、群聊、搜账号加好友、UDP 37020 局域网发现、1v1/Mesh 语音视频通话与朋友圈。

---

## 三、 期末汇报 Wireshark 抓包演示过滤指令

在 Wireshark 选择 `Adapter for loopback traffic capture`（本机演示）或 `WLAN`（双机局域网演示）：

1. **HTTP 登录与 WebSocket 升级握手（TCP 8000）**：`tcp.port == 8000 && (http || websocket)`
2. **WebSocket 心跳帧 (`ping`/`pong`) 与聊天消息帧**：`websocket`
3. **UDP 局域网广播发现附近同学（Week 6，UDP 37020）**：`udp.port == 37020`
4. **WebRTC 音视频通话 P2P UDP/RTP 媒体流**：`stun || rtp || dtls`
