"""Piezas para el OpenAPI generado por drf-spectacular."""

from drf_spectacular.extensions import OpenApiAuthenticationExtension
from rest_framework import serializers


class DummyBearerScheme(OpenApiAuthenticationExtension):
    target_class = "core.authentication.DummyBearerAuthentication"
    name = "bearerAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "description": "Fase de transición: `dummy-<userId>`. El JWT RS256 llega en A2.",
        }


class ErrorSerializer(serializers.Serializer):
    code = serializers.CharField(help_text="Código estable en MAYÚSCULAS, p. ej. USER_NOT_FOUND.")
    message = serializers.CharField(help_text="Texto legible.")
    details = serializers.DictField(required=False, help_text="Información adicional (opcional).")

    class Meta:
        ref_name = "Error"


class HealthStatusSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok"])
