"""Cuentas y sesiones: la lógica que usan las vistas y los comandos."""
import hashlib
import secrets
import uuid
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.db import IntegrityError
from django.utils import timezone

from .errors import ApiError
from .models import RefreshToken, User
from .tokens import ACCESS_TOKEN_SECONDS, REFRESH_TOKEN_SECONDS, create_access_token


def create_user(username, email, password, **fields):
    _check_not_taken(username, email)
    user = User(username=username, email=email, **fields)
    user.set_password(password)
    try:
        user.save()
    except IntegrityError:
        # Otra petición ha registrado lo mismo a la vez: los índices únicos de Mongo lo han frenado.
        _check_not_taken(username, email)
        raise
    return user


def _check_not_taken(username, email):
    if User.objects.filter(email=email.lower()).exists():
        raise ApiError(409, "EMAIL_TAKEN", "Ya hay una cuenta con ese email.")
    if User.objects.filter(username_key=username.lower()).exists():
        raise ApiError(409, "USERNAME_TAKEN", "Ese nombre de usuario ya existe.")


def check_credentials(identifier, password):
    """El usuario con ese email o nombre, si la contraseña es la suya y puede entrar."""
    # Un nombre de usuario no puede llevar @, así que no hay ambigüedad.
    field = "email" if "@" in identifier else "username_key"
    user = User.objects.filter(**{field: identifier.lower()}).exclude(status=User.Status.DELETED).first()
    if user is None:
        make_password(password)  # Tarda lo mismo que comprobarla: el tiempo no revela si la cuenta existe.
    if user is None or not user.check_password(password):
        raise ApiError(401, "INVALID_CREDENTIALS", "Email, usuario o contraseña incorrectos.")
    if settings.REQUIRE_EMAIL_VERIFICATION and user.status == User.Status.PENDING_VERIFICATION:
        raise ApiError(403, "EMAIL_NOT_VERIFIED", "Verifica tu email antes de entrar.")
    return user


def open_session(user):
    """Los dos tokens de una sesión nueva."""
    return {
        "access_token": create_access_token(user.pk, user.username, user.roles),
        "token_type": "Bearer",
        "expires_in": ACCESS_TOKEN_SECONDS,
        "refresh_token": _create_refresh_token(user, session_id=uuid.uuid4().hex),
        "refresh_expires_in": REFRESH_TOKEN_SECONDS,
    }


def _create_refresh_token(user, session_id):
    token = f"rt_{secrets.token_urlsafe(32)}"
    RefreshToken.objects.create(
        token_hash=hash_refresh_token(token),
        user=user,
        session_id=session_id,
        expires_at=timezone.now() + timedelta(seconds=REFRESH_TOKEN_SECONDS),
    )
    return token


def hash_refresh_token(token):
    # Basta SHA-256, sin sal: el token es aleatorio y largo, no se puede adivinar como una contraseña.
    return hashlib.sha256(token.encode()).hexdigest()
