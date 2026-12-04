-- =====================================================================
-- Modelo de datos - Fase 1B (extensión del MVP)
-- Agrega las 7 tablas que faltan para cubrir los 9 módulos de acompañamiento.
-- Requiere haber corrido antes docs/fase1_schema.sql (usa sus tablas y la
-- función set_updated_at). PostgreSQL 16+ con pgvector.
--
-- Uso:  psql -h localhost -U postgres -d app -f fase1b_schema.sql
-- IMPORTANTE: igual que fase1_schema.sql, es una REFERENCIA. En el proyecto
-- las tablas las crean los modelos de SQLModel y Alembic.
-- Las columnas "cifrado" guardan texto cifrado por la aplicación.
-- =====================================================================

BEGIN;

-- =====================================================================
-- MÓDULO 5: EVALUACIÓN Y PROGRAMA (módulos 1, 4 y 9 de la app)
-- =====================================================================

-- Resultados de tests: evaluación inicial, reevaluaciones y encuesta mensual
CREATE TABLE assessment (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id        uuid NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    user_habit_id  uuid REFERENCES user_habit(id) ON DELETE SET NULL,
    instrument     varchar(30) NOT NULL,          -- ej. 'pgsi', 'monthly_followup'
    kind           varchar(20) NOT NULL
                   CHECK (kind IN ('initial', 'periodic', 'monthly_followup')),
    score          smallint CHECK (score >= 0),
    severity       varchar(20)
                   CHECK (severity IN ('none', 'low', 'moderate', 'high')),
    answers        text,                          -- cifrado (JSON con las respuestas)
    gambling_days  smallint CHECK (gambling_days BETWEEN 0 AND 31),   -- últimos 30 días
    amount_gambled numeric(12,2) CHECK (amount_gambled >= 0),         -- últimos 30 días
    currency       char(3) NOT NULL DEFAULT 'COP',
    taken_at       timestamptz NOT NULL DEFAULT now(),
    created_at     timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_assessment_user_time ON assessment (user_id, taken_at DESC);
CREATE INDEX ix_assessment_habit ON assessment (user_habit_id);

-- Lecciones del programa (TCC y motivación). Contenido aprobado por un profesional.
CREATE TABLE lesson (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    habit_type_id     uuid REFERENCES habit_type(id) ON DELETE SET NULL, -- null = general
    position          smallint NOT NULL CHECK (position > 0),
    slug              varchar(80) NOT NULL UNIQUE,
    title             varchar(255) NOT NULL,
    summary           varchar(500),
    content           text,                       -- markdown
    exercise          jsonb NOT NULL DEFAULT '{}'::jsonb,  -- preguntas del ejercicio
    estimated_minutes smallint CHECK (estimated_minutes > 0),
    version           integer NOT NULL DEFAULT 1,
    reviewed_by       uuid REFERENCES professional(id) ON DELETE SET NULL,
    reviewed_at       timestamptz,
    is_active         boolean NOT NULL DEFAULT false,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_lesson_reviewed_to_activate
        CHECK (NOT is_active OR (reviewed_by IS NOT NULL AND reviewed_at IS NOT NULL))
);
CREATE UNIQUE INDEX ux_lesson_position ON lesson (habit_type_id, position) NULLS NOT DISTINCT;

-- Avance del usuario en cada lección
CREATE TABLE lesson_progress (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      uuid NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    lesson_id    uuid NOT NULL REFERENCES lesson(id) ON DELETE CASCADE,
    status       varchar(20) NOT NULL DEFAULT 'in_progress'
                 CHECK (status IN ('in_progress', 'completed')),
    started_at   timestamptz NOT NULL DEFAULT now(),
    completed_at timestamptz,
    answers      text,                            -- cifrado (respuestas al ejercicio)
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ux_lesson_progress UNIQUE (user_id, lesson_id),
    CONSTRAINT ck_lesson_completed_at
        CHECK ((status = 'completed') = (completed_at IS NOT NULL))
);
CREATE INDEX ix_lesson_progress_lesson ON lesson_progress (lesson_id);

-- =====================================================================
-- MÓDULO 6: BARRERAS Y DINERO
-- =====================================================================

-- Casas de apuestas autorizadas y su guía de autoexclusión.
-- Cargar desde el listado oficial de operadores autorizados de Coljuegos.
CREATE TABLE gambling_operator (
    id                   uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name                 varchar(100) NOT NULL UNIQUE,
    website              varchar(255),
    is_authorized        boolean NOT NULL DEFAULT true,
    self_exclusion_url   varchar(500),
    self_exclusion_steps text,                    -- markdown paso a paso
    verified_at          timestamptz,             -- última vez que se verificó la guía
    is_active            boolean NOT NULL DEFAULT true,
    created_at           timestamptz NOT NULL DEFAULT now(),
    updated_at           timestamptz NOT NULL DEFAULT now()
);

-- Checklist de barreras del usuario
CREATE TABLE user_barrier (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id      uuid NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    type         varchar(30) NOT NULL
                 CHECK (type IN ('operator_self_exclusion', 'device_block', 'bank_limit',
                                 'money_management', 'other')),
    operator_id  uuid REFERENCES gambling_operator(id) ON DELETE CASCADE,
    status       varchar(20) NOT NULL DEFAULT 'pending'
                 CHECK (status IN ('pending', 'done', 'skipped')),
    completed_at timestamptz,
    note         text,                            -- cifrado
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now(),
    -- La autoexclusión siempre apunta a un operador; los demás tipos no
    CONSTRAINT ck_barrier_operator
        CHECK ((type = 'operator_self_exclusion') = (operator_id IS NOT NULL)),
    CONSTRAINT ck_barrier_completed_at
        CHECK ((status = 'done') = (completed_at IS NOT NULL))
);
CREATE UNIQUE INDEX ux_user_barrier ON user_barrier (user_id, type, operator_id) NULLS NOT DISTINCT;
CREATE INDEX ix_user_barrier_operator ON user_barrier (operator_id);

-- Deudas del usuario (para el plan de dinero)
CREATE TABLE debt (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         uuid NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    creditor        text,                         -- cifrado (nombre del acreedor)
    creditor_type   varchar(20) NOT NULL DEFAULT 'other'
                    CHECK (creditor_type IN ('bank', 'fintech', 'family_friend', 'informal', 'other')),
    original_amount numeric(12,2) CHECK (original_amount >= 0),
    current_balance numeric(12,2) NOT NULL CHECK (current_balance >= 0),
    monthly_payment numeric(12,2) CHECK (monthly_payment >= 0),
    currency        char(3) NOT NULL DEFAULT 'COP',
    due_day         smallint CHECK (due_day BETWEEN 1 AND 31),
    status          varchar(20) NOT NULL DEFAULT 'active'
                    CHECK (status IN ('active', 'in_plan', 'paid')),
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_debt_user ON debt (user_id);

-- =====================================================================
-- MÓDULO 7: PROFESIONALES
-- =====================================================================

-- Citas con psicólogos aliados (sin notas clínicas: eso es fase 2)
CREATE TABLE appointment (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          uuid NOT NULL REFERENCES "user"(id) ON DELETE CASCADE,
    professional_id  uuid NOT NULL REFERENCES professional(id) ON DELETE RESTRICT,
    scheduled_at     timestamptz NOT NULL,
    duration_minutes smallint NOT NULL DEFAULT 50 CHECK (duration_minutes BETWEEN 10 AND 240),
    modality         varchar(20) NOT NULL DEFAULT 'video'
                     CHECK (modality IN ('video', 'in_person', 'phone')),
    status           varchar(20) NOT NULL DEFAULT 'requested'
                     CHECK (status IN ('requested', 'confirmed', 'completed', 'cancelled', 'no_show')),
    meeting_url      varchar(500),
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_appointment_user_time ON appointment (user_id, scheduled_at DESC);
CREATE INDEX ix_appointment_professional_time ON appointment (professional_id, scheduled_at);
-- Un profesional no puede tener dos citas activas a la misma hora
CREATE UNIQUE INDEX ux_appointment_slot ON appointment (professional_id, scheduled_at)
    WHERE status IN ('requested', 'confirmed');

-- =====================================================================
-- Triggers de updated_at
-- =====================================================================
DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY[
        'assessment', 'lesson', 'lesson_progress', 'gambling_operator',
        'user_barrier', 'debt', 'appointment'
    ] LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%s_updated_at BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION set_updated_at()', t, t);
    END LOOP;
END $$;

-- =====================================================================
-- Datos iniciales: las 8 lecciones como BORRADOR (is_active = false).
-- El contenido lo escribe y aprueba el psicólogo antes de activarlas.
-- =====================================================================
INSERT INTO lesson (habit_type_id, position, slug, title, estimated_minutes)
SELECT h.id, v.position, v.slug, v.title, v.minutes
FROM habit_type h,
     (VALUES
        (1, 'tus-disparadores',        'Conoce tus disparadores',                 8),
        (2, 'pensamientos-tramposos',  'Los pensamientos tramposos del juego',    10),
        (3, 'recuperar-lo-perdido',    'La trampa de recuperar lo perdido',       8),
        (4, 'tu-dinero-bajo-control',  'Tu dinero bajo control',                  10),
        (5, 'plan-ante-recaidas',      'Tu plan ante las recaídas',               10),
        (6, 'actividades-sustitutas',  'Qué hacer en lugar de apostar',           8),
        (7, 'pedir-ayuda',             'Pedir ayuda y hablar con tu familia',     8),
        (8, 'mantenerte-firme',        'Mantenerte firme a largo plazo',          8)
     ) AS v(position, slug, title, minutes)
WHERE h.code = 'gambling'
ON CONFLICT (slug) DO NOTHING;

COMMIT;
