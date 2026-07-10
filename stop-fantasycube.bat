@echo off
setlocal EnableExtensions
cd /d "%~dp0"
set "PID_FILE=%CD%\fantasycube.pid"

if not exist "%PID_FILE%" (
  echo [FantasyCube] No PID file found; nothing to stop.
  exit /b 0
)
for /f "usebackq delims=" %%P in ("%PID_FILE%") do set "FC_PID=%%P"
if not defined FC_PID (
  del /q "%PID_FILE%" >nul 2>&1
  echo [FantasyCube] Invalid PID file removed.
  exit /b 1
)

powershell -NoProfile -Command "$p=Get-CimInstance Win32_Process -Filter ('ProcessId=' + $env:FC_PID) -ErrorAction SilentlyContinue; if(-not $p){exit 2}; if($p.CommandLine -notmatch 'app[\\/]server\.py'){exit 3}; Stop-Process -Id ([int]$env:FC_PID) -Force -ErrorAction Stop"
set "RC=%ERRORLEVEL%"
if "%RC%"=="2" (
  del /q "%PID_FILE%" >nul 2>&1
  echo [FantasyCube] Process was already stopped.
  exit /b 0
)
if not "%RC%"=="0" (
  echo [FantasyCube] Refused to stop PID %FC_PID% because it is not the FantasyCube server.
  exit /b 1
)

del /q "%PID_FILE%" >nul 2>&1
echo [FantasyCube] Stopped PID %FC_PID%.
exit /b 0
