@echo off
echo [FantasyCube] Starting backend...
start "" /B python "D:\FantasyCube\app\server.py"
timeout /t 5 /nobreak >nul
echo [FantasyCube] Starting Cloudflare Tunnel...
start "" /B cloudflared --config "%USERPROFILE%\.cloudflared\config.yml" --protocol http2 tunnel run 033ea5ae-5017-4685-8631-52a08a3519de
echo [FantasyCube] All services started.
