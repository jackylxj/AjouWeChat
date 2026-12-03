from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from apps.accounts.auth import create_token, hash_password, jwt_required, parse_json_body, verify_password
from apps.accounts.models import Account


@csrf_exempt
def register_view(request):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    body = parse_json_body(request)
    username = str(body.get("username", "")).strip()
    password = str(body.get("password", ""))
    nickname = str(body.get("nickname", "")).strip() or username
    if not username or not password:
        return JsonResponse({"detail": "Username and password required"}, status=400)
    if Account.objects.filter(username=username).exists():
        return JsonResponse({"detail": "Username already exists"}, status=409)
    remember_me = bool(body.get("remember_me", False))
    acc = Account.objects.create(username=username, nickname=nickname, password_hash=hash_password(password))
    return JsonResponse({"user": acc.to_dict(), "token": create_token(acc.id, acc.username, remember_me=remember_me)})


@csrf_exempt
def login_view(request):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    body = parse_json_body(request)
    username = str(body.get("username", "")).strip()
    password = str(body.get("password", ""))
    remember_me = bool(body.get("remember_me", False))
    acc = Account.objects.filter(username=username).first()
    if not acc or not verify_password(password, acc.password_hash):
        return JsonResponse({"detail": "Invalid username or password"}, status=401)
    return JsonResponse({"user": acc.to_dict(), "token": create_token(acc.id, acc.username, remember_me=remember_me)})


@jwt_required
def me_view(request):
    return JsonResponse(request.account.to_dict())


@csrf_exempt
@jwt_required
def update_avatar_view(request):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    body = parse_json_body(request)
    avatar = str(body.get("avatar", "")).strip()[:255]
    acc = request.account
    acc.avatar = avatar
    acc.save(update_fields=["avatar"])
    return JsonResponse({"user": acc.to_dict()})
