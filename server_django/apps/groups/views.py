from django.conf import settings
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from apps.accounts.auth import jwt_required, parse_json_body
from apps.accounts.models import Account
from apps.groups.models import ChatGroup, GroupMember


@csrf_exempt
@jwt_required
def groups_root_view(request):
    me = request.account
    if request.method == "GET":
        memberships = GroupMember.objects.select_related("group").filter(user=me).order_by("-group_id")
        groups = []
        for m in memberships:
            g = m.group
            member_names = list(
                GroupMember.objects.select_related("user")
                .filter(group=g)
                .order_by("joined_at")
                .values_list("user__nickname", flat=True)[:9]
            )
            groups.append({
                "id": g.id,
                "name": g.name,
                "owner_id": g.owner_id,
                "max_members": g.max_members,
                "member_count": g.members.count(),
                "member_avatars": member_names,
            })
        return JsonResponse({"groups": groups})

    if request.method == "POST":
        body = parse_json_body(request)
        name = str(body.get("name", "")).strip()
        if not name:
            return JsonResponse({"detail": "Group name required"}, status=400)
        member_ids = list(dict.fromkeys([me.id] + [int(x) for x in body.get("member_ids", []) if int(x) != me.id]))
        if len(member_ids) > settings.MAX_GROUP_MEMBERS:
            return JsonResponse({"detail": "Group member limit exceeded"}, status=400)
        g = ChatGroup.objects.create(name=name, owner=me, max_members=settings.MAX_GROUP_MEMBERS)
        valid_users = Account.objects.filter(id__in=member_ids)
        for u in valid_users:
            GroupMember.objects.get_or_create(
                group=g, user=u, defaults={"role": "owner" if u.id == me.id else "member"}
            )
        return JsonResponse({
            "group": {
                "id": g.id,
                "name": g.name,
                "owner_id": g.owner_id,
                "max_members": g.max_members,
                "member_count": g.members.count(),
            }
        })

    return JsonResponse({"detail": "Method not allowed"}, status=405)


@jwt_required
def group_members_view(request, group_id: int):
    if not GroupMember.objects.filter(group_id=group_id, user=request.account).exists():
        return JsonResponse({"detail": "Not a member of this group"}, status=403)
    rows = GroupMember.objects.select_related("user").filter(group_id=group_id).order_by("joined_at")
    return JsonResponse({
        "members": [
            {**r.user.to_dict(), "role": r.role}
            for r in rows
        ]
    })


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
