# Resumen de la evidencia del avance 3

Generado por `run_evidencia.py` el 2026-11-30 23:28 por el usuario `edson`. La fecha y el entorno de cada corrida están en su `resumen.md` y su `entorno.txt`.

## Corridas completas

| Carpeta | Código | Fecha | Resultado |
|---|---|---|---|
| `antes_avance02` | `ca49101cfe48…` | 2026-11-24 | **FAIL**: 58 PASS, 25 FAIL, 8 ERROR, 0 SKIP |
| `despues_avance03` | `2f6e906ba276…` | 2026-12-01 | **PASS**: 91 PASS, 0 FAIL, 0 ERROR, 0 SKIP |
| `despues_avance03_corrida2` | `2f6e906ba276…` | 2026-12-01 | **PASS**: 91 PASS, 0 FAIL, 0 ERROR, 0 SKIP |

Con el código del avance 2 es normal que fallen las pruebas del avance 3: son lo que esa versión no tenía. Con el código actual deben pasar todas.

## Repeticiones

| Grupo (`--filtro`) | Código | Carga | Corridas PASS | `database is locked`* |
|---|---|---|---|---|
| `arranque_y_cliente` | avance 3 corregido | sin carga | 3 de 3 | 0 |
| `regresion_issues` | avance 3 corregido | sin carga | 3 de 3 | 0 |
| `tc004` | avance 3 corregido | sin carga | 3 de 3 | 0 |
| `tc008` | avance 3 corregido | sin carga | 3 de 3 | 0 |
| `tc009` | avance 3 corregido | sin carga | 5 de 5 | 0 |
| `tc022` | avance 3 corregido | sin carga | 10 de 10 | 0 |
| `tc004` | avance 3 corregido | **con carga** | 3 de 3 | 0 |
| `tc008` | avance 3 corregido | **con carga** | 3 de 3 | 0 |
| `tc022` | avance 3 corregido | **con carga** | 8 de 8 | 0 |
| `tc022` | avance 2 | **con carga** | 0 de 8 | 8 |

\* Sin contar `test_si_la_base_no_responde…`, que provoca el error a propósito y debe registrar una sola línea `PERSIST_ERROR … database is locked`.

Con el avance 2 y `--filtro tc022` nunca da PASS, porque ese filtro incluye las regresiones de #58 y #59, que fallan siempre con ese código. Lo que importa ahí son las pruebas propias de TC-022 (`test_bajar_max_queue_con_pendientes` y `test_base_integra_tras_kill9_durante_escrituras`), que fallan solo algunas veces: ese es el Issue #59.

### Pruebas que no pasaron

**`tc022`, avance 2, con carga** (pruebas que no pasaron, en 8 corridas):

- `TC013SaludEnTransito.test_health_cuenta_los_trabajos_en_transito`: 8 FAIL
- `TC022RecuperacionCapacidad.test_bajar_max_queue_con_pendientes`: 1 FAIL
- `TC022RecuperacionCapacidad.test_base_integra_tras_kill9_durante_escrituras`: 6 FAIL
- `TC024BaseOcupada.test_bloqueo_de_7s_no_marca_failed_un_trabajo_valido`: 8 FAIL
- `TC024BaseOcupada.test_si_la_base_no_responde_el_cupo_se_libera`: 8 FAIL

