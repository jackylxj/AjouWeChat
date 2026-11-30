import uuid
from pathlib import Path
from django.conf import settings
from django.db.models import Max, Q
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from apps.accounts.auth import jwt_required, parse_json_body
from apps.chat.models import Message, ReadCursor
from apps.contacts.models import Friendship
from apps.groups.models import GroupMember


@jwt_required
def get_messages_view(request):
    target_type = request.GET.get("target_type", "")
    target_id = int(request.GET.get("target_id", 0))
    limit = min(max(int(request.GET.get("limit", 50)), 1), 200)
    before_id = int(request.GET.get("before_id", 0))
    me = request.account

    if target_type == "group":
        if not GroupMember.objects.filter(group_id=target_id, user=me).exists():
            return JsonResponse({"detail": "Not a group member"}, status=403)
        qs = Message.objects.select_related("sender").filter(target_type="group", target_id=target_id)
    elif target_type == "private":
        qs = Message.objects.select_related("sender").filter(
            Q(target_type="private", sender_id=me.id, target_id=target_id)
            | Q(target_type="private", sender_id=target_id, target_id=me.id)
        )
    else:
        return JsonResponse({"detail": "Invalid target_type"}, status=400)

    if before_id > 0:
        qs = qs.filter(id__lt=before_id)
    rows = list(qs.order_by("-id")[:limit])
    rows.reverse()
    return JsonResponse({"messages": [m.to_dict() for m in rows]})


@csrf_exempt
@jwt_required
def mark_read_view(request):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    body = parse_json_body(request)
    target_type = body.get("target_type", "")
    target_id = int(body.get("target_id", 0))
    me = request.account
    if target_type == "private":
        max_id = Message.objects.filter(
            Q(target_type="private", sender_id=me.id, target_id=target_id)
            | Q(target_type="private", sender_id=target_id, target_id=me.id)
        ).aggregate(m=Max("id"))["m"] or 0
    elif target_type == "group":
        max_id = Message.objects.filter(target_type="group", target_id=target_id).aggregate(m=Max("id"))["m"] or 0
    else:
        return JsonResponse({"detail": "Invalid target_type"}, status=400)

    ReadCursor.objects.update_or_create(
        user=me,
        target_type=target_type,
        target_id=target_id,
        defaults={"last_read_msg_id": max_id},
    )
    return JsonResponse({"ok": True})


@jwt_required
def list_conversations_view(request):
    me = request.account
    conversations = []

    for f in Friendship.objects.select_related("friend").filter(user=me):
        fid = f.friend_id
        last_msg = Message.objects.filter(
            Q(target_type="private", sender_id=me.id, target_id=fid)
            | Q(target_type="private", sender_id=fid, target_id=me.id)
        ).order_by("-id").first()
        cursor = ReadCursor.objects.filter(user=me, target_type="private", target_id=fid).first()
        last_read = cursor.last_read_msg_id if cursor else 0
        unread = Message.objects.filter(
            target_type="private", sender_id=fid, target_id=me.id, id__gt=last_read
        ).count()
        conversations.append({
            "target_type": "private",
            "target_id": fid,
            "name": f.remark or f.friend.nickname,
            "avatar": f.friend.avatar or "",
            "last_message": last_msg.content if last_msg else "",
            "last_time": last_msg.created_at.strftime("%Y-%m-%d %H:%M:%S") if last_msg else "",
            "unread_count": unread,
        })

    for gm in GroupMember.objects.select_related("group").filter(user=me):
        gid = gm.group_id
        last_msg = Message.objects.filter(target_type="group", target_id=gid).order_by("-id").first()
        cursor = ReadCursor.objects.filter(user=me, target_type="group", target_id=gid).first()
        last_read = cursor.last_read_msg_id if cursor else 0
        unread = Message.objects.filter(
            target_type="group", target_id=gid, id__gt=last_read
        ).exclude(sender_id=me.id).count()
        conversations.append({
            "target_type": "group",
            "target_id": gid,
            "name": gm.group.name,
            "avatar": "",
            "last_message": last_msg.content if last_msg else "",
            "last_time": last_msg.created_at.strftime("%Y-%m-%d %H:%M:%S") if last_msg else "",
            "unread_count": unread,
        })

    conversations.sort(key=lambda x: x["last_time"] or "", reverse=True)
    return JsonResponse({"conversations": conversations})


@csrf_exempt
@jwt_required
def upload_file_view(request):
    if request.method != "POST" or "file" not in request.FILES:
        return JsonResponse({"detail": "File required"}, status=400)
    up = request.FILES["file"]
    ext = Path(up.name).suffix[:12]
    safe_name = f"{uuid.uuid4().hex}{ext}"
    dest = settings.MEDIA_ROOT / safe_name
    with open(dest, "wb") as fp:
        for chunk in up.chunks():
            fp.write(chunk)
    return JsonResponse({"url": f"/uploads/{safe_name}", "filename": up.name})
