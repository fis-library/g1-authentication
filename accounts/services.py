"""Cuentas, sesiones y perfiles: la lógica que usan las vistas y los comandos."""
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
from .tokens import (
    ACCESS_TOKEN_SECONDS,
    REFRESH_REUSE_SECONDS,
    REFRESH_TOKEN_SECONDS,
    create_access_token,
)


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
    if not _can_enter(user):
        raise ApiError(403, "EMAIL_NOT_VERIFIED", "Verifica tu email antes de entrar.")
    return user


def _can_enter(user):
    if user.status == User.Status.PENDING_VERIFICATION:
        return not settings.REQUIRE_EMAIL_VERIFICATION
    return user.status == User.Status.ACTIVE


def open_session(user, session_id=None):
    """Los dos tokens de una sesión: nueva, o la de `session_id` si se está renovando."""
    return {
        "access_token": create_access_token(user.pk, user.username, user.roles),
        "token_type": "Bearer",
        "expires_in": ACCESS_TOKEN_SECONDS,
        "refresh_token": _create_refresh_token(user, session_id or uuid.uuid4().hex),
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


def refresh_session(token):
    """Cambia un refresh token por un par nuevo. Reutilizar uno viejo cierra todas las sesiones."""
    now = timezone.now()
    saved = (RefreshToken.objects.filter(token_hash=hash_refresh_token(token), expires_at__gt=now)
             .select_related("user").first())
    if saved is None or not _can_enter(saved.user):
        raise _invalid_refresh_token()

    # Mirar si está sin usar y marcarlo es una sola operación: solo una petición puede ser la primera.
    is_first_use = RefreshToken.objects.filter(pk=saved.pk, used_at=None).update(used_at=now)
    if not is_first_use:
        used_at = RefreshToken.objects.filter(pk=saved.pk).values_list("used_at", flat=True).first()
        if used_at is None:  # Han cerrado la sesión mientras tanto.
            raise _invalid_refresh_token()
        if now - used_at > timedelta(seconds=REFRESH_REUSE_SECONDS):
            close_all_sessions(saved.user_id)  # Puede ser robado: no se sabe quién de los dos es el dueño.
            raise _invalid_refresh_token()

    tokens = open_session(saved.user, saved.session_id)
    if not RefreshToken.objects.filter(pk=saved.pk).exists():
        # Han cerrado la sesión mientras se renovaba: el token recién creado no puede sobrevivir.
        _close_session(saved.session_id)
        raise _invalid_refresh_token()
    return tokens


def _invalid_refresh_token():
    return ApiError(401, "INVALID_REFRESH_TOKEN", "La sesión ha caducado. Vuelve a iniciar sesión.")


def logout(token):
    """Cierra la sesión de ese refresh token. Si no existe, ya está cerrada."""
    saved = RefreshToken.objects.filter(token_hash=hash_refresh_token(token)).first()
    if saved is not None:
        _close_session(saved.session_id)


def _close_session(session_id):
    RefreshToken.objects.filter(session_id=session_id).delete()


def close_all_sessions(user_id):
    RefreshToken.objects.filter(user_id=user_id).delete()


# --- Perfiles públicos ---

# Lo único que se lee de la base: el email y la contraseña no llegan a salir de MongoDB.
PUBLIC_FIELDS = ("username", "status", "created_at")


def get_users(ids):
    """Los usuarios que existen, sin repetir y en el orden pedido. Una sola consulta."""
    found = {str(user.pk): user for user in User.objects.only(*PUBLIC_FIELDS).filter(pk__in=ids)}
    return [found[user_id] for user_id in dict.fromkeys(ids) if user_id in found]


def find_by_username(username):
    """El usuario con ese nombre, sin distinguir mayúsculas. None si no existe o se eliminó."""
    return (User.objects.only(*PUBLIC_FIELDS).filter(username_key=username.lower())
            .exclude(status=User.Status.DELETED).first())


def user_not_found():
    return ApiError(404, "USER_NOT_FOUND", "No existe ningún usuario con ese id.")


def get_public_user(user_id):
    user = User.objects.only(*PUBLIC_FIELDS).filter(pk=user_id).first()
    if user is None:
        raise user_not_found()
    if user.status == User.Status.DELETED:
        raise ApiError(410, "USER_DELETED", "Esta cuenta se ha eliminado.")
    return user
