"""
Serializers de los stubs, con los nombres de `components.schemas` de
docs/openapi/authentication.yaml (API1). Los campos van en snake_case en Python;
djangorestframework-camel-case los pasa a camelCase en el JSON.

Con COMPONENT_SPLIT_REQUEST, drf-spectacular añade el sufijo «Request» a los
componentes de entrada: `RegisterSerializer` → `RegisterRequest`.
"""

from rest_framework import serializers

PLAN_CHOICES = ["BASIC", "MEDIUM", "ADVANCED"]
ACCOUNT_STATUS = ["PENDING_VERIFICATION", "ACTIVE", "DELETED"]
ROLES = ["user", "admin"]
SUBSCRIPTION_STATUS = ["ACTIVE", "CANCELLED", "EXPIRED"]


# --- Sesión ---------------------------------------------------------------------


class RegisterSerializer(serializers.Serializer):
    username = serializers.CharField(help_text="3–20 caracteres; letras, números y guion bajo.")
    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, help_text="Al menos 8 caracteres y un número.")
    accepted_terms = serializers.BooleanField()


class RegisterResponseSerializer(serializers.Serializer):
    id = serializers.CharField()
    username = serializers.CharField()
    email = serializers.EmailField()
    status = serializers.ChoiceField(choices=ACCOUNT_STATUS)
    created_at = serializers.DateTimeField()


class LoginSerializer(serializers.Serializer):
    identifier = serializers.CharField(help_text="Email o nombre de usuario.")
    password = serializers.CharField(write_only=True)


class RefreshSerializer(serializers.Serializer):
    refresh_token = serializers.CharField()


class TokenPairSerializer(serializers.Serializer):
    access_token = serializers.CharField(help_text="Fase de transición: `dummy-<userId>`. JWT RS256 en A2.")
    token_type = serializers.ChoiceField(choices=["Bearer"])
    expires_in = serializers.IntegerField(help_text="Segundos de vida del access token (900).")
    refresh_token = serializers.CharField(help_text="Token opaco, solo lo acepta Auth.")
    refresh_expires_in = serializers.IntegerField(help_text="Segundos de vida del refresh token (604800).")


# --- Usuarios -------------------------------------------------------------------


class AvatarSerializer(serializers.Serializer):
    type = serializers.ChoiceField(choices=["upload", "preset", "initials"])
    preset_id = serializers.CharField(required=False, help_text="Solo con `preset`.")
    url = serializers.URLField(allow_null=True, required=False, help_text="Con `upload` y `preset`.")


class MeSerializer(serializers.Serializer):
    id = serializers.CharField()
    username = serializers.CharField()
    email = serializers.EmailField()
    pending_email = serializers.EmailField(allow_null=True)
    bio = serializers.CharField(allow_null=True, max_length=160)
    avatar = AvatarSerializer()
    auth_methods = serializers.ListField(child=serializers.ChoiceField(choices=["password", "google"]))
    roles = serializers.ListField(child=serializers.ChoiceField(choices=ROLES))
    status = serializers.ChoiceField(choices=ACCOUNT_STATUS)
    member_since = serializers.DateTimeField()
    plan = serializers.ChoiceField(
        choices=PLAN_CHOICES, help_text="Solo para mostrarlo; las restricciones las decide SPACE."
    )


class PublicProfileSerializer(serializers.Serializer):
    id = serializers.CharField()
    username = serializers.CharField()
    avatar = AvatarSerializer()
    bio = serializers.CharField(allow_null=True)
    member_since = serializers.DateTimeField()


class UserSummarySerializer(serializers.Serializer):
    id = serializers.CharField()
    username = serializers.CharField(allow_null=True, help_text="`null` si la cuenta se eliminó.")
    avatar_url = serializers.URLField(allow_null=True, help_text="`null` si usa iniciales o se eliminó.")
    deleted = serializers.BooleanField()


class _PageMeta(serializers.Serializer):
    total = serializers.IntegerField()
    limit = serializers.IntegerField()
    offset = serializers.IntegerField()


class UserSummaryPageSerializer(_PageMeta):
    items = UserSummarySerializer(many=True)


class PublicProfilePageSerializer(_PageMeta):
    items = PublicProfileSerializer(many=True)


# --- Pricing --------------------------------------------------------------------


class PricingFeatureSerializer(serializers.Serializer):
    name = serializers.CharField(help_text="`<micro>.<feature>` (conventions.md §5).")
    display_name = serializers.CharField()
    icon = serializers.CharField(allow_null=True, required=False)
    section = serializers.CharField()
    highlighted = serializers.BooleanField()
    value_type = serializers.ChoiceField(choices=["BOOLEAN", "NUMERIC", "TEXT"])
    period = serializers.ChoiceField(choices=["MONTHLY"], allow_null=True, required=False)


class PricingPlanSerializer(serializers.Serializer):
    name = serializers.ChoiceField(choices=PLAN_CHOICES)
    price = serializers.FloatField(help_text="Precio mensual.")
    features = serializers.DictField(help_text="Valor de cada feature o límite en este plan.")


class PricingAddOnSerializer(serializers.Serializer):
    name = serializers.CharField()
    display_name = serializers.CharField()
    description = serializers.CharField(required=False)
    price = serializers.FloatField()
    per_unit = serializers.BooleanField()
    available_for = serializers.ListField(child=serializers.ChoiceField(choices=PLAN_CHOICES))


class PricingSerializer(serializers.Serializer):
    version = serializers.CharField()
    currency = serializers.CharField()
    plans = PricingPlanSerializer(many=True)
    add_ons = PricingAddOnSerializer(many=True)
    features = PricingFeatureSerializer(many=True)


class ScheduledChangeSerializer(serializers.Serializer):
    plan = serializers.ChoiceField(choices=PLAN_CHOICES)
    effective_at = serializers.DateTimeField()


class BillingSerializer(serializers.Serializer):
    monthly_total = serializers.FloatField()
    currency = serializers.CharField()
    renews_on = serializers.DateTimeField(allow_null=True)
    scheduled_change = ScheduledChangeSerializer(allow_null=True)


class UsageItemSerializer(serializers.Serializer):
    feature = serializers.CharField()
    section = serializers.CharField()
    used = serializers.IntegerField(min_value=0)
    limit = serializers.IntegerField(allow_null=True, min_value=0)
    period = serializers.ChoiceField(choices=["MONTHLY"], required=False)


class SubscriptionSerializer(serializers.Serializer):
    plan = serializers.ChoiceField(choices=PLAN_CHOICES)
    add_ons = serializers.DictField(child=serializers.IntegerField(min_value=0),
                                    help_text="Cantidad contratada de cada add-on.")
    pricing_version = serializers.CharField()
    status = serializers.ChoiceField(choices=SUBSCRIPTION_STATUS)
    billing = BillingSerializer()
    usage = UsageItemSerializer(many=True)


class PricingTokenSerializer(serializers.Serializer):
    pricing_token = serializers.CharField(help_text="JWT de SPACE con las features y límites del usuario.")
    expires_at = serializers.DateTimeField()
