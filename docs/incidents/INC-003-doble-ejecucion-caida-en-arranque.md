# INC-003 — Un trabajo se ejecuta dos veces si el servicio cae mientras lo arranca

| Campo | Contenido |
| --- | --- |
| Estado | Cerrado · corregido en el avance 3 (ADR-016, Issue #69) |
| Severidad | Media: la ventana dura milisegundos, pero el efecto (un comando ejecutado dos veces y un proceso sin control) contradice RF-27, RNF-30 y RNF-31 |
| Versión afectada | Avance 2 |
| Detectado por | Revisión del avance 2, con una prueba que ensancha la ventana de arranque |

## Síntomas
Tras reiniciar el servicio después de una caída, el efecto de un trabajo aparece dos veces, y `ps` muestra dos procesos del mismo comando: uno hijo del servicio y otro con PPID 1.

## Evidencia
Se reprodujo con un `launcher.start` que tarda 3 s en regresar después de crear el proceso (para ensanchar la ventana) y un trabajo que escribe una línea en un archivo antes de dormir:

| Momento | Base | Procesos del trabajo |
| --- | --- | --- |
| 1 s después del envío | QUEUED, sin PID | 1 |
| `kill -9` al servicio y reinicio | RUNNING, PID nuevo | 2 |
| Líneas escritas en el archivo | | 2 |

La bitácora del trabajo solo tiene `CREATED` y un `STARTED`, sin `INTERRUPTED` ni `ORPHAN_KILLED`: para la base, el trabajo nunca había arrancado.

## Hipótesis
| Hipótesis | Cómo se contrastó | Resultado |
| --- | --- | --- |
| H1. La recuperación no mata huérfanos | Sí los mata cuando el trabajo estaba RUNNING (TC-007) | Descartada |
| H2. El trabajo no tenía PID en la base al caer | Consulta directa durante la ventana: QUEUED con `pid` vacío | Confirmada |
| H3. La recuperación reencola un QUEUED sin revisar nada más | Lectura de `recover_on_startup` | Confirmada |

## Caso mínimo
Un launcher que crea el proceso y nunca regresa, `kill -9` al servicio y reinicio con el servicio real: el comando se ejecuta dos veces.

## Causa raíz
Entre `launcher.start` (el proceso ya existe) y `mark_running` (se guardan RUNNING y el PID) hay un estado que solo existe en memoria: proceso vivo, base en QUEUED. Una caída en ese instante pierde el único vínculo entre el trabajo y su proceso. La recuperación ve QUEUED, que para ella significa "nunca corrió", y lo lanza otra vez.

## Corrección
ADR-016, con dos piezas que se complementan:
- **Marca de entorno** (`launcher.py`): cada trabajo se lanza con `JOBRUNNER_JOB_ID=<id>`, que heredan todos sus descendientes. La recuperación busca en `/proc/*/environ` los procesos con esa marca y termina su grupo.
- **Hora de arranque guardada** (`control.py`, `persistencia.py`): antes de crear el proceso se guarda `launch_started_at`. El estado visible sigue siendo QUEUED, así que el protocolo no cambia. Al recuperar, un QUEUED con `launch_started_at` se trata como interrumpido: se terminan sus procesos por la marca y queda FAILED con `INTERRUPTED`, sin relanzarse.

## Regresión
`verif/scripts/test_tc005_tc007_tc009_tc013_robustez_avance03.py::TC007CaidaEnArranque::test_caida_durante_el_arranque_no_ejecuta_el_trabajo_dos_veces` (TC-007). Simula la caída en la ventana, mata el servicio con SIGKILL y reinicia el servicio real.
- Avance 2: el comando se ejecuta **2** veces.
- Avance 3: **1** vez, sin huérfanos, FAILED con `INTERRUPTED` y `ORPHAN_KILLED`.

## Riesgo residual
- Un descendiente lanzado con un entorno vacío (`env -i`, algunos demonios) no lleva la marca: si además sale de su grupo, la recuperación no lo encuentra. Aun así el trabajo no se relanza, porque `launch_started_at` basta para marcarlo como interrumpido.
- La semántica del envío ante una caída en la ventana cambia de "al menos una vez" a "a lo más una vez": el trabajo queda FAILED con `INTERRUPTED` aunque no haya llegado a ejecutarse, y el usuario decide si lo reenvía.

Ambos se aceptan y quedan documentados en ADR-016.
