"""
Autenticación de la fase de transición (conventions.md §4).

Acepta `Authorization: Bearer dummy-<userId>`, la misma cabecera que usan G2, G3 y G4.
El JWT RS256 real sustituye a esta clase en la tarea A2.
"""

from rest_framework import exceptions
from rest_framework.authentication import BaseAuthentication, get_authorization_header

DUMMY_PREFIX = "dummy-"


class DummyUser:
    """Usuario mínimo: solo lleva el id que viene en el token."""

    is_authenticated = True
    is_anonymous = False

    def __init__(self, user_id):
        self.id = user_id

    def __str__(self):
        return self.id


class DummyBearerAuthentication(BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        header = get_authorization_header(request).decode("latin-1").split()
        if not header:
            return None  # sin token: IsAuthenticated devuelve 401 UNAUTHORIZED

        if len(header) != 2 or header[0].lower() != self.keyword.lower():
            raise exceptions.AuthenticationFailed(
                "La cabecera Authorization debe ser 'Bearer <token>'."
            )

        token = header[1]
        user_id = token[len(DUMMY_PREFIX):] if token.startswith(DUMMY_PREFIX) else ""
        if not user_id or user_id.startswith("refresh-"):
            raise exceptions.AuthenticationFailed(
                "Token no válido. En la fase de transición se usa 'dummy-<userId>'."
            )
        return DummyUser(user_id), token

    def authenticate_header(self, request):
        # Con esto DRF responde 401 (y no 403) cuando falta el token.
        return f'{self.keyword} realm="buks"'
