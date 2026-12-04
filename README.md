# App Hábitos — Backend

API REST del proyecto App Hábitos, construida con **FastAPI**, **SQLModel**, **PostgreSQL** y **Alembic**.

> Este repositorio parte del backend de la plantilla
> [fastapi/full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template)
> (© 2019 Sebastián Ramírez, licencia MIT). Se ha convertido en un repositorio
> independiente solo de backend: sin monorepo, sin frontend y sin Traefik.
> Ver [LICENSE](LICENSE).

## Requisitos

- [Docker](https://docs.docker.com/get-docker/) con Docker Compose v2 (`docker compose`).
- Opcional, para trabajar fuera de Docker: [uv](https://docs.astral.sh/uv/) y Python 3.14.

## Estructura

```
app/
├── alembic/          # Migraciones de base de datos
├── api/
│   ├── deps.py       # Dependencias (sesión de BD, usuario actual…)
│   └── routes/       # Endpoints: login, users, utils, private (solo dev)
├── core/             # Configuración (Settings), BD, seguridad
├── crud/             # Acceso a datos, un archivo por dominio (user.py…)
├── models/           # Tablas SQLModel, un archivo por dominio (user.py…)
├── schemas/          # Esquemas de entrada/salida de la API (user.py, auth.py, common.py)
├── services/         # Lógica de negocio (vacío por ahora)
├── email-templates/  # Plantillas HTML de correo
└── main.py           # Aplicación FastAPI
tests/                # Tests con pytest
scripts/              # prestart, test, lint, format
```

## Configuración

Toda la configuración se lee desde el archivo `.env` en la raíz de este repositorio
(`app/core/config.py`). Crea el tuyo a partir del ejemplo:

```bash
cp .env.example .env
```

Para cualquier entorno que no sea local cambia al menos `SECRET_KEY`,
`FIRST_SUPERUSER_PASSWORD` y `POSTGRES_PASSWORD` (con `FASTAPI_ENV` vacío, la app
se niega a arrancar si alguno sigue siendo `changethis`). Puedes generar un secreto con:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

## Cómo levantar el entorno

```bash
docker compose up -d --build
```

Esto arranca:

| Servicio  | URL                          | Descripción                                   |
|-----------|------------------------------|-----------------------------------------------|
| `backend` | http://localhost:8000        | API con recarga en caliente (`fastapi dev`)   |
|           | http://localhost:8000/docs   | Documentación interactiva (Swagger UI)        |
| `db`      | `localhost:5432`             | PostgreSQL 18 (volumen `app-db-data`)         |
| `adminer` | http://localhost:8080        | Administrador web de la BD (servidor: `db`)   |

Al arrancar, el contenedor `backend` ejecuta `scripts/prestart.sh`, que aplica las
migraciones pendientes y crea el superusuario inicial (`FIRST_SUPERUSER`).

El código está montado como volumen, así que cualquier cambio en `app/` recarga el
servidor automáticamente. Si cambias dependencias (`pyproject.toml`), reconstruye:
`docker compose up -d --build backend`.

Comandos útiles:

```bash
docker compose logs -f backend     # ver logs
docker compose exec backend bash   # shell dentro del contenedor
docker compose down                # parar (conserva los datos)
docker compose down -v             # parar y BORRAR la base de datos
```

### Probar el login

```bash
curl -X POST http://localhost:8000/api/v1/login/access-token \
  -d "username=admin@example.com&password=changethis"
```

O desde `/docs`, con el botón **Authorize**.

## Tests

Los tests usan la base de datos del entorno de desarrollo (el superusuario debe existir):

```bash
docker compose exec backend bash scripts/test.sh
```

Genera además un informe de cobertura en `htmlcov/index.html`. Para ejecutar solo una parte:

```bash
docker compose exec backend pytest tests/api/routes/test_login.py -x
```

## Lint y formato

```bash
docker compose exec backend bash scripts/lint.sh     # mypy + ty + ruff check + ruff format --check
docker compose exec backend bash scripts/format.sh   # corrige y formatea con ruff
```

## Migraciones (Alembic)

Las migraciones viven en `app/alembic/versions/`. Después de crear o cambiar un modelo
en `app/models/` (y exportarlo en `app/models/__init__.py` para que Alembic lo vea):

```bash
# 1. Generar la migración a partir de los modelos
docker compose exec backend alembic revision --autogenerate -m "Descripción del cambio"

# 2. Revisar el archivo generado en app/alembic/versions/ y aplicarlo
docker compose exec backend alembic upgrade head
```

Otros comandos:

```bash
docker compose exec backend alembic current     # revisión actual de la BD
docker compose exec backend alembic history     # historial
docker compose exec backend alembic downgrade -1
```

## Desarrollo sin Docker (opcional)

Con una base de datos PostgreSQL accesible según `DATABASE_URL` en `.env`
(por ejemplo, `docker compose up -d db`):

```bash
uv sync
source .venv/bin/activate
alembic upgrade head
python app/initial_data.py
fastapi dev
```

## Imagen de producción

El `Dockerfile` tiene dos etapas: `dev` (usada por `compose.yml`) y `prod` (la de
por defecto), que instala solo dependencias de producción, corre como usuario no-root,
aplica migraciones al arrancar y sirve con 4 workers:

```bash
docker build -t app-habitos-backend .
```

## Licencia

MIT. Basado en [full-stack-fastapi-template](https://github.com/fastapi/full-stack-fastapi-template)
de Sebastián Ramírez; ver [LICENSE](LICENSE).
