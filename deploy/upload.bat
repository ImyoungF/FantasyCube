@echo off
echo === FantasyCube ?????? ===
echo.
echo ?? app ??...
cd /d D:\FantasyCube
tar -czf deploy\fantasycube-app.tar.gz --exclude=__pycache__ --exclude=build --exclude=dist --exclude=*.db app\
echo.
echo ???: deploy\fantasycube-app.tar.gz
echo.
echo === ?????? ===
echo ??1 - SCP (?? YOUR_SERVER_IP):
echo   scp deploy\fantasycube-app.tar.gz deploy\deploy.sh root@YOUR_SERVER_IP:/root/
echo.
echo ??2 - ????: ????????????? /root/
echo.
echo === ?????? ===
echo   ssh root@YOUR_SERVER_IP
echo   cd /root
echo   tar -xzf fantasycube-app.tar.gz
echo   mv app/* /opt/fantasycube/
echo   chmod +x deploy.sh
echo   sudo ./deploy.sh
echo.
pause
