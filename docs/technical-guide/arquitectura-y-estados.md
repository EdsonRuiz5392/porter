# Arquitectura y modelo de estados — Porter (entrega final)

Describe cómo está construido el servicio y qué transiciones de estado son válidas. Las razones de cada decisión están en [`docs/decisions/`](../decisions/); las firmas, en [`contratos-interfaces.md`](contratos-interfaces.md).

## 1. Vista general

```
  Laptop (cli.py)            Navegador (monitor, solo lectura)
        │ TCP, LAN/VPN               │ HTTP
        ▼                            ▼
  ┌────────────── Servicio JobRunner (un proceso, asyncio) ──────────────┐
  │ acceso_red: ¿la IP de origen está en JOBRUNNER_ALLOWED_NETWORKS?     │
  │      │                                    │                          │
  │      ▼                                    ▼                          │
  │ Entrada (entrada.py) ── Operación     Monitor (monitor.py)           │
  │      │                 (config, salud,     ▲ eventos                 │
  │      ▼                  cierre)            │                         │
  │ Control (control.py) ─► Cola ───────► Bitácora (jobrunner.log)       │
  │      │                                                               │
  │      ├─► Persistencia (SQLite, modo WAL)                             │
  │      └─► Lanzador (launcher.py) ──► un grupo de procesos por trabajo │
  └──────────────────────────────────────────────────────────────────────┘
```

`main.py` arma las piezas, recupera el historial, abre los puertos y atiende las señales de cierre.

## 2. Red y acceso (ADR-013, ADR-014)

| Capa | Qué hace |
|---|---|
| Escucha | En todas las direcciones de `JOBRUNNER_HOST` (por defecto solo `127.0.0.1`). Rechaza al arrancar las direcciones públicas |
| Acceso | Compara la IP de origen con `JOBRUNNER_ALLOWED_NETWORKS`. Si no está, responde `ACCESS_DENIED`, registra el intento y cierra |
| Límite | Más de `JOBRUNNER_MAX_CLIENTS` conexiones: `TOO_MANY_CLIENTS` |
| Tiempos | Un cliente sin mandar nada por `JOBRUNNER_IDLE_TIMEOUT`, o un mensaje empezado que no termina en `JOBRUNNER_MESSAGE_TIMEOUT`, cierra la conexión |
| Mensajes | 4 bytes de longitud + JSON. Tolera mensajes que llegan en pedazos o pegados, y responde un error antes de cerrar ante uno inválido |
| Respuestas grandes | `output` responde por partes; una respuesta que no cabe en `MAX_MESSAGE_BYTES` recibe `RESPONSE_TOO_LARGE` (ADR-015) |

El monitor web (ADR-019) usa la misma lista de redes, escucha en las mismas direcciones, en su propio puerto, y solo acepta `GET`.

## 3. Modelo de concurrencia

Un solo proceso y un solo hilo de `asyncio` atienden a los clientes, al monitor y a los trabajos (ADR-001). SQLite se usa desde hilos con `run_in_executor` (ADR-003). Cada trabajo es un proceso aparte, en su propio grupo y con la marca `JOBRUNNER_JOB_ID` (ADR-008, ADR-016).

| Riesgo | Mecanismo | Referencia |
|---|---|---|
| Dos envíos revisan la cola y encolan a la vez | `_submit_lock` de revisar a encolar | ADR-006 |
| Dos envíos con el mismo folio | El mismo candado y `UNIQUE` en la base | ADR-007 |
| Pasarse del límite de concurrencia | Lugar reservado al sacar de la cola; `mark_finished` lo libera siempre | ADR-009, ADR-018 |
| Cancelar un trabajo que está arrancando | `_en_curso` y `_cancel_requested`, revisados antes y después de lanzar | ADR-008 |
| Caída mientras un trabajo arranca | `launch_started_at` se guarda antes de crear el proceso; la recuperación busca sus procesos por la marca | ADR-016, INC-003 |
| Base ocupada | Cada conexión espera hasta 15 s; si aun así falla, `PERSIST_ERROR` y el cupo se libera | ADR-018 |

## 4. Máquina de estados

```
                    ┌──────────► CANCELED   (cancelado en cola o al arrancar)
                    │
   (envío) ──► QUEUED ─────────► FAILED     (no se pudo lanzar, o caída mientras arrancaba)
                    │
                    ▼
                 RUNNING ──────► SUCCEEDED  (código 0, sin cancelación pedida)
                    │ │
                    │ └────────► CANCELED   (alguien pidió cancelar, o el cierre)
                    └──────────► FAILED     (código ≠ 0, señal ajena, falla de captura o caída)
```

`SUCCEEDED`, `FAILED` y `CANCELED` son **terminales**.

| De | A | Cuándo | Quién lo escribe | Evento |
|---|---|---|---|---|
| — | QUEUED | Envío aceptado | `submit` | `CREATED` |
| QUEUED | CANCELED | Se cancela en la cola o mientras arranca | `request_cancel` o `_run_job` | `CANCEL_REQUESTED`, `CANCELED` |
| QUEUED | FAILED | `launcher.start` falla. Código -1 | `_run_job` | `FAILED`, `ERROR` |
| QUEUED | FAILED | Al arrancar, el trabajo estaba en la ventana de arranque de una caída. Código -1 | `recover_on_startup` | `INTERRUPTED` |
| QUEUED | RUNNING | El proceso arrancó | `mark_running` | `STARTED` |
| RUNNING | SUCCEEDED | Código 0 y nadie pidió cancelar | `_run_job` | `SUCCEEDED` |
| RUNNING | FAILED | Código distinto de 0, o señal que nadie pidió | `_run_job` | `FAILED`, `KILLED_BY_SIGNAL` |
| RUNNING | FAILED | Al arrancar, había quedado RUNNING tras una caída. Código -1 | `recover_on_startup` | `INTERRUPTED` |
| RUNNING | CANCELED | Se pidió cancelar | `_run_job` | `CANCEL_REQUESTED`, `CANCELED` |

**Trabajos "arrancando":** entre `dequeue()` y `mark_running()` el trabajo sigue `QUEUED` en la base. `health` los reporta en `starting` y los incluye en `queued`, así que nunca dice 0 y 0 con trabajo pendiente (ADR-017, issue #59).

## 5. Recuperación tras reinicio (ADR-010, ADR-016)

| Estado guardado | Acción |
|---|---|
| SUCCEEDED, FAILED, CANCELED | No se toca |
| QUEUED sin `launch_started_at` | Vuelve a la cola con `restore()` |
| QUEUED con `launch_started_at` | Estaba arrancando: se terminan sus procesos por la marca y queda FAILED (-1), `INTERRUPTED` |
| RUNNING | Se termina su grupo si sigue vivo y es nuestro, y queda FAILED (-1), `INTERRUPTED` |

La recuperación no lanza nada: los trabajos recuperados se despachan **después** de abrir el puerto (ADR-011, revisión 1).

## 6. Arranque y cierre (ADR-011)

**Arranque:** manejadores de señales → validar configuración → recuperar sin lanzar → abrir puerto (si falla, termina) → `SERVICE_STARTED` → despachar → atender.

**Cierre (SIGINT o SIGTERM):** `SHUTDOWN_STARTED` → dejar de aceptar → esperar hasta `SHUTDOWN_TIMEOUT` → cancelar lo que siga → cerrar puerto y conexiones → `SERVICE_STOPPED`.

## 7. Eventos de la bitácora

Formato: `fecha UTC | job=<ID o -> | EVENTO | detalle`, una línea por evento.

| Grupo | Eventos |
|---|---|
| Ciclo de un trabajo | `CREATED`, `STARTED`, `SUCCEEDED`, `FAILED`, `CANCELED` |
| Cancelación y fallas | `CANCEL_REQUESTED`, `KILLED_BY_SIGNAL`, `ERROR`, `PERSIST_ERROR` |
| Solicitudes | `REJECTED`, `DUPLICATE`, `REQUEST_ID_CONFLICT`, `PROTOCOL_ERROR`, `INTERNAL_ERROR` |
| Red | `ACCESS_DENIED`, `CLIENT_REJECTED`, `CLIENT_TIMEOUT`, `BIND_ALL_INTERFACES` |
| Recuperación | `INTERRUPTED`, `ORPHAN_KILLED`, `ORPHAN_SKIPPED`, `ORPHAN_ERROR`, `RECOVERY_OVER_CAPACITY` |
| Servicio | `SERVICE_STARTED`, `SHUTDOWN_STARTED`, `SERVICE_STOPPED`, `SERVICE_ERROR`, `MONITOR_STARTED` |

## 8. Límites conocidos

| Tema | Situación | Referencia |
|---|---|---|
| Autenticación | Se controla por IP de origen, no por usuario; la VPN agrega la identificación del equipo | ADR-013 |
| Trabajos interactivos | No soportados: `stdin` vacío | ADR-009 |
| Crecimiento del disco | Sin borrado automático | ADR-012 |
| Base muy ocupada | Pasados 15 s, el trabajo queda con `PERSIST_ERROR` y la recuperación lo deja en un estado final al siguiente arranque | ADR-018 |
