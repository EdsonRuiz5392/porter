# Plan de Verificación, Validación y Aceptación — Porter

**Responsable:** Edson Ruiz (líder de verificación) · **Aprueba:** Ángel (responsable de producto)
**Versión:** 1.0 (Entrega final) · **Fecha:** 2026-12-01
**Base:** doc 05 (Plan de verificación del cliente), doc 04 (Estándares), doc 06 (Hitos).
**Matriz asociada:** [traceability-matrix.md](traceability-matrix.md)

## 1. Propósito

Demostrar, con evidencia objetiva y reproducible, que Porter cumple los requisitos RF-01 a RF-30 y RNF-01 a RNF-34 y que resuelve las necesidades del usuario.

Toda verificación sigue la cadena del doc 05:

**Requisito → Método → Caso → Resultado esperado → Evidencia → PASS/FAIL**

Una demostración manual, o un reporte generado por IA, no sustituye una prueba reproducible.

## 2. Responsabilidades

| Rol | Quién | Qué hace |
|---|---|---|
| Líder de verificación | Edson | Mantiene este plan y la matriz; diseña los casos TC; mantiene el script de verificación; registra la evidencia |
| Autor de cada módulo | Dylan (`cli`, `cola`, `control`, `monitor`), Juan (`entrada`, `protocolo`, `acceso_red`), Ángel (`persistencia`, `bitacora`, `operacion`, `main`), Marcos (`launcher`) | Implementa su módulo con pruebas unitarias y corre los casos de su área |
| Revisor distinto del autor | Según `project-management/roles-matrix.md` | Confirma los resultados críticos del área que revisa |
| Responsable de producto | Ángel | Decide la aceptación y aprueba las excepciones |

## 3. Métodos de verificación

| Método | Cuándo se usa | Ejemplo en Porter |
|---|---|---|
| **Prueba** | Se ejecuta el sistema con entradas controladas y se compara con el resultado esperado | Enviar `false` y comprobar que el código de salida registrado es 1 |
| **Análisis** | Se revisa código, arquitectura o datos para demostrar una propiedad | Revisar que la escritura en la base de datos sea atómica |
| **Inspección** | Se comprueban directamente archivos, configuración o estructura | Verificar que `src/` esté dividido en módulos |
| **Demostración** | Se muestra una operación ante el cliente | El flujo remoto entre dos equipos en la presentación final. Complementa, no reemplaza, a la prueba |

## 4. Niveles de prueba

| Nivel | Qué cubre | Dónde vive | Primer hito |
|---|---|---|---|
| Unitarias | Interfaces de los módulos | `verif/scripts/anteriores/test_contratos.py` | H1 |
| Integración | Procesos, IPC, persistencia y red | `verif/scripts/` | H1 |
| Sistema | Flujo completo del cliente al servicio | Casos TC | H1 |
| Robustez | Fallos, límites y desconexiones | TC-007, TC-008, TC-016 a TC-022, TC-024 | H1 y H2 |
| Seguridad | Exposición, validación y autorización de red | TC-010, TC-011, TC-012 | H3 |
| Regresión | Defectos corregidos (#58, #59, INC-001 a INC-003) | `test_tc013_tc022_tc024_regresion_issues_avance03.py` y repeticiones con carga | H2 y H4 |
| Aceptación | Escenarios de usuario sobre una versión candidata | Escenarios A a E (sección 11) | H4 |

## 5. Formato de los casos TC

Cada caso vive en `verif/test-cases/TC-XXX.md` y contiene, como pide el doc 05:

1. Identificador y título
2. Requisitos cubiertos
3. Objetivo
4. Precondiciones
5. Entorno y configuración
6. Datos de entrada
7. Pasos reproducibles
8. Resultado esperado
9. Resultado observado
10. Artefactos de evidencia
11. Estado: PASS, FAIL o BLOCKED
12. Responsable y versión probada (commit o etiqueta)

Los datos de entrada controlados van en `verif/test-data/`.

## 6. Entorno controlado

Entorno de referencia, **confirmado por producto**:

| Elemento | Valor |
|---|---|
| Distribución | Ubuntu 24.04 LTS |
| Arquitectura | x86_64 |
| Plataforma | VM Multipass `sisav`, sin privilegios de root |
| Python | 3.12 |
| Límite de concurrencia | 3 (valor de RNF-04) |
| Interfaz y puerto | 127.0.0.1, puerto 9000 por defecto; cada prueba usa un puerto libre |
| Topología LAN/VPN | Hotspot de un celular o VPN WireGuard, con `JOBRUNNER_HOST` y `JOBRUNNER_ALLOWED_NETWORKS` (guía de usuario, sección 4). Las pruebas automatizadas usan varias direcciones `127.0.0.x` de un mismo equipo |

**Entorno de apoyo:** Kali Linux Rolling en WSL2, Python 3.12.15, SQLite 3.53.1, sin root. En él se tomaron las evidencias "antes" y "después" de la entrega final y las repeticiones con carga, para comparar las dos versiones en las mismas condiciones. Por ser más lento que la VM, fue el que destapó las fallas intermitentes #58 y #59.

Cada corrida registra además el **commit** probado y la configuración usada. Si un integrante usa otra distribución, sus resultados sirven como apoyo, pero la evidencia formal se confirma en el entorno de referencia (RNF-01 exige *una* distribución declarada). En la entrega final, la confirmación es `2026-12-01_tc014-clon-limpio-ubuntu`.

**Herramienta de pruebas:** `unittest` de la biblioteca estándar, ejecutado con `python3 verif/scripts/run_verificacion.py`. No requiere instalar nada, lo que favorece la construcción desde un clon limpio (RNF-02). La prueba de contratos usa `pytest`, declarado en `src/requirements.txt`. Cómo correr todo paso a paso, también en WSL: [`verif/scripts/GUIA_EJECUCION.md`](../scripts/GUIA_EJECUCION.md).

## 7. Criterios de entrada y de salida

**Para iniciar una verificación formal** (doc 05): el código está integrado en una versión candidata; la construcción es limpia; los requisitos están en línea base; los casos fueron revisados; el entorno está disponible; y los defectos críticos previos están cerrados o aceptados formalmente.

**Para dar por terminada la verificación final** (doc 05), con su estado al 2026-12-01:

| Criterio | Estado |
|---|---|
| 100 % de los RF y RNF obligatorios trazados en la matriz | Cumplido: 64 de 64 con caso o método, dueño y resultado |
| 100 % de los casos críticos en PASS | Cumplido: los 23 casos automatizados en PASS, dos veces en Kali y una en Ubuntu |
| Ningún defecto bloqueante o crítico abierto | Cumplido: #58 y #59 cerrados con sus regresiones |
| Evidencia completa | Cumplido para las pruebas. Faltan las demostraciones de la presentación |
| Instalación reproducida por un tercero | Pendiente: verificación cruzada con otro equipo |
| Validación remota en LAN o VPN | Pendiente: presentación del 1 o 3 de diciembre |
| Acta de aceptación o lista explícita de excepciones | Pendiente (Ángel): RNF-15, RNF-16, RNF-19, RNF-23 y RNF-34 |

## 8. Evidencia

**Evidencia aceptable** (doc 05): salidas de scripts, bitácoras, archivos de resultados, capturas cuando aporten contexto, mediciones, configuración y hash del commit. Toda evidencia identifica el caso, la fecha, el entorno y la versión.

**Dónde se guarda** (doc 04): cada ejecución formal en `verif/results/<run-id>/`, con:

- versión o commit
- entorno
- configuración
- comando ejecutado
- resultados
- bitácoras
- resumen PASS/FAIL

**Convención de `run-id`:** por defecto `<fecha>_<hora>_<commit corto>`. Con `--run-id` se puede usar un nombre que conserve la fecha, por ejemplo `2026-11-02_avance02-final`. El commit exacto queda en `version.txt`. Las carpetas de la entrega final (`antes_avance02`, `despues_avance03`, `despues_avance03_corrida2` y `repeticiones_avance03/`) las nombra `run_evidencia.py`, y su fecha en UTC queda en `entorno.txt`.

Los resultados **no se editan** para ocultar fallas (doc 04).

## 9. Gestión de defectos

- Todo **FAIL** genera un issue de defecto con severidad, pasos, resultado esperado, resultado observado y evidencia (doc 05).
- **Severidades:** Bloqueante (impide probar o demostrar), Crítica (incumple un requisito crítico o de seguridad), Mayor (incumple un requisito con solución alternativa) y Menor (cosmética o de documentación).
- Después de corregir, se repite el caso y las pruebas de regresión afectadas.
- Una falla intermitente se considera corregida solo si sus repeticiones pasan también con carga: una corrida en PASS no demuestra que el defecto no exista.
- Una **excepción** requiere impacto, riesgo residual, responsable y aprobación del responsable de producto.
- El issue de defecto se liga al requisito en la columna "Defecto/Excepción" de la matriz.

## 10. Verificación por hito

| Hito | Casos que se verifican | Además |
|---|---|---|
| H1 · Avance 01 | TC-001, TC-002 (parcial), TC-003, TC-004, TC-005, TC-006, TC-008, TC-014, TC-015. Recomendados: TC-020 y TC-021 | Pruebas unitarias; script de verificación con un solo comando (RNF-20); primera corrida registrada sobre la versión etiquetada |
| H2 · Concurrencia y persistencia (Avance 02) | TC-002, TC-007, TC-009, TC-013, TC-016, TC-017, TC-018, TC-020, TC-021, TC-022 y, en local, TC-012, TC-019, TC-023 y TC-024. Corrida `2026-11-02_avance02-final` | Incidente [INC-001](../../docs/incidents/INC-001-trabajos-fantasma-cola-llena.md) con su prueba de regresión (doc 06) |
| **H3 · Operación remota** | TC-010, TC-011 y repetir TC-012, TC-019 y TC-023 con el servicio escuchando en varias direcciones. PASS en `despues_avance03` | Conexión permitida y conexión rechazada (doc 01). Entre dos equipos reales: en la presentación |
| **H4 · Candidato de entrega** | TC-014 en `2026-12-01_tc014-clon-limpio-ubuntu` y regresión completa: `despues_avance03`, `despues_avance03_corrida2` y repeticiones con carga | Incidentes [INC-002](../../docs/incidents/INC-002-reenviar-folio-borra-historial.md) e [INC-003](../../docs/incidents/INC-003-doble-ejecucion-caida-en-arranque.md). Verificación cruzada con otro equipo; instalación desde clon limpio por un tercero |
| H5 · Aceptación | Matriz completa en PASS/FAIL | Requisito elegido al azar trazado de punta a punta |

## 11. Validación con usuarios

Escenarios del doc 05, que el usuario completa sin ayuda sustantiva:

| Escenario | Qué hace el usuario | Hito |
|---|---|---|
| A | Instalar e iniciar siguiendo la documentación | H4 |
| B | Enviar un trabajo, consultarlo y recuperar su salida | H4 |
| C | Cancelar un trabajo largo | H4 |
| D | Operar desde otro equipo en la LAN o la VPN | H4 |
| E | Diagnosticar una entrada inválida | H4 |

Los ejecuta el equipo verificador en la verificación cruzada; su resultado define RNF-23.

## 12. Decisión de aceptación

| Resultado | Condición (doc 05) |
|---|---|
| ACEPTADO | Se cumplen los criterios de salida |
| ACEPTADO CON EXCEPCIONES | Solo quedan defectos no críticos, con riesgo y fecha acordados |
| RECHAZADO | Falta trazabilidad, evidencia, seguridad de red o reproducibilidad, o existe un defecto crítico |

## 13. Verificación independiente y cruzada

- Una parte de la verificación la diseña o ejecuta un integrante distinto del autor. El líder de verificación diseña los casos, y el revisor de cada área confirma los resultados críticos.
- En la fase de candidato, otro equipo actuará como verificador y entregará defectos reproducibles ligados a requisitos (doc 05 y doc 06, Hito 4). Se le entrega el repositorio, el README y `verif/scripts/GUIA_EJECUCION.md`, y se le pide ejecutar TC-014 y los escenarios A a E.

## 14. Incidente no anunciado

En una revisión técnica, el cliente puede introducir una falla sin aviso (doc 05). El equipo responde así:

1. Recopilar evidencia **antes** de modificar el sistema.
2. Formular y contrastar hipótesis.
3. Reducir el problema a un caso reproducible.
4. Decidir y justificar si se corrige, se mitiga o se acepta el riesgo.
5. Agregar una prueba de regresión y registrar el incidente en `docs/incidents/`.

## 15. Evidencia generada con IA

Una explicación, prueba o reporte producido por IA no es evidencia suficiente sin una ejecución reproducible y revisión humana (doc 05). Toda prueba sugerida por IA se ejecuta en el entorno de referencia, se revisa y se registra en `docs/ai-usage/` antes de contar como evidencia. Por eso, las fichas TC distinguen la corrida de referencia hecha con ayuda de IA el 21 de noviembre de la corrida oficial `despues_avance03`, ejecutada por el equipo.

## 16. Decisiones

| Decisión | Resultado | Responsable |
|---|---|---|
| Distribución de referencia | Ubuntu 24.04 LTS | Ángel |
| Herramienta de pruebas | `unittest`, con `run_verificacion.py` | Equipo |
| Entorno para comparar "antes" y "después" | Kali en WSL2, el mismo para las dos versiones, con confirmación en Ubuntu 24.04 | Edson |
| Analizador estático para RNF-19 | Pendiente: propuesto como excepción | Ángel |
| Casos propuestos TC-025, TC-026 y TC-027 | Pendiente: decidir si se dan por cubiertos | Ángel |

## 17. Resultados por avance

| Corrida | Código | Entorno | Pruebas | Resultado |
|---|---|---|---|---|
| `2026-10-21_avance01-linea-base_bc113057` | Avance 01 | Kali en WSL2 | 57 | 23 PASS, 32 FAIL, 2 ERROR |
| `2026-11-02_avance02-final` | Avance 02 | Ubuntu 24.04 | 57 | 57 PASS |
| `antes_avance02` | Avance 02 (`3960a29`) | Kali en WSL2 | 91 | 58 PASS, 25 FAIL, 8 ERROR |
| `despues_avance03` | Entrega final (`2f6e906`) | Kali en WSL2 | 91 | 91 PASS |
| `despues_avance03_corrida2` | Entrega final (`2f6e906`) | Kali en WSL2 | 91 | 91 PASS |
| `2026-12-01_tc014-clon-limpio-ubuntu` | Entrega final (`2e6033f`, mismo `src/` que `2f6e906`), clon limpio | Ubuntu 24.04.4 LTS | 91 | 91 PASS |

**Cómo leer la comparación.** Las mismas pruebas corren contra dos versiones del código. Como las pruebas no cambian, la diferencia se atribuye al código. Las 33 pruebas que fallan en `antes_avance02` son lo que el Avance 02 no tenía: red privada y restricción de acceso, límites de clientes, salida por partes y las regresiones de #58 y #59.

**Fallas intermitentes del Avance 02.** Repetir las pruebas de carga en Kali mostró dos defectos que no aparecieron en la corrida formal en Ubuntu 24.04: #58 (`database is locked` con carga) y #59 (`health` no contaba los trabajos en tránsito). Se registraron como issues y no se ocultaron. En la entrega final se corrigieron (ADR-018 y ADR-017) y se comprobó con repeticiones: el código final pasó 41 de 41 repeticiones, 14 de ellas con la CPU saturada, sin ningún `database is locked`; con el Avance 02, TC-022 con carga pasó 0 de 8 veces. El detalle está en [`verif/results/RESUMEN_avance03.md`](../results/RESUMEN_avance03.md).
