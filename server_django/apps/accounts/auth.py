import hashlib
import json
import os
from datetime import datetime, timedelta, timezone
from functools import wraps
import jwt
from django.conf import settings
from django.http import JsonResponse
from apps.accounts.models import Account


def hash_password(password: str) -> str:
    salt = os.urandom(16).hex()
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        salt, hex_hash = stored.split("$", 1)
    except ValueError:
        return False
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 100_000)
    return dk.hex() == hex_hash


def create_token(user_id: int, username: str, remember_me: bool = False) -> str:
    delta = timedelta(days=30) if remember_me else timedelta(hours=settings.JWT_EXPIRE_HOURS)
    payload = {
        "sub": str(user_id),
        "username": username,
        "exp": datetime.now(timezone.utc) + delta,
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except jwt.PyJWTError:
        return None


def parse_json_body(request) -> dict:
    try:
        return json.loads(request.body.decode("utf-8") or "{}")
    except Exception:
        return {}


def jwt_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return JsonResponse({"detail": "Missing Authorization token"}, status=401)
        claims = decode_token(auth_header[7:].strip())
        if not claims:
            return JsonResponse({"detail": "Invalid or expired token"}, status=401)
        account = Account.objects.filter(id=int(claims["sub"])).first()
        if not account:
            return JsonResponse({"detail": "User not found"}, status=401)
        request.account = account
        return view_func(request, *args, **kwargs)

    return wrapper
