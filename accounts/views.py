"""Endpoints de Auth. Solo users?ids= es un stub con datos fijos (fixtures.py)."""
import re

from django.conf import settings
from django.db import connection
from django.utils import timezone
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import fixtures, services
from . import serializers as s
from .errors import ApiError
from .keys import get_signing_key

TAG_SYSTEM = "Sistema"
TAG_SESSION = "Sesión"
TAG_USERS = "Usuarios"


def err(description):
    return OpenApiResponse(s.ErrorSerializer, description=description)


UNAUTHORIZED = err("UNAUTHORIZED: no hay token o no es válido")
BAD_REQUEST = err("INVALID_PARAMETER o TOO_MANY_IDS")


def validated(serializer_class, request):
    params = serializer_class(data=request.query_params)
    if not params.is_valid():
        raise ApiError(400, "INVALID_PARAMETER", "Hay parámetros no válidos.", params.errors)
    return params.validated_data


# Código propio del campo cuando es lo único que está mal; si no, VALIDATION_ERROR.
FIELD_ERROR_CODES = {
    "username": ("INVALID_USERNAME", "El nombre de usuario no es válido."),
    "password": ("WEAK_PASSWORD", "La contraseña necesita al menos 8 caracteres y un número."),
    "accepted_terms": ("TERMS_NOT_ACCEPTED", "Hay que aceptar los términos."),
}


def validated_body(serializer_class, request, field_codes=None):
    body = serializer_class(data=request.data)
    if body.is_valid():
        return body.validated_data
    code, message = "VALIDATION_ERROR", "Hay campos no válidos."
    if len(body.errors) == 1:
        (field, errors), = body.errors.items()
        if errors[0].code != "required":
            code, message = (field_codes or {}).get(field, (code, message))
    raise ApiError(422, code, message, body.errors)


class PublicView(APIView):
    """Vista sin token."""

    authentication_classes = []
    permission_classes = [AllowAny]


# --- Sistema ------------------------------------------------------------------


def mongo_ping():
    connection.ensure_connection()
    connection.database.command("ping")


class HealthView(PublicView):
    @extend_schema(operation_id="getHealth", tags=[TAG_SYSTEM], auth=[],
                   summary="Liveness (no toca la base de datos)", responses={200: s.HealthSerializer})
    def get(self, request):
        return Response({"status": "ok"})


class ReadyView(PublicView):
    @extend_schema(operation_id="getReady", tags=[TAG_SYSTEM], auth=[],
                   summary="Readiness (conecta con MongoDB)",
                   responses={200: s.HealthSerializer, 503: err("NOT_READY: no conecta con MongoDB")})
    def get(self, request):
        try:
            mongo_ping()
        except Exception as exc:  # noqa: BLE001  Cualquier fallo de Mongo es 503.
            raise ApiError(503, "NOT_READY", "No hay conexión con la base de datos.",
                           {"mongo": type(exc).__name__}) from exc
        return Response({"status": "ok"})


class JwksView(PublicView):
    @extend_schema(
        operation_id="getJwks", tags=[TAG_SYSTEM], auth=[],
        summary="Claves públicas para verificar el JWT (JWKS)",
        description="Público y cacheable. El `kid` de la cabecera del JWT indica con qué clave se comprueba.",
        parameters=[OpenApiParameter("Cache-Control", str, OpenApiParameter.HEADER, response=[200])],
        responses={200: s.JwksSerializer},
    )
    def get(self, request):
        return Response({"keys": [get_signing_key().jwk()]}, headers={"Cache-Control": "public, max-age=3600"})


# --- Sesión --------------------------------------------------------------------


class RegisterView(PublicView):
    @extend_schema(
        operation_id="register", tags=[TAG_SESSION], auth=[], summary="Crear una cuenta",
        description="No devuelve tokens: después hay que hacer login. La cuenta nace en `PENDING_VERIFICATION`.",
        request=s.RegisterSerializer,
        parameters=[OpenApiParameter("Location", str, OpenApiParameter.HEADER, response=[201])],
        responses={
            201: s.RegisterResponseSerializer,
            409: err("EMAIL_TAKEN o USERNAME_TAKEN"),
            422: err("WEAK_PASSWORD, INVALID_USERNAME, TERMS_NOT_ACCEPTED o VALIDATION_ERROR"),
        },
    )
    def post(self, request):
        data = validated_body(s.RegisterSerializer, request, FIELD_ERROR_CODES)
        del data["accepted_terms"]
        user = services.create_user(**data, roles=["user"], terms_accepted_at=timezone.now())
        return Response(s.RegisterResponseSerializer(user).data, status=201,
                        headers={"Location": f"/{settings.API_PREFIX}users/{user.pk}"})


class LoginView(PublicView):
    @extend_schema(
        operation_id="login", tags=[TAG_SESSION], auth=[],
        summary="Iniciar sesión con email o usuario y contraseña",
        request=s.LoginSerializer,
        responses={
            200: s.TokenPairSerializer,
            401: err("INVALID_CREDENTIALS: el mismo error si falla el usuario o la contraseña"),
            403: err("EMAIL_NOT_VERIFIED, solo con AUTH_REQUIRE_EMAIL_VERIFICATION=1"),
            422: err("VALIDATION_ERROR"),
        },
    )
    def post(self, request):
        user = services.check_credentials(**validated_body(s.LoginSerializer, request))
        return Response(services.open_session(user), headers={"Cache-Control": "no-store"})


class RefreshView(PublicView):
    @extend_schema(
        operation_id="refreshToken", tags=[TAG_SESSION], auth=[],
        summary="Renovar el token de acceso con el refresh token",
        description=(
            "No pide JWT. El refresh token usado se cambia por el nuevo. Se puede repetir durante 10 segundos, por "
            "si dos pestañas renuevan a la vez; después, reutilizarlo cierra todas las sesiones del usuario."
        ),
        request=s.RefreshSerializer,
        responses={
            200: s.TokenPairSerializer,
            401: err("INVALID_REFRESH_TOKEN: no existe, ha caducado o la sesión está cerrada"),
            422: err("VALIDATION_ERROR"),
        },
    )
    def post(self, request):
        tokens = services.refresh_session(validated_body(s.RefreshSerializer, request)["refresh_token"])
        return Response(tokens, headers={"Cache-Control": "no-store"})


class LogoutView(PublicView):
    @extend_schema(
        operation_id="logout", tags=[TAG_SESSION], auth=[], summary="Cerrar sesión",
        description=(
            "No pide JWT. Responde 204 aunque el refresh token no exista. El JWT ya emitido sigue valiendo hasta "
            "que caduca (15 min)."
        ),
        request=s.RefreshSerializer,
        responses={204: None, 422: err("VALIDATION_ERROR")},
    )
    def post(self, request):
        services.logout(validated_body(s.RefreshSerializer, request)["refresh_token"])
        return Response(status=204)


class LogoutAllView(APIView):
    @extend_schema(
        operation_id="logoutAll", tags=[TAG_SESSION], summary="Cerrar todas las sesiones del usuario",
        request=None, responses={204: None, 401: UNAUTHORIZED},
    )
    def post(self, request):
        services.close_all_sessions(request.user.id)
        return Response(status=204)


# --- Usuarios -----------------------------------------------------------------


def parse_ids(raw):
    ids = [i.strip() for i in raw.split(",") if i.strip()]
    if not ids:
        raise ApiError(400, "INVALID_PARAMETER", "Hace falta al menos un id.", {"ids": raw})
    if len(ids) > s.MAX_IDS:
        raise ApiError(400, "TOO_MANY_IDS", f"Como mucho {s.MAX_IDS} ids.", {"count": len(ids)})
    bad = [i for i in ids if not re.fullmatch(s.USER_ID, i)]
    if bad:
        raise ApiError(400, "INVALID_PARAMETER", "Hay ids mal formados.", {"ids": bad})
    return ids


class UserListView(APIView):
    @extend_schema(
        operation_id="listUsers", tags=[TAG_USERS],
        summary="Nombre y avatar de varios lectores (?ids=), para otros micros",
        description=(
            "Hasta 50 ids; devuelve uno por id, en el orden pedido. Las cuentas eliminadas vienen con "
            "`deleted: true` y `username` y `avatarUrl` a null. `total` es el número de elementos.\n\n"
            "Stub A1: 4 lectores fijos y, para cualquier otro id (también `u-123`), un lector inventado "
            "`lector_<6 últimos caracteres>` sin avatar. La consulta real y `?username=` llegan con A4."
        ),
        parameters=[s.UserListParams],
        responses={200: s.UserSummaryPage, 400: BAD_REQUEST, 401: UNAUTHORIZED},
    )
    def get(self, request):
        p = validated(s.UserListParams, request)
        users = fixtures.get_users(parse_ids(p["ids"]))
        return Response({"items": users, "total": len(users), "limit": s.MAX_IDS, "offset": 0})
