@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "PID_FILE=%CD%\fantasycube.pid"
set "FANTASYCUBE_HOST=127.0.0.1"
set "FANTASYCUBE_REQUIRE_AUTH=0"

if exist "%PID_FILE%" (
  for /f "usebackq delims=" %%P in ("%PID_FILE%") do set "OLD_PID=%%P"
  powershell -NoProfile -Command "$p=Get-CimInstance Win32_Process -Filter ('ProcessId=' + $env:OLD_PID) -ErrorAction SilentlyContinue; if($p -and $p.CommandLine -match 'app[\\/]server\.py'){exit 0}else{exit 1}"
  if not errorlevel 1 (
    echo [FantasyCube] Already running. PID=%OLD_PID%
    exit /b 0
  )
  del /q "%PID_FILE%" >nul 2>&1
)

set "FC_ROOT=%CD%"
set "FC_PYTHON=python"
if exist "%CD%\.venv\Scripts\python.exe" set "FC_PYTHON=%CD%\.venv\Scripts\python.exe"
if exist "%CD%\app\.venv\Scripts\python.exe" set "FC_PYTHON=%CD%\app\.venv\Scripts\python.exe"

where "%FC_PYTHON%" >nul 2>&1
if errorlevel 1 if not exist "%FC_PYTHON%" (
  echo [FantasyCube] Python was not found.
  exit /b 1
)

for /f "usebackq delims=" %%P in (`powershell -NoProfile -Command "$p=Start-Process -FilePath $env:FC_PYTHON -ArgumentList @('app\server.py') -WorkingDirectory $env:FC_ROOT -PassThru -WindowStyle Hidden; $p.Id"`) do set "FC_PID=%%P"
if not defined FC_PID (
  echo [FantasyCube] Failed to start the backend.
  exit /b 1
)

>"%PID_FILE%" echo %FC_PID%
timeout /t 2 /nobreak >nul
powershell -NoProfile -Command "try{$r=Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 http://127.0.0.1:8082/health; if($r.StatusCode -eq 200){exit 0}}catch{}; exit 1"
if errorlevel 1 (
  echo [FantasyCube] Backend did not pass the health check. PID=%FC_PID%
  exit /b 1
)

echo [FantasyCube] Running locally at http://127.0.0.1:8082  PID=%FC_PID%
exit /b 0
