# Patrologix Backend — Production Dockerfile
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

RUN apt-get update \
 && apt-get install -y --no-install-recommends curl \
 && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Remove dev-only scripts and local artifacts from the production image
RUN rm -rf /app/scripts /app/venv /app/venv2 /app/db.sqlite3 /app/.env \
    /app/debug_auth.py /app/test_api_login.py /app/test_api_login_urllib.py \
    /app/scratch_*.py /app/test_pg.py \
 && mkdir -p /app/logs \
 && sed -i 's/\r$//' /app/start.sh && chmod +x /app/start.sh

RUN DJANGO_ENV=build python manage.py collectstatic --noinput

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=10s --start-period=20s --retries=3 \
    CMD curl -f http://localhost:${PORT:-8000}/api/health/ || exit 1

CMD ["/app/start.sh"]
