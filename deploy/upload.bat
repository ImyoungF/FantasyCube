@echo off
setlocal EnableExtensions
cd /d "%~dp0\.."

echo === FantasyCube deployment package ===
set "ARCHIVE=%CD%\deploy\fantasycube-app.tar.gz"
if exist "%ARCHIVE%" del /q "%ARCHIVE%"

tar -czf "%ARCHIVE%" ^
  --exclude=.git ^
  --exclude=.venv ^
  --exclude=node_modules ^
  --exclude=.pytest_cache ^
  --exclude=.ruff_cache ^
  --exclude=__pycache__ ^
  --exclude=*.db ^
  --exclude=fantasycube.pid ^
  app pdf-toolbox-pro deploy README.md SECURITY.md LICENSE Dockerfile
if errorlevel 1 (
  echo Failed to create the archive.
  exit /b 1
)

echo Created: %ARCHIVE%
echo Upload both deploy\fantasycube-app.tar.gz and deploy\deploy.sh to the server.
echo Then extract the archive and run: sudo DOMAIN=your-domain.example.com ./deploy\deploy.sh
exit /b 0
