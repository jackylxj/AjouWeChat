import json
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from apps.accounts.auth import jwt_required, parse_json_body
from apps.contacts.models import Friendship
from apps.moments.models import Moment, MomentInteraction


@csrf_exempt
@jwt_required
def moments_root_view(request):
    me = request.account
    if request.method == "POST":
        body = parse_json_body(request)
        content = str(body.get("content", "")).strip()
        images = body.get("images") or []
        if not content and not images:
            return JsonResponse({"detail": "Moment content required"}, status=400)
        m = Moment.objects.create(user=me, content=content, images_json=json.dumps(images))
        return JsonResponse({
            "moment": {
                "id": m.id,
                "user": me.to_dict(),
                "content": m.content,
                "images": images,
                "likes": [],
                "comments": [],
                "created_at": m.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            }
        })

    if request.method == "GET":
        friend_ids = list(Friendship.objects.filter(user=me).values_list("friend_id", flat=True))
        visible_ids = [me.id] + friend_ids
        filter_uid = request.GET.get("user_id")
        if filter_uid and filter_uid.isdigit():
            uid = int(filter_uid)
            if uid not in visible_ids:
                return JsonResponse({"moments": []})
            target_ids = [uid]
        else:
            target_ids = visible_ids
        rows = Moment.objects.select_related("user").filter(user_id__in=target_ids).order_by("-id")[:50]
        moments = []
        for m in rows:
            inters = MomentInteraction.objects.select_related("user").filter(moment=m).order_by("id")
            likes = [{"user_id": i.user_id, "nickname": i.user.nickname} for i in inters if i.type == "like"]
            comments = [
                {"id": i.id, "user_id": i.user_id, "nickname": i.user.nickname, "text": i.comment_text}
                for i in inters
                if i.type == "comment"
            ]
            moments.append({
                "id": m.id,
                "user": m.user.to_dict(),
                "content": m.content,
                "images": json.loads(m.images_json or "[]"),
                "likes": likes,
                "comments": comments,
                "created_at": m.created_at.strftime("%Y-%m-%d %H:%M:%S"),
            })
        return JsonResponse({"moments": moments})

    return JsonResponse({"detail": "Method not allowed"}, status=405)


@csrf_exempt
@jwt_required
def like_moment_view(request, moment_id: int):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    me = request.account
    existing = MomentInteraction.objects.filter(moment_id=moment_id, user=me, type="like").first()
    if existing:
        existing.delete()
        liked = False
    else:
        MomentInteraction.objects.create(moment_id=moment_id, user=me, type="like")
        liked = True
    cnt = MomentInteraction.objects.filter(moment_id=moment_id, type="like").count()
    return JsonResponse({"liked": liked, "like_count": cnt})


@csrf_exempt
@jwt_required
def comment_moment_view(request, moment_id: int):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    body = parse_json_body(request)
    text = str(body.get("text", "")).strip()
    if not text:
        return JsonResponse({"detail": "Comment text required"}, status=400)
    me = request.account
    inter = MomentInteraction.objects.create(moment_id=moment_id, user=me, type="comment", comment_text=text)
    return JsonResponse({"comment": {"id": inter.id, "user_id": me.id, "nickname": me.nickname, "text": text}})


@csrf_exempt
@jwt_required
def delete_moment_view(request, moment_id: int):
    if request.method not in ("DELETE", "POST"):
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    m = Moment.objects.filter(id=moment_id).first()
    if not m:
        return JsonResponse({"detail": "Moment not found"}, status=404)
    if m.user_id != request.account.id:
        return JsonResponse({"detail": "Cannot delete others' moments"}, status=403)
    m.delete()
    return JsonResponse({"ok": True})
