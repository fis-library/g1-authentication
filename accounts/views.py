"""
Stubs de Auth con datos fijos y la forma final del contrato:
docs/openapi/authentication.yaml (API1), que adapta endpoints-auth.md a conventions.md.

Nada se guarda: registro, login, refresh y logout devuelven respuestas simuladas.
"""

import base64
import json
import re
from datetime import UTC, datetime, timedelta

from bson import ObjectId
from django.conf import settings
from drf_spectacular.utils import (
    OpenApiParameter,
    OpenApiResponse,
    PolymorphicProxySerializer,
    extend_schema,
)
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts import fixtures, serializers as s
from core.exceptions import APIError
from core.schema import ErrorSerializer

ACCESS_TOKEN_TTL = 15 * 60  # 15 min (conventions.md §4)
REFRESH_TOKEN_TTL = 7 * 24 * 60 * 60  # 7 días
REFRESH_PREFIX = "dummy-refresh-"
USERNAME_RE = re.compile(r"^[A-Za-z0-9_]{3,20}$")
OBJECT_ID_RE = re.compile(r"^[a-f0-9]{24}$")
MAX_IDS = 50


def err(description):
    return OpenApiResponse(ErrorSerializer, description=description)


def now_iso(delta_seconds=0):
    moment = datetime.now(UTC).replace(microsecond=0) + timedelta(seconds=delta_seconds)
    return moment.isoformat().replace("+00:00", "Z")


def token_pair(user_id):
    return {
        "access_token": f"dummy-{user_id}",
        "token_type": "Bearer",
        "expires_in": ACCESS_TOKEN_TTL,
        "refresh_token": f"{REFRESH_PREFIX}{user_id}",
        "refresh_expires_in": REFRESH_TOKEN_TTL,
    }


def me_payload(user):
    return {k: user[k] for k in s.MeSerializer().fields}


def public_profile(user):
    basic = user["plan"] == "BASIC"  # stub: en la versión real lo decide SPACE
    return {
        "id": user["id"],
        "username": user["username"],
        "avatar": fixtures.INITIALS_AVATAR if basic else user["avatar"],
        "bio": None if basic else user["bio"],
        "member_since": user["member_since"],
    }


def user_summary(user):
    if user["deleted"]:
        return {"id": user["id"], "username": None, "avatar_url": None, "deleted": True}
    no_avatar = user["plan"] == "BASIC" or user["avatar"]["type"] == "initials"
    return {
        "id": user["id"],
        "username": user["username"],
        "avatar_url": None if no_avatar else user["avatar"]["url"],
        "deleted": False,
    }


def current_user(request):
    return fixtures.get_user(request.user.id) or fixtures.synthetic_user(request.user.id)


# --- Sesión ---------------------------------------------------------------------


class PublicAPIView(APIView):
    """Rutas sin JWT."""

    authentication_classes = []
    permission_classes = [AllowAny]


class RegisterView(PublicAPIView):
    @extend_schema(
        tags=["Sesión"],
        operation_id="register",
        auth=[],
        summary="Crear una cuenta local (FREQ-001)",
        description="Stub: no guarda nada. Devuelve un id nuevo en cada llamada.",
        request=s.RegisterSerializer,
        responses={
            201: s.RegisterResponseSerializer,
            409: err("`EMAIL_TAKEN` o `USERNAME_TAKEN`."),
            422: err("`WEAK_PASSWORD`, `INVALID_USERNAME`, `TERMS_NOT_ACCEPTED` o `VALIDATION_ERROR`."),
        },
    )
    def post(self, request):
        data = s.RegisterSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        d = data.validated_data

        if not USERNAME_RE.match(d["username"]):
            raise APIError(422, "INVALID_USERNAME", "El nombre de usuario debe tener 3–20 letras, números o guion bajo.")
        if len(d["password"]) < 8 or not any(c.isdigit() for c in d["password"]):
            raise APIError(422, "WEAK_PASSWORD", "La contraseña necesita al menos 8 caracteres y un número.")
        if not d["accepted_terms"]:
            raise APIError(422, "TERMS_NOT_ACCEPTED", "Hay que aceptar los términos de uso.")
        if fixtures.find_by_identifier(d["email"]):
            raise APIError(409, "EMAIL_TAKEN", "Ya hay una cuenta con ese email.")
        if fixtures.find_by_username(d["username"]):
            raise APIError(409, "USERNAME_TAKEN", "Ese nombre de usuario ya existe.")

        user_id = str(ObjectId())
        body = {
            "id": user_id,
            "username": d["username"],
            "email": d["email"],
            "status": "PENDING_VERIFICATION",
            "created_at": now_iso(),
        }
        location = f"/{settings.API_PREFIX}users/{user_id}"  # relativa, como en el YAML
        return Response(body, status=status.HTTP_201_CREATED, headers={"Location": location})


class LoginView(PublicAPIView):
    @extend_schema(
        tags=["Sesión"],
        operation_id="login",
        auth=[],
        summary="Iniciar sesión con email o usuario y contraseña (FREQ-002)",
        description="Stub: acepta cualquier contraseña para los usuarios de prueba.",
        request=s.LoginSerializer,
        responses={
            200: s.TokenPairSerializer,
            401: err("`INVALID_CREDENTIALS`."),
            403: err("`EMAIL_NOT_VERIFIED`."),
            422: err("`VALIDATION_ERROR`."),
        },
    )
    def post(self, request):
        data = s.LoginSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        user = fixtures.find_by_identifier(data.validated_data["identifier"])
        if user is None:
            raise APIError(401, "INVALID_CREDENTIALS", "Email, usuario o contraseña incorrectos.")
        if user["status"] == "PENDING_VERIFICATION":
            raise APIError(403, "EMAIL_NOT_VERIFIED", "Verifica tu email antes de entrar.")
        return Response(token_pair(user["id"]))


class RefreshView(PublicAPIView):
    @extend_schema(
        tags=["Sesión"],
        operation_id="refreshToken",
        auth=[],
        summary="Renovar el access token con el refresh token",
        description="Stub: acepta `dummy-refresh-<userId>` y no rota nada.",
        request=s.RefreshSerializer,
        responses={
            200: s.TokenPairSerializer,
            401: err("`INVALID_REFRESH_TOKEN`."),
            422: err("`VALIDATION_ERROR`."),
        },
    )
    def post(self, request):
        data = s.RefreshSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        token = data.validated_data["refresh_token"]
        user_id = token[len(REFRESH_PREFIX):] if token.startswith(REFRESH_PREFIX) else ""
        if not user_id:
            raise APIError(401, "INVALID_REFRESH_TOKEN", "La sesión ha caducado. Vuelve a iniciar sesión.")
        return Response(token_pair(user_id))


class LogoutView(PublicAPIView):
    @extend_schema(
        tags=["Sesión"],
        operation_id="logout",
        auth=[],
        summary="Cerrar sesión (revoca el refresh token, FREQ-004)",
        description="Idempotente: `204` aunque el token no exista o ya estuviera revocado.",
        request=s.RefreshSerializer,
        responses={204: None, 422: err("`VALIDATION_ERROR`.")},
    )
    def post(self, request):
        s.RefreshSerializer(data=request.data).is_valid(raise_exception=True)
        return Response(status=status.HTTP_204_NO_CONTENT)


class LogoutAllView(APIView):
    @extend_schema(
        tags=["Sesión"],
        operation_id="logoutAll",
        summary="Cerrar todas las sesiones del usuario",
        request=None,
        responses={204: None, 401: err("`UNAUTHORIZED`.")},
    )
    def post(self, request):
        return Response(status=status.HTTP_204_NO_CONTENT)


# --- Usuarios -------------------------------------------------------------------


class UsersView(APIView):
    @extend_schema(
        tags=["Usuarios"],
        operation_id="listUsers",
        summary="Nombre y avatar de varios lectores (`?ids=`) o buscar por `?username=`",
        description=(
            "Hace falta exactamente uno de los dos filtros. `ids`: hasta 50 ObjectId separados por "
            "comas; las cuentas eliminadas vienen con `deleted: true` y los ids desconocidos se omiten. "
            "`username`: 0 o 1 perfiles públicos. En los dos modos se ignoran `limit` y `offset`."
        ),
        parameters=[
            OpenApiParameter("ids", str, description="ObjectId separados por comas (máx. 50)"),
            OpenApiParameter("username", str, description="Nombre de usuario exacto"),
        ],
        responses={
            200: PolymorphicProxySerializer(
                component_name="UserListResponse",
                serializers=[s.UserSummaryPageSerializer, s.PublicProfilePageSerializer],
                resource_type_field_name=None,
            ),
            400: err("`INVALID_FILTER`, `TOO_MANY_IDS` o `INVALID_PARAMETER`."),
            401: err("`UNAUTHORIZED`."),
        },
    )
    def get(self, request):
        ids_param = request.query_params.get("ids")
        username = request.query_params.get("username")

        if (ids_param is None) == (username is None):
            raise APIError(400, "INVALID_FILTER", "Usa ids o username, pero no los dos.")

        if ids_param is not None:
            ids = list(dict.fromkeys(i.strip() for i in ids_param.split(",") if i.strip()))
            if not ids:
                raise APIError(400, "INVALID_PARAMETER", "ids no puede estar vacío.")
            if len(ids) > MAX_IDS:
                raise APIError(400, "TOO_MANY_IDS", f"Como máximo {MAX_IDS} ids por llamada.",
                               {"max": MAX_IDS, "received": len(ids)})
            invalid = [i for i in ids if not OBJECT_ID_RE.match(i)]
            if invalid:
                raise APIError(400, "INVALID_PARAMETER", "Algún id no es un ObjectId.", {"ids": invalid})
            items = [user_summary(u) for u in map(fixtures.get_user, ids) if u]
            limit = MAX_IDS
        else:
            user = fixtures.find_by_username(username)
            items = [public_profile(user)] if user else []
            limit = 1

        return Response({"items": items, "total": len(items), "limit": limit, "offset": 0})


class MeView(APIView):
    @extend_schema(
        tags=["Usuarios"],
        operation_id="getMe",
        summary="Mi perfil y los datos de mi cuenta (A6)",
        description="Stub: un userId que no está en los datos fijos recibe un perfil BASIC inventado.",
        responses={200: s.MeSerializer, 401: err("`UNAUTHORIZED`.")},
    )
    def get(self, request):
        return Response(me_payload(current_user(request)))


class UserDetailView(APIView):
    @extend_schema(
        tags=["Usuarios"],
        operation_id="getUser",
        summary="Perfil público de un lector (A7, FREQ-007)",
        responses={
            200: s.PublicProfileSerializer,
            401: err("`UNAUTHORIZED`."),
            404: err("`USER_NOT_FOUND`."),
            410: err("`USER_DELETED`."),
        },
    )
    def get(self, request, userId):  # noqa: N803 - nombre del parámetro en el contrato
        user = fixtures.get_user(userId)
        if user is None:
            raise APIError(404, "USER_NOT_FOUND", "No existe ningún usuario con ese id.")
        if user["deleted"]:
            raise APIError(410, "USER_DELETED", "Esta cuenta se ha eliminado.")
        return Response(public_profile(user))


# --- Pricing --------------------------------------------------------------------


class PricingView(PublicAPIView):
    @extend_schema(
        tags=["Pricing"],
        operation_id="getPricing",
        auth=[],
        summary="Pricing publicado (planes, add-ons, features, límites y precios)",
        description="Público. Stub con valores de ejemplo; llegará de SPHERE/SPACE.",
        responses={200: s.PricingSerializer},
    )
    def get(self, request):
        return Response(fixtures.PRICING)


class SubscriptionView(APIView):
    @extend_schema(
        tags=["Pricing"],
        operation_id="getMySubscription",
        summary="Mi plan, mis add-ons, uso de cada límite y facturación (A8)",
        responses={200: s.SubscriptionSerializer, 401: err("`UNAUTHORIZED`.")},
    )
    def get(self, request):
        user = current_user(request)
        plan = user["plan"]
        plan_price = next(p["price"] for p in fixtures.PLANS if p["name"] == plan)
        add_ons = {"notifications.telegramBot": 1} if plan != "BASIC" else {}
        add_ons_price = sum(a["price"] * add_ons.get(a["name"], 0) for a in fixtures.ADD_ONS)
        limits = fixtures.PLAN_VALUES[plan]
        usage = []
        for f in fixtures.FEATURES:
            if f["value_type"] != "NUMERIC":
                continue
            item = {
                "feature": f["name"],
                "section": f["section"],
                "used": fixtures.USAGE_BY_FEATURE.get(f["name"], 0),
                "limit": limits[f["name"]],
            }
            if f["period"]:
                item["period"] = f["period"]
            usage.append(item)
        return Response(
            {
                "plan": plan,
                "add_ons": add_ons,
                "pricing_version": fixtures.PRICING["version"],
                "status": "ACTIVE",
                "billing": {
                    "monthly_total": round(plan_price + add_ons_price, 2),
                    "currency": fixtures.PRICING["currency"],
                    "renews_on": None if plan == "BASIC" else "2027-01-01T00:00:00Z",
                    "scheduled_change": None,
                },
                "usage": usage,
            }
        )


def _b64(data):
    raw = json.dumps(data, separators=(",", ":")).encode()
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()


class PricingTokenView(APIView):
    @extend_schema(
        tags=["Pricing"],
        operation_id="getMyPricingToken",
        summary="Pricing token de SPACE para el frontend",
        description="Stub: un JWT **sin firmar** (`alg: none`) con el plan y las features del usuario.",
        responses={200: s.PricingTokenSerializer, 401: err("`UNAUTHORIZED`.")},
    )
    def get(self, request):
        user = current_user(request)
        issued = int(datetime.now(UTC).timestamp())
        payload = {
            "sub": user["id"],
            "iat": issued,
            "exp": issued + ACCESS_TOKEN_TTL,
            "subscriptionContext": {"plan": user["plan"]},
            "features": fixtures.PLAN_VALUES[user["plan"]],
        }
        token = f'{_b64({"alg": "none", "typ": "JWT"})}.{_b64(payload)}.'
        return Response({"pricing_token": token, "expires_at": now_iso(ACCESS_TOKEN_TTL)})
