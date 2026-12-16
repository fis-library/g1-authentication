"""Extensiones de drf-spectacular."""
from drf_spectacular.extensions import OpenApiAuthenticationExtension


class DummyBearerScheme(OpenApiAuthenticationExtension):
    target_class = "accounts.authentication.DummyBearerAuthentication"
    name = "bearerAuth"

    def get_security_definition(self, auto_schema):
        return {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "De momento, `dummy-<userId>`. Con A2, el JWT RS256.",
        }
