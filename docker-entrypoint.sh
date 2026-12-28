#!/bin/sh

# Si algo falla (por ejemplo, migrate), el contenedor se para
set -e

python manage.py ensure_jwt_key
python manage.py migrate --noinput

# Con hilos, unos cuantos logins a la vez (cifrar la contraseña es lento) no dejan sin respuesta a /health
exec gunicorn config.wsgi:application \
     --bind 0.0.0.0:8000 --workers 2 --threads 4 --access-logfile -
