"""Forma de las respuestas y de los parámetros, que también genera el OpenAPI.

Los campos van en snake_case y se publican en camelCase.
"""
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from .models import User

OBJECT_ID = r"^[a-f0-9]{24}$"
USERNAME = r"^[A-Za-z0-9_]{3,20}$"
MAX_IDS = 50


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


class StrictSerializer(serializers.Serializer):
    """Rechaza los campos que no conoce (`additionalProperties: false` en el contrato)."""

    def to_internal_value(self, data):
        unknown = set(data) - set(self.fields) if isinstance(data, dict) else ()
        errors = {field: ["Este campo no existe."] for field in unknown}
        try:
            value = super().to_internal_value(data)
        except serializers.ValidationError as exc:
            errors.update(exc.detail)
        if errors:
            raise serializers.ValidationError(errors)
        return value


class AccountSerializer(StrictSerializer):
    """Los datos de una cuenta nueva, venga del registro o de create_admin."""

    username = serializers.RegexField(
        USERNAME,
        error_messages={"invalid": "Usa de 3 a 20 letras, números o guiones bajos."},
    )
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(min_length=8, max_length=128, trim_whitespace=False)

    def validate_password(self, value):
        if not any(char.isdigit() for char in value):
            raise serializers.ValidationError("Tiene que llevar al menos un número.")
        return value


class RegisterSerializer(AccountSerializer):
    accepted_terms = serializers.BooleanField(help_text="Tiene que ser true. Se guarda con la fecha")

    def validate_accepted_terms(self, value):
        # Se mira el valor original: BooleanField también da por buenos "yes" o 1.
        if self.initial_data["accepted_terms"] is not True:
            raise serializers.ValidationError("Hay que aceptar los términos.")
        return value


class RegisterResponseSerializer(serializers.Serializer):
    id = serializers.CharField(source="pk")
    username = serializers.CharField()
    email = serializers.EmailField()
    status = serializers.ChoiceField(choices=User.Status.values)
    created_at = serializers.DateTimeField()


class LoginSerializer(StrictSerializer):
    identifier = serializers.CharField(max_length=254, help_text="Email o nombre de usuario")
    password = serializers.CharField(max_length=128, trim_whitespace=False)


class RefreshSerializer(StrictSerializer):
    refresh_token = serializers.CharField(help_text="El último que devolvió el login o el refresh")


class TokenPairSerializer(serializers.Serializer):
    access_token = serializers.CharField(help_text="JWT RS256, para la cabecera Authorization")
    token_type = serializers.ChoiceField(choices=["Bearer"])
    expires_in = serializers.IntegerField(help_text="Segundos de vida del token de acceso")
    refresh_token = serializers.CharField(help_text="Opaco; solo lo acepta Auth")
    refresh_expires_in = serializers.IntegerField(help_text="Segundos de vida del refresh token")


class UserSummarySerializer(serializers.Serializer):
    """Nombre y avatar para los demás micros."""

    id = serializers.RegexField(OBJECT_ID, source="pk")
    username = serializers.SerializerMethodField(help_text="null si la cuenta se eliminó")
    avatar_url = serializers.SerializerMethodField(help_text="null si usa iniciales o se eliminó")
    deleted = serializers.SerializerMethodField()

    def get_username(self, user) -> str | None:
        return None if self.get_deleted(user) else user.username

    @extend_schema_field(serializers.URLField(allow_null=True))
    def get_avatar_url(self, user):
        return None  # Hasta A3 nadie tiene avatar.

    def get_deleted(self, user) -> bool:
        return user.status == User.Status.DELETED


class AvatarSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=["upload", "preset", "initials"])
    preset_id = serializers.CharField(required=False, help_text="Solo con `preset`")
    url = serializers.URLField(required=False, allow_null=True, help_text="Con `upload` y `preset`")


class PublicProfileSerializer(serializers.Serializer):
    """Lo que cualquiera puede ver de un lector. Nunca el email, los roles ni el estado."""

    id = serializers.RegexField(OBJECT_ID, source="pk")
    username = serializers.RegexField(USERNAME)
    avatar = serializers.SerializerMethodField()
    bio = serializers.SerializerMethodField()
    member_since = serializers.DateTimeField(source="created_at")

    # Hasta A3 nadie tiene avatar ni bio.
    @extend_schema_field(AvatarSerializer)
    def get_avatar(self, user):
        return {"type": "initials"}

    def get_bio(self, user) -> str | None:
        return None


UserSummaryPage = paginated(UserSummarySerializer, "UserSummaryPage")
PublicProfilePage = paginated(PublicProfileSerializer, "PublicProfilePage")
