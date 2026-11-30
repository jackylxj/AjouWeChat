@echo off
chcp 65001 >nul
:: Check administrator privileges and auto-elevate if needed
net session >nul 2>&1
if %errorLevel% neq 0 (
    echo 正在请求管理员权限以配置 Windows 防火墙...
    powershell -Command "Start-Process '%~f0' -Verb RunAs"
    exit /b
)

echo ==================================================
echo   WeChatLite 防火墙端口一键放行 (TCP 8000 / UDP 37020)
echo ==================================================

netsh advfirewall firewall delete rule name="WeChatLite Server TCP 8000" >nul 2>&1
netsh advfirewall firewall delete rule name="WeChatLite UDP Discovery 37020" >nul 2>&1

netsh advfirewall firewall add rule name="WeChatLite Server TCP 8000" dir=in action=allow protocol=TCP localport=8000 profile=any
netsh advfirewall firewall add rule name="WeChatLite UDP Discovery 37020" dir=in action=allow protocol=UDP localport=37020 profile=any

echo.
echo [完成] 已放行 TCP 8000 (Django/WebSocket) 和 UDP 37020 (局域网发现)！
echo.
echo 本机当前局域网 IPv4 地址（供其他电脑在客户端登录框填写 http://IP:8000）：
ipconfig | findstr /i "IPv4"
echo.
pause
