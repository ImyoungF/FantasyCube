#!/usr/bin/env bash
# Secure single-host deployment for Ubuntu 22.04+ / Debian 12+.
set -Eeuo pipefail
umask 077

if [[ ${EUID} -ne 0 ]]; then
  echo "Run this script as root." >&2
  exit 1
fi

DOMAIN=${DOMAIN:-}
EMAIL=${EMAIL:-}
ALLOW_HTTP=${ALLOW_HTTP:-0}
APP_DIR=${APP_DIR:-/opt/fantasycube}
DATA_DIR=${DATA_DIR:-/var/lib/fantasycube}
PORT=${PORT:-8082}
SOURCE_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)

if [[ -z ${DOMAIN} || ${DOMAIN} == "your-domain.example.com" ]]; then
  echo "Set DOMAIN to the real public hostname, for example: DOMAIN=pdf.example.com" >&2
  exit 1
fi
if [[ -z ${EMAIL} && ${ALLOW_HTTP} != "1" ]]; then
  echo "Set EMAIL for automatic TLS, or explicitly set ALLOW_HTTP=1 for an insecure HTTP-only deployment." >&2
  exit 1
fi
if [[ ! -f ${SOURCE_DIR}/app/server.py || ! -f ${SOURCE_DIR}/app/requirements.txt ]]; then
  echo "Run deploy.sh from an extracted FantasyCube source package." >&2
  exit 1
fi

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  python3 python3-venv python3-pip rsync openssl apache2-utils \
  nginx certbot python3-certbot-nginx \
  ghostscript qpdf tesseract-ocr tesseract-ocr-chi-sim \
  libreoffice-core libreoffice-writer libreoffice-calc libreoffice-impress fonts-noto-cjk

install -d -m 0755 "${APP_DIR}" "${APP_DIR}/app"
install -d -o www-data -g www-data -m 0700 "${DATA_DIR}" "${DATA_DIR}/jobs"
rsync -a --delete \
  --exclude='.venv' --exclude='__pycache__' --exclude='*.pyc' --exclude='*.db' \
  "${SOURCE_DIR}/app/" "${APP_DIR}/app/"
python3 -m venv "${APP_DIR}/.venv"
"${APP_DIR}/.venv/bin/python" -m pip install --upgrade pip
"${APP_DIR}/.venv/bin/python" -m pip install -r "${APP_DIR}/app/requirements.lock.txt"
chown -R root:root "${APP_DIR}"
chmod -R o-w "${APP_DIR}"

API_TOKEN=$(openssl rand -hex 32)
BASIC_USER=${BASIC_USER:-fantasycube}
BASIC_PASSWORD=$(openssl rand -hex 16)
htpasswd -bcm /etc/nginx/.fantasycube.htpasswd "${BASIC_USER}" "${BASIC_PASSWORD}" >/dev/null
chmod 0640 /etc/nginx/.fantasycube.htpasswd
chown root:www-data /etc/nginx/.fantasycube.htpasswd

cat > /etc/fantasycube.env <<EOF
PORT=${PORT}
FANTASYCUBE_MODE=server
FANTASYCUBE_HOST=127.0.0.1
FANTASYCUBE_REQUIRE_AUTH=1
FANTASYCUBE_API_TOKEN=${API_TOKEN}
FANTASYCUBE_ADMIN_TOKEN=${API_TOKEN}
FANTASYCUBE_TRUST_PROXY=1
FANTASYCUBE_ORIGINS=https://${DOMAIN},http://${DOMAIN}
FANTASYCUBE_DATA_DIR=${DATA_DIR}
FANTASYCUBE_JOB_ROOT=${DATA_DIR}/jobs
FANTASYCUBE_JOB_STORAGE_LIMIT_MB=${JOB_STORAGE_LIMIT_MB:-4096}
FANTASYCUBE_JOB_MIN_FREE_MB=${JOB_MIN_FREE_MB:-512}
FANTASYCUBE_MAX_PENDING_JOBS=${MAX_PENDING_JOBS:-100}
EOF
chmod 0600 /etc/fantasycube.env

cat > /etc/systemd/system/fantasycube.service <<EOF
[Unit]
Description=FantasyCube PDF Toolbox
After=network.target

[Service]
Type=simple
User=www-data
Group=www-data
WorkingDirectory=${APP_DIR}/app
EnvironmentFile=/etc/fantasycube.env
ExecStart=${APP_DIR}/.venv/bin/python ${APP_DIR}/app/server.py
Restart=on-failure
RestartSec=5
TimeoutStopSec=20
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=${DATA_DIR}
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6

[Install]
WantedBy=multi-user.target
EOF

cat > /etc/nginx/sites-available/fantasycube <<EOF
server {
    listen 80;
    listen [::]:80;
    server_name ${DOMAIN};

    client_max_body_size 210M;
    auth_basic "FantasyCube";
    auth_basic_user_file /etc/nginx/.fantasycube.htpasswd;

    location / {
        proxy_pass http://127.0.0.1:${PORT};
        proxy_http_version 1.1;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
        proxy_set_header Authorization "Bearer ${API_TOKEN}";
        proxy_read_timeout 1800s;
        proxy_send_timeout 1800s;
        proxy_connect_timeout 15s;
    }
}
EOF
ln -sfn /etc/nginx/sites-available/fantasycube /etc/nginx/sites-enabled/fantasycube
rm -f /etc/nginx/sites-enabled/default
nginx -t

systemctl daemon-reload
systemctl enable --now fantasycube
systemctl reload nginx

if [[ -n ${EMAIL} ]]; then
  certbot --nginx --non-interactive --agree-tos --redirect \
    --email "${EMAIL}" -d "${DOMAIN}"
else
  echo "WARNING: HTTP-only mode exposes Basic Auth credentials in transit." >&2
fi

CREDENTIAL_FILE=/root/fantasycube-credentials.txt
cat > "${CREDENTIAL_FILE}" <<EOF
URL: $([[ -n ${EMAIL} ]] && echo https || echo http)://${DOMAIN}
Username: ${BASIC_USER}
Password: ${BASIC_PASSWORD}
Generated: $(date -u +%FT%TZ)
EOF
chmod 0600 "${CREDENTIAL_FILE}"

curl --fail --silent http://127.0.0.1:${PORT}/health >/dev/null
printf 'FantasyCube is running. Login credentials were written to %s (mode 0600).\n' "${CREDENTIAL_FILE}"
