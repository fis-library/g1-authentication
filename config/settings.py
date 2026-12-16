"""
Configuración del micro de Auth (g1-authentication).

Toda la configuración entra por variables de entorno (conventions.md §6).
La plantilla con todas las variables está en `.env.example`.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from pymongo.uri_parser import parse_uri as parse_mongo_uri

BASE_DIR = Path(__file__).resolve().parent.parent

SERVICE_NAME = "authentication"
API_PREFIX = f"api/v1/{SERVICE_NAME}/"


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


# --- Entorno ----------------------------------------------------------------

ENV = os.environ.get("ENV", "local")  # local / ci / prod
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"  # se lee como == "1", no con bool()
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
PORT = int(os.environ.get("PORT", "8000"))

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if ENV == "prod":
        raise ImproperlyConfigured("DJANGO_SECRET_KEY es obligatoria en prod.")
    SECRET_KEY = "insecure-dev-key-only-for-local-and-ci"

ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

# --- Aplicaciones -------------------------------------------------------------
# Sin django.contrib.auth/admin: los usuarios los gestiona este micro con su
# propio modelo (llega con la persistencia real). DRF funciona sin ellos porque
# UNAUTHENTICATED_USER es None y la autenticación es propia.

INSTALLED_APPS = [
    "django_mongodb_backend",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "drf_spectacular",
    "core",
    "accounts",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
    }
]

# --- MongoDB --------------------------------------------------------------------
# MONGODB_URI incluye el nombre de la base (buks_authentication, conventions.md §1).

MONGODB_URI = os.environ.get("MONGODB_URI", "mongodb://localhost:27017/buks_authentication")
MONGODB_DB_NAME = parse_mongo_uri(MONGODB_URI).get("database") or f"buks_{SERVICE_NAME}"

DATABASES = {
    "default": {
        "ENGINE": "django_mongodb_backend",
        "HOST": MONGODB_URI,
        "NAME": MONGODB_DB_NAME,
        # Que /ready responda rápido (503) si Mongo no está, en vez de esperar 30 s.
        "OPTIONS": {"serverSelectionTimeoutMS": 3000, "connectTimeoutMS": 3000},
    }
}
DEFAULT_AUTO_FIELD = "django_mongodb_backend.fields.ObjectIdAutoField"

# --- Internacionalización -----------------------------------------------------

LANGUAGE_CODE = "es-es"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"

# --- CORS -------------------------------------------------------------------------

CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")

# --- DRF ------------------------------------------------------------------------
# camelCase en JSON (conventions.md §3), errores {code, message, details?},
# paginación limit/offset y auth dummy (conventions.md §4, fase de transición).

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["djangorestframework_camel_case.render.CamelCaseJSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["djangorestframework_camel_case.parser.CamelCaseJSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": ["core.authentication.DummyBearerAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "core.pagination.LimitOffsetPagination",
    "PAGE_SIZE": 20,
    "EXCEPTION_HANDLER": "core.exceptions.exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "UNAUTHENTICATED_USER": None,
    "UNAUTHENTICATED_TOKEN": None,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "bUkS · Authentication API",
    "DESCRIPTION": (
        "Micro de autenticación, perfiles y planes de bUkS (G1). "
        "**Fase de transición:** las respuestas son stubs con datos fijos y la "
        "autenticación acepta `Authorization: Bearer dummy-<userId>`."
    ),
    "VERSION": "0.1.0",
    "OAS_VERSION": "3.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": rf"/{API_PREFIX}",
    "COMPONENT_SPLIT_REQUEST": True,
    "CAMELIZE_NAMES": False,
    "ENUM_NAME_OVERRIDES": {
        "Plan": "accounts.serializers.PLAN_CHOICES",
        "AccountStatusValue": "accounts.serializers.ACCOUNT_STATUS",
        "SubscriptionStatus": "accounts.serializers.SUBSCRIPTION_STATUS",
        "HealthStatusValue": ["ok"],
    },
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.hooks.postprocess_schema_enums",
        "drf_spectacular.contrib.djangorestframework_camel_case.camelize_serializer_fields",
    ],
}

# --- Logs -------------------------------------------------------------------------
# Por stdout (conventions.md §7). El formato JSON con requestId llega con la observabilidad.

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "plain": {"format": f"%(asctime)s %(levelname)s {SERVICE_NAME} %(name)s %(message)s"}
    },
    "handlers": {"console": {"class": "logging.StreamHandler", "formatter": "plain"}},
    "root": {"handlers": ["console"], "level": LOG_LEVEL},
}
