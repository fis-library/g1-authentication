"""Crear y validar el token de acceso: JWT RS256 con los claims de conventions.md §4."""
import time

import jwt

from .keys import get_signing_key

ALGORITHM = "RS256"
ISSUER = "buks-auth"
AUDIENCE = "buks"
ACCESS_TOKEN_SECONDS = 15 * 60
REFRESH_TOKEN_SECONDS = 7 * 24 * 60 * 60
REFRESH_REUSE_SECONDS = 10  # Margen para usar otra vez el mismo: dos pestañas pueden renovar a la vez.
CLOCK_SKEW_SECONDS = 10  # Margen por si los relojes de dos máquinas no van iguales.
CLAIMS = ["sub", "username", "roles", "iss", "aud", "iat", "exp"]


def create_access_token(user_id, username, roles):
    key = get_signing_key()
    now = int(time.time())
    claims = {
        "sub": str(user_id),
        "username": username,
        "roles": list(roles),
        "iss": ISSUER,
        "aud": AUDIENCE,
        "iat": now,
        "exp": now + ACCESS_TOKEN_SECONDS,
    }
    return jwt.encode(claims, key.private_key, algorithm=ALGORITHM, headers={"kid": key.kid})


def decode_access_token(token):
    """Devuelve los claims, o lanza `jwt.InvalidTokenError` si algo no cuadra."""
    return jwt.decode(
        token,
        get_signing_key().public_key,
        algorithms=[ALGORITHM],  # Fijo: nunca el que diga la cabecera del token.
        issuer=ISSUER,
        audience=AUDIENCE,
        leeway=CLOCK_SKEW_SECONDS,
        options={"require": CLAIMS},
    )
