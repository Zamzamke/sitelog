#!/bin/sh
# Runs the whole app in one container: Celery (worker + scheduler) in the background, Gunicorn in front.
# They share one disk, so photos and voice notes saved by the worker can be served by the web process.
set -e
celery -A config worker --beat --loglevel info --concurrency 2 --schedule /tmp/celerybeat-schedule &
exec gunicorn config.wsgi --bind "0.0.0.0:${PORT:-8000}" --workers 2 --timeout 120 --access-logfile -
