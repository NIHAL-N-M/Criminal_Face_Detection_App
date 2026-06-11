#!/bin/sh
set -e

# Run migrations
python manage.py migrate --noinput || true

# Collect static files
python manage.py collectstatic --noinput || true

# Start Gunicorn
exec gunicorn project28.wsgi:application --bind 0.0.0.0:${PORT:-8000} --workers 3

