"""Lo que Auth guarda en MongoDB: las cuentas y los refresh tokens.

Los campos con UniqueConstraint llevan además db_index: el índice único que crea django-mongodb-backend es
parcial y MongoDB no lo usa para buscar.
"""
from django.contrib.auth.base_user import AbstractBaseUser
from django.db import models
from django_mongodb_backend.fields import ArrayField


class User(AbstractBaseUser):
    """Una cuenta. De Django solo usa el cifrado de la contraseña, no sus grupos ni permisos."""

    class Status(models.TextChoices):
        PENDING_VERIFICATION = "PENDING_VERIFICATION"
        ACTIVE = "ACTIVE"
        DELETED = "DELETED"

    last_login = None  # Viene de AbstractBaseUser y aquí no se usa.

    username = models.CharField(max_length=20)  # Como lo escribió el usuario.
    username_key = models.CharField(max_length=20, db_index=True)  # En minúsculas: `Ana` y `ana` son el mismo.
    email = models.EmailField(db_index=True)  # En minúsculas.
    status = models.CharField(max_length=20, choices=Status, default=Status.PENDING_VERIFICATION)
    roles = ArrayField(models.CharField(max_length=10))
    terms_accepted_at = models.DateTimeField(null=True)  # Vacío en los admin creados por comando.
    created_at = models.DateTimeField(auto_now_add=True)

    USERNAME_FIELD = "username_key"

    class Meta:
        db_table = "users"
        constraints = [
            models.UniqueConstraint(fields=["username_key"], name="users_username_key_unique"),
            models.UniqueConstraint(fields=["email"], name="users_email_unique"),
        ]

    def save(self, *args, **kwargs):
        self.username_key = self.username.lower()
        self.email = self.email.lower()
        super().save(*args, **kwargs)


class RefreshToken(models.Model):
    """Un refresh token emitido. Se guarda su hash: con lo que hay en la base no se puede entrar."""

    token_hash = models.CharField(max_length=64, db_index=True)
    user = models.ForeignKey(User, on_delete=models.CASCADE)
    session_id = models.CharField(max_length=32, db_index=True)  # El mismo en todas las rotaciones de un login.
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField()
    used_at = models.DateTimeField(null=True)

    class Meta:
        db_table = "refresh_tokens"
        constraints = [models.UniqueConstraint(fields=["token_hash"], name="refresh_tokens_hash_unique")]
