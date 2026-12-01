#!/bin/sh
# Production entrypoint: migrate, seed missing users, optionally start Celery, then serve.
set -e
python manage.py migrate --noinput
python create_users.py

# Celery is optional: only start a worker when a Redis broker is configured.
if [ -n "$REDIS_URL" ]; then
  celery -A medical_billing worker --loglevel=info --concurrency=2 &
fi

exec gunicorn medical_billing.wsgi:application \
  --bind 0.0.0.0:${PORT:-8000} \
  --workers ${WEB_CONCURRENCY:-2} \
  --threads 2 \
  --timeout 120 \
  --access-logfile - \
  --error-logfile -
