"""Forma de las respuestas y de los parámetros, que también genera el OpenAPI.

Los campos van en snake_case y se publican en camelCase.
"""
from rest_framework import serializers


class ErrorSerializer(serializers.Serializer):
    code = serializers.CharField(help_text="Código estable, p. ej. INVALID_PARAMETER")
    message = serializers.CharField()
    details = serializers.DictField(required=False)


def paginated(child_class, name):
    """Sobre de paginación común: {items, total, limit, offset}."""
    return type(name, (serializers.Serializer,), {
        "items": child_class(many=True),
        "total": serializers.IntegerField(),
        "limit": serializers.IntegerField(),
        "offset": serializers.IntegerField(),
    })


class HealthSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=["ok"])


class JwkSerializer(serializers.Serializer):
    kty = serializers.ChoiceField(choices=["RSA"])
    use = serializers.ChoiceField(choices=["sig"])
    alg = serializers.ChoiceField(choices=["RS256"])
    kid = serializers.CharField(help_text="Id de la clave; coincide con el `kid` de la cabecera del JWT")
    n = serializers.CharField(help_text="Módulo (base64url)")
    e = serializers.CharField(help_text="Exponente (base64url)")


class JwksSerializer(serializers.Serializer):
    keys = JwkSerializer(many=True)


class UserSummarySerializer(serializers.Serializer):
    id = serializers.CharField()
    username = serializers.CharField(allow_null=True, help_text="null si la cuenta se eliminó")
    avatar_url = serializers.URLField(allow_null=True, help_text="null si usa iniciales o se eliminó")
    deleted = serializers.BooleanField()


UserSummaryPage = paginated(UserSummarySerializer, "UserSummaryPage")


# Mientras dure el dummy se acepta cualquier id (los de otros grupos no son ObjectId).
USER_ID = r"^[A-Za-z0-9_-]{1,64}$"
MAX_IDS = 50


class UserListParams(serializers.Serializer):
    ids = serializers.CharField(
        help_text="Hasta 50 userId separados por comas. Devuelve uno por id, en el orden pedido.",
    )
