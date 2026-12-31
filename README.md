# g1-authentication

Micro de **Auth** de bUkS: cuentas, sesión, perfiles y planes de los lectores.

Django 5.2 + DRF + `django-mongodb-backend` + drf-spectacular, con Python 3.12.

## Arrancar en local

### Con Docker

Levanta el micro y su MongoDB:

```bash
cp .env.example .env               # y cambia los CAMBIAME de Django y de MongoDB
docker compose up --build
```

El usuario y la contraseña de `MONGODB_URI` son los mismos que en `MONGO_INITDB_*`. Mejor solo con letras
y números. Los `CAMBIAME` de "Servicios" todavía no se usan.

En menos de un minuto, `docker compose ps` muestra `app` como `healthy`. El micro queda en el puerto 8000 y
MongoDB en el 27017; se cambian con `APP_PORT` y `MONGO_PORT`. Auth usa 8000 y 27017 y Catálogo 8001 y 27018,
para poder tener los dos levantados a la vez.

`docker compose down` lo para; con `-v` borra también los datos.

### Con `runserver`

Para programar sin reconstruir la imagen. Con el `.env` ya creado, levanta solo MongoDB:

```bash
docker compose up -d db
```

En el `.env`, cambia `db:27017` por `localhost:27017` en `MONGODB_URI`: el nombre `db` solo existe dentro de
Docker. Para volver a levantar el micro con Docker, deshaz ese cambio.

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
python manage.py runserver 8000
```

Swagger en <http://localhost:8000/api/v1/authentication/docs>. Para las rutas protegidas, pulsa
**Authorize** y pega un token de acceso ([cómo conseguirlo](#tokens-jwt)).

### Con el gateway

Lo normal es usar el compose global de [`app`](https://github.com/fis-library/app). Para conectar solo este
micro, con el [gateway](https://github.com/fis-library/gateway) ya arrancado:

```bash
docker network connect --alias authentication buks buks-authentication-app-1
curl http://localhost:8080/api/v1/authentication/health
```

Hay que repetirlo cada vez que se vuelva a crear el contenedor. CORS lo configura el gateway, no el micro.

## Variables de entorno

Están todas en [`.env.example`](.env.example). `ENV` solo admite `local` (por defecto), `ci` y `prod`.
Con `ENV=prod`, `DJANGO_SECRET_KEY`, `MONGODB_URI` y `AUTH_JWT_PRIVATE_KEY` son obligatorias.

La base de datos es la de `MONGODB_DB_NAME`. Si falta, la que lleve `MONGODB_URI` en la ruta y, si no,
`buks_authentication`.

## Tokens (JWT)

Auth firma los tokens con RS256 y es el único con la clave privada. Los demás micros los validan con la
pública, como explica la [guía](https://github.com/fis-library/docs/blob/main/infrastructure/jwt-guide.md).

| Entorno | Clave privada |
|---|---|
| Producción | `AUTH_JWT_PRIVATE_KEY`. Si falta o no es válida, el micro no arranca |
| Local | Si la variable está vacía, se crea una en `.dev/` y se reutiliza. En Docker dura lo que el contenedor |
| Tests | Una nueva en memoria en cada ejecución |

Auth no acepta el token de pruebas `dummy-<userId>`, tampoco en local.

Para conseguir un token, regístrate y haz login:

```bash
API=http://localhost:8000/api/v1/authentication
curl -X POST $API/register -H "Content-Type: application/json" \
  -d '{"username": "ana_lectora", "email": "ana@example.com", "password": "lecturas2026", "acceptedTerms": true}'
curl -X POST $API/login -H "Content-Type: application/json" \
  -d '{"identifier": "ana_lectora", "password": "lecturas2026"}'
```

## Cuentas

- El email y el nombre de usuario son únicos, sin distinguir mayúsculas de minúsculas.
- La cuenta nace en `PENDING_VERIFICATION`. Con `AUTH_REQUIRE_EMAIL_VERIFICATION=0` puede entrar igualmente. Se
  pondrá a 1 en A8, cuando se pueda verificar el email.

### Sesiones

El token de acceso dura 15 minutos. `refresh` lo renueva con el refresh token, que dura 7 días y se cambia por uno
nuevo en cada uso:

- Repetir uno ya usado vale durante 10 segundos, por si dos pestañas renuevan a la vez. Después se toma por un robo:
  se cierran todas las sesiones de la cuenta.
- `logout` cierra la sesión de ese refresh token y `logout-all`, todas las del usuario. El token de acceso ya emitido
  sigue valiendo hasta que caduca.
- MongoDB borra solo los refresh tokens caducados, con un índice TTL.

### Perfil público

Todos los usuarios con sesión pueden ver el `id`, el nombre, el avatar, la bio y la fecha de alta de los demás. El email,
los roles y el estado de la cuenta no salen nunca. El avatar y la bio llegan con A3: hasta entonces, `avatarUrl` y `bio`
son `null` y `avatar` es `{"type": "initials"}`.

| | `users?ids=` | `users?username=` | `users/{userId}` |
|---|---|---|---|
| No existe | Se omite | Lista vacía | `404 USER_NOT_FOUND` |
| Cuenta eliminada | `deleted: true`, sin nombre ni avatar | Lista vacía | `410 USER_DELETED` |
| Sin verificar | Como las demás | Como las demás | Como las demás |

- `?ids=` admite hasta 50 ids, separados por comas. Responde en el orden pedido y sin repetir. Como los que no existen se
  omiten, busca cada usuario por su `id`, no por su posición.
- `?username=` no distingue mayúsculas de minúsculas.
- Sin filtro, con los dos o con uno repetido (`?ids=a&ids=b`), responde `400 INVALID_FILTER`.

```bash
curl -H "Authorization: Bearer $TOKEN" "$API/users?username=ana_lectora"
```

### Administradores

Para crear uno (pide la contraseña por teclado):

```bash
python manage.py create_admin --username jefa --email jefa@example.com
```

Con Docker, el mismo comando detrás de `docker compose exec app`.

## Endpoints

Prefijo `/api/v1/authentication/`. Todas las rutas piden `Authorization: Bearer <token>`
salvo `register`, `login`, `refresh`, `logout`, `health`, `ready`, `.well-known/jwks.json`, `docs` y `openapi.json`.

| Método | Ruta | Para qué |
|---|---|---|
| GET | `health` | Liveness, sin tocar la base de datos |
| GET | `ready` | 200 si conecta con MongoDB; si no, 503 |
| GET | `.well-known/jwks.json` | Clave pública para validar los tokens |
| GET | `docs`, `openapi.json` | Swagger UI y esquema OpenAPI |
| POST | `register` | Crear una cuenta |
| POST | `login` | Entrar con email o usuario; devuelve los tokens |
| POST | `refresh` | Cambiar el refresh token por un par de tokens nuevo |
| POST | `logout` | Cerrar la sesión de un refresh token |
| POST | `logout-all` | Cerrar todas las sesiones del usuario |
| GET | `users?ids=a,b` | Nombre y avatar de hasta 50 lectores, para otros micros |
| GET | `users?username=x` | Buscar un lector por su nombre: 0 o 1 perfiles públicos |
| GET | `users/{userId}` | Perfil público de un lector |

## Eventos

Ninguno todavía.

## Tests

```bash
docker compose up -d db
pytest
```

Necesitan MongoDB: usan el de `MONGODB_URI`, en una base aparte (`test_...`) que se borra al acabar. Con el `.env`
preparado para `runserver` no hay que configurar nada más.

Los de `tests/out_of_process` llaman por HTTP al micro ya levantado y solo se ejecutan si se piden. `BASE_URL` cambia la
dirección (por defecto, `http://localhost:8000`):

```bash
pytest tests/out_of_process -m e2e
```

Antes de subir cambios, pasa también el lint: `ruff check .` (con `--fix` arregla lo que puede).

La CI ([`ci.yml`](.github/workflows/ci.yml)) pasa el lint, la validación del OpenAPI y todos los tests en cada PR y en
cada push a `develop` o `main`. En esos push, si todo está en verde, publica la imagen en GHCR.

El job `Contrato` compara el OpenAPI del código con el acordado en `fis-library/docs`
([`compare_openapi.py`](scripts/compare_openapi.py)). De momento solo informa.

## Estructura

```
config/              settings y urls
accounts/
  views.py           endpoints
  services.py        registro, credenciales, sesiones y perfiles públicos
  models.py          lo que se guarda en MongoDB
  serializers.py     forma de respuestas y parámetros (y del OpenAPI)
  keys.py            clave que firma los tokens y su parte pública
  tokens.py          crear y validar el JWT
  authentication.py  usuario de la petición, según su JWT
  management/        comandos ensure_jwt_key y create_admin
  errors.py          formato de error {code, message, details?}
tests/
  in_process/        con el cliente de Django
  out_of_process/    contra el micro levantado (marca e2e)
```
