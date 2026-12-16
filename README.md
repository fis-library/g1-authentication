# g1-authentication

Micro de **Auth** de bUkS: cuentas, sesión, perfiles y planes de los lectores.

Django 5.2 + DRF + `django-mongodb-backend` + drf-spectacular, con Python 3.12.

## Arrancar en local

Hace falta una MongoDB a la que apunte `MONGODB_URI`, porque `runserver` comprueba las
migraciones al arrancar. Por ejemplo:

```bash
docker run -d -p 27017:27017 mongo:7
```

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env
python manage.py runserver 8000
```

Swagger en <http://localhost:8000/api/v1/authentication/docs>. Para las rutas protegidas, pulsa
**Authorize** y escribe `dummy-<userId>`, por ejemplo `dummy-u-123`.

## Variables de entorno

Están todas en [`.env.example`](.env.example), con sus valores por defecto. Con `ENV=prod`,
`DJANGO_SECRET_KEY` y `MONGODB_URI` son obligatorias.

## Endpoints

Prefijo `/api/v1/authentication/`. Todas las rutas piden `Authorization: Bearer dummy-<userId>`
salvo `health`, `ready`, `docs` y `openapi.json`.

| Método | Ruta | Para qué |
|---|---|---|
| GET | `health` | Liveness, sin tocar la base de datos |
| GET | `ready` | 200 si conecta con MongoDB; si no, 503 |
| GET | `docs`, `openapi.json` | Swagger UI y esquema OpenAPI |
| GET | `users?ids=a,b` | Nombre y avatar de hasta 50 lectores, para otros micros |

`users` es un stub sin MongoDB ([`accounts/fixtures.py`](accounts/fixtures.py)), hasta A4:

- Para **cualquier id** (letras, números, `-` y `_`; también los de los tokens dummy, como `u-123`)
  devuelve un lector inventado y siempre igual: `username` = `lector_<6 últimos caracteres>`
  (`u-123` → `lector_u_123`), `avatarUrl: null` (se pintan las iniciales) y `deleted: false`.
- Hay 4 lectores fijos para probar los otros casos:

| id | Caso |
|---|---|
| `675a1f0c2b9e4a0012345601` | `ana_lectora`, con avatar subido |
| `675a1f0c2b9e4a0012345602` | `lectora_macondo`, con avatar predefinido |
| `675a1f0c2b9e4a0012345603` | `pepe_basico`, sin avatar (iniciales) |
| `675a1f0c2b9e4a0012345699` | Cuenta eliminada: `deleted: true`, `username` y `avatarUrl` a `null` |

Con el JWT de A2 los ids serán ObjectId (24 caracteres hexadecimales).

## Eventos

Ninguno todavía.

## Tests

```bash
pytest
```

No necesitan MongoDB.

## Estructura

```
config/              settings y urls
accounts/
  views.py           endpoints
  serializers.py     forma de respuestas y parámetros (y del OpenAPI)
  fixtures.py        datos fijos de los stubs
  authentication.py  Bearer dummy-<userId>
  errors.py          formato de error {code, message, details?}
tests/
  in_process/        con el cliente de Django
  out_of_process/    contra el micro levantado (marca e2e; aún vacío)
```
