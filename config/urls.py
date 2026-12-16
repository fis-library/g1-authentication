from django.conf import settings
from django.urls import include, path
from drf_spectacular.views import SpectacularJSONAPIView, SpectacularSwaggerView

from core.views import HealthView, ReadyView

prefix = settings.API_PREFIX  # "api/v1/authentication/"

urlpatterns = [
    path(f"{prefix}health", HealthView.as_view(), name="health"),
    path(f"{prefix}ready", ReadyView.as_view(), name="ready"),
    path(f"{prefix}openapi.json", SpectacularJSONAPIView.as_view(), name="openapi"),
    path(f"{prefix}docs", SpectacularSwaggerView.as_view(url_name="openapi"), name="docs"),
    path(prefix, include("accounts.urls")),
]

# Errores fuera de DRF (ruta inexistente, fallo interno) con el formato común.
handler404 = "core.views.not_found"
handler500 = "core.views.server_error"
