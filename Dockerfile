# FantasyCube PDF Toolbox - Dockerfile
FROM python:3.12-slim

# Install system deps for PDF processing
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1-mesa-glx libglib2.0-0 tesseract-ocr tesseract-ocr-chi-sim \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements first for caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy app code
COPY . .

# Build frontend (React)
WORKDIR /app/../pdf-toolbox-pro
COPY ../pdf-toolbox-pro/package.json ../pdf-toolbox-pro/package-lock.json ./
RUN npm install && npm run build
RUN mkdir -p /app/static && cp -r dist/* /app/static/

WORKDIR /app

EXPOSE 8082
ENV PORT=8082
ENV FANTASYCUBE_MODE=server

CMD ["python", "server.py"]
