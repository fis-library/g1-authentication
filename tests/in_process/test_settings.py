import os
import subprocess
import sys

import pytest
from django.conf import settings


@pytest.mark.parametrize(("db_name", "uri", "expected"), [
    ("buks_otra", "mongodb://localhost:27017/buks_uri", "buks_otra"),
    ("", "mongodb://localhost:27017/buks_uri", "buks_uri"),
    ("", "mongodb://u:p@localhost:27017/?authSource=admin", "buks_authentication"),
])
def test_nombre_de_la_base(db_name, uri, expected):
    """MONGODB_DB_NAME manda; si falta, la base de la URI; si no, la del micro."""
    # En otro proceso, porque settings.py lee el entorno al importarse.
    res = subprocess.run(
        [sys.executable, "-c", "from config import settings; print(settings.DATABASES['default']['NAME'])"],
        cwd=settings.BASE_DIR, env={**os.environ, "MONGODB_DB_NAME": db_name, "MONGODB_URI": uri},
        capture_output=True, text=True, check=True,
    )
    assert res.stdout.strip() == expected


PROD = {"DJANGO_SECRET_KEY": "x", "MONGODB_URI": "mongodb://localhost/x", "AUTH_JWT_PRIVATE_KEY": "x"}


def allow_dummy_with(env):
    return subprocess.run(
        [sys.executable, "-c", "from config import settings; print(settings.ALLOW_DUMMY_TOKEN)"],
        cwd=settings.BASE_DIR, env={**os.environ, **PROD, "ENV": env},
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )


@pytest.mark.parametrize(("env", "expected"), [("local", "True"), ("ci", "True"), ("prod", "False")])
def test_el_dummy_solo_se_acepta_fuera_de_produccion(env, expected):
    res = allow_dummy_with(env)
    assert res.stdout.strip() == expected, res.stderr


@pytest.mark.parametrize("env", ["PROD", "production", "prod ", ""])
def test_un_env_desconocido_no_arranca(env):
    res = allow_dummy_with(env)
    assert res.returncode != 0
    assert "ENV tiene que ser local, ci o prod" in res.stderr
