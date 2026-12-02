# KariyerAI canlı imajı: derlenmiş arayüz + API tek süreçte, tek adreste (cookie aynı origin'de).
# Derleme: docker build -t kariyerai .
# Çalıştırma: docker run -p 8000:8000 -v kariyerai-data:/app/backend/data \
#   -e JWT_SECRET=... -e COOKIE_SECURE=true ... kariyerai   (ayrıntı: docs/CANLIYA-ALMA.md)

FROM node:24-slim AS frontend
WORKDIR /app/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim AS runtime
RUN pip install --no-cache-dir uv==0.11.32
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app/backend
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --locked --no-dev --no-install-project
COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY backend/app ./app
COPY --from=frontend /app/frontend/dist /app/frontend/dist

# DB ve yüklenen CV'ler /app/backend/data altında; kalıcı veri için oraya disk bağlanmalı.
# Giriş sayacı istemci IP'sine göre çalışır; X-Forwarded-For yalnızca barındırmanın iç ağındaki
# proxy'den kabul edilir, böylece dışarıdan sahte başlıkla sayaç atlatılamaz.
ENV DATABASE_URL=sqlite:///./data/kariyerai.db \
    UPLOAD_DIR=./data/uploads \
    FRONTEND_DIST_DIR=/app/frontend/dist \
    COOKIE_SECURE=true \
    PORT=8000 \
    FORWARDED_ALLOW_IPS="127.0.0.1,10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7"

EXPOSE 8000

# Hesap kurulumu hatası (ör. kısa şifre) sunucuyu durdurmaz: neden loglarda görünür ve
# ayar düzeltilip yeniden başlatılınca kurulum tamamlanır.
# Tek worker: LLM eşzamanlılık sınırı ve giriş sayacı süreç içi bellekte tutulur.
CMD ["sh", "-c", "mkdir -p data/uploads && alembic upgrade head && { python -m app.cli bootstrap-admin; python -m app.cli bootstrap-demo; true; } && exec uvicorn app.main:app --host 0.0.0.0 --port \"$PORT\" --proxy-headers --workers 1"]
