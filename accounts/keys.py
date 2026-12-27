"""Clave RSA con la que Auth firma los tokens, y su parte pública para el JWKS.

- Con `AUTH_JWT_PRIVATE_KEY` se usa esa. Con ENV=prod es obligatoria (lo comprueba settings.py).
- Sin ella, en local, se crea una en `.dev/` la primera vez y se reutiliza después.
"""
import logging
import os
from dataclasses import dataclass
from functools import lru_cache

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from jwt.algorithms import RSAAlgorithm
from jwt.utils import base64url_encode

logger = logging.getLogger(__name__)

MIN_KEY_BITS = 2048


@dataclass(frozen=True)
class SigningKey:
    private_key: rsa.RSAPrivateKey
    public_key: rsa.RSAPublicKey
    kid: str  # Identifica la clave en la cabecera del token y en el JWKS.

    def jwk(self):
        """La clave pública en formato JWK. Solo lleva `n` y `e`: nada de la privada."""
        numbers = RSAAlgorithm.to_jwk(self.public_key, as_dict=True)
        return {"kty": "RSA", "use": "sig", "alg": "RS256", "kid": self.kid,
                "n": numbers["n"], "e": numbers["e"]}


@lru_cache(maxsize=1)
def get_signing_key():
    """La clave de este proceso. Se lee una sola vez."""
    pem = settings.JWT_PRIVATE_KEY or _dev_key_pem()
    private_key = _parse(pem)
    public_key = private_key.public_key()
    return SigningKey(private_key, public_key, _kid(public_key))


def _parse(pem):
    # El error no incluye la causa para que ningún trozo de la clave acabe en el log.
    try:
        key = serialization.load_pem_private_key(pem.encode(), password=None)
    except (ValueError, TypeError):
        raise ImproperlyConfigured("La clave privada del JWT no es un PEM válido sin contraseña.") from None
    if not isinstance(key, rsa.RSAPrivateKey) or key.key_size < MIN_KEY_BITS:
        raise ImproperlyConfigured(f"La clave privada del JWT tiene que ser RSA de al menos {MIN_KEY_BITS} bits.")
    return key


def _kid(public_key):
    """Huella de la clave pública: si cambia la clave, cambia el `kid` sin configurar nada."""
    der = public_key.public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)
    digest = hashes.Hash(hashes.SHA256())
    digest.update(der)
    return base64url_encode(digest.finalize()).decode()


def _dev_key_pem():
    """Lee la clave de desarrollo; si no existe, la crea."""
    path = settings.JWT_DEV_KEY_FILE
    logger.warning("Sin AUTH_JWT_PRIVATE_KEY: se usa la clave de desarrollo de %s", path)
    if not path.exists():
        pem = rsa.generate_private_key(public_exponent=65537, key_size=MIN_KEY_BITS).private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
        path.parent.mkdir(exist_ok=True)
        # O_EXCL: falla si el fichero ya existe, para no pisar nunca una clave.
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as file:
            file.write(pem)
    return path.read_text()
