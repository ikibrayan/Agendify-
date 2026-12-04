# Modelo de datos — MVP (fase 1 + fase 1B)

Backend: FastAPI + SQLModel + Alembic + PostgreSQL 16+ con pgvector.
Este documento es la fuente de verdad del modelo. Todo cambio de tablas se refleja aquí y en una migración de Alembic.

## Decisiones de la fase 1

| Tema | Decisión | Cómo se cambia después |
|---|---|---|
| Registro | Correo obligatorio; en la app se muestra solo el alias | Agregar `auth_provider` a `user` para login con Google, Apple o teléfono |
| Hábitos | El MVP muestra solo apuestas (`gambling`), pero el modelo soporta varios | Insertar filas en `habit_type`; no hay que tocar tablas |
| Retención del chat | Mensajes completos por 90 días (`CHAT_RETENTION_DAYS`); después queda solo el resumen en `user_memory` | Cambiar la variable de entorno |
| Cifrado | `content` y `note` sensibles se cifran en la aplicación (tipo `EncryptedText`, clave en `DATA_ENCRYPTION_KEY`) | Rotación de clave con `key_version` |
| Borrado | Borrado real en cascada al eliminar la cuenta (derecho de supresión, Ley 1581) | — |

## Convenciones para escalar

1. **Clave primaria UUID** (`id`) en todas las tablas, generada en la aplicación.
2. **`created_at` y `updated_at`** (`timestamptz`, UTC) en todas las tablas, mediante un mixin base (`TimestampMixin`).
3. **Listas que pueden crecer = tablas catálogo** (`habit_type`, `trigger`), no texto libre.
4. **Estados fijos = `varchar` + `StrEnum` de Python + `CHECK` en la base.** No usar enums nativos de Postgres: cuesta mucho modificarlos en migraciones.
5. **Dinero:** `numeric(12,2)` + columna `currency` (ISO 4217, por defecto `COP`). Nunca `float`.
6. **`metadata jsonb`** solo en tablas donde se esperan datos variables (eventos y documentos), nunca para datos que se filtran a menudo.
7. **Un archivo por dominio** en `app/models/`, `app/schemas/`, `app/crud/` y `app/services/`. Las rutas no hablan con la base directamente: pasan por `crud/` o `services/`.
8. **Índices** en toda llave foránea y en cada combinación que se consulta por usuario y fecha.
9. **Valores derivados no se guardan** (días sin apostar, dinero ahorrado): se calculan en `services/progress.py`.
10. **Embeddings versionados:** `knowledge_chunk` guarda `embedding_model`, para poder cambiar de modelo y re-generar sin perder datos.

---

## Módulo 1: Identidad y consentimiento

### `user` (viene de la plantilla)
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| email | varchar(255) | único, indexado |
| hashed_password | varchar | |
| full_name | varchar(255) | opcional; nunca se envía a la IA |
| is_active | bool | default true |
| is_superuser | bool | default false |
| created_at, updated_at | timestamptz | |

### `user_profile` (1:1 con user)
| Columna | Tipo | Reglas |
|---|---|---|
| user_id | uuid | PK y FK → user.id, ON DELETE CASCADE |
| alias | varchar(50) | obligatorio; es el nombre que ve la IA |
| birth_year | smallint | CHECK: edad ≥ 18 al registrarse |
| city | varchar(100) | opcional |
| timezone | varchar(64) | default `America/Bogota` |
| locale | varchar(10) | default `es-CO` |
| onboarding_completed_at | timestamptz | null hasta terminar el onboarding |

### `consent` (solo inserción, nunca se edita)
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK → user, CASCADE, indexado |
| type | varchar(40) | `terms`, `privacy`, `sensitive_data`, `ai_processing` |
| version | varchar(20) | versión del texto aceptado |
| granted | bool | true = acepta, false = retira |
| created_at | timestamptz | |

El consentimiento vigente es el último registro por (user_id, type).

### `professional`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK → user, nullable (si tiene cuenta en el sistema) |
| full_name | varchar(255) | |
| profession | varchar(50) | `psychologist`, `psychiatrist`, `social_worker` |
| license_number | varchar(50) | tarjeta profesional |
| specialty | varchar(100) | ej. adicciones |
| is_active | bool | |

---

## Módulo 2: Hábito y progreso

### `habit_type` (catálogo)
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| code | varchar(30) | único: `gambling`, `alcohol`, `tobacco` |
| name | varchar(100) | texto para mostrar |
| is_enabled | bool | solo `gambling` en true en la fase 1 |

### `trigger` (catálogo)
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| habit_type_id | uuid | FK → habit_type, nullable (null = aplica a todos) |
| code | varchar(40) | único |
| name | varchar(100) | estrés, partido de fútbol, quincena o pago, publicidad, aburrimiento, soledad, discusión, alcohol |
| is_active | bool | |

### `user_habit`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK → user, CASCADE, indexado |
| habit_type_id | uuid | FK → habit_type |
| goal | varchar(20) | `quit`, `reduce` |
| status | varchar(20) | `active`, `paused`, `completed` |
| started_at | timestamptz | cuándo empezó el proceso |
| streak_started_at | timestamptz | inicio de la racha actual; se reinicia con una recaída |
| baseline_weekly_spend | numeric(12,2) | gasto semanal antes de dejar |
| currency | char(3) | default `COP` |
| personal_reason | EncryptedText | el "para qué" del usuario |

Índice único parcial: (user_id, habit_type_id) WHERE status = 'active'.

### `checkin`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_habit_id | uuid | FK → user_habit, CASCADE |
| date | date | fecha local del usuario |
| mood | smallint | CHECK 1–5 |
| craving | smallint | CHECK 0–10 |
| note | EncryptedText | opcional |

Único: (user_habit_id, date).

### `craving_event`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_habit_id | uuid | FK → user_habit, CASCADE |
| occurred_at | timestamptz | |
| intensity | smallint | CHECK 0–10 |
| trigger_id | uuid | FK → trigger, nullable |
| coping_action | varchar(30) | `breathing`, `chat`, `call_someone`, `walk`, `other` |
| outcome | varchar(20) | `resisted`, `relapsed`, `unknown` |
| metadata | jsonb | ej. ejercicio usado, duración |

Índice: (user_habit_id, occurred_at DESC).

### `relapse`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_habit_id | uuid | FK → user_habit, CASCADE |
| occurred_at | timestamptz | |
| amount_lost | numeric(12,2) | opcional |
| currency | char(3) | default `COP` |
| trigger_id | uuid | FK → trigger, nullable |
| note | EncryptedText | opcional |

Al crear una recaída: `user_habit.streak_started_at = occurred_at` en la misma transacción.

---

## Módulo 3: IA, memoria y RAG

### `conversation`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK → user, CASCADE, indexado |
| user_habit_id | uuid | FK → user_habit, nullable |
| last_message_at | timestamptz | indexado |

### `chat_message`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| conversation_id | uuid | FK → conversation, CASCADE |
| role | varchar(20) | `user`, `assistant`, `safety` (respuesta fija de crisis) |
| content | EncryptedText | |
| model | varchar(50) | modelo usado (solo assistant) |
| tokens_in, tokens_out | integer | para controlar costos |
| flagged | bool | true si pasó por la alerta de seguridad |
| created_at | timestamptz | |

Índice: (conversation_id, created_at). Un job diario borra los mensajes con más de `CHAT_RETENTION_DAYS` días, después de actualizar `user_memory`.
Escala: si la tabla crece mucho, se particiona por mes en `created_at`.

### `user_memory` (1:1 con user)
| Columna | Tipo | Reglas |
|---|---|---|
| user_id | uuid | PK y FK → user, CASCADE |
| summary | EncryptedText | resumen narrativo para la IA |
| facts | jsonb | datos estructurados: disparadores frecuentes, horarios de riesgo, apoyos, metas |
| messages_covered | integer | cuántos mensajes resume |
| updated_at | timestamptz | |

### `knowledge_document`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| title | varchar(255) | |
| category | varchar(50) | `craving`, `relapse`, `debt`, `family`, `psychoeducation`, `crisis` |
| habit_type_id | uuid | FK → habit_type, nullable (null = general) |
| source | varchar(255) | origen o referencia |
| version | integer | |
| reviewed_by | uuid | FK → professional, obligatorio para activarlo |
| reviewed_at | timestamptz | |
| is_active | bool | solo los documentos activos entran al RAG |
| metadata | jsonb | |

### `knowledge_chunk`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| document_id | uuid | FK → knowledge_document, CASCADE |
| chunk_index | integer | único con document_id |
| content | text | texto del fragmento (no es dato personal, no se cifra) |
| token_count | integer | |
| embedding | vector(1536) | |
| embedding_model | varchar(50) | ej. `text-embedding-3-small` |

Índice HNSW sobre `embedding` con `vector_cosine_ops`.

---

## Módulo 4: Seguridad

### `crisis_event`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK → user, CASCADE, indexado |
| message_id | uuid | FK → chat_message, SET NULL (el mensaje puede borrarse por retención) |
| risk_level | varchar(10) | `low`, `medium`, `high` |
| categories | jsonb | categorías detectadas (moderación + reglas propias) |
| action_taken | varchar(30) | `crisis_message_sent`, `escalated` |
| reviewed_by | uuid | FK → professional, nullable |
| reviewed_at | timestamptz | |
| created_at | timestamptz | |

Índice parcial: WHERE reviewed_at IS NULL (cola de revisión).

---

## Relaciones (resumen)

```
user 1──1 user_profile
user 1──1 user_memory
user 1──* consent
user 1──* user_habit *──1 habit_type
user_habit 1──* checkin | craving_event | relapse
craving_event *──1 trigger ; relapse *──1 trigger
user 1──* conversation 1──* chat_message
knowledge_document 1──* knowledge_chunk ; knowledge_document *──1 professional (reviewed_by)
user 1──* crisis_event *──0..1 chat_message ; crisis_event *──0..1 professional
```

## Datos iniciales (seed)
- `habit_type`: gambling (habilitado), alcohol y tobacco (deshabilitados).
- `trigger`: la lista del catálogo con códigos estables.

---

# Fase 1B: extensión para los 9 módulos de acompañamiento

Referencia SQL probada: `docs/fase1b_schema.sql` (se corre después de `docs/fase1_schema.sql`).
Corresponde a los módulos de la app descritos en el estudio funcional:
1 Evaluación · 2 Progreso · 3 SOS · 4 Programa · 5 IA · 6 Barreras y dinero · 7 Crisis · 8 Personas · 9 Medición.

| Módulo de la app | Tablas que lo soportan |
|---|---|
| 1. Evaluación y plan | `assessment`, `user_habit`, `user_profile` |
| 2. Progreso | `user_habit`, `relapse` (+ cálculo en `services/progress.py`) |
| 3. Antojo SOS | `craving_event`, `trigger` |
| 4. Programa TCC | `lesson`, `lesson_progress` |
| 5. Acompañante IA | `conversation`, `chat_message`, `user_memory`, `knowledge_document`, `knowledge_chunk` |
| 6. Barreras y dinero | `gambling_operator`, `user_barrier`, `debt` |
| 7. Seguridad y crisis | `crisis_event` |
| 8. Personas | `professional`, `appointment` |
| 9. Medición | `checkin`, `assessment` (encuesta mensual), `craving_event` |

## Módulo 5: Evaluación y programa

### `assessment`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK → user, CASCADE |
| user_habit_id | uuid | FK → user_habit, SET NULL |
| instrument | varchar(30) | ej. `pgsi`, `monthly_followup` |
| kind | varchar(20) | `initial`, `periodic`, `monthly_followup` |
| score | smallint | ≥ 0 |
| severity | varchar(20) | `none`, `low`, `moderate`, `high` |
| answers | EncryptedText | JSON con las respuestas |
| gambling_days | smallint | 0–31, últimos 30 días |
| amount_gambled | numeric(12,2) | últimos 30 días |
| currency | char(3) | default `COP` |
| taken_at | timestamptz | |

Índice: (user_id, taken_at DESC). El test de gravedad se elige con el psicólogo y se verifica su licencia de uso.

### `lesson`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| habit_type_id | uuid | FK → habit_type, null = general |
| position | smallint | > 0; único por (habit_type_id, position) |
| slug | varchar(80) | único |
| title, summary | varchar | |
| content | text | markdown |
| exercise | jsonb | preguntas del ejercicio |
| estimated_minutes | smallint | |
| version | integer | |
| reviewed_by, reviewed_at | uuid, timestamptz | FK → professional |
| is_active | bool | solo si fue revisada (CHECK) |

Seed: las 8 lecciones como borrador (inactivas) con su título; el contenido lo aprueba el psicólogo.

### `lesson_progress`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK → user, CASCADE |
| lesson_id | uuid | FK → lesson, CASCADE |
| status | varchar(20) | `in_progress`, `completed` |
| started_at, completed_at | timestamptz | completed_at obligatorio si y solo si está completada |
| answers | EncryptedText | respuestas al ejercicio |

Único: (user_id, lesson_id).

## Módulo 6: Barreras y dinero

### `gambling_operator`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| name | varchar(100) | único |
| website | varchar(255) | |
| is_authorized | bool | según el listado oficial de Coljuegos |
| self_exclusion_url | varchar(500) | |
| self_exclusion_steps | text | guía paso a paso en markdown |
| verified_at | timestamptz | última verificación de la guía |
| is_active | bool | |

No se siembran operadores inventados: se cargan desde el listado oficial de Coljuegos.

### `user_barrier`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK → user, CASCADE |
| type | varchar(30) | `operator_self_exclusion`, `device_block`, `bank_limit`, `money_management`, `other` |
| operator_id | uuid | FK → gambling_operator; obligatorio solo para `operator_self_exclusion` (CHECK) |
| status | varchar(20) | `pending`, `done`, `skipped` |
| completed_at | timestamptz | obligatorio si y solo si `done` |
| note | EncryptedText | |

Único: (user_id, type, operator_id) con NULLS NOT DISTINCT.

### `debt`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK → user, CASCADE |
| creditor | EncryptedText | nombre del acreedor |
| creditor_type | varchar(20) | `bank`, `fintech`, `family_friend`, `informal`, `other` |
| original_amount, current_balance, monthly_payment | numeric(12,2) | ≥ 0 |
| currency | char(3) | default `COP` |
| due_day | smallint | 1–31 |
| status | varchar(20) | `active`, `in_plan`, `paid` |

## Módulo 7: Profesionales

### `appointment`
| Columna | Tipo | Reglas |
|---|---|---|
| id | uuid | PK |
| user_id | uuid | FK → user, CASCADE |
| professional_id | uuid | FK → professional, RESTRICT |
| scheduled_at | timestamptz | |
| duration_minutes | smallint | 10–240, default 50 |
| modality | varchar(20) | `video`, `in_person`, `phone` |
| status | varchar(20) | `requested`, `confirmed`, `completed`, `cancelled`, `no_show` |
| meeting_url | varchar(500) | |

Índice único parcial: (professional_id, scheduled_at) WHERE status IN ('requested', 'confirmed').
Sin notas clínicas en el MVP (eso es `professional_note`, fase 2).

## Fase 2 (ya prevista, no se implementa ahora)
`program`, `cohort`, `enrollment`, `group_session`, `attendance` (grupos), `payment`, `subscription` (pagos), `support_contact` (modo familia), `professional_note` (notas clínicas), `safety_plan` (plan de seguridad personal), `nudge` (avisos proactivos antes de momentos de riesgo).
Se conectan a `user`, `user_habit` y `professional` sin modificar las tablas de la fase 1.
