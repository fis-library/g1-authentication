"""Datos fijos del stub de A1, sin MongoDB. Se borra cuando A4 haga la consulta real.

Los ids ya tienen forma de ObjectId para que otros micros puedan guardarlos.
"""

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


def get_users(ids):
    """Los que existen, en el orden pedido."""
    return [_BY_ID[i] for i in ids if i in _BY_ID]
