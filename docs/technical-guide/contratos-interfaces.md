# Contratos de interfaz — JobRunner

Qué expone cada módulo, qué recibe, qué regresa y qué RF y ADR cubre. Versión de la entrega final. Si algo no coincide con el código, manda el código.

---

## 1. Propósito

Cada módulo es responsable de un archivo. Este documento define su interfaz pública para que los demás puedan usarlo sin conocer su implementación.

## 2. Formato de las firmas

Sintaxis de Python con anotaciones de tipo. `async def` es una corrutina y se llama con `await`. `X | None` significa que el valor puede venir vacío. `self` no se cuenta como parámetro.

## 3. Estados válidos

`QUEUED → RUNNING → (SUCCEEDED | FAILED | CANCELED)`, o directo `QUEUED → CANCELED` (cancelado antes de lanzarse) y `QUEUED → FAILED` (no se pudo lanzar, o se interrumpió mientras arrancaba). Los estados finales no cambian. El detalle está en [`arquitectura-y-estados.md`](arquitectura-y-estados.md).

---

## 4. `comun/models.py`

Sin dueño único: todos los módulos lo importan.

```python
class JobStatus(str, Enum):
    QUEUED, RUNNING, SUCCEEDED, FAILED, CANCELED

@dataclass
class Job:
    id: str
    command: str
    args: list[str]
    status: JobStatus
    client_request_id: str | None = None
    pid: int | None = None
    submitted_at: str | None = None
    started_at: str | None = None
    finished_at: str | None = None
    exit_code: int | None = None
    stdout_path: str | None = None
    stderr_path: str | None = None
    launch_started_at: str | None = None   # ADR-016; no se expone en el protocolo
```

---

## 5. `comun/protocolo.py`

- **Dueño:** Juan · **RF:** 21 · **RNF:** 14, 24, 32 · **ADR:** ADR-004, ADR-014, ADR-015

Framing: 4 bytes de longitud (`struct`, `!I`) + JSON en UTF-8. Versión del protocolo: **1**. Los cambios de la entrega final son aditivos, así que un cliente del Avance 02 sigue funcionando.

```python
async def read_message(reader, max_len: int, idle_timeout: float | None = None,
                       message_timeout: float | None = None) -> dict
def encode_message(message: dict) -> bytes
async def write_message(writer, message: dict, timeout: float | None = None,
                        max_len: int | None = None) -> None
```

Excepciones: `ProtocolError` (base), `MessageTooLargeError`, `InvalidMessageError`, `MessageTimeoutError`, `ClientIdleTimeout` y `ResponseTooLargeError`.

Códigos de error: `INVALID_REQUEST`, `QUEUE_FULL`, `NOT_FOUND`, `VERSION_UNSUPPORTED`, `SERVICE_CLOSING`, `INTERNAL_ERROR`, `REQUEST_ID_CONFLICT`, `ACCESS_DENIED`, `TOO_MANY_CLIENTS`, `TIMEOUT` y `RESPONSE_TOO_LARGE`.

### Esquema de mensajes (`"version": 1` obligatorio en todos)

| Solicitud | Campos | Respuesta | Campos |
|---|---|---|---|
| `submit` | `command`, `args`, `client_request_id?` | `submit_response` | `ok`, `job_id`, `status` |
| `status` | `job_id` | `status_response` | `job` |
| `list` | `status_filter?` | `list_response` | `jobs` (`id`, `command`, `status`, `exit_code`) |
| `cancel` | `job_id` | `cancel_response` | `job_id`, `result` (`CANCELING` o `ALREADY_FINISHED`) |
| `output` | `job_id`, `stream`, `offset?`, `limit?`, `max_bytes?` | `output_response` | `content`, `offset`, `next_offset`, `total_size`, `eof`, `finished` |
| `health` | — | `health_response` | `active`, `running`, `queued`, `starting`, `recent_errors`, `recent_rejected`, `error_window_s`, `last_errors`, `max_concurrency`, `max_queue`, `protocol_version`, `uptime_s`, `clients_connected`, `max_clients`, `listening` |
| — | — | `error` | `code`, `message` |

`output` responde por partes (ADR-015): el cliente pide desde `offset` y repite con `next_offset` hasta recibir `eof: true`. Un trabajo inexistente responde `error` con `NOT_FOUND`.

---

## 6. `comun/acceso_red.py`

- **Dueño:** Juan · **RF:** 20 · **RNF:** 12, 13, 26 · **ADR:** ADR-013

```python
def parse_hosts(texto: str) -> list[str]
def parse_redes(texto: str) -> list[IPv4Network | IPv6Network]
def normalizar(direccion: str) -> IPv4Address | IPv6Address | None
def esta_permitida(direccion: str, redes: list) -> bool
def escucha_en_todas(hosts: list[str]) -> bool
```

`parse_hosts` y `parse_redes` lanzan `ValueError` si algo no es una IP o una red válida, si la lista queda vacía o si incluye direcciones públicas de Internet. Solo usa el módulo estándar `ipaddress`. También lo usa el monitor web.

---

## 7. `servicio/entrada.py`

- **Dueño:** Juan · **RF:** 18, 19, 20, 21, 22, 28 · **ADR:** ADR-001, ADR-004, ADR-013, ADR-014, ADR-015

```python
class ServidorEntrada:
    def __init__(self, job_manager, hosts: list[str], port: int, allowed_networks: list,
                 max_message_bytes: int, max_clients: int, idle_timeout: float, message_timeout: float)
    async def abrir(self) -> None
    async def servir(self) -> None
    async def cerrar(self, espera: float = 2.0) -> None
    def clientes_conectados(self) -> int
    def tiempo_activo(self) -> float
    async def handle_client(self, reader, writer, origen) -> None
```

Al aceptar cada conexión: si la IP no está permitida responde `ACCESS_DENIED`; si se alcanzó `max_clients`, `TOO_MANY_CLIENTS`. Cada mensaje se traduce a una función de `control.py` (u `operacion.py` para `health`), y las excepciones a un mensaje `error`. Registra en la bitácora `ACCESS_DENIED`, `CLIENT_REJECTED`, `CLIENT_TIMEOUT`, `PROTOCOL_ERROR` y `REJECTED`.

---

## 8. `servicio/gestion_trabajos/cola.py` y `control.py`

- **Dueño:** Dylan · **RF:** 01, 02, 03, 05, 06, 07, 08, 09, 17, 25, 27 · **ADR:** ADR-001, ADR-005, ADR-006, ADR-007, ADR-010, ADR-015, ADR-016, ADR-017, ADR-018

### `cola.py`
```python
def __init__(self, max_size: int)
def is_full(self) -> bool
def enqueue(self, job_id: str) -> None
def restore(self, job_id: str) -> None      # solo en la recuperación; no aplica el límite
def dequeue(self) -> str | None
def remove(self, job_id: str) -> bool
def size(self) -> int
```

### `control.py`
```python
def __init__(self, cola, launcher, persistencia, bitacora, max_concurrency: int,
             grace_seconds: float, data_dir: str, max_respuesta_salida: int)
async def submit(self, command, args, client_request_id, origen=None) -> Job
async def get(self, job_id: str) -> Job | None
async def list(self, status_filter=None) -> list[Job]
async def request_cancel(self, job_id: str) -> str
async def get_output(self, job_id: str, stream: str, offset=0, limit=None, max_bytes=None) -> dict | None
async def mark_running(self, job_id: str, pid: int) -> None
async def mark_finished(self, job_id: str, exit_code: int | None, status: JobStatus) -> None
async def recover_on_startup(self, despachar: bool = True) -> None
def iniciar_despacho(self) -> None
async def cancel_all_running(self, motivo: str) -> int
def in_progress_count(self) -> int
def is_accepting(self) -> bool
def stop_accepting(self) -> None
def running_count(self) -> int
def starting_count(self) -> int
def queued_count(self) -> int
def recent_errors_count(self) -> int
```

Excepciones: `ControlError` (base), `InvalidRequestError`, `QueueFullError`, `ServiceClosingError` y `RequestIdConflictError`.

- `recover_on_startup(despachar=False)` recupera sin lanzar nada; `iniciar_despacho()` empieza a lanzar después de abrir el puerto (ADR-011, revisión 1).
- `starting_count()` cuenta los trabajos que salieron de la cola y aún no tienen proceso; `queued_count()` los incluye (ADR-017, revisión 1).
- `mark_finished()` libera siempre el cupo; si no puede guardar en la base, registra `PERSIST_ERROR` (ADR-018).

---

## 9. `servicio/gestion_trabajos/launcher.py`

- **Dueño:** Marcos · **RF:** 04, 10, 26, 29, 30 · **ADR:** ADR-002, ADR-008, ADR-009, ADR-016

```python
async def start(self, command: str, args: list[str], job_id: str) -> asyncio.subprocess.Process
async def cancel(self, proc, grace_seconds: float, job_id: str | None = None) -> None
async def stream_output(self, proc, stdout_path: str, stderr_path: str) -> int

def procesos_del_trabajo(job_id: str) -> list[int]
def terminar_por_marca(job_id: str) -> int
```

`start` lanza el trabajo en su propio grupo de procesos, con `stdin=DEVNULL` y la variable `JOBRUNNER_JOB_ID=<id>`, que heredan sus descendientes. `cancel` envía SIGTERM al grupo y a los procesos con esa marca, espera `grace_seconds` y, si queda alguno, SIGKILL. `stream_output` lee stdout y stderr al mismo tiempo, por bloques de bytes.

---

## 10. `servicio/persistencia.py`, `bitacora.py`, `operacion.py`, `monitor.py`

- **Dueño:** Ángel · **RF:** 11, 12, 13, 14, 15, 16, 23, 24 · **ADR:** ADR-001, ADR-003, ADR-007, ADR-010, ADR-011, ADR-012, ADR-017, ADR-018, ADR-019

### `persistencia.py`
```python
def __init__(self, db_path: str, busy_timeout: float = 15.0)
async def save_job(self, job: Job) -> None
async def load_job(self, job_id: str) -> Job | None
async def load_all(self) -> list[Job]
async def find_by_client_request_id(self, client_request_id: str) -> Job | None
```
Cada conexión espera hasta `busy_timeout` segundos si la base está ocupada (ADR-018). `save_job` usa `INSERT … ON CONFLICT(id) DO UPDATE`. La columna `launch_started_at` se agrega sola a las bases del Avance 02. Excepción: `DuplicateClientRequestError`.

### `bitacora.py`
```python
def __init__(self, log_path: str, ventana_errores: float = 900.0)
def add_listener(self, funcion) -> None
def log_event(self, job_id: str | None, event: str, detail: str = "") -> None
def errores_recientes(self) -> int
def rechazos_recientes(self) -> int
def ultimos_errores(self, cuantos: int = 5) -> list[dict]
```
Una línea por evento: los saltos de línea del detalle se escriben como `\n`. `add_listener` entrega cada evento también al monitor web; si un oyente falla, la bitácora no se rompe.

### `operacion.py`
```python
def load_config() -> dict
async def shutdown(job_manager, timeout: float) -> None
async def health_summary(job_manager, servidor=None) -> dict
def check_rate_limit(current_count: int, max_allowed: int) -> bool
```
`load_config` termina el proceso con un mensaje claro si una variable es inválida o si la configuración de red incluye direcciones públicas.

### `monitor.py`
```python
class Monitor:
    def __init__(self, job_manager, hosts: list[str], port: int, allowed_networks: list, config: dict)
    def publish(self, evento: dict) -> None
    async def serve(self) -> None
```
Servidor HTTP de solo lectura (ADR-019): `GET /`, `GET /api/state`, `GET /api/events` (Server-Sent Events) y `GET /api/jobs/<id>/output` (últimos 64 KB). Responde `403` a las IPs fuera de `JOBRUNNER_ALLOWED_NETWORKS` y `405` a cualquier método que no sea `GET`.

---

## 11. `cliente/cli.py`

- **Dueño:** Dylan; los cambios de red del flujo final los subió Marcos · **RF:** 17, 18 (además expone 09, 11, 24 y 27)

```python
class Conexion:
    def __init__(self, host: str, port: int, timeout: float, max_len: int)
    async def pedir(self, mensaje: dict) -> dict
def main() -> int
```

Uso: `[--host IP] [--port PUERTO] [--timeout SEG] <comando> [argumentos]`, con los comandos `submit [--request-id FOLIO]`, `status`, `list [--status ESTADO]`, `cancel`, `output [stdout|stderr]` y `health`. `output` descarga por partes por la misma conexión. Termina con código 0 si hubo éxito y 1 si hubo un error. Lee sus propias variables de entorno y no importa nada del servicio.

---

## 12. `servicio/main.py`

- **Dueño:** Ángel · **ADR:** ADR-011, ADR-013

```python
async def arrancar() -> None
```

Orden de arranque:
1. Instala los manejadores de SIGINT y SIGTERM.
2. Valida la configuración, incluida la de red.
3. Recupera el historial **sin lanzar** trabajos.
4. Abre el puerto; si falla, termina sin haber lanzado nada.
5. Despacha los trabajos recuperados.
6. Atiende conexiones hasta recibir una señal.

Al cerrar llama a `operacion.shutdown()` y después cierra el puerto y las conexiones.

---

## 13. Flujo de referencia: enviar un trabajo

`cli.py` → `protocolo.write_message()` → `entrada.ServidorEntrada` (¿IP permitida?, ¿hay lugar?) → `protocolo.read_message()` → `control.submit()` (con `_submit_lock`: duplicados y capacidad → `persistencia.save_job()` → `cola.enqueue()` → `bitacora.log_event()`) → `control._try_dispatch()` → `launcher.start()` → respuesta por el mismo camino.

---

## 14. Configuración

| Variable | Tipo | Por defecto | Válido |
|---|---|---|---|
| `JOBRUNNER_HOST` | lista de IP | `127.0.0.1` | IPs no públicas o `localhost` |
| `JOBRUNNER_PORT` | int | `9000` | 1 a 65535 |
| `JOBRUNNER_ALLOWED_NETWORKS` | lista de IP o CIDR | `127.0.0.1,::1` | Sin redes públicas |
| `JOBRUNNER_MAX_CLIENTS` | int | `128` | 1 a 10000 |
| `JOBRUNNER_IDLE_TIMEOUT` | float | `60` | Mayor que 0 |
| `JOBRUNNER_MESSAGE_TIMEOUT` | float | `10` | Mayor que 0 |
| `JOBRUNNER_MAX_MESSAGE_BYTES` | int | `1048576` | Al menos 4096 |
| `JOBRUNNER_MAX_CONCURRENCY` | int | `3` | Al menos 1 |
| `JOBRUNNER_MAX_QUEUE` | int | `100` | Al menos 1 |
| `JOBRUNNER_GRACE_SECONDS` | float | `5` | 0 o más |
| `JOBRUNNER_SHUTDOWN_TIMEOUT` | float | `30` | 0 o más |
| `JOBRUNNER_DATA_DIR` | str | `./data` | — |
| `JOBRUNNER_ERROR_WINDOW` | float | `900` | Al menos 1 |
| `JOBRUNNER_MONITOR_PORT` | int | ver `src/.env.example` | `0` lo desactiva |
| `JOBRUNNER_TIMEOUT` | float | `30` | Solo el cliente |

---

## 15. Cambios al contrato

Cualquier cambio de firma se coordina con el equipo y con producto (Ángel), y se actualiza aquí y en `verif/scripts/anteriores/test_contratos.py`.
