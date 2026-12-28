"""MongoDB borra solo los refresh tokens caducados. Django no sabe declarar un índice TTL en el modelo."""
from django.db import migrations

INDEX = "refresh_tokens_ttl"


def create_index(apps, schema_editor):
    schema_editor.connection.database["refresh_tokens"].create_index("expires_at", name=INDEX, expireAfterSeconds=0)


def drop_index(apps, schema_editor):
    schema_editor.connection.database["refresh_tokens"].drop_index(INDEX)


class Migration(migrations.Migration):

    dependencies = [("accounts", "0001_initial")]

    operations = [migrations.RunPython(create_index, drop_index)]
