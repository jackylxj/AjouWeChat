@echo off
chcp 65001 >nul
echo ==========================================================
echo   WeChatLite 公网穿透 (-> 127.0.0.1:8000)
echo   请先确保 start_server.bat 已启动！
echo   启动后把下面出现的 https://... 地址发给组员即可
echo ==========================================================
echo.
"%~dp0tools\cloudflared.exe" tunnel --url http://127.0.0.1:8000
if %errorlevel% neq 0 (
    echo.
    echo [提示] Cloudflare 临时隧道限流或不可用，正在自动切换到 Serveo 公网隧道...
    ssh -T -o StrictHostKeyChecking=no -o ServerAliveInterval=30 -R 80:127.0.0.1:8000 serveo.net
)
pause
