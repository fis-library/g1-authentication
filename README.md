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
**Authorize** y escribe `dummy-<userId>`, por ejemplo `dummy-u-123`.

### Con el gateway

Lo normal es usar el compose global de [`app`](https://github.com/fis-library/app). Para conectar solo este
micro, con el [gateway](https://github.com/fis-library/gateway) ya arrancado:

```bash
docker network connect --alias authentication buks buks-authentication-app-1
curl http://localhost:8080/api/v1/authentication/health
```

Hay que repetirlo cada vez que se vuelva a crear el contenedor. CORS lo configura el gateway, no el micro.

## Variables de entorno

Están todas en [`.env.example`](.env.example). Con `ENV=prod`, `DJANGO_SECRET_KEY` y `MONGODB_URI` son
obligatorias.

La base de datos es la de `MONGODB_DB_NAME`. Si falta, la que lleve `MONGODB_URI` en la ruta y, si no,
`buks_authentication`.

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
