"""De dónde sale la clave privada y qué pasa si falta o está mal."""
import os
import subprocess
import sys

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.conf import settings as django_settings
from django.core.exceptions import ImproperlyConfigured

from accounts.keys import get_signing_key
from tests.conftest import new_pem


def load(settings, pem):
    settings.JWT_PRIVATE_KEY = pem
    get_signing_key.cache_clear()
    return get_signing_key()


def test_el_kid_depende_solo_de_la_clave(settings):
    pem = new_pem()
    assert load(settings, pem).kid == load(settings, pem).kid
    assert load(settings, pem).kid != load(settings, new_pem()).kid


def test_en_local_se_crea_una_vez_y_se_reutiliza(settings, tmp_path):
    settings.JWT_DEV_KEY_FILE = tmp_path / ".dev" / "jwt.pem"
    first = load(settings, "").kid
    assert settings.JWT_DEV_KEY_FILE.exists()
    assert load(settings, "").kid == first


def test_clave_mal_formada_no_aparece_en_el_error(settings):
    with pytest.raises(ImproperlyConfigured) as error:
        load(settings, "esto-no-es-una-clave")
    assert "esto-no-es" not in str(error.value)


def test_solo_rsa_de_2048_o_mas(settings):
    ec_pem = ec.generate_private_key(ec.SECP256R1()).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    for pem in (ec_pem, new_pem(bits=1024)):
        with pytest.raises(ImproperlyConfigured, match="2048"):
            load(settings, pem)


def run_command(**env):
    # En otro proceso, porque settings.py lee el entorno al importarse.
    return subprocess.run(
        [sys.executable, "manage.py", "ensure_jwt_key"], cwd=django_settings.BASE_DIR,
        env={**os.environ, "ENV": "prod", "DJANGO_SECRET_KEY": "x", "MONGODB_URI": "mongodb://localhost/x", **env},
        capture_output=True, text=True, encoding="utf-8", errors="replace", check=False,
    )


def test_produccion_no_arranca_sin_clave():
    res = run_command(AUTH_JWT_PRIVATE_KEY="")
    assert res.returncode != 0
    assert "AUTH_JWT_PRIVATE_KEY es obligatoria" in res.stderr


def test_produccion_lee_la_clave_en_una_sola_linea():
    pem = new_pem()
    res = run_command(AUTH_JWT_PRIVATE_KEY=pem.replace("\n", "\\n"))
    assert res.returncode == 0, res.stderr
    assert "kid" in res.stdout
    assert "PRIVATE" not in res.stdout + res.stderr
