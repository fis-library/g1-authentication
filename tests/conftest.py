import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from rest_framework.test import APIClient

from accounts.keys import get_signing_key
from accounts.tokens import create_access_token

API = "/api/v1/authentication"


def new_pem(bits=2048):
    """Una clave privada nueva, solo en memoria."""
    return rsa.generate_private_key(public_exponent=65537, key_size=bits).private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()


@pytest.fixture(scope="session")
def session_pem():
    return new_pem()


@pytest.fixture(autouse=True)
def jwt_key(settings, session_pem):
    """Los tests firman con su propia clave: ni la real ni la de .dev/."""
    settings.JWT_PRIVATE_KEY = session_pem
    get_signing_key.cache_clear()
    yield
    get_signing_key.cache_clear()


@pytest.fixture(autouse=True)
def fast_passwords(settings):
    """El cifrado real tarda a propósito casi un segundo; en los tests sobra."""
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]


@pytest.fixture
def anon():
    """Cliente sin token."""
    return APIClient()


@pytest.fixture
def client():
    """Cliente con el JWT de un usuario."""
    c = APIClient()
    token = create_access_token("675f1a2b3c4d5e6f7a8b9c0d", "ana_lectora", ["user"])
    c.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
    return c


@pytest.fixture
def api():
    return API
