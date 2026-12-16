import logging

from django.db import connection
from django.http import JsonResponse
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from core.exceptions import error_body
from core.schema import ErrorSerializer, HealthStatusSerializer

logger = logging.getLogger(__name__)


def check_mongodb():
    """Lanza una excepción si MongoDB no responde."""
    connection.ensure_connection()
    connection.connection.admin.command("ping")


class HealthView(APIView):
    """Liveness: no toca la base de datos."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(tags=["Sistema"], operation_id="getHealth", auth=[], responses={200: HealthStatusSerializer})
    def get(self, request):
        return Response({"status": "ok"})


class ReadyView(APIView):
    """Readiness: 200 si conecta con MongoDB; 503 si no."""

    authentication_classes = []
    permission_classes = [AllowAny]

    @extend_schema(
        tags=["Sistema"],
        operation_id="getReady",
        auth=[],
        responses={
            200: HealthStatusSerializer,
            503: OpenApiResponse(ErrorSerializer, description="MongoDB no responde"),
        },
    )
    def get(self, request):
        try:
            check_mongodb()
        except Exception as exc:  # noqa: BLE001 - cualquier fallo es "no listo"
            logger.warning("Readiness: MongoDB no responde (%s)", exc.__class__.__name__)
            return Response(
                error_body(
                    "NOT_READY",
                    "No hay conexión con la base de datos.",
                    {"checks": {"mongodb": "down"}},
                ),
                status=503,
            )
        return Response({"status": "ok"})


def not_found(request, exception=None):
    return JsonResponse(error_body("NOT_FOUND", "La ruta no existe."), status=404)


def server_error(request):
    return JsonResponse(error_body("INTERNAL_ERROR", "Error interno del servidor."), status=500)
