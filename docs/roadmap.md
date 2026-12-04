# Hoja de ruta del backend — MVP

Cada paso se hace en su propia rama, con tests, y se une a `main` con un Pull Request.
Antes de cada prompt, Claude Code debe leer `CLAUDE.md`, `docs/database.md` y este archivo.

Los 9 módulos de acompañamiento de la app:
1 Evaluación y plan · 2 Progreso · 3 Antojo SOS · 4 Programa TCC · 5 Acompañante IA ·
6 Barreras y dinero · 7 Seguridad y crisis · 8 Personas · 9 Medición

| Paso | Rama | Qué entrega | Módulos |
|---|---|---|---|
| 0 | feature/modelo-datos-fase1 | Tablas de la fase 1 (en curso) | base |
| 1 | feature/modelo-datos-fase1b | 7 tablas nuevas | 1, 4, 6, 8, 9 |
| 2 | feature/cuenta-onboarding | Registro, consentimientos, onboarding, perfil, exportar y borrar cuenta | 1 |
| 3 | feature/evaluacion | Test inicial, encuesta mensual, historial | 1, 9 |
| 4 | feature/progreso-seguimiento | Progreso, check-in, antojo SOS, recaídas | 2, 3, 9 |
| 5 | feature/barreras-dinero | Operadores, checklist de barreras, deudas | 6 |
| 6 | feature/programa | Lecciones y avance | 4 |
| 7 | feature/seguridad-crisis | Detección de riesgo y cola de alertas | 7 |
| 8 | feature/chat-ia | RAG, memoria y chat | 5 |
| 9 | feature/profesionales | Citas y panel de revisión | 8 |
| 10 | feature/contenido-admin | Carga y aprobación de documentos y lecciones | 4, 5 |

La seguridad (paso 7) va ANTES del chat (paso 8): el chat nunca se publica sin ella.

---

## Paso 1 — Tablas de la fase 1B
```
Lee CLAUDE.md y docs/database.md (sección "Fase 1B"). Implementa las 7 tablas nuevas: assessment, lesson, lesson_progress, gambling_operator, user_barrier, debt y appointment, en archivos de app/models/ por dominio (assessment, program, barriers, professionals). Usa docs/fase1b_schema.sql como referencia exacta de restricciones e índices, sin ejecutarlo contra la base. Crea UNA migración nueva de Alembic, agrega al seed las 8 lecciones en borrador y escribe tests de cada restricción (CHECK, únicos, índices parciales, cascada). Al final compara el esquema con docs/fase1b_schema.sql y muéstrame las diferencias.
```

## Paso 2 — Cuenta y onboarding
```
Crea los endpoints de cuenta: registro con consentimientos (terms, privacy, sensitive_data, ai_processing, todos obligatorios, con versión), validación de mayor de 18 con birth_year, onboarding (alias, hábito, meta, fecha de inicio, gasto semanal, motivo personal), ver y editar perfil, exportar todos mis datos en JSON (descifrados) y borrar mi cuenta con todo en cascada. Schemas en app/schemas/, lógica en app/services/, tests de cada caso, incluido que un menor no pueda registrarse.
```

## Paso 3 — Evaluación
```
Crea los endpoints de evaluación: guardar la evaluación inicial, guardar la encuesta mensual (días y dinero apostados en los últimos 30 días) e historial del usuario. El cálculo de puntaje y severidad va en app/services/assessment.py con el instrumento configurable; deja el instrumento como TODO marcado hasta que el psicólogo confirme cuál usar y su licencia. Tests.
```

## Paso 4 — Progreso y seguimiento
```
Crea los endpoints de: resumen de progreso (días sin apostar, dinero ahorrado, racha más larga, hitos 1/7/30/90 días), check-in diario (uno por día en la zona horaria del usuario), antojo SOS (registrar intensidad, disparador, acción y resultado) y recaídas (que reinician la racha sin borrar historial). Usa services/progress.py y services/relapse.py. Tests de bordes: cambio de día por zona horaria, recaída hoy, varios hábitos.
```

## Paso 5 — Barreras y dinero
```
Crea los endpoints de: listar operadores activos con su guía de autoexclusión, checklist de barreras del usuario (crear, marcar hecho u omitido) y CRUD de deudas con el total adeudado y el total de cuotas mensuales. Crea un comando para cargar operadores desde un CSV (no inventes operadores). Tests.
```

## Paso 6 — Programa
```
Crea los endpoints del programa: listar lecciones activas con el avance del usuario, ver una lección, guardar respuestas del ejercicio (cifradas) y marcarla completada. Solo se muestran lecciones activas (revisadas por un profesional). Tests.
```

## Paso 7 — Seguridad y crisis
```
Crea app/services/safety.py siguiendo CLAUDE.md: API de moderación de OpenAI más reglas propias en español colombiano para detectar riesgo (ideas de hacerse daño, desesperanza grave, violencia), con niveles low/medium/high. Si hay riesgo: no se llama al modelo, se devuelve el mensaje fijo de crisis con las líneas de ayuda de Colombia y se crea un crisis_event. Crea los endpoints para profesionales: cola de alertas pendientes y marcar revisada. Si la moderación falla, el sistema debe fallar hacia lo seguro (tratar como riesgo y no llamar al modelo). Muchos tests con frases reales en español; usa mocks de OpenAI.
```

## Paso 8 — Chat con IA
```
Crea el chat: app/services/rag.py (embeddings y búsqueda de los 4 knowledge_chunk activos más cercanos), app/services/coach.py (prompt de sistema motivacional que no diagnostica ni receta; contexto con alias, user_memory, días sin apostar, últimos check-ins y antojos, chunks del RAG y últimos 10 mensajes; nunca nombre ni correo) y el endpoint POST /chat que hace: safety → rag → coach → guardar mensajes → responder. Cada 20 mensajes actualiza user_memory. Agrega el job de retención que borra mensajes de más de CHAT_RETENTION_DAYS. Tests con mocks de OpenAI.
```

## Paso 9 — Profesionales
```
Crea los endpoints de citas: el usuario solicita una cita con un profesional activo, el profesional confirma o cancela, y ambos ven sus citas. Respeta el índice único de horario. Agrega roles: un usuario puede estar ligado a un professional y solo ellos acceden a la cola de crisis y a sus citas. Tests de permisos.
```

## Paso 10 — Contenido
```
Crea endpoints de administración (solo superusuario o profesional) para: cargar documentos del RAG desde markdown (se dividen en chunks y se generan embeddings), cargar y editar lecciones, y aprobarlos (reviewed_by, reviewed_at, is_active). Nada se activa sin aprobación. Tests.
```
