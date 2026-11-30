@echo off
cd /d "%~dp0server_django"
echo Starting WeChatLite Django + Channels (Daphne ASGI) Server on http://0.0.0.0:8000 ...
python -m daphne -b 0.0.0.0 -p 8000 config.asgi:application
pause
