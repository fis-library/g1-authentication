"""
Datos fijos de los stubs (fase de transición).

Se sustituyen por MongoDB y SPACE en las tareas siguientes (A2 en adelante).
Los ids son ObjectId serializados (conventions.md §3).
Las claves de los diccionarios que se devuelven tal cual (features, add-ons) no
llevan guion bajo, para que el renderer camelCase no las cambie.
"""

ANA_ID = "675a1f0c2b9e4a0012345601"
MACONDO_ID = "675a1f0c2b9e4a0012345602"
PEPE_ID = "675a1f0c2b9e4a0012345603"
PENDING_ID = "675a1f0c2b9e4a0012345604"
DELETED_ID = "675a1f0c2b9e4a0012345699"

USERS = {
    ANA_ID: {
        "id": ANA_ID,
        "username": "ana_lectora",
        "email": "ana.lectora@gmail.com",
        "pending_email": None,
        "bio": "Leo sobre todo novela latinoamericana.",
        "avatar": {"type": "upload", "url": f"https://cdn.buks.example/avatars/{ANA_ID}.jpg"},
        "auth_methods": ["password", "google"],
        "member_since": "2025-11-04T10:00:00Z",
        "plan": "MEDIUM",
        "roles": ["user"],
        "status": "ACTIVE",
        "deleted": False,
    },
    MACONDO_ID: {
        "id": MACONDO_ID,
        "username": "lectora_macondo",
        "email": "macondo@proton.me",
        "pending_email": None,
        "bio": "Todo lo que sea realismo mágico me vale.",
        "avatar": {"type": "preset", "preset_id": "moon", "url": "https://cdn.buks.example/presets/moon.png"},
        "auth_methods": ["password"],
        "member_since": "2025-03-12T09:00:00Z",
        "plan": "ADVANCED",
        "roles": ["user", "admin"],
        "status": "ACTIVE",
        "deleted": False,
    },
    PEPE_ID: {
        "id": PEPE_ID,
        "username": "pepe_basico",
        "email": "pepe@example.com",
        "pending_email": None,
        "bio": "Esta bio no se ve en el perfil público porque estoy en BASIC.",
        "avatar": {"type": "preset", "preset_id": "owl", "url": "https://cdn.buks.example/presets/owl.png"},
        "auth_methods": ["google"],
        "member_since": "2026-01-20T08:30:00Z",
        "plan": "BASIC",
        "roles": ["user"],
        "status": "ACTIVE",
        "deleted": False,
    },
    PENDING_ID: {
        "id": PENDING_ID,
        "username": "sin_verificar",
        "email": "pendiente@example.com",
        "pending_email": None,
        "bio": None,
        "avatar": {"type": "initials", "url": None},
        "auth_methods": ["password"],
        "member_since": "2026-12-15T18:00:00Z",
        "plan": "BASIC",
        "roles": ["user"],
        "status": "PENDING_VERIFICATION",
        "deleted": False,
    },
    DELETED_ID: {
        "id": DELETED_ID,
        "username": None,
        "email": None,
        "pending_email": None,
        "bio": None,
        "avatar": {"type": "initials", "url": None},
        "auth_methods": [],
        "member_since": "2025-06-01T12:00:00Z",
        "plan": "BASIC",
        "roles": ["user"],
        "status": "DELETED",
        "deleted": True,
    },
}

INITIALS_AVATAR = {"type": "initials", "url": None}


def get_user(user_id):
    return USERS.get(user_id)


def find_by_username(username):
    return next(
        (u for u in USERS.values() if not u["deleted"] and u["username"] == username), None
    )


def find_by_identifier(identifier):
    """Busca por email o por nombre de usuario (login)."""
    identifier = (identifier or "").strip().lower()
    return next(
        (
            u
            for u in USERS.values()
            if not u["deleted"] and identifier in {u["email"], (u["username"] or "").lower()}
        ),
        None,
    )


def synthetic_user(user_id):
    """
    Perfil para un userId que no está en los datos fijos.

    En la fase de transición el resto de grupos usa `dummy-<cualquier id>`, así que
    /users/me devuelve un perfil BASIC inventado en vez de un 404.
    """
    return {
        "id": user_id,
        "username": f"lector_{user_id[-6:]}",
        "email": f"{user_id}@example.com",
        "pending_email": None,
        "bio": None,
        "avatar": INITIALS_AVATAR,
        "auth_methods": ["password"],
        "member_since": "2026-12-01T00:00:00Z",
        "plan": "BASIC",
        "roles": ["user"],
        "status": "ACTIVE",
        "deleted": False,
    }


# --- Pricing (stub de lo que vendrá de SPHERE/SPACE) ----------------------------
# Forma de components.schemas.Pricing en docs/openapi/authentication.yaml.
# Nombres de features `<micro>.<feature>` (conventions.md §5). Valores de ejemplo.

FEATURES = [
    {"name": "catalogue.monthlyBookAdditions", "display_name": "Libros añadidos por ISBN al mes",
     "icon": "book-plus", "section": "catalogue", "highlighted": True, "value_type": "NUMERIC", "period": "MONTHLY"},
    {"name": "catalogue.savedSearches", "display_name": "Búsquedas guardadas",
     "icon": "bookmark", "section": "catalogue", "highlighted": False, "value_type": "NUMERIC", "period": None},
    {"name": "catalogue.advancedSearch", "display_name": "Búsqueda avanzada",
     "icon": "search", "section": "catalogue", "highlighted": False, "value_type": "BOOLEAN", "period": None},
    {"name": "library.books", "display_name": "Libros en tu biblioteca",
     "icon": "library", "section": "library", "highlighted": True, "value_type": "NUMERIC", "period": None},
    {"name": "authentication.fullProfile", "display_name": "Avatar y bio en tu perfil",
     "icon": "user-circle", "section": "authentication", "highlighted": True, "value_type": "BOOLEAN", "period": None},
]

PLAN_VALUES = {
    "BASIC": {"catalogue.monthlyBookAdditions": 0, "catalogue.savedSearches": 0, "catalogue.advancedSearch": False,
              "library.books": 25, "authentication.fullProfile": False},
    "MEDIUM": {"catalogue.monthlyBookAdditions": 3, "catalogue.savedSearches": 1, "catalogue.advancedSearch": True,
               "library.books": 200, "authentication.fullProfile": True},
    "ADVANCED": {"catalogue.monthlyBookAdditions": 5, "catalogue.savedSearches": 5, "catalogue.advancedSearch": True,
                 "library.books": 1000, "authentication.fullProfile": True},
}

PLANS = [
    {"name": "BASIC", "price": 0, "features": PLAN_VALUES["BASIC"]},
    {"name": "MEDIUM", "price": 2.99, "features": PLAN_VALUES["MEDIUM"]},
    {"name": "ADVANCED", "price": 5.99, "features": PLAN_VALUES["ADVANCED"]},
]

ADD_ONS = [
    {"name": "catalogue.extraBookAdditions", "display_name": "Más altas por ISBN",
     "description": "+5 altas al mes.", "price": 0.99, "per_unit": True, "available_for": ["MEDIUM", "ADVANCED"]},
    {"name": "notifications.telegramBot", "display_name": "Avisos por Telegram",
     "description": "Recibe tus avisos de bUkS en un bot de Telegram.", "price": 0.99, "per_unit": False,
     "available_for": ["MEDIUM", "ADVANCED"]},
]

PRICING = {
    "version": "1.0.0",
    "currency": "EUR",
    "plans": PLANS,
    "add_ons": ADD_ONS,
    "features": FEATURES,
}

USAGE_BY_FEATURE = {
    "catalogue.monthlyBookAdditions": 1,
    "catalogue.savedSearches": 1,
    "library.books": 18,
}
