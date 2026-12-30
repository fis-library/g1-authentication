"""Crea una cuenta de administrador, ya activa. La contraseña se pide por teclado."""
from getpass import getpass

from django.core.management.base import BaseCommand, CommandError

from accounts.errors import ApiError
from accounts.models import User
from accounts.serializers import AccountSerializer
from accounts.services import create_user


class Command(BaseCommand):
    help = "Crea una cuenta de administrador (pide la contraseña por teclado)."

    def add_arguments(self, parser):
        parser.add_argument("--username", required=True)
        parser.add_argument("--email", required=True)

    def handle(self, *args, username, email, **options):
        password = getpass("Contraseña: ")
        if password != getpass("Repítela: "):
            raise CommandError("Las contraseñas no coinciden.")

        data = AccountSerializer(data={"username": username, "email": email, "password": password})
        if not data.is_valid():
            raise CommandError("\n".join(f"{field}: {' '.join(errors)}" for field, errors in data.errors.items()))
        try:
            user = create_user(**data.validated_data, roles=["admin"], status=User.Status.ACTIVE)
        except ApiError as exc:
            raise CommandError(exc.message) from exc
        self.stdout.write(self.style.SUCCESS(f"Administrador {user.username} creado (id {user.pk})"))
