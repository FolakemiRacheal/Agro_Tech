#!/usr/bin/env bash

set -e

DJANGO_ENV=${DJANGO_ENV:-production}

echo "Starting container entrypoint for environment: $DJANGO_ENV"

if [ "$1" != 'celery' ] && [ "$1" != 'flower' ] && [ "$1" != 'run_celery' ] && [ "$1" != 'run_flower' ]; then
    echo "Creating migration files..."
    python manage.py makemigrations --noinput

    echo "Running database migrations..."
    python manage.py migrate --noinput

    echo "Collecting static files..."
    python manage.py collectstatic --noinput
fi

if [ "$1" = 'start_uwsgi' ]; then
    echo "Starting uWSGI production application server..."
    exec uwsgi --ini /app/docker/uwsgi.ini
elif [ "$1" = 'celery' ]; then
    echo "Starting Celery worker process..."
    exec celery -A app worker --loglevel=info
elif [ "$1" = 'flower' ]; then
    echo "Starting Flower monitoring dashboard..."
    exec celery -A app flower --port=5555
elif [ "$1" = 'run_celery' ]; then
    echo "Starting Celery worker process..."
    exec celery -A app worker --loglevel=info
elif [ "$1" = 'run_flower' ]; then
    echo "Starting Flower monitoring dashboard..."
    exec celery -A app flower --port=5555
elif [ "$1" = 'start_dev' ]; then
    echo "Starting Django development server..."
    exec python manage.py runserver 0.0.0.0:${PORT:-8000}
else

    exec "$@"
fi
