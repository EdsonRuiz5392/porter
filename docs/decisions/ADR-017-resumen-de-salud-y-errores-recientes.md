# ADR-017: Resumen de salud, errores recientes y registro de rechazos (Python)

- Estado: Aceptado
- Fecha: 2026-11-30
- Requisitos relacionados: RF-14, RF-23, RF-24, RNF-15, RNF-21, RNF-22, RNF-31 (revisión 1)
- Relación con otros ADR: los eventos nuevos vienen de ADR-013 y ADR-014. La sección «`queued` coherente con la base» resuelve una inconsistencia con la ventana de arranque de ADR-016 (Issue #59); los errores recientes incluyen el evento `PERSIST_ERROR` de ADR-018.

## Contexto y problema
RF-24 pide un resumen de salud con "servicio activo, trabajos en ejecución, en cola y errores recientes". Hasta el avance 2:

1. `recent_errors` era un contador de trabajos FAILED **desde el arranque** que nunca bajaba: después de un día con un error, el servicio seguía reportando "1 error reciente".
2. Los rechazos por validación (comando vacío, tamaños excedidos) no se registraban en la bitácora, aunque RF-23 pide "rechazar y registrar".
3. Con operación remota, el administrador necesita saber también cuántos clientes hay, desde dónde se envió cada trabajo y si hubo accesos rechazados.
4. Un comando con saltos de línea se escribía tal cual en la bitácora y podía *fingir* líneas de eventos.

## Alternativas consideradas (errores recientes)

### Alternativa A: contador desde el arranque (avance 2)
- Desventajas/riesgos: no significa "reciente".

### Alternativa B: los últimos N errores, sin importar cuándo
- Desventajas/riesgos: un servicio sin errores desde hace una semana seguiría mostrando N.

### Alternativa C: ventana de tiempo configurable, en memoria
- Descripción: la bitácora recuerda los errores de los últimos `JOBRUNNER_ERROR_WINDOW` segundos (por defecto 900 s = 15 min) en una cola acotada.
- Ventajas: significado claro; no requiere leer el archivo de la bitácora en cada consulta.
- Desventajas/riesgos: se reinicia con el servicio (lo anterior sigue en el archivo de la bitácora).

### Alternativa D: calcularlo leyendo `jobrunner.log` en cada `health`
- Desventajas/riesgos: el costo crece con el archivo; contradice RNF-05 a largo plazo.

## Decisión
**Alternativa C.** La clase `Bitacora` clasifica cada evento al escribirlo:

| Categoría | Eventos | Campo de `health` |
|---|---|---|
| Errores | `FAILED`, `INTERRUPTED`, `INTERNAL_ERROR`, `SERVICE_ERROR`, `ORPHAN_ERROR`, `PERSIST_ERROR` (revisión 1) | `recent_errors` y `last_errors` (los 5 más recientes) |
| Rechazos | `REJECTED`, `ACCESS_DENIED`, `CLIENT_REJECTED`, `PROTOCOL_ERROR`, `REQUEST_ID_CONFLICT` | `recent_rejected` |

`ERROR` no se cuenta porque siempre acompaña a un `FAILED` del mismo trabajo y se contaría dos veces. La cola guarda a lo más 1000 registros.

**Campos de `health_response`.** Los cuatro de RF-24 conservan nombre y significado (`active`, `running`, `queued`, `recent_errors`, que ahora es "dentro de la ventana"). Se agregan, de forma compatible (ADR-015): `recent_rejected`, `error_window_s`, `last_errors`, `uptime_s`, `max_concurrency`, `max_queue`, `clients_connected`, `max_clients`, `listening` y `protocol_version`. **No** se incluye la lista de redes permitidas: cualquier cliente autorizado puede pedir `health` y no necesita conocer la configuración de acceso.

**Bitácora:**
- Los rechazos por validación se registran como `REJECTED` con `INVALID_REQUEST`, el tipo de solicitud y el origen; el detalle se corta a 200 caracteres para no copiar entradas enormes (un comando de 100 KB).
- `CREATED` incluye `origen=<ip>:<puerto>` (RNF-22: correlacionar solicitud, equipo y trabajo).
- Los saltos de línea del detalle se escriben como `\n`: una línea por evento, siempre.
- `SERVICE_STARTED` incluye las direcciones de escucha y las redes permitidas, que no son secretos (RNF-15); no hay contraseñas ni llaves en la configuración.

El CLI muestra los campos nuevos en `health` y, si los hay, los últimos errores.

## Consecuencias
- Positivas: "errores recientes" significa algo verificable; el administrador ve accesos rechazados y saturación sin abrir el archivo de la bitácora; todo rechazo queda registrado (RF-23); la bitácora no puede ser alterada con comandos que contengan saltos de línea.
- Negativas: los contadores en memoria se reinician con el servicio.
- Riesgos y mitigación: un ataque que genere miles de rechazos por segundo hace crecer el archivo de la bitácora → acotado por `MAX_CLIENTS` y por el filtro de red; la cola en memoria tiene tope.

## Evidencia / prueba
`verif/scripts/test_tc005_tc007_tc009_tc013_robustez_avance03.py::TC013SaludAmpliada`: campos nuevos y CLI, error que vence con una ventana de 2 s, rechazos por validación registrados sin copiar la entrada, origen en `CREATED`. Siguen pasando las pruebas de salud y consultas del avance 2 (`test_tc004_tc013_consultas_y_salud.py`).

## `queued` coherente con la base y campo `starting`

**Issue #59:** "TC-022 intermitente: `health` reporta 0 en ejecución y 0 en cola mientras la base tiene un trabajo QUEUED en tránsito".

**Problema.** `queued` contaba solo los identificadores que estaban en la cola en memoria, y `running` solo los que ya tenían proceso. Un trabajo que ya salió de la cola pero todavía no tiene proceso (está guardando `launch_started_at` o creando el proceso, ADR-016) no aparecía en ninguno de los dos, aunque `status` y `list --status QUEUED` sí lo mostraban como QUEUED. Pasa con cualquier trabajo y en cualquier máquina; en una máquina lenta o cargada la ventana dura más y se nota. La prueba `esperar_vacio` de la suite consulta `health`, así que a veces daba por terminado el trabajo antes de tiempo y TC-022 fallaba.

**Alternativas.**
- *A: cambiar solo la prueba* (que espere a la base y no a `health`). Descartada: la prueba encontró una inconsistencia real que vería cualquier cliente, incluido el monitor web de solo lectura (ADR-019).
- *B: un estado visible `STARTING`.* Descartada por lo mismo que en ADR-016: cambia lo que ven los clientes.
- *C: que `queued` signifique "estado QUEUED en la base" y agregar `starting`.* **Elegida.**

**Decisión.**
- `queued` = trabajos en la cola + trabajos arrancando + trabajos que se están admitiendo (ya guardados, a punto de entrar a la cola). Coincide con lo que la base reporta como QUEUED.
- Nuevo campo `starting`: cuántos de los `queued` están en la ventana de arranque. Es aditivo y opcional (ADR-015); el CLI no cambia.
- `running` no cambia.

**Consecuencias.** `running + queued` ya no puede ser 0 mientras exista un trabajo QUEUED o RUNNING en la base. Durante unos milisegundos, entre que la base guarda RUNNING y que se actualiza el contador en memoria, un trabajo puede aparecer en `queued` aunque la base ya diga RUNNING; el total no cambia.

**Evidencia.** `verif/scripts/test_tc013_tc022_tc024_regresion_issues_avance03.py::TC013SaludEnTransito` (un launcher que tarda 2 s ensancha la ventana: con el código anterior `health` da `running=0, queued=0` y la base QUEUED). Corridas en `verif/results/antes_avance02/`, `despues_avance03/` y `repeticiones_avance03/` (las genera `verif/scripts/run_evidencia.py`).

