#!/bin/bash
# ============================================
# FantasyCube ??????????
# ??: Ubuntu 20.04+ / Debian 11+
# ??: chmod +x deploy.sh && sudo ./deploy.sh
# ============================================
set -e

APP_DIR="/opt/fantasycube"
DOMAIN="your-domain.example.com"
PORT=8082

echo "=== FantasyCube ???? ==="

# 1. ???? + ????
echo "[1/6] ??????..."
apt update -y
apt install -y python3 python3-pip python3-venv tesseract-ocr tesseract-ocr-chi-sim tesseract-ocr-chi-tra nginx certbot python3-certbot-nginx

# 2. ??????
echo "[2/6] ??????..."
mkdir -p $APP_DIR
# ?????? app/ ?????? /opt/fantasycube/

# 3. ?? Python ??
echo "[3/6] ?? Python ??..."
if [ -f "$APP_DIR/requirements.txt" ]; then
    pip3 install -r $APP_DIR/requirements.txt --break-system-packages
else
    echo "??? app/ ??????? $APP_DIR/"
    echo "??????: pip3 install -r $APP_DIR/requirements.txt"
fi

# 4. ?? systemd ??
echo "[4/6] ?? systemd ????..."
cat > /etc/systemd/system/fantasycube.service << 'SERVICEEOF'
[Unit]
Description=FantasyCube PDF Toolbox
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/fantasycube
Environment="PORT=8082"
Environment="TESSDATA_PREFIX=/usr/share/tesseract-ocr/5/tessdata"
ExecStart=/usr/bin/python3 /opt/fantasycube/server.py
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
SERVICEEOF

systemctl daemon-reload
systemctl enable fantasycube

# 5. ?? Nginx ????
echo "[5/6] ?? Nginx..."
cat > /etc/nginx/sites-available/fantasycube << NGINXEOF
server {
    listen 80;
    server_name $DOMAIN www.$DOMAIN;

    client_max_body_size 100M;

    location / {
        proxy_pass http://127.0.0.1:$PORT;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_read_timeout 300s;
        proxy_connect_timeout 75s;
    }
}
NGINXEOF

ln -sf /etc/nginx/sites-available/fantasycube /etc/nginx/sites-enabled/
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx

# 6. ????
echo "[6/6] ????..."
systemctl start fantasycube
sleep 3
systemctl status fantasycube --no-pager

echo ""
echo "========================================"
echo "  ?????"
echo "  ????: systemctl status fantasycube"
echo "  ????: journalctl -u fantasycube -f"
echo "  ????: http://$DOMAIN"
echo "========================================"
echo ""
echo "???: ?? SSL ??"
echo "  sudo certbot --nginx -d $DOMAIN -d www.$DOMAIN"
