import time
import uuid
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from apps.accounts.auth import create_token, jwt_required, parse_json_body

QR_TTL_SECONDS = 120
_qr_sessions: dict[str, dict] = {}


def _prune_expired():
    now = time.time()
    expired = [k for k, v in _qr_sessions.items() if now - v["created_at"] > QR_TTL_SECONDS + 30]
    for k in expired:
        _qr_sessions.pop(k, None)


def _get_session(qr_id: str) -> dict | None:
    _prune_expired()
    s = _qr_sessions.get(qr_id)
    if not s:
        return None
    if time.time() - s["created_at"] > QR_TTL_SECONDS and s["status"] in ("pending", "scanned"):
        s["status"] = "expired"
    return s


@csrf_exempt
def qr_create_view(request):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    body = parse_json_body(request)
    qr_id = uuid.uuid4().hex[:16]
    _qr_sessions[qr_id] = {
        "status": "pending",
        "remember_me": bool(body.get("remember_me", False)),
        "created_at": time.time(),
        "user": None,
        "token": None,
    }
    return JsonResponse({"qr_id": qr_id, "expires_in": QR_TTL_SECONDS})


def qr_status_view(request, qr_id: str):
    s = _get_session(qr_id)
    if not s:
        return JsonResponse({"status": "expired"})
    if s["status"] == "confirmed":
        data = {"status": "confirmed", "user": s["user"], "token": s["token"]}
        _qr_sessions.pop(qr_id, None)
        return JsonResponse(data)
    return JsonResponse({"status": s["status"]})


@csrf_exempt
@jwt_required
def qr_confirm_view(request, qr_id: str):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    s = _get_session(qr_id)
    if not s or s["status"] == "expired":
        return JsonResponse({"detail": "二维码已过期，请刷新后重试"}, status=400)
    acc = request.account
    s["status"] = "confirmed"
    s["user"] = acc.to_dict()
    s["token"] = create_token(acc.id, acc.username, remember_me=s["remember_me"])
    return JsonResponse({"ok": True})


@csrf_exempt
def qr_cancel_view(request, qr_id: str):
    if request.method != "POST":
        return JsonResponse({"detail": "Method not allowed"}, status=405)
    s = _get_session(qr_id)
    if s and s["status"] in ("pending", "scanned"):
        s["status"] = "cancelled"
    return JsonResponse({"ok": True})


def qr_mobile_page_view(request, qr_id: str):
    s = _get_session(qr_id)
    if s and s["status"] == "pending":
        s["status"] = "scanned"
    expired = (not s) or (s["status"] == "expired")
    html = f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1" />
<title>AjouWeChat 扫码登录确认</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Microsoft YaHei", sans-serif; background: #f5f5f5; color: #191919; min-height: 100vh; display: flex; align-items: center; justify-content: center; padding: 20px; }}
  .card {{ width: 100%; max-width: 360px; background: #fff; border-radius: 14px; padding: 28px 22px; box-shadow: 0 8px 28px rgba(0,0,0,0.08); text-align: center; }}
  .logo {{ font-size: 22px; font-weight: 700; color: #07c160; margin-bottom: 6px; }}
  .sub {{ font-size: 13px; color: #888; margin-bottom: 22px; }}
  .avatar {{ width: 64px; height: 64px; border-radius: 10px; background: #4c8bf5; color: #fff; font-size: 26px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; overflow: hidden; margin-bottom: 10px; }}
  .avatar img {{ width: 100%; height: 100%; object-fit: cover; }}
  .name {{ font-size: 17px; font-weight: 600; margin-bottom: 4px; }}
  .uid {{ font-size: 12px; color: #888; margin-bottom: 22px; }}
  input {{ width: 100%; padding: 11px 12px; border: 1px solid #ddd; border-radius: 8px; font-size: 15px; margin-bottom: 12px; }}
  .btn {{ width: 100%; padding: 12px; border: none; border-radius: 8px; font-size: 15px; font-weight: 600; cursor: pointer; margin-bottom: 10px; }}
  .btn-green {{ background: #07c160; color: #fff; }}
  .btn-ghost {{ background: #f0f0f0; color: #333; }}
  .btn-link {{ background: transparent; color: #576b95; font-size: 13px; font-weight: 400; }}
  .err {{ color: #fa5151; font-size: 13px; margin-bottom: 10px; }}
  .done {{ color: #07c160; font-size: 16px; font-weight: 600; padding: 20px 0; }}
</style>
</head>
<body>
  <div class="card">
    <div class="logo">AjouWeChat</div>
    <div class="sub">Windows 电脑端登录确认</div>
    <div id="content"></div>
  </div>
<script>
const QR_ID = "{qr_id}";
const EXPIRED = {str(expired).lower()};
const STORE_KEY = "ajou_mobile_auth_v1";
const el = document.getElementById("content");

function getSaved() {{
  try {{ return JSON.parse(localStorage.getItem(STORE_KEY) || "null"); }} catch {{ return null; }}
}}

function renderExpired() {{
  el.innerHTML = '<div class="err">二维码已过期，请在电脑端点击「刷新二维码」后重新扫描。</div>';
}}

function renderDone(msg) {{
  el.innerHTML = '<div class="done">' + msg + '</div><div class="sub">您可以关闭此页面了</div>';
}}

function renderLoginForm(errMsg) {{
  el.innerHTML = `
    <div class="sub" style="margin-bottom:14px">首次扫码请验证您的 AjouWeChat 账号（验证后手机将记住登录，下次扫码直接一键确认）</div>
    <input id="u" placeholder="账号" autocomplete="username" />
    <input id="p" type="password" placeholder="密码" autocomplete="current-password" />
    ${{errMsg ? '<div class="err">' + errMsg + '</div>' : ''}}
    <button class="btn btn-green" onclick="doMobileLogin()">验证并登录</button>
  `;
}}

function renderConfirm(saved) {{
  const u = saved.user;
  const avatarHtml = u.avatar ? `<img src="${{u.avatar}}" />` : (u.nickname || '?').slice(0, 1).toUpperCase();
  el.innerHTML = `
    <div class="avatar">${{avatarHtml}}</div>
    <div class="name">${{u.nickname}}</div>
    <div class="uid">@${{u.username}} · ID: ${{u.id}}</div>
    <div id="cerr" class="err"></div>
    <button class="btn btn-green" onclick="doConfirm()">确认登录 AjouWeChat 电脑端</button>
    <button class="btn btn-ghost" onclick="doCancel()">取消登录</button>
    <button class="btn btn-link" onclick="switchAccount()">切换其他账号</button>
  `;
}}

async function doMobileLogin() {{
  const username = document.getElementById("u").value.trim();
  const password = document.getElementById("p").value;
  if (!username || !password) return renderLoginForm("请输入账号和密码");
  try {{
    const res = await fetch("/api/auth/login", {{
      method: "POST",
      headers: {{ "Content-Type": "application/json" }},
      body: JSON.stringify({{ username, password, remember_me: true }})
    }});
    const data = await res.json();
    if (!res.ok) return renderLoginForm(data.detail || "账号或密码错误");
    localStorage.setItem(STORE_KEY, JSON.stringify({{ token: data.token, user: data.user }}));
    renderConfirm(data);
  }} catch (e) {{
    renderLoginForm("网络错误：" + e.message);
  }}
}}

async function doConfirm() {{
  const saved = getSaved();
  if (!saved) return renderLoginForm("");
  try {{
    const res = await fetch("/api/auth/qr/confirm/" + QR_ID, {{
      method: "POST",
      headers: {{ "Authorization": "Bearer " + saved.token }}
    }});
    const data = await res.json();
    if (res.status === 401) {{
      localStorage.removeItem(STORE_KEY);
      return renderLoginForm("手机登录态已失效，请重新验证");
    }}
    if (!res.ok) {{
      document.getElementById("cerr").textContent = data.detail || "确认失败";
      return;
    }}
    renderDone("✓ 已确认登录电脑端");
  }} catch (e) {{
    document.getElementById("cerr").textContent = "网络错误：" + e.message;
  }}
}}

async function doCancel() {{
  await fetch("/api/auth/qr/cancel/" + QR_ID, {{ method: "POST" }}).catch(() => {{}});
  renderDone("已取消本次登录");
}}

function switchAccount() {{
  localStorage.removeItem(STORE_KEY);
  renderLoginForm("");
}}

if (EXPIRED) {{
  renderExpired();
}} else {{
  const saved = getSaved();
  if (saved && saved.token && saved.user) renderConfirm(saved);
  else renderLoginForm("");
}}
</script>
</body>
</html>"""
    return HttpResponse(html, content_type="text/html; charset=utf-8")
