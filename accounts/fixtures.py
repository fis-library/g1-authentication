"""Datos fijos del stub de A1, sin MongoDB. Se borra cuando A4 haga la consulta real.

Hay 4 lectores fijos (con forma de ObjectId, para probar avatar, iniciales y cuenta eliminada).
Para cualquier otro id se inventa un lector estable, para que los demás grupos vean un nombre con
los ids de sus tokens dummy (p. ej. `dummy-u-123` → `lector_u_123`).
"""
import re

USERS = [
    {
        "id": "675a1f0c2b9e4a0012345601",
        "username": "ana_lectora",
        "avatar_url": "https://cdn.buks.example/avatars/675a1f0c2b9e4a0012345601.jpg",
        "deleted": False,
    },
    {
        "id": "675a1f0c2b9e4a0012345602",
        "username": "lectora_macondo",
        "avatar_url": "https://cdn.buks.example/presets/moon.png",
        "deleted": False,
    },
    {
        "id": "675a1f0c2b9e4a0012345603",
        "username": "pepe_basico",
        "avatar_url": None,  # Usa iniciales.
        "deleted": False,
    },
    {
        "id": "675a1f0c2b9e4a0012345699",
        "username": None,
        "avatar_url": None,
        "deleted": True,
    },
]

_BY_ID = {user["id"]: user for user in USERS}


def fake_user(user_id):
    """Lector inventado y siempre igual para un id: username con los 6 últimos caracteres e iniciales."""
    suffix = re.sub(r"[^A-Za-z0-9_]", "_", user_id[-6:])
    return {"id": user_id, "username": f"lector_{suffix}", "avatar_url": None, "deleted": False}


def get_users(ids):
    """Uno por id, en el orden pedido: el fijo si existe y, si no, uno inventado."""
    return [_BY_ID.get(i) or fake_user(i) for i in ids]
