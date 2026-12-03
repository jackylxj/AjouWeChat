import asyncio
import json
from channels.testing import WebsocketCommunicator
from django.test import Client, TransactionTestCase
from config.asgi import application


class WeChatDjangoFullFlowTests(TransactionTestCase):
    def test_http_and_channels_websocket_full_flow(self):
        c = Client()

        # 1. Register 3 accounts
        r1 = c.post("/api/auth/register", json.dumps({"username": "alice", "password": "123", "nickname": "Alice"}), content_type="application/json").json()
        r2 = c.post("/api/auth/register", json.dumps({"username": "bob", "password": "123", "nickname": "Bob"}), content_type="application/json").json()
        r3 = c.post("/api/auth/register", json.dumps({"username": "charlie", "password": "123", "nickname": "Charlie"}), content_type="application/json").json()
        h1 = {"HTTP_AUTHORIZATION": f"Bearer {r1['token']}"}
        h2 = {"HTTP_AUTHORIZATION": f"Bearer {r2['token']}"}
        h3 = {"HTTP_AUTHORIZATION": f"Bearer {r3['token']}"}

        # 2. Search & Add friend
        search = c.get("/api/users/search?q=bob", **h1).json()
        self.assertEqual(len(search["users"]), 1)
        req = c.post("/api/friends/request", json.dumps({"to_user_id": r2["user"]["id"], "message": "hi"}), content_type="application/json", **h1).json()
        reqs = c.get("/api/friends/requests", **h2).json()
        self.assertEqual(len(reqs["requests"]), 1)
        self.assertTrue(c.post(f"/api/friends/requests/{req['id']}/accept", **h2).json()["ok"])

        friends = c.get("/api/friends", **h1).json()["friends"]
        self.assertEqual([f["username"] for f in friends], ["bob"])

        # 3. Group create
        grp = c.post(
            "/api/groups",
            json.dumps({"name": "NetProg", "member_ids": [r2["user"]["id"], r3["user"]["id"]]}),
            content_type="application/json",
            **h1,
        ).json()["group"]
        self.assertEqual(grp["member_count"], 3)

        # 4. Channels WebSocket: ping, private chat, group chat, 1v1 & mesh RTC signaling
        async def run_ws():
            ws_a = WebsocketCommunicator(application, f"/ws?token={r1['token']}")
            ws_b = WebsocketCommunicator(application, f"/ws?token={r2['token']}")
            ok_a, _ = await ws_a.connect()
            ok_b, _ = await ws_b.connect()
            assert ok_a and ok_b

            await ws_a.send_json_to({"type": "ping", "seq": "p1"})
            assert (await ws_a.receive_json_from())["type"] == "pong"

            await ws_a.send_json_to({
                "type": "chat",
                "seq": "m1",
                "payload": {"target_type": "private", "target_id": r2["user"]["id"], "msg_type": "text", "content": "Hello Bob"},
            })
            assert (await ws_a.receive_json_from())["type"] == "ack"
            recv_b = await ws_b.receive_json_from()
            assert recv_b["payload"]["message"]["content"] == "Hello Bob"

            await ws_a.send_json_to({
                "type": "chat",
                "seq": "g1",
                "payload": {"target_type": "group", "target_id": grp["id"], "msg_type": "text", "content": "Hello Group"},
            })
            assert (await ws_a.receive_json_from())["type"] == "ack"
            assert (await ws_b.receive_json_from())["payload"]["message"]["content"] == "Hello Group"

            await ws_a.send_json_to({
                "type": "rtc_signal",
                "payload": {"room_id": "call_1_2", "call_mode": "1v1", "media_type": "audio", "action": "invite", "target_user_id": r2["user"]["id"]},
            })
            assert (await ws_b.receive_json_from())["payload"]["action"] == "invite"

            await ws_a.send_json_to({"type": "rtc_signal", "payload": {"room_id": "group_1", "call_mode": "mesh", "action": "join_room"}})
            assert (await ws_a.receive_json_from())["payload"]["peers"] == []
            await ws_b.send_json_to({"type": "rtc_signal", "payload": {"room_id": "group_1", "call_mode": "mesh", "action": "join_room"}})
            assert (await ws_b.receive_json_from())["payload"]["peers"] == [r1["user"]["id"]]
            assert (await ws_a.receive_json_from())["payload"]["action"] == "peer_joined"

            await ws_a.disconnect()
            await ws_b.disconnect()

        asyncio.run(run_ws())

        # 5. Offline unread conversations & message history
        convs = c.get("/api/conversations", **h3).json()["conversations"]
        self.assertEqual(convs[0]["unread_count"], 1)
        hist = c.get(f"/api/messages?target_type=private&target_id={r2['user']['id']}", **h1).json()["messages"]
        self.assertEqual(len(hist), 2)
        self.assertEqual(hist[0]["content"], "我已通过了你的好友认证")
        self.assertEqual(hist[1]["content"], "Hello Bob")

        # 6. Moments
        m = c.post("/api/moments", json.dumps({"content": "Django multi-app works!"}), content_type="application/json", **h1).json()["moment"]
        self.assertEqual(c.post(f"/api/moments/{m['id']}/like", **h2).json()["like_count"], 1)
        self.assertEqual(
            c.post(f"/api/moments/{m['id']}/comment", json.dumps({"text": "Awesome"}), content_type="application/json", **h2).json()["comment"]["text"],
            "Awesome",
        )
        feed = c.get("/api/moments", **h2).json()["moments"]
        self.assertEqual(len(feed), 1)
