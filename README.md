# g1-authentication

Microservicio de **autenticación, perfiles y planes** de bUkS (grupo G1). Django + Django REST
Framework + [`django-mongodb-backend`](https://github.com/mongodb/django-mongodb-backend), Python 3.12.

> **Estado: esqueleto (A1).** Todas las rutas son **stubs con datos fijos** que ya tienen la forma
> final del contrato ([`docs/openapi/authentication.yaml`](https://github.com/fis-library/docs)).
> La autenticación es la de la fase de transición: `Authorization: Bearer dummy-<userId>`.
> El JWT RS256 llega en A2, SPACE en P2 y Google OAuth en A10.

Sigue [`docs/infrastructure/conventions.md`](https://github.com/fis-library/docs/blob/main/infrastructure/conventions.md).

## Arrancar en local

Necesitas Python 3.12 y una MongoDB. La forma más corta de tener Mongo es el `docker-compose.yml`
del repo (solo levanta Mongo; el Dockerfile del micro es la tarea I1).

```bash
# 1. Mongo local (si el 27017 ya está ocupado: AUTH_MONGO_PORT=27018 docker compose up -d)
docker compose up -d

# 2. Entorno de Python
python -m venv .venv            # o: uv venv --python 3.12 .venv
source .venv/bin/activate       # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt

# 3. Variables (ver la tabla de abajo)
cp .env.example .env            # y ajústalo; exporta las variables en tu shell o usa tu IDE

# 4. Servidor en http://localhost:8000
python manage.py migrate
python manage.py runserver
```

Si ya tienes el Mongo de otro micro en el 27017 (por ejemplo el de `g1-catalogue`), puedes usarlo:
cada micro tiene su propia base (`buks_authentication`, `buks_catalogue`).

Comprobación rápida:

```bash
curl localhost:8000/api/v1/authentication/health    # 200 {"status":"ok"}
curl localhost:8000/api/v1/authentication/ready     # 200 si conecta con Mongo, 503 si no
curl -H "Authorization: Bearer dummy-675a1f0c2b9e4a0012345601" localhost:8000/api/v1/authentication/users/me
```

Swagger UI: <http://localhost:8000/api/v1/authentication/docs> · OpenAPI:
<http://localhost:8000/api/v1/authentication/openapi.json>

## Tests

```bash
pytest
```

Los tests de `tests/in_process` no necesitan Mongo: la comprobación de `/ready` se simula.
Los tests out-of-process (marca `e2e`, carpeta `tests/out_of_process`) llegarán con el CI.

## Variables de entorno

Todas entran por entorno; la plantilla completa está en [`.env.example`](.env.example).

| Variable | Por defecto | Para qué |
|---|---|---|
| `PORT` | `8000` | Puerto del micro (lo usa gunicorn en la imagen, tarea I1) |
| `ENV` | `local` | `local`, `ci` o `prod` |
| `LOG_LEVEL` | `INFO` | Nivel de los logs (por stdout) |
| `MONGODB_URI` | `mongodb://localhost:27017/buks_authentication` | Conexión a Mongo **con el nombre de la base**. En prod, la URI de Atlas |
| `DJANGO_SECRET_KEY` | clave insegura de desarrollo | **Obligatoria en `prod`** |
| `DJANGO_DEBUG` | `0` | Se activa solo con `1` |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Lista separada por comas |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:5173` | Orígenes del frontend, separados por comas |
| `AUTH_MONGO_PORT` | `27017` | Solo para `docker compose`: puerto del host para Mongo |

Las de JWT, SPACE, broker, Stripe y Google están comentadas en `.env.example` hasta su tarea.

## Endpoints (stubs)

Prefijo: `/api/v1/authentication/`. JSON en camelCase, errores `{ code, message, details? }`.

| Método | Ruta | Auth | Stub |
|---|---|---|---|
| GET | `health` | — | `{"status":"ok"}`, sin tocar la base |
| GET | `ready` | — | 200, o 503 `NOT_READY` si Mongo no responde |
| POST | `register` | — | 201 + `Location`; 422 `WEAK_PASSWORD` / `INVALID_USERNAME` / `TERMS_NOT_ACCEPTED`; 409 `EMAIL_TAKEN` / `USERNAME_TAKEN`. No guarda nada |
| POST | `login` | — | Tokens `dummy-<id>` para los usuarios de prueba (cualquier contraseña); 401 `INVALID_CREDENTIALS`; 403 `EMAIL_NOT_VERIFIED` con `sin_verificar` |
| POST | `refresh` | — | Acepta `dummy-refresh-<id>`; 401 `INVALID_REFRESH_TOKEN` |
| POST | `logout` | — | 204 siempre (idempotente) |
| POST | `logout-all` | Bearer | 204 |
| GET | `users?ids=a,b` | Bearer | `{items,total,limit,offset}` con `{id, username, avatarUrl, deleted}`; hasta 50 ObjectId |
| GET | `users?username=x` | Bearer | 0 o 1 perfiles públicos |
| GET | `users/{userId}` | Bearer | Perfil público; 404 `USER_NOT_FOUND`; 410 `USER_DELETED` |
| GET | `users/me` | Bearer | Mi cuenta. Un id que no está en los datos fijos recibe un perfil BASIC inventado |
| GET | `pricing` | — | Pricing de ejemplo (planes, add-ons, features) |
| GET | `users/me/subscription` | Bearer | Plan, add-ons, uso y facturación de ejemplo |
| GET | `users/me/pricing-token` | Bearer | JWT **sin firmar** con el plan y las features |

Usuarios de prueba (`accounts/fixtures.py`):

| id | username | plan | Para probar |
|---|---|---|---|
| `675a1f0c2b9e4a0012345601` | `ana_lectora` | MEDIUM | Caso normal |
| `675a1f0c2b9e4a0012345602` | `lectora_macondo` | ADVANCED | Avatar predefinido, rol admin |
| `675a1f0c2b9e4a0012345603` | `pepe_basico` | BASIC | Perfil público sin avatar ni bio |
| `675a1f0c2b9e4a0012345604` | `sin_verificar` | BASIC | Login → 403 `EMAIL_NOT_VERIFIED` |
| `675a1f0c2b9e4a0012345699` | — | — | Cuenta eliminada (`deleted: true`, 410) |

Aún sin stub (están en el contrato): verificación de email, recuperación de contraseña, Google,
`PATCH`/`DELETE users/me`, avatar, cambio de email y de contraseña, cambios de suscripción,
webhook de pagos y `.well-known/jwks.json`.

## Eventos

Todavía no publica ni consume eventos. Publicará `user.deleted`, `user.updated` y
`user.plan.changed` (ver el contrato).

## Estructura

```
config/     settings (solo variables de entorno), urls, wsgi/asgi
core/       health/ready, formato de error, auth dummy, paginación, piezas de OpenAPI
accounts/   stubs de sesión, usuarios y pricing, con sus datos fijos
tests/      in_process/ (pytest + pytest-django)
```
