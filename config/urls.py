from django.conf import settings
from django.urls import include, path

urlpatterns = [
    path(settings.API_PREFIX, include("accounts.urls")),
]

handler404 = "accounts.errors.not_found_view"
handler500 = "accounts.errors.server_error_view"
