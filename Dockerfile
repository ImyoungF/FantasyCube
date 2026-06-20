# syntax=docker/dockerfile:1.7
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
    FANTASYCUBE_DATA_DIR=/data

RUN apt-get update && apt-get install -y --no-install-recommends \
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
    && mkdir -p /data \
    && chown -R fantasycube:fantasycube /app /data

USER fantasycube
EXPOSE 8082
VOLUME ["/data"]
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD curl --fail --silent http://127.0.0.1:8082/health >/dev/null || exit 1

# A token is intentionally not baked into the image. Supply a random value of
# at least 24 characters with -e FANTASYCUBE_API_TOKEN=... when starting it.
CMD ["python", "server.py"]
