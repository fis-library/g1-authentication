"""health, ready y jwks.json son definitivas; users?ids= es un stub con datos fijos (fixtures.py)."""
import re

from django.db import connection
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from . import fixtures
from . import serializers as s
from .errors import ApiError
from .keys import get_signing_key

TAG_SYSTEM = "Sistema"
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


# --- Sistema ------------------------------------------------------------------


def mongo_ping():
    connection.ensure_connection()
    connection.database.command("ping")


class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(operation_id="getHealth", tags=[TAG_SYSTEM], auth=[],
                   summary="Liveness (no toca la base de datos)", responses={200: s.HealthSerializer})
    def get(self, request):
        return Response({"status": "ok"})


class ReadyView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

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


class JwksView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        operation_id="getJwks", tags=[TAG_SYSTEM], auth=[],
        summary="Claves públicas para verificar el JWT (JWKS)",
        description="Público y cacheable. El `kid` de la cabecera del JWT indica con qué clave se comprueba.",
        parameters=[OpenApiParameter("Cache-Control", str, OpenApiParameter.HEADER, response=[200])],
        responses={200: s.JwksSerializer},
    )
    def get(self, request):
        return Response({"keys": [get_signing_key().jwk()]}, headers={"Cache-Control": "public, max-age=3600"})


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
