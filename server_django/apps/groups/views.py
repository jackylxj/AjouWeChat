from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from apps.accounts.auth import jwt_required, parse_json_body
from apps.accounts.models import Account
from apps.contacts.models import Friendship
from apps.groups.models import ChatGroup, GroupMember


def get_group_member_avatars(group_id: int) -> list[dict]:
    rows = GroupMember.objects.select_related("user").filter(group_id=group_id).order_by("joined_at")[:9]
    return [
        {"id": r.user_id, "nickname": r.user.nickname, "avatar": r.user.avatar or ""}
        for r in rows
    ]


@csrf_exempt
@jwt_required
def groups_root_view(request):
    me = request.account
    if request.method == "GET":
        memberships = GroupMember.objects.select_related("group").filter(user=me).order_by("-group_id")
        groups = []
        for m in memberships:
            g = m.group
            groups.append({
                "id": g.id,
                "name": g.name,
                "announcement": g.announcement or "",
                "owner_id": g.owner_id,
                "max_members": g.max_members,
                "member_count": g.members.count(),
                "member_avatars": get_group_member_avatars(g.id),
            })
        return JsonResponse({"groups": groups})

    if request.method == "POST":
        body = parse_json_body(request)
        name = str(body.get("name", "")).strip()
        member_ids = list(dict.fromkeys([me.id] + [int(x) for x in body.get("member_ids", []) if int(x) != me.id]))
        if len(member_ids) > settings.MAX_GROUP_MEMBERS:
            return JsonResponse({"detail": "Group member limit exceeded"}, status=400)

        users_by_id = {u.id: u for u in Account.objects.filter(id__in=member_ids)}
        ordered_users = [users_by_id[uid] for uid in member_ids if uid in users_by_id]

        # If group name not provided, build default name from creator nickname + friends' remarks (WeChat style)
        if not name:
            remark_map = dict(
                Friendship.objects.filter(user=me, friend_id__in=member_ids).values_list("friend_id", "remark")
            )
            labels = []
            for u in ordered_users:
                lbl = (remark_map.get(u.id) or "").strip() if u.id != me.id else ""
                labels.append(lbl or u.nickname)
            name = "、".join(labels[:6])
            if len(labels) > 6:
                name += f"等{len(labels)}人"
            name = name[:120] or f"{me.nickname}的群聊"

        g = ChatGroup.objects.create(name=name, owner=me, max_members=settings.MAX_GROUP_MEMBERS)
        for u in ordered_users:
            GroupMember.objects.get_or_create(
                group=g, user=u, defaults={"role": "owner" if u.id == me.id else "member"}
            )
        return JsonResponse({
            "group": {
                "id": g.id,
                "name": g.name,
                "announcement": g.announcement or "",
                "owner_id": g.owner_id,
                "max_members": g.max_members,
                "member_count": g.members.count(),
                "member_avatars": get_group_member_avatars(g.id),
            }
        })

    return JsonResponse({"detail": "Method not allowed"}, status=405)


@jwt_required
def group_detail_view(request, group_id: int):
    me = request.account
    g = ChatGroup.objects.filter(id=group_id).first()
    if not g:
        return JsonResponse({"detail": "Group not found"}, status=404)
    if not GroupMember.objects.filter(group=g, user=me).exists():
        return JsonResponse({"detail": "Not a member of this group"}, status=403)
    remark_map = dict(Friendship.objects.filter(user=me).values_list("friend_id", "remark"))
    rows = GroupMember.objects.select_related("user").filter(group=g).order_by("joined_at")
    members = []
    for r in rows:
        remark = (remark_map.get(r.user_id) or "").strip() if r.user_id != me.id else ""
        members.append({
            **r.user.to_dict(),
            "role": r.role,
            "display_name": remark or r.user.nickname,
        })
    return JsonResponse({
        "group": {
            "id": g.id,
            "name": g.name,
            "announcement": g.announcement or "",
            "owner_id": g.owner_id,
            "max_members": g.max_members,
            "member_count": len(members),
            "members": members,
        }
    })


@jwt_required
def group_members_view(request, group_id: int):
    if not GroupMember.objects.filter(group_id=group_id, user=request.account).exists():
        return JsonResponse({"detail": "Not a member of this group"}, status=403)
    rows = GroupMember.objects.select_related("user").filter(group_id=group_id).order_by("joined_at")
    return JsonResponse({
        "members": [{**r.user.to_dict(), "role": r.role} for r in rows]
    })


@csrf_exempt
@jwt_required
def update_group_view(request, group_id: int):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    g = ChatGroup.objects.filter(id=group_id).first()
    if not g:
        return JsonResponse({"detail": "Group not found"}, status=404)
    if not GroupMember.objects.filter(group=g, user=request.account).exists():
        return JsonResponse({"detail": "Not a member of this group"}, status=403)
    body = parse_json_body(request)
    updated = []
    if "name" in body:
        new_name = str(body.get("name", "")).strip()[:120]
        if new_name:
            g.name = new_name
            updated.append("name")
    if "announcement" in body:
        g.announcement = str(body.get("announcement", "")).strip()[:1000]
        updated.append("announcement")
    if updated:
        g.save(update_fields=updated)
    return JsonResponse({"ok": True, "name": g.name, "announcement": g.announcement})


@csrf_exempt
@jwt_required
def invite_members_view(request, group_id: int):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    g = ChatGroup.objects.filter(id=group_id).first()
    if not g:
        return JsonResponse({"detail": "Group not found"}, status=404)
    if not GroupMember.objects.filter(group=g, user=request.account).exists():
        return JsonResponse({"detail": "Not a member of this group"}, status=403)
    body = parse_json_body(request)
    user_ids = [int(x) for x in body.get("user_ids", [])]
    if g.members.count() + len(user_ids) > g.max_members:
        return JsonResponse({"detail": "Group member limit exceeded"}, status=400)
    for u in Account.objects.filter(id__in=user_ids):
        GroupMember.objects.get_or_create(group=g, user=u, defaults={"role": "member"})
    return JsonResponse({"ok": True, "member_count": g.members.count()})


@csrf_exempt
@jwt_required
def kick_member_view(request, group_id: int):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    g = ChatGroup.objects.filter(id=group_id).first()
    if not g:
        return JsonResponse({"detail": "Group not found"}, status=404)
    if g.owner_id != request.account.id:
        return JsonResponse({"detail": "只有群主可以移出群成员"}, status=403)
    body = parse_json_body(request)
    target_id = int(body.get("user_id", 0))
    if target_id == g.owner_id:
        return JsonResponse({"detail": "不能移出群主本人"}, status=400)
    GroupMember.objects.filter(group=g, user_id=target_id).delete()
    return JsonResponse({"ok": True, "member_count": g.members.count()})


@csrf_exempt
@jwt_required
def leave_group_view(request, group_id: int):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    g = ChatGroup.objects.filter(id=group_id).first()
    if not g:
        return JsonResponse({"detail": "Group not found"}, status=404)
    me = request.account
    GroupMember.objects.filter(group=g, user=me).delete()
    remaining = GroupMember.objects.filter(group=g).order_by("joined_at")
    if not remaining.exists():
        g.delete()
    elif g.owner_id == me.id:
        next_owner = remaining.first()
        next_owner.role = "owner"
        next_owner.save(update_fields=["role"])
        g.owner_id = next_owner.user_id
        g.save(update_fields=["owner"])
    return JsonResponse({"ok": True})
