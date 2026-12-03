from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db.models import Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from apps.accounts.auth import jwt_required, parse_json_body
from apps.accounts.models import Account
from apps.chat.presence import is_user_online
from apps.contacts.models import FriendRequest, Friendship


def _notify_user(user_id: int, frame: dict):
    channel_layer = get_channel_layer()
    if channel_layer:
        async_to_sync(channel_layer.group_send)(
            f"user_{user_id}",
            {"type": "push.frame", "frame": frame},
        )


@jwt_required
def search_users_view(request):
    q = (request.GET.get("q") or "").strip()
    if not q:
        return JsonResponse({"users": []})
    me = request.account
    query = Q(username__icontains=q) | Q(nickname__icontains=q)
    if q.isdigit():
        query |= Q(id=int(q))
    rows = Account.objects.exclude(id=me.id).filter(query)[:20]
    friend_ids = set(Friendship.objects.filter(user=me).values_list("friend_id", flat=True))
    users = []
    for u in rows:
        d = u.to_dict()
        d["is_friend"] = u.id in friend_ids
        users.append(d)
    return JsonResponse({"users": users})


@csrf_exempt
@jwt_required
def send_friend_request_view(request):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    body = parse_json_body(request)
    to_user_id = int(body.get("to_user_id", 0))
    message = str(body.get("message", ""))
    me = request.account
    if to_user_id == me.id:
        return JsonResponse({"detail": "Cannot add yourself"}, status=400)
    target = Account.objects.filter(id=to_user_id).first()
    if not target:
        return JsonResponse({"detail": "Target user not found"}, status=404)
    if Friendship.objects.filter(user=me, friend=target).exists():
        return JsonResponse({"detail": "Already friends"}, status=400)
    existing = FriendRequest.objects.filter(from_user=me, to_user=target, status="pending").first()
    if existing:
        return JsonResponse({"id": existing.id, "status": "pending"})
    fr = FriendRequest.objects.create(from_user=me, to_user=target, message=message)
    _notify_user(
        target.id,
        {"type": "friend_notify", "payload": {"event": "new_request", "user": me.to_dict(), "request_id": fr.id}},
    )
    return JsonResponse({"id": fr.id, "status": "pending"})


@jwt_required
def list_friend_requests_view(request):
    reqs = FriendRequest.objects.select_related("from_user").filter(
        to_user=request.account, status="pending"
    ).order_by("-id")
    return JsonResponse({
        "requests": [
            {
                "id": r.id,
                "from_user": r.from_user.to_dict(),
                "message": r.message,
                "status": r.status,
                "created_at": r.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            }
            for r in reqs
        ]
    })


@csrf_exempt
@jwt_required
def accept_friend_request_view(request, request_id: int):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    me = request.account
    fr = FriendRequest.objects.filter(id=request_id, to_user=me).first()
    if not fr:
        return JsonResponse({"detail": "Friend request not found"}, status=404)
    if fr.status == "pending":
        from apps.chat.models import Message

        fr.status = "accepted"
        fr.save(update_fields=["status"])
        Friendship.objects.get_or_create(user=me, friend=fr.from_user)
        Friendship.objects.get_or_create(user=fr.from_user, friend=me)
        greeting = Message.objects.create(
            sender=me,
            target_type="private",
            target_id=fr.from_user_id,
            msg_type="text",
            content="我已通过了你的好友认证",
        )
        greeting = Message.objects.select_related("sender").get(id=greeting.id)
        msg_dict = greeting.to_dict()
        _notify_user(
            fr.from_user_id,
            {"type": "friend_notify", "payload": {"event": "accepted", "user": me.to_dict()}},
        )
        _notify_user(fr.from_user_id, {"type": "chat", "payload": {"message": msg_dict}})
        _notify_user(me.id, {"type": "chat", "payload": {"message": msg_dict}})
    return JsonResponse({"ok": True})


@csrf_exempt
@jwt_required
def reject_friend_request_view(request, request_id: int):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    fr = FriendRequest.objects.filter(id=request_id, to_user=request.account).first()
    if not fr:
        return JsonResponse({"detail": "Friend request not found"}, status=404)
    fr.status = "rejected"
    fr.save(update_fields=["status"])
    return JsonResponse({"ok": True})


@jwt_required
def list_friends_view(request):
    rows = Friendship.objects.select_related("friend").filter(user=request.account).order_by("friend__nickname")
    friends = []
    for f in rows:
        d = f.friend.to_dict()
        d["online"] = is_user_online(f.friend_id)
        d["remark"] = f.remark or ""
        d["display_name"] = f.remark or f.friend.nickname
        friends.append(d)
    return JsonResponse({"friends": friends})


@csrf_exempt
@jwt_required
def update_friend_remark_view(request, friend_id: int):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    body = parse_json_body(request)
    remark = str(body.get("remark", "")).strip()[:64]
    fs = Friendship.objects.filter(user=request.account, friend_id=friend_id).first()
    if not fs:
        return JsonResponse({"detail": "Not friends"}, status=404)
    fs.remark = remark
    fs.save(update_fields=["remark"])
    return JsonResponse({"ok": True, "remark": fs.remark})


@jwt_required
def user_profile_view(request, user_id: int):
    import json
    from apps.moments.models import Moment

    target = Account.objects.filter(id=user_id).first()
    if not target:
        return JsonResponse({"detail": "User not found"}, status=404)
    me = request.account
    is_self = target.id == me.id
    fs = None if is_self else Friendship.objects.filter(user=me, friend=target).first()
    is_friend = is_self or (fs is not None)
    remark = fs.remark if fs else ""
    recent_images = []
    moment_count = 0
    if is_friend:
        qs = Moment.objects.filter(user=target).order_by("-id")
        moment_count = qs.count()
        for m in qs[:10]:
            for img in json.loads(m.images_json or "[]"):
                if len(recent_images) < 3:
                    recent_images.append(img)
    return JsonResponse({
        "user": {
            **target.to_dict(),
            "online": is_user_online(target.id),
            "is_self": is_self,
            "is_friend": is_friend,
            "remark": remark,
            "display_name": remark or target.nickname,
            "created_at": target.created_at.strftime("%Y-%m-%d"),
            "moment_count": moment_count,
            "recent_images": recent_images,
        }
    })
