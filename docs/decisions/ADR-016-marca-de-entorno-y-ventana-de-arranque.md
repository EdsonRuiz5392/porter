# ADR-016: Marca de entorno por trabajo y cierre de la ventana de arranque (Python)

- Estado: Aceptado
- Fecha: 2026-11-29
- Requisitos relacionados: RF-10, RF-13, RF-27, RNF-10, RNF-30, RNF-31
- Relación con otros ADR: **corrige el incidente INC-03** y **modifica ADR-010** (la recuperación ahora también trata como interrumpidos a los trabajos que estaban arrancando). Amplía el alcance de la cancelación de ADR-008.

## Contexto y problema
El avance 2 tenía tres defectos con la misma causa: el servicio no tenía una forma infalible de saber qué procesos son de cada trabajo.

1. **INC-03, ventana de arranque.** Entre `launcher.start` (el proceso ya existe) y `mark_running` (se guarda RUNNING y el PID), la base decía QUEUED. Si el servicio caía ahí, al reiniciar el trabajo se lanzaba **otra vez** y el proceso original quedaba huérfano sin que nadie lo supiera. Se reprodujo: el comando se ejecutó dos veces.
2. **Descendientes con `setsid`.** Un nieto que se sale del grupo con `setsid` sobrevivía a la cancelación, y como mantenía los pipes abiertos el trabajo se quedaba RUNNING indefinidamente (comprobado: la prueba esperó 20 s sin estado final).
3. **Grupos con solo zombis.** `os.killpg(pgid, 0)` dice que el grupo existe aunque solo queden zombis, y la cancelación esperaba la gracia completa sin necesidad.

## Alternativas consideradas

### Alternativa A: marca de entorno `JOBRUNNER_JOB_ID=<id>` en cada trabajo
- Descripción: se lanza cada trabajo con esa variable; sus descendientes la heredan aunque cambien de grupo o de sesión. Para encontrar los procesos de un trabajo se lee `/proc/<pid>/environ`.
- Ventajas: la marca nace con el proceso, en el mismo `exec`; no depende de que se haya guardado el PID; alcanza a los que se salen del grupo; no requiere root (RNF-03).
- Desventajas/riesgos: recorrer `/proc`; un programa puede lanzar hijos con un entorno vacío (`env -i`) y esos no llevan la marca.

### Alternativa B: estado intermedio visible `STARTING`
- Ventajas: fácil de entender; RF-06 permite estados adicionales.
- Desventajas/riesgos: cambia el protocolo y lo que ven los clientes (un trabajo en STARTING sin PID); por sí sola no encuentra el proceso huérfano.

### Alternativa C: cgroups v2 por trabajo
- Ventajas: control total.
- Desventajas/riesgos: requiere configuración del sistema o permisos (RNF-03); ya se había descartado en ADR-008.

**Una variante que se probó y se descartó:** guardar RUNNING (sin PID) antes de crear el proceso. Cerraba la ventana, pero un cliente podía ver RUNNING sin PID durante unos milisegundos, y una prueba del avance 2 que espera RUNNING y luego usa el PID falló. El estado visible no debe cambiar.

## Decisión
**Alternativa A**, más una marca **interna** en la base que no cambia lo que ven los clientes:

1. `launcher.start` lanza cada trabajo con `JOBRUNNER_JOB_ID=<id>` en su entorno.
2. Antes de crear el proceso, `_run_job` guarda en la base la hora en que empieza el arranque, en la columna nueva **`launch_started_at`**. El estado sigue siendo QUEUED hasta `mark_running`, así que el protocolo no cambia. La columna se agrega sola a las bases del avance 2 (`ALTER TABLE` al abrir).
3. **Recuperación** (modifica ADR-010):

| En la base al arrancar | Qué se hace | Eventos |
|---|---|---|
| RUNNING | Igual que ADR-010 (grupo por PID con verificación de identidad) **y además** se terminan los procesos con la marca del trabajo; queda FAILED (-1) | `ORPHAN_KILLED` (una vez por trabajo), `INTERRUPTED` |
| QUEUED **con** `launch_started_at` | Estaba arrancando cuando cayó el servicio: se trata como RUNNING, **no se relanza** | `ORPHAN_KILLED` si había procesos, `INTERRUPTED` ("durante el arranque") |
| QUEUED sin `launch_started_at` | Nunca empezó: vuelve a la cola, como antes | — |

4. **Cancelación** (amplía ADR-008): después del escalamiento al grupo, `launcher.cancel` termina con SIGKILL a cualquier proceso que todavía tenga la marca del trabajo (los que se salieron con `setsid`).
5. **Grupo vivo**: `_grupo_vivo` revisa `/proc` y cuenta solo procesos que no son zombis; si `/proc` no está disponible usa la señal 0 como antes.

**Semántica resultante del envío:** antes era "al menos una vez" ante una caída en la ventana de arranque; ahora es **"a lo más una vez"**. Un trabajo que cae justo al arrancar queda FAILED con `INTERRUPTED`, aunque no haya llegado a ejecutarse, igual que un RUNNING interrumpido (ADR-010, que ya había rechazado relanzar comandos que no se sabe si son seguros de repetir). El usuario decide si lo reenvía.

## Consecuencias
- Positivas: se cierra INC-03; la cancelación alcanza a descendientes fuera del grupo, así que esos trabajos ya no se quedan RUNNING; la recuperación encuentra procesos aunque no se haya guardado el PID; la marca no se confunde con procesos ajenos, por lo que es segura aunque el PID se haya reutilizado; las cancelaciones de grupos con zombis no esperan de más.
- Negativas: una escritura más en la base por trabajo; recorrer `/proc` en cada cancelación y en la recuperación (cientos de entradas: milisegundos).
- Riesgos y mitigación (límites conocidos):
  - Un proceso lanzado con un entorno vacío (`env -i`, algunos demonios) no lleva la marca y sigue fuera de control, como en ADR-008 → se documenta.
  - Solo se leen procesos del mismo usuario; es suficiente porque el servicio no cambia de usuario (RNF-16).
  - La marca está en el entorno *inicial* del proceso; un programa que sobrescriba esa zona de memoria podría borrarla → improbable y se documenta.

## Evidencia / prueba
`verif/scripts/test_tc005_tc007_tc009_tc013_robustez_avance03.py`:
- `TC007CaidaEnArranque.test_caida_durante_el_arranque_no_ejecuta_el_trabajo_dos_veces`: un launcher que crea el proceso y nunca regresa simula la ventana; se mata el servicio con SIGKILL y se reinicia el servicio real. Avance 2: el comando se ejecuta **2** veces. Avance 3: **1** vez, sin huérfanos, FAILED con `INTERRUPTED` y `ORPHAN_KILLED`.
- `TC005CancelacionDescendientes.test_descendiente_con_setsid_tambien_se_termina`: avance 2, el trabajo nunca llega a CANCELED; avance 3, CANCELED y el proceso con `setsid` terminado.

Siguen pasando las pruebas de recuperación de ADR-010 (`test_tc007_tc022_recuperacion.py`), incluida la del PID reutilizado.
