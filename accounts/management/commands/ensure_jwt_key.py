"""Comprueba la clave del JWT antes de arrancar y, en local, la crea si falta.

El entrypoint lo ejecuta antes de gunicorn: así todos sus procesos leen la misma clave y, si la
clave está mal, el contenedor se para en vez de fallar en el primer login.
"""
from django.core.management.base import BaseCommand

from accounts.keys import get_signing_key


class Command(BaseCommand):
    help = "Comprueba la clave que firma los JWT (en local, la crea si no existe)."

    def handle(self, *args, **options):
        self.stdout.write(f"Clave del JWT lista (kid {get_signing_key().kid})")
