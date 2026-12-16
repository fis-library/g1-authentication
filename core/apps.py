from django.apps import AppConfig


class CoreConfig(AppConfig):
    name = "core"
    verbose_name = "Base común (salud, errores, auth dummy, paginación)"

    def ready(self):
        from core import schema  # noqa: F401 - registra la extensión de OpenAPI
