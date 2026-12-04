# CLAUDE.md — App de acompañamiento para dejar las apuestas (nombre provisional)

## Qué es
App móvil que acompaña a personas en Colombia que quieren dejar las apuestas en línea:
contador de días y dinero ahorrado, botón de antojo, diario de disparadores, chat de
acompañamiento con IA y programa con psicólogos. Después se sumarán alcohol y cigarrillo.

## Arquitectura
- Este repositorio es SOLO el backend: FastAPI, basado en fastapi/full-stack-fastapi-template (SQLModel, Alembic, JWT, uv). La app móvil (React Native con Expo) vive en otro repositorio.
- Base de datos: PostgreSQL 18 con la extensión pgvector (imagen `pgvector/pgvector:pg18`); no usar una base vectorial aparte.
- Modelo de datos: la especificación está en `docs/database.md` y la referencia SQL probada en `docs/fase1_schema.sql`. Las tablas las crean los modelos de SQLModel y las migraciones de Alembic; nunca ejecutar el SQL contra la base del proyecto.
- IA: API de OpenAI. Respuestas del chat con un modelo de chat; embeddings con `text-embedding-3-small` (1536 dimensiones).
- Todo corre en Docker Compose: `db`, `backend`, `adminer`.

## Reglas de seguridad (obligatorias, nunca saltarlas)
1. Antes de llamar al modelo, todo mensaje del usuario pasa por `app/services/safety.py`:
   detección de riesgo (ideas de hacerse daño, crisis, violencia) con la API de moderación
   más reglas propias en español. Si hay riesgo: NO se genera respuesta libre; se devuelve
   el mensaje fijo de crisis con las líneas de ayuda de Colombia y se registra un `CrisisEvent`.
2. El prompt de sistema prohíbe diagnosticar, recetar o prometer curas, y siempre
   recomienda ayuda profesional cuando corresponde.
3. No enviar a OpenAI nombre, correo, teléfono ni documento del usuario: solo un alias y
   el contexto necesario.
4. Datos de salud = datos sensibles (Ley 1581 de 2012): guardar el consentimiento con fecha,
   permitir exportar y borrar la cuenta.
5. Secretos solo en `.env`; nunca en el código ni en git.

## Convenciones
- Código y nombres de tablas en inglés; textos para el usuario en español de Colombia.
- Cada cambio de modelo lleva su migración de Alembic.
- Cada endpoint nuevo lleva tests en `tests/`.
- Correr `bash scripts/lint.sh` y `bash scripts/test.sh` antes de dar algo por terminado.

## Comandos
- Levantar todo: `docker compose watch`
- Docs de la API: http://localhost:8000/docs
- Adminer: http://localhost:8080
- Migración nueva: `docker compose exec backend alembic revision --autogenerate -m "mensaje"`
- Tests: `docker compose exec backend bash scripts/tests-start.sh`
