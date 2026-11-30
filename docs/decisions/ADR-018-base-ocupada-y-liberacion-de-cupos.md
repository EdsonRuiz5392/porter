# ADR-018: Base de datos ocupada, liberación de cupos y límite aceptado (Python)

- Estado: Aceptado
- Fecha: 2026-11-30
- Requisitos relacionados: RF-29, RNF-06, RNF-08, RNF-31, RNF-33
- Relación con otros ADR: **amplía ADR-003** (persistencia en SQLite). Se apoya en la recuperación de ADR-010 y ADR-016. Agrega el evento `PERSIST_ERROR` a los errores recientes de ADR-017. Usa el `client_request_id` de ADR-007. Fija la espera del cliente, que complementa los tiempos del servicio de ADR-014.

## Contexto y problema
**Issue #58:** "`database is locked` marca como FAILED -1 trabajos válidos" (TC-004, TC-008 y TC-024 intermitentes en Kali).

Cada operación de `persistencia.py` abre su propia conexión a SQLite desde el grupo de hilos de `run_in_executor` (ADR-003). Varias conexiones del mismo servicio compiten por el candado de escritura de la base. `sqlite3` espera por defecto 5 s a que se libere; si no se libera, lanza `sqlite3.OperationalError: database is locked`. Se reprodujo de tres formas:

1. Otra conexión toma la base 7 s mientras termina un `sleep 1`: el trabajo queda `FAILED -1` aunque terminó bien.
2. Con la espera de SQLite reducida a 1 ms, 300 envíos simultáneos producen `database is locked`: los que chocan son conexiones del propio servicio.
3. Con la CPU saturada a propósito, TC-022 falló 4 de 8 veces.

Había además un defecto de manejo de errores que no depende de la carga. Si guardar el resultado final fallaba, `mark_finished` lanzaba la excepción antes de quitar el trabajo de memoria. El trabajo seguía contando como "en curso" y **su lugar de ejecución se perdía hasta reiniciar el servicio**; con `MAX_CONCURRENCY=1` la cola dejaba de avanzar. La excepción terminaba como "Task exception was never retrieved".

El error de base ocupada solo aparece con carga alta o con otro programa bloqueando la base. La especificación del proyecto no pide optimizar el desempeño bajo carga extrema, y Python se eligió por su velocidad de desarrollo (ADR-000) y el alcance académico del proyecto, no por su desempeño.

## Alternativas consideradas

### Alternativa A: no cambiar el código y documentar la limitación
- Ventajas: ningún riesgo de introducir fallas nuevas.
- Desventajas/riesgos: el cupo perdido no es un problema de velocidad sino de lógica; deja una cola atorada con una sola falla de la base.

### Alternativa B: cambio mínimo
- Descripción: esperar 15 s en vez de 5 s a que la base se libere, y que `mark_finished` libere siempre el cupo y nunca lance excepciones.
- Ventajas: unas pocas líneas en `persistencia.py` y `control.py`; corrige el defecto de lógica; un bloqueo de hasta 15 s ya no marca FAILED a un trabajo válido.
- Desventajas/riesgos: las conexiones del servicio siguen compitiendo entre sí; con un bloqueo de más de 15 s el error sigue apareciendo (ver Consecuencias).

### Alternativa C: arreglo completo de la capa de persistencia
- Descripción: una sola conexión usada desde un hilo dedicado, reintentos con espera creciente, devolver a la cola un trabajo cuyo arranque no se pudo registrar, no matar un trabajo si falla guardar RUNNING.
- Ventajas: elimina la causa de fondo. Se prototipó y pasó la suite completa y una prueba de 300 envíos con espera de 1 ms.
- Desventajas/riesgos: cerca de 500 líneas de cambio en seis archivos a pocos días de la entrega; es optimización que la especificación no pide; más código que el equipo tiene que entender y defender.

## Decisión
**Alternativa B.** Cambios:

- `persistencia.py`: `ESPERA_BASE_OCUPADA_S = 15.0`; todas las conexiones se abren con `timeout=15`. Se puede cambiar con el parámetro `busy_timeout` de `Persistencia`.
- `control.py`, `mark_finished`: guarda el estado final dentro de `try`; si falla, registra `PERSIST_ERROR` con el estado y el código de salida que no se pudieron guardar. En un `finally` siempre quita el trabajo de memoria, libera su cupo y vuelve a despachar. Para saber si el trabajo contaba en `running` ya no se consulta la base sino un conjunto en memoria (`_corriendo`), así el cupo se libera aunque la base no responda.
- `bitacora.py`: `PERSIST_ERROR` cuenta como error reciente en `health` (ADR-017).

**La espera del cliente (consecuencia de subir la del servicio).** El cliente esperaba 10 s. Con la base ocupada, el servicio puede tardar hasta 15 s por escritura, y un `submit` con `--request-id` hace dos accesos: buscar el folio y guardar, hasta 30 s. Si el cliente se rinde antes, la persona cree que falló, lo reenvía y el trabajo se ejecuta dos veces. Regla: **el cliente espera al menos lo que suman dos esperas del servicio a la base.**

- `cli.py`: `TIMEOUT_POR_DEFECTO = 30` (antes 10), también en la ayuda y en `.env.example`. Se puede cambiar con `JOBRUNNER_TIMEOUT` o `--timeout`.
- Si el tiempo se agota en `submit`, el CLI avisa que el servicio pudo haber aceptado el trabajo y que lo revisen con `list` antes de reenviarlo. Si se usó `--request-id`, sugiere reenviar con el mismo folio: si ya se había aceptado, el servicio devuelve el trabajo original (ADR-007). En `cancel` sugiere revisar con `status`.
- Alternativa descartada: bajar la espera del servicio a 5 s para no tocar el cliente. Reabriría el Issue de `database is locked`.

## Consecuencias
- Positivas: un bloqueo de la base de hasta 15 s ya no marca FAILED a un trabajo válido; ninguna falla de la base deja un cupo perdido ni la cola atorada; si el resultado no se pudo guardar, se ve en `health` (`recent_errors`, `last_errors`) y en la bitácora.
- Negativas (**limitaciones aceptadas**, fuera del alcance del proyecto):
  1. Con carga extrema o con otro programa bloqueando la base más de 15 s, puede seguir apareciendo `database is locked`.
  2. Si la base falla justo **antes** de lanzar un trabajo (al guardar `launch_started_at` o `RUNNING`), ese trabajo se marca `FAILED -1` aunque era válido.
  3. Si la base falla al guardar el **resultado final**, la fila se queda como estaba (RUNNING o QUEUED) mientras el servicio siga activo; `status` no muestra el resultado real. En el siguiente arranque la recuperación la marca `FAILED -1` como interrumpida (ADR-010). El resultado real queda en la bitácora (`PERSIST_ERROR`) y la salida en `data/output/`.
  4. Si la base falla al guardar una cancelación desde la cola, el trabajo sale de la cola pero la base lo sigue mostrando QUEUED hasta el siguiente arranque, que lo vuelve a encolar.
  5. Ningún tiempo fijo garantiza que el cliente espere más que el servicio: los `submit` se atienden de uno en uno, y uno puede quedar formado detrás de otros que también esperan a la base. Para ese caso queda el aviso del CLI y el `--request-id`. El CLI no genera un folio por su cuenta, porque cambiaría lo que ve el usuario en cada envío.
- Riesgos y mitigación: que la limitación aparezca en la demostración de concurrencia y saturación → la suite completa pasa con el cambio (91 de 91 en dos corridas) y TC-022, TC-004 y TC-008 pasan repetidamente también con la CPU saturada; si apareciera, la Alternativa C ya está prototipada y se puede retomar.
- Recomendación de entorno (no comprobada): en Kali sobre WSL2, clonar el repositorio dentro del sistema de archivos de Linux (`~`) y no bajo `/mnt/c`, donde los candados de SQLite son más lentos. Se revisa con `df -T .`.

## Evidencia / prueba
`verif/scripts/test_tc013_tc022_tc024_regresion_issues_avance03.py::TC024BaseOcupada`:
- `test_bloqueo_de_7s_no_marca_failed_un_trabajo_valido`: con el código anterior el trabajo queda `FAILED -1`.
- `test_si_la_base_no_responde_el_cupo_se_libera`: la base "no responde" a los 0.5 s mientras termina un trabajo; con `MAX_CONCURRENCY=1` otro trabajo debe poder correr después. Con el código anterior se queda QUEUED para siempre. También comprueba la limitación 3: tras reiniciar, el trabajo queda `FAILED -1` con `INTERRUPTED`.

`verif/scripts/test_tc009_tc015_arranque_y_cliente_avance03.py::TC015TiempoDeEsperaDelCliente`:
- `test_el_cliente_espera_mas_que_el_servicio`: comprueba la regla con las constantes del código, y que la ayuda diga el valor real.
- `test_tiempo_agotado_avisa_que_pudo_haberse_aceptado`: un servidor que acepta la conexión y nunca contesta.

Corridas antes y después, y repeticiones con y sin la CPU saturada, en `verif/results/antes_avance02/`, `despues_avance03/` y `repeticiones_avance03/`. Las genera `verif/scripts/run_evidencia.py`.
