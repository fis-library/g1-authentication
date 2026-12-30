"""Configuración del micro de Auth.

Toda la configuración entra por variables de entorno (conventions.md §6).
En local se puede usar un fichero `.env` en la raíz (no se sube al repo).
"""
import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured
from pymongo.uri_parser import parse_uri

BASE_DIR = Path(__file__).resolve().parent.parent

try:  # Solo para desarrollo local: en la imagen no hay .env.
    from dotenv import load_dotenv

    load_dotenv(BASE_DIR / ".env")
except ImportError:  # pragma: no cover
    pass


def env_list(name, default=""):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


ENV = os.environ.get("ENV", "local")
if ENV not in ("local", "ci", "prod"):
    # Sin esto, un `ENV=production` arrancaría como local: con el dummy y sin exigir los secretos.
    raise ImproperlyConfigured(f"ENV tiene que ser local, ci o prod, no {ENV!r}")
IS_PROD = ENV == "prod"

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if IS_PROD:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY es obligatoria con ENV=prod")
    SECRET_KEY = "insecure-dev-key-solo-para-local"

# --- JWT ---------------------------------------------------------------------
# Clave privada RSA en PEM. Se puede escribir en una sola línea, con \n en vez de saltos de línea.
JWT_PRIVATE_KEY = os.environ.get("AUTH_JWT_PRIVATE_KEY", "").replace("\\n", "\n").strip()
if IS_PROD and not JWT_PRIVATE_KEY:
    raise ImproperlyConfigured("AUTH_JWT_PRIVATE_KEY es obligatoria con ENV=prod")
# Sin clave, en local se crea una aquí (accounts/keys.py). No se sube a git.
JWT_DEV_KEY_FILE = BASE_DIR / ".dev" / "jwt-private.pem"
# `Bearer dummy-<userId>`: solo para pruebas, nunca en producción. Se retira en A4.
ALLOW_DUMMY_TOKEN = not IS_PROD

# Exigir el email verificado para entrar. Apagado hasta A8: todavía no se puede verificar.
REQUIRE_EMAIL_VERIFICATION = os.environ.get("AUTH_REQUIRE_EMAIL_VERIFICATION", "0") == "1"

DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")

INSTALLED_APPS = [
    # Sin django.contrib.auth: el modelo de usuario es propio (accounts/models.py).
    "rest_framework",
    "drf_spectacular",
    "accounts",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
APPEND_SLASH = False

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {"context_processors": ["django.template.context_processors.request"]},
    }
]

# --- MongoDB -----------------------------------------------------------------
MONGODB_URI = os.environ.get("MONGODB_URI")
if not MONGODB_URI:
    if IS_PROD:
        raise ImproperlyConfigured("MONGODB_URI es obligatoria con ENV=prod")
    MONGODB_URI = "mongodb://localhost:27017/buks_authentication"

# Las URI de Docker y de Atlas no llevan la base en la ruta; por eso va en su propia variable.
MONGODB_DB_NAME = (
    os.environ.get("MONGODB_DB_NAME") or parse_uri(MONGODB_URI)["database"] or "buks_authentication"
)

DATABASES = {
    "default": {
        "ENGINE": "django_mongodb_backend",
        "HOST": MONGODB_URI,
        "NAME": MONGODB_DB_NAME,
        "OPTIONS": {
            "serverSelectionTimeoutMS": int(os.environ.get("AUTH_MONGODB_TIMEOUT_MS", "3000")),
        },
    }
}
DEFAULT_AUTO_FIELD = "django_mongodb_backend.fields.ObjectIdAutoField"

# --- Internacionalización ----------------------------------------------------
LANGUAGE_CODE = "es-es"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# --- API ---------------------------------------------------------------------
API_PREFIX = "api/v1/authentication/"

REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["djangorestframework_camel_case.render.CamelCaseJSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["djangorestframework_camel_case.parser.CamelCaseJSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": ["accounts.authentication.BearerAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "UNAUTHENTICATED_USER": None,
    "UNAUTHENTICATED_TOKEN": None,
    "EXCEPTION_HANDLER": "accounts.errors.exception_handler",
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
}

SPECTACULAR_SETTINGS = {
    "TITLE": "bUkS · Auth",
    "DESCRIPTION": "Micro de Auth (G1). Esqueleto A1: `users?ids=` es un stub con datos fijos.",
    "VERSION": "0.1.0",
    "OAS_VERSION": "3.1.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "SCHEMA_PATH_PREFIX": r"/api/v1/authentication",
    "COMPONENT_SPLIT_REQUEST": True,
    "POSTPROCESSING_HOOKS": [
        "drf_spectacular.contrib.djangorestframework_camel_case.camelize_serializer_fields",
        "drf_spectacular.hooks.postprocess_schema_enums",
    ],
}

# --- Logs --------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
}
