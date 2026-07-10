FROM node:22-bookworm-slim AS frontend
WORKDIR /frontend
COPY pdf-toolbox-pro/package.json pdf-toolbox-pro/package-lock.json ./
RUN npm ci --ignore-scripts
COPY pdf-toolbox-pro/ ./
RUN npm run lint && npm run build

FROM python:3.12-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PORT=8082 \
    FANTASYCUBE_MODE=server \
    FANTASYCUBE_HOST=0.0.0.0 \
    FANTASYCUBE_REQUIRE_AUTH=1 \
    FANTASYCUBE_DATA_DIR=/data \
    FANTASYCUBE_JOB_ROOT=/data/jobs \
    FANTASYCUBE_JOB_STORAGE_LIMIT_MB=4096 \
    FANTASYCUBE_JOB_STORAGE_LIMIT_MB_PER_OWNER=1024 \
    FANTASYCUBE_MAX_PENDING_JOBS_PER_OWNER=10 \
    FANTASYCUBE_JOB_MIN_FREE_MB=512

RUN sed -i "s|deb.debian.org|mirrors.ustc.edu.cn|g" /etc/apt/sources.list.d/debian.sources 2>/dev/null || sed -i "s|deb.debian.org|mirrors.ustc.edu.cn|g" /etc/apt/sources.list; apt-get update && apt-get install -y --no-install-recommends \
      curl \
      ghostscript \
      qpdf \
      tesseract-ocr \
      tesseract-ocr-chi-sim \
      libreoffice-core \
      libreoffice-writer \
      libreoffice-calc \
      libreoffice-impress \
      fonts-noto-cjk \
      libgl1 \
      libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY app/requirements.txt app/requirements.lock.txt /tmp/
RUN python -m pip install --upgrade pip \
    && python -m pip install -r /tmp/requirements.lock.txt \
    && rm /tmp/requirements.txt /tmp/requirements.lock.txt

COPY app/ /app/
COPY --from=frontend /frontend/dist/ /app/static/

RUN groupadd --system fantasycube \
    && useradd --system --gid fantasycube --home-dir /app --shell /usr/sbin/nologin fantasycube \
    && mkdir -p /data/jobs \
    && chmod 0700 /data /data/jobs \
    && chown -R fantasycube:fantasycube /app /data

USER fantasycube
EXPOSE 8082
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl --fail --silent http://127.0.0.1:8082/health >/dev/null || exit 1

# Secrets are intentionally not baked into the image. Supply a random API token.
# For a public HTTPS deployment also set FANTASYCUBE_PUBLIC_MODE=1, a random
# FANTASYCUBE_SESSION_SECRET (32+ chars), and FANTASYCUBE_SESSION_COOKIE_SECURE=1.
CMD ["python", "server.py"]