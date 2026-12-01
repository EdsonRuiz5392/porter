# Matriz de Trazabilidad — Porter (JobRunner)

**Responsable:** Edson Ruiz (líder de verificación) · **Aprueba excepciones:** Ángel Vences (responsable de producto)
**Estado:** Entrega final · **Última actualización:** 2026-12-01 · **Commit de referencia:** `2f6e906`
**Referencias:** RF (doc 02), RNF (doc 03), casos y columnas obligatorias (doc 05), hitos (doc 06), dueños según `project-management/roles-matrix.md`.
**Plan asociado:** [plan-verificacion.md](plan-verificacion.md) · **Evidencia:** `verif/results/<run-id>/`

## Reglas de esta matriz

- Cadena obligatoria (doc 05): **Requisito → Método → Caso → Resultado esperado → Evidencia → PASS/FAIL**.
- Un requisito pasa a **PASS** solo con una corrida registrada en `verif/results/<run-id>/` (commit, entorno, comando, salida). Sin corrida, queda **Pendiente** aunque "parezca" cumplirse (doc 02, reglas de aceptación).
- Todo **FAIL** o defecto detectado por inspección abre un issue, y su número va en la columna Defecto/Excepción (doc 05, gestión de defectos).
- **Dueño:** quien responde por el requisito en la revisión, según `roles-matrix.md`. Que una función viva en otro módulo no cambia al dueño (ver `trazabilidad-funciones.md`).
- **Métodos** (doc 05): Prueba, Análisis, Inspección, Demostración.
- **Hito** (doc 06): H1 = Avance 01; H2 = concurrencia y persistencia (Avance 02); H3 = red privada; H4 = candidato de entrega; H5 = aceptación.
- **Evidencia de los PASS:** corrida `despues_avance03` (Kali en WSL2, el mismo entorno de `antes_avance02`, para que la comparación sea válida), repetida en `despues_avance03_corrida2` y confirmada en el entorno de referencia, Ubuntu 24.04, con `2026-12-01_tc014-clon-limpio-ubuntu`, hecha desde un clon limpio (TC-014). Salvo que la fila diga otra cosa.
- **Prueba frente a demostración:** las pruebas de red automatizadas usan varias direcciones de un mismo equipo (`127.0.0.x`). La demostración entre dos equipos reales, en hotspot o VPN, se hace en la presentación y se anota en la columna Defecto/Excepción mientras no tenga evidencia propia.
- Los casos TC-001 a TC-024 y su mapeo son los del doc 05. TC-025 a TC-027 los **propone el equipo** para requisitos sin caso asignado; los aprueba producto.

## Requisitos funcionales (RF-01 a RF-30)

| Req ID | Descripción breve | Dueño | Prioridad | Método | Caso(s) | Evidencia | Resultado | Defecto/Excepción | Hito |
|---|---|---|---|---|---|---|---|---|---|
| RF-01 | Enviar comando con argumentos y recibir un ID único | Dylan | Alta | Prueba | TC-001 | Salida del cliente + bitácora | PASS | — | H1 |
| RF-02 | Rechazar entradas vacías, mal formadas o no autorizadas con mensaje útil | Dylan | Alta | Prueba | TC-001, TC-011 | Respuesta `error` + código de salida del cliente + `ACCESS_DENIED` | PASS | Los accesos no autorizados se cubren con RF-20 | H1 · H3 |
| RF-03 | Mantener cola cuando no hay capacidad inmediata | Dylan | Alta | Prueba | TC-002 | Línea de tiempo de estados | PASS | — | H1 |
| RF-04 | Ejecutar en procesos separados sin bloquear nuevas solicitudes | Marcos | Alta | Prueba | TC-002 | `ps` con PID/PPID + tiempos de respuesta | PASS | — | H1 |
| RF-05 | Configurar y respetar el máximo de trabajos simultáneos | Dylan | Alta | Prueba | TC-002 | Línea de tiempo + bitácora | PASS | — | H2 |
| RF-06 | Estados QUEUED, RUNNING, SUCCEEDED, FAILED y CANCELED | Dylan | Alta | Prueba / Inspección | TC-003 | Secuencia de estados + `models.JobStatus` | PASS | — | H1 |
| RF-07 | Tiempos de recepción, inicio y fin, y código de salida | Dylan | Alta | Prueba | TC-003, TC-006 | Campos del `Job` en `status` | PASS | — | H1 |
| RF-08 | Consultar estado y metadatos por ID | Dylan | Alta | Prueba | TC-004 | Salida de `status` | PASS | — | H1 |
| RF-09 | Listar trabajos con filtro por estado | Dylan | Media | Prueba | TC-004 | Salida de `list` con y sin filtro | PASS | — | H1 |
| RF-10 | Cancelar en cola o en ejecución y reflejar el resultado | Marcos | Alta | Prueba | TC-005 | Estados + señal enviada + `ps` | PASS | Procesos que se salen del grupo: marca de entorno (ADR-016) | H1 |
| RF-11 | Capturar stdout y stderr sin mezclarlos y consultarlos | Ángel | Alta | Prueba | TC-006 | Archivos `stdout_path` / `stderr_path` + `output` por partes | PASS | Salidas de varios MB: ADR-015 | H1 · H3 |
| RF-12 | Conservar metadatos y resultados tras reiniciar el servicio | Ángel | Crítica | Prueba | TC-007 | Estado antes y después del reinicio | PASS | — | H2 |
| RF-13 | Recuperar historial y marcar trabajos interrumpidos al arrancar | Ángel | Crítica | Prueba | TC-007 | Estados tras el reinicio + bitácora | PASS | INC-003: caída durante el arranque (ADR-016) | H2 |
| RF-14 | Bitácora de eventos y errores con marca temporal e ID de trabajo | Ángel | Alta | Prueba / Inspección | TC-009, TC-013, TC-016, TC-020 | Extracto de `jobrunner.log` | PASS | TC-025 sin documento; cubierto por los eventos que revisan estas pruebas | H2 |
| RF-15 | Inicio y detención controlados, sin aceptar trabajos durante el cierre | Ángel | Alta | Prueba | TC-009 | Bitácora del cierre + rechazo durante el cierre | PASS | Señales desde el inicio: ADR-011, revisión 1 | H2 |
| RF-16 | Configurar directorio de datos, concurrencia, interfaz y puerto | Ángel | Media | Prueba / Inspección | TC-013 | Variables `JOBRUNNER_*` + comportamiento | PASS | — | H2 |
| RF-17 | Ayuda de uso y códigos de salida adecuados en el cliente | Dylan | Media | Prueba | TC-015 | Salida de `--help` + códigos de salida | PASS | — | H1 |
| RF-18 | Cliente remoto: enviar, consultar, listar y cancelar | Juan | Alta | Prueba / Demostración | TC-010 | `test_flujo_completo_desde_otra_direccion_autorizada` + bitácora | PASS | Demostración entre dos equipos reales: Pendiente (presentación del 1 o 3 de diciembre) | H3 |
| RF-19 | Misma semántica en operación local y remota | Juan | Alta | Prueba | TC-010 | `test_misma_semantica_local_y_remota` | PASS | Demostración entre dos equipos reales: Pendiente | H3 |
| RF-20 | Restringir el acceso remoto a redes o direcciones permitidas | Juan | Crítica | Prueba / Análisis | TC-011 | `JOBRUNNER_ALLOWED_NETWORKS` + intento rechazado con `ACCESS_DENIED` | PASS | Equipo real no autorizado: en la presentación | H3 |
| RF-21 | Delimitar mensajes, identificar errores y tolerar lecturas parciales | Juan | Alta | Prueba | TC-012 | Registro de mensajes fragmentados | PASS | — | H3 |
| RF-22 | Manejar desconexiones del cliente sin afectar el servicio | Juan | Alta | Prueba | TC-012, TC-019 | Servicio vivo + estados coherentes | PASS | — | H3 |
| RF-23 | Rechazar y registrar solicitudes que exceden límites | Ángel | Media | Prueba | TC-001, TC-013, TC-016 | Respuesta de rechazo (`QUEUE_FULL`, `TOO_MANY_CLIENTS`) + bitácora + `recent_rejected` | PASS | TC-026 sin documento; cubierto por estas pruebas | H2 · H3 |
| RF-24 | Resumen de salud del servicio | Ángel | Media | Prueba | TC-013 | Respuesta `health_response` | PASS | #59 cerrado: campo `starting` (ADR-017) | H3 |
| RF-25 | Rechazo explícito con la cola llena, sin perder trabajos aceptados | Dylan | Alta | Prueba | TC-016 | Respuesta `QUEUE_FULL` + estados | PASS | INC-001 | H2 |
| RF-26 | Dos cancelaciones concurrentes dan un estado final coherente | Marcos | Alta | Prueba | TC-017 | Respuestas de ambos clientes + estado final | PASS | — | H2 |
| RF-27 | Solicitudes duplicadas sin estados contradictorios | Dylan | Media | Prueba | TC-018 | Estados + semántica del ADR-007 | PASS | INC-002 | H2 |
| RF-28 | Estado coherente si el cliente se desconecta durante una solicitud | Juan | Alta | Prueba | TC-019 | Estado final + bitácora | PASS | — | H3 |
| RF-29 | Detectar la terminación inesperada de un hijo y liberar sus recursos | Marcos | Crítica | Prueba | TC-020, TC-024 | Estado terminal + `ps` sin zombis | PASS | #58 cerrado: el cupo se libera aunque la base no responda (ADR-018) | H2 |
| RF-30 | Escalamiento documentado si el trabajo no termina al cancelarse | Marcos | Alta | Prueba | TC-021 | Bitácora con SIGTERM y SIGKILL | PASS | — | H2 |

## Requisitos no funcionales (RNF-01 a RNF-34)

| Req ID | Descripción breve | Dueño | Prioridad | Método | Caso(s) | Evidencia | Resultado | Defecto/Excepción | Hito |
|---|---|---|---|---|---|---|---|---|---|
| RNF-01 | Ejecutar en la distribución Linux declarada | Edson | Crítica | Prueba / Inspección | TC-014 | `entorno.txt` de `2026-12-01_tc014-clon-limpio-ubuntu` | PASS | Ubuntu 24.04.4 LTS. Kali en WSL2 como segundo entorno | H1 |
| RNF-02 | Construcción reproducible desde un clon limpio | Edson | Alta | Prueba / Inspección | TC-014 | `verif/results/2026-12-01_tc014-clon-limpio-ubuntu/TC-014.txt` | PASS (equipo) | Falta que lo reproduzca un tercero: verificación cruzada | H1 · H4 |
| RNF-03 | Operar sin privilegios de root | Marcos | Alta | Prueba / Análisis | TC-014 | `id -u` durante la corrida | PASS | uid 1000 en `2026-12-01_tc014-clon-limpio-ubuntu` y uid 1000 en `despues_avance03` | H1 |
| RNF-04 | Mantener 3 trabajos simultáneos con límite 3 | Dylan | Alta | Prueba | TC-002 | Línea de tiempo + `ps` | PASS | — | H2 |
| RNF-05 | Consulta de estado en 1 s o menos con 100 trabajos | Dylan | Media | Prueba | TC-004 | Medición de tiempos | PASS | — | H2 |
| RNF-06 | Soportar al menos 500 registros sin pérdida de metadatos | Ángel | Media | Prueba | TC-004, TC-024 | Conteo antes y después | PASS | #58 cerrado (ADR-018): TC-004 3 de 3 con la CPU saturada | H2 |
| RNF-07 | Nunca más procesos que el límite de concurrencia | Dylan | Alta | Prueba | TC-002 | Máximo de procesos observado | PASS | — | H2 |
| RNF-08 | Una solicitud inválida o una desconexión no termina el servicio | Juan | Crítica | Prueba | TC-008, TC-012, TC-024 | Servicio vivo tras entradas inválidas | PASS | — | H1 |
| RNF-09 | El fallo de un trabajo no afecta a otros | Marcos | Crítica | Prueba | TC-008 | Bitácora + estados de los demás trabajos | PASS | — | H1 |
| RNF-10 | Tras un reinicio, no reportar RUNNING un proceso no controlado | Ángel | Crítica | Prueba | TC-007 | Estados tras el reinicio | PASS | — | H2 |
| RNF-11 | Escritura persistente sin estados parciales | Ángel | Crítica | Prueba / Análisis | TC-007 | Integridad de `jobs.db` tras interrupción | PASS | — | H2 |
| RNF-12 | No escuchar en interfaces públicas por defecto | Juan | Crítica | Inspección / Prueba | TC-011 | `test_por_defecto_solo_localhost` + `test_configuracion_de_red_invalida_no_arranca` | PASS | — | H3 |
| RNF-13 | Acceso remoto solo desde localhost, subred privada o VPN | Juan | Crítica | Prueba | TC-011 | Intento permitido y rechazado; redes en notación CIDR | PASS | Equipo real no autorizado: en la presentación | H3 |
| RNF-14 | Validar longitud y formato de los mensajes de red | Juan | Alta | Prueba | TC-001, TC-006, TC-012 | Respuestas a mensajes inválidos o demasiado grandes | PASS | — | H3 |
| RNF-15 | Las bitácoras no exponen secretos ni configuración sensible | Ángel | Media | Inspección | TC-025 | Revisión de `jobrunner.log` | Pendiente | La bitácora guarda el comando de cada trabajo; falta la inspección documentada | H4 |
| RNF-16 | Mínimo privilegio y modelo de amenazas documentado | Ángel | Media | Inspección / Análisis | TC-014 | Documento de amenazas + corrida sin root | Pendiente | La corrida sin root ya existe (`2026-12-01_tc014-clon-limpio-ubuntu`); falta el documento de amenazas | H3 |
| RNF-17 | Código en módulos con responsabilidades identificables | Edson | Media | Inspección | Prueba de contratos | `src/` por módulo y dueño + `verif/results/20260929-1508-2cedea0/` | PASS | — | H1 |
| RNF-18 | Interfaces públicas y decisiones relevantes documentadas | Edson | Media | Inspección | Prueba de contratos | `contratos-interfaces.md` de la entrega final (PR #81) + ADR-000 a ADR-019 | PASS | La prueba de contratos de `anteriores/` es del Avance 01 y no revisa las firmas nuevas; la revisión fue por inspección | Todos |
| RNF-19 | Sin advertencias nuevas bajo las opciones acordadas | Edson | Media | Análisis | — | Salida del analizador estático | Pendiente | No se acordó analizador. Se propone como excepción; decide producto | H1 |
| RNF-20 | Pruebas automatizadas ejecutables con un solo comando | Edson | Alta | Prueba | `run_verificacion.py` | `python3 verif/scripts/run_verificacion.py` → `despues_avance03` (91 pruebas) | PASS | — | H1 |
| RNF-21 | Errores que indican operación, causa y acción sugerida | Dylan | Media | Prueba | TC-015 | Mensajes de error capturados | PASS | — | H1 |
| RNF-22 | La bitácora correlaciona una solicitud con su trabajo | Ángel | Media | Prueba / Inspección | TC-013, TC-017, TC-020 | Extracto de la bitácora con `origen=ip:puerto` | PASS | TC-025 sin documento; cubierto por los eventos con ID de trabajo | H2 |
| RNF-23 | La guía de usuario permite usar el sistema sin ayuda | Dylan | Media | Demostración | TC-015 | Escenarios A, B y E del doc 05 | Pendiente | Lo ejecuta otro equipo en la verificación cruzada | H4 |
| RNF-24 | Protocolo tolera mensajes fragmentados y solicitudes seguidas | Juan | Alta | Prueba | TC-012 | Registro de mensajes fragmentados | PASS | — | H3 |
| RNF-25 | Liberar sockets y procesos hijos al cerrar | Ángel | Alta | Prueba | TC-009 | `ss` y `ps` después del cierre | PASS | — | H2 |
| RNF-26 | Demostración remota solo en red privada o VPN | Juan | Crítica | Inspección / Demostración | TC-010, TC-011 | El servicio no arranca con IP o redes públicas; `BIND_ALL_INTERFACES` advertido | PASS (inspección y prueba) | La demostración en hotspot o VPN se hace en la presentación | H3 |
| RNF-27 | Transiciones de estado consistentes bajo concurrencia | Dylan | Alta | Prueba | TC-017 | Secuencias de estado sin regresiones | PASS | — | H2 |
| RNF-28 | Actualizaciones persistentes atómicas o recuperables | Ángel | Crítica | Prueba | TC-022 | Integridad tras la interrupción | PASS | #59 cerrado (ADR-017): TC-022 8 de 8 con la CPU saturada; con el Avance 02, 0 de 8 | H2 |
| RNF-29 | Backpressure o rechazo al llegar a los límites | Dylan | Alta | Prueba | TC-016 | `QUEUE_FULL` y `TOO_MANY_CLIENTS` | PASS | INC-001 | H2 · H3 |
| RNF-30 | Sin procesos huérfanos tras un cierre o una falla | Marcos | Crítica | Prueba | TC-005, TC-007, TC-009, TC-020 | `ps` después del cierre | PASS | — | H2 |
| RNF-31 | La recuperación distingue pendientes, terminados e interrumpidos | Ángel | Alta | Prueba | TC-007, TC-013, TC-022 | Estados tras la recuperación | PASS | #59 cerrado | H2 |
| RNF-32 | Versionado del protocolo y rechazo de mensajes incompatibles | Juan | Media | Prueba | TC-023 | Respuesta `VERSION_UNSUPPORTED` | PASS | — | H3 |
| RNF-33 | Liberar memoria, procesos, archivos y sockets bajo estrés | Marcos | Alta | Prueba | TC-024 | Mediciones antes y después de la carga | PASS | #58 cerrado. 200 conexiones no dejan sockets abiertos | H4 |
| RNF-34 | Decisiones de seguridad, consistencia o recuperación con análisis de riesgo y prueba | Ángel | Media | Inspección | — | Revisión de `docs/decisions/` | Pendiente | ADR-006 a ADR-019 incluyen riesgos y pruebas; falta la revisión de producto | Todos |

## Decisiones de arquitectura (ADR) y los requisitos que cubren

Tomado del encabezado "Requisitos relacionados" de cada ADR.

| ADR | Decisión | Estado | Requisitos | Módulos |
|---|---|---|---|---|
| ADR-000 | Python 3 como lenguaje | Aceptado | Transversal | Todos |
| ADR-001 | Concurrencia del servicio con `asyncio` | Aceptado | RF-04, 05, 18, 19, 22; RNF-04, 07, 24, 27 | `entrada`, `control` |
| ADR-002 | IPC con procesos hijos vía `asyncio.create_subprocess_exec` | Aceptado | RF-04, 07, 11, 29; RNF-09, 25, 30 | `launcher` |
| ADR-003 | Persistencia en SQLite (modo WAL) | Aceptado | RF-12, 13; RNF-06, 10, 11, 28, 31 | `persistencia` |
| ADR-004 | Protocolo con prefijo de longitud y JSON | Aceptado | RF-18, 21, 22; RNF-14, 24, 32 | `protocolo`, `entrada`, `cli` |
| ADR-005 | Saturación: rechazo inmediato. Sus decisiones de duplicados y escalamiento las reemplazan ADR-007 y ADR-008 | Aceptado | RF-25, 27, 30; RNF-29 | `control`, `cola` |
| ADR-006 | Atomicidad en la admisión con `asyncio.Lock` | Aceptado | RF-25, 27; RNF-27, 29 | `control` |
| ADR-007 | Duplicados: idempotencia con verificación de contenido | Aceptado | RF-12, 27, 28; RNF-14, 27 | `control`, `persistencia`, `protocolo`, `cli` |
| ADR-008 | Cancelación por grupo de procesos, escalamiento y estado final | Aceptado | RF-10, 26, 29, 30; RNF-09, 27, 30 | `launcher`, `control` |
| ADR-009 | Captura de salida por bloques y `stdin=DEVNULL` | Aceptado | RF-05, 11, 29; RNF-07, 09, 33 | `launcher`, `control` |
| ADR-010 | Recuperación tras reinicio | Aceptado | RF-12, 13, 25; RNF-10, 28, 30, 31 | `control`, `cola` |
| ADR-011 | Arranque y cierre controlado. Revisión 1: señales desde el inicio y despacho después de abrir el puerto | Aceptado | RF-14, 15, 16; RNF-21, 25, 30 | `operacion`, `main` |
| ADR-012 | Retención de resultados | Aceptado | RF-12; RNF-05, 06 | Operación |
| ADR-013 | Acceso de red: dónde escucha el servicio y quién puede conectarse | Aceptado | RF-18, 19, 20; RNF-12, 13, 15, 26 | `acceso_red`, `entrada`, `operacion` |
| ADR-014 | Límite de clientes, tiempos de espera y ciclo de vida de las conexiones | Aceptado | RF-15, 22, 23; RNF-08, 25, 29, 33 | `entrada`, `protocolo` |
| ADR-015 | Salida por partes y compatibilidad del protocolo | Aceptado | RF-11, 18; RNF-14, 24, 32 | `control`, `protocolo`, `cli` |
| ADR-016 | Marca de entorno por trabajo y ventana de arranque (INC-003) | Aceptado | RF-10, 13, 27; RNF-10, 30, 31 | `launcher`, `control`, `persistencia` |
| ADR-017 | Resumen de salud, errores recientes y rechazos (#59) | Aceptado | RF-14, 23, 24; RNF-15, 21, 22, 31 | `operacion`, `bitacora`, `control` |
| ADR-018 | Base ocupada, liberación de cupos y espera del cliente (#58) | Aceptado | RF-29; RNF-06, 08, 31, 33 | `persistencia`, `control`, `cli` |
| ADR-019 | Monitor web de solo lectura. Ampliación del alcance, registrada en CR-001 | Aceptado | RF-14, 20, 24; RNF-08, 12, 13, 15, 25, 26 | `monitor` |

## Casos de prueba

Mapeo oficial del doc 05, con los requisitos que el equipo agregó a cada caso. Cada caso tiene su archivo en `verif/test-cases/TC-XXX.md` con el formato del doc 05.

| Caso | Título | Requisitos | Hito | Resultado (`despues_avance03`) |
|---|---|---|---|---|
| TC-001 | Enviar trabajo válido | RF-01, RF-02, RNF-14 | H1 | PASS |
| TC-002 | Cola y límite de concurrencia | RF-03, RF-04*, RF-05, RNF-04, RNF-07 | H1 · H2 | PASS |
| TC-003 | Estados y tiempos | RF-06, RF-07 | H1 | PASS |
| TC-004 | Consultar y listar | RF-08, RF-09, RNF-05, RNF-06* | H1 · H2 | PASS |
| TC-005 | Cancelar en cola y en ejecución | RF-10, RNF-30* | H1 | PASS |
| TC-006 | Capturar stdout, stderr y código de salida | RF-11, RF-07, RNF-14* | H1 · H3 | PASS |
| TC-007 | Reinicio y recuperación | RF-12, RF-13, RNF-10, RNF-11, RNF-30*, RNF-31*, RF-27* | H2 | PASS |
| TC-008 | Aislamiento de fallo | RNF-08, RNF-09 | H1 | PASS |
| TC-009 | Cierre controlado | RF-15, RNF-25, RNF-30* | H2 | PASS |
| TC-010 | Flujo remoto completo en LAN/VPN | RF-18, RF-19, RNF-26 | H3 | PASS (automatizado); demostración entre dos equipos pendiente |
| TC-011 | Restricción de red | RF-20, RNF-12, RNF-13 | H3 | PASS (automatizado); demostración entre dos equipos pendiente |
| TC-012 | Fragmentación y desconexión | RF-21, RF-22, RNF-14, RNF-24 | H3 | PASS |
| TC-013 | Configuración y salud | RF-16, RF-24, RF-23*, RNF-22*, RNF-31* | H2 · H3 | PASS |
| TC-014 | Construcción desde clon limpio | RNF-01, RNF-02, RNF-03, RNF-16* | H1 · H4 | PASS en `2026-12-01_tc014-clon-limpio-ubuntu`; falta un tercero |
| TC-015 | Usabilidad documental | RF-17, RNF-21, RNF-23 | H1 · H4 | PASS (automatizado); RNF-23 pendiente |
| TC-016 | Saturación de cola y rechazo explícito | RF-25, RNF-29, RF-23* | H2 · H3 | PASS |
| TC-017 | Cancelaciones concurrentes | RF-26, RNF-27 | H2 | PASS |
| TC-018a / TC-018b | Solicitud duplicada, con y sin `client_request_id` (ADR-007) | RF-27 | H2 | PASS |
| TC-019 | Desconexión durante una solicitud | RF-28, RF-22 | H3 | PASS |
| TC-020 | Terminación inesperada del proceso hijo | RF-29, RNF-30 | H2 | PASS |
| TC-021 | Escalamiento de la cancelación | RF-30 | H2 | PASS |
| TC-022 | Interrupción durante la persistencia | RNF-28, RNF-31 | H2 | PASS |
| TC-023 | Compatibilidad de protocolo | RNF-32 | H3 | PASS |
| TC-024 | Liberación de recursos bajo carga | RNF-33, RF-29*, RNF-06*, RNF-08* | H4 | PASS |
| TC-025 | Bitácora de eventos correlacionable (**propuesto**) | RF-14, RNF-15, RNF-22 | H2 | Sin documento |
| TC-026 | Solicitud que excede los límites configurados (**propuesto**) | RF-23 | H2 | Sin documento |
| TC-027 | Carga de 500 registros sin pérdida (**propuesto**) | RNF-06 | H2 | Sin documento |
| Prueba de contratos | `verif/scripts/anteriores/test_contratos.py`: cada módulo expone las funciones del contrato del Avance 01 | RNF-17, RNF-18 | H1 | — |
| Suite automatizada | `verif/scripts/run_verificacion.py`: 91 pruebas de TC-001 a TC-013 y TC-015 a TC-024 | RNF-20 | H2 · H3 | PASS |

\* Requisito que el equipo agregó al caso, además del mapeo oficial del doc 05.

## Corridas registradas

| run-id | Qué se corrió | Commit | Resultado | Defectos |
|---|---|---|---|---|
| `20260929-1508-2cedea0` | Prueba de contratos (56 comprobaciones) | `2cedea0` | 53 PASS, 3 FAIL | #15, cerrado |
| `2026-10-21_avance01-linea-base_bc113057` | Suite del Avance 02 (57 pruebas) contra el código del Avance 01, Kali en WSL2 | `bc11305` | 23 PASS, 32 FAIL, 2 ERROR | #35 a #47, cerrados |
| `2026-11-02_avance02-final` | Suite del Avance 02 (57 pruebas), Ubuntu 24.04 | `3755ec6` | 57 PASS | #58 y #59, cerrados en la entrega final |
| `antes_avance02` | Suite final (91 pruebas) contra el código del Avance 02, Kali en WSL2 | `3960a29` (SHA de `src/` `ca49101c…`) | 58 PASS, 25 FAIL, 8 ERROR | Lo que faltaba en el Avance 02: red, límites, salida por partes, #58 y #59 |
| `despues_avance03` | Suite final (91 pruebas), Kali en WSL2 | `2f6e906` | 91 PASS | — |
| `despues_avance03_corrida2` | Segunda corrida completa, Kali en WSL2 | `2f6e906` | 91 PASS | — |
| `repeticiones_avance03/` | 41 repeticiones del código final (27 sin carga y 14 con la CPU saturada) y 8 del Avance 02 con carga | `2f6e906` / `3960a29` | Código final: 41 de 41 PASS. Avance 02: TC-022 0 de 8 | `database is locked`: 0 con el código final y 8 con el Avance 02 |
| `2026-12-01_tc014-clon-limpio-ubuntu` | TC-014 desde un clon limpio y suite final (91 pruebas), Ubuntu 24.04.4 LTS | `2e6033f` (mismo `src/` que `2f6e906`) | 91 PASS | — |

El resumen de las corridas de la entrega final está en [`verif/results/RESUMEN_avance03.md`](../results/RESUMEN_avance03.md).

## Cobertura

| Grupo | Total | Con caso o método asignado | Con dueño | PASS | Pendiente |
|---|---|---|---|---|---|
| RF-01 a RF-30 | 30 | 30 | 30 | 30 | 0 |
| RNF-01 a RNF-34 | 34 | 34 | 34 | 29 | 5 |

**Pendientes:** RNF-15 y RNF-16 (inspección y modelo de amenazas, Ángel), RNF-19 (analizador estático, propuesto como excepción), RNF-23 (validación con usuarios en la verificación cruzada) y RNF-34 (revisión de los ADR por producto).

**Demostraciones pendientes** que no cambian el resultado de la prueba, pero que el doc 05 pide ver: operación entre dos equipos reales en hotspot o VPN (RF-18, RF-19, RF-20, RNF-13, RNF-26) y reproducción de TC-014 por otro equipo (RNF-02).

## Pendientes de decisión (producto: Ángel)

1. Decidir si los casos propuestos TC-025, TC-026 y TC-027 se documentan aparte o se dan por cubiertos con las pruebas actuales.
2. Aceptar RNF-19 como excepción (sin analizador estático acordado) o elegir uno y correrlo.
3. Revisar RNF-34: los ADR-006 a ADR-019 incluyen análisis de riesgo y prueba asociada.
4. Documentar la inspección de RNF-15 y el modelo de amenazas de RNF-16.

## Historial de cambios

| Fecha | Cambio | Autor |
|---|---|---|
| 2026-09-20 | Versión inicial con 17 requisitos | Dylan |
| 2026-09-29 | Matriz completa (RF-01 a RF-30, RNF-01 a RNF-34) con columna de dueño según `roles-matrix.md`, ADR remapeados a los seis archivos actuales, casos TC-025 a TC-027 propuestos y sección de corridas. RNF-01 y RNF-03 regresan de PASS a Pendiente por no existir corrida registrada (doc 02). RNF-17, RNF-18 y RNF-20 pasan a PASS con la corrida `20260929-1508-2cedea0`. Defecto #15 anotado en RF-04, RF-10, RF-29 y RF-30 | Edson |
| 2026-11-02 | Resultados del Avance 02 con la corrida `2026-11-02_avance02-final`, ADR renumerados, casos TC actualizados y defectos abiertos | Edson |
| 2026-12-01 | Entrega final: resultados con `despues_avance03`, su segunda corrida y las repeticiones; TC-014 en `2026-12-01_tc014-clon-limpio-ubuntu`; RF-18 a RF-20, RNF-02, RNF-12, RNF-13 y RNF-26 pasan a PASS; #58 y #59 cerrados; ADR-013 a ADR-019; columna de resultado por caso | Edson |
