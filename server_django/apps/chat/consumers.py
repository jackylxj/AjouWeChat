from urllib.parse import parse_qs
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from apps.accounts.auth import decode_token
from apps.accounts.models import Account
from apps.chat.models import Message
from apps.chat.presence import (
    get_rtc_room_members,
    join_rtc_room,
    leave_rtc_room,
    mark_offline,
    mark_online,
)
from apps.groups.models import GroupMember


class ChatConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        qs = parse_qs(self.scope.get("query_string", b"").decode("utf-8"))
        token = (qs.get("token") or [""])[0]
        claims = decode_token(token)
        if not claims:
            await self.close(code=4001)
            return
        user = await self._get_user(int(claims["sub"]))
        if not user:
            await self.close(code=4001)
            return
        self.user = user
        self.user_group = f"user_{user['id']}"
        await self.channel_layer.group_add(self.user_group, self.channel_name)
        mark_online(user["id"])
        await self.accept()

    async def disconnect(self, _close_code):
        if hasattr(self, "user"):
            mark_offline(self.user["id"])
            await self.channel_layer.group_discard(self.user_group, self.channel_name)

    async def push_frame(self, event):
        await self.send_json(event["frame"])

    async def receive_json(self, content, **_kwargs):
        ftype = content.get("type")
        seq = content.get("seq")
        payload = content.get("payload") or {}

        if ftype == "ping":
            await self.send_json({"type": "pong", "seq": seq, "payload": {}})
        elif ftype == "chat":
            await self._handle_chat(seq, payload)
        elif ftype == "rtc_signal":
            await self._handle_rtc_signal(payload)

    async def _handle_chat(self, seq, payload):
        target_type = payload.get("target_type")
        target_id = int(payload.get("target_id", 0))
        msg_type = payload.get("msg_type", "text")
        text = str(payload.get("content", ""))
        if target_type not in ("private", "group") or not target_id or not text:
            await self.send_json({"type": "error", "seq": seq, "payload": {"detail": "Invalid chat payload"}})
            return

        result = await self._persist_message(self.user["id"], target_type, target_id, msg_type, text)
        if result is None:
            await self.send_json({"type": "error", "seq": seq, "payload": {"detail": "Not a group member"}})
            return

        msg_obj, recipient_ids = result
        await self.send_json({"type": "ack", "seq": seq, "payload": {"message": msg_obj}})
        for uid in set(recipient_ids):
            if uid == self.user["id"]:
                continue
            await self.channel_layer.group_send(
                f"user_{uid}",
                {"type": "push.frame", "frame": {"type": "chat", "payload": {"message": msg_obj}}},
            )

    async def _handle_rtc_signal(self, payload):
        action = payload.get("action")
        room_id = str(payload.get("room_id", ""))
        target_user_id = payload.get("target_user_id")
        out_payload = {**payload, "from_user_id": self.user["id"], "from_nickname": self.user["nickname"]}

        if action == "join_room" and room_id:
            existing = join_rtc_room(room_id, self.user["id"])
            out_payload["peers"] = existing
            await self.send_json({"type": "rtc_signal", "payload": out_payload})
            for pid in existing:
                await self.channel_layer.group_send(
                    f"user_{pid}",
                    {"type": "push.frame", "frame": {"type": "rtc_signal", "payload": {**out_payload, "action": "peer_joined"}}},
                )
            return

        if action == "hangup" and room_id:
            leave_rtc_room(room_id, self.user["id"])

        if target_user_id:
            await self.channel_layer.group_send(
                f"user_{int(target_user_id)}",
                {"type": "push.frame", "frame": {"type": "rtc_signal", "payload": out_payload}},
            )
        elif room_id:
            for pid in get_rtc_room_members(room_id):
                if pid != self.user["id"]:
                    await self.channel_layer.group_send(
                        f"user_{pid}",
                        {"type": "push.frame", "frame": {"type": "rtc_signal", "payload": out_payload}},
                    )

    @database_sync_to_async
    def _get_user(self, user_id: int):
        acc = Account.objects.filter(id=user_id).first()
        return acc.to_dict() if acc else None

    @database_sync_to_async
    def _persist_message(self, sender_id: int, target_type: str, target_id: int, msg_type: str, content: str):
        if target_type == "group":
            if not GroupMember.objects.filter(group_id=target_id, user_id=sender_id).exists():
                return None
            recipient_ids = list(GroupMember.objects.filter(group_id=target_id).values_list("user_id", flat=True))
        else:
            recipient_ids = [target_id]
        msg = Message.objects.create(
            sender_id=sender_id,
            target_type=target_type,
            target_id=target_id,
            msg_type=msg_type,
            content=content,
        )
        msg = Message.objects.select_related("sender").get(id=msg.id)
        return msg.to_dict(), recipient_ids
