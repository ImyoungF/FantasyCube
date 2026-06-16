@echo off
echo [FantasyCube] Stopping services...
taskkill /f /im python.exe /fi "WINDOWTITLE eq FantasyCube*" 2>nul
taskkill /f /im cloudflared.exe 2>nul
echo [FantasyCube] All services stopped.
