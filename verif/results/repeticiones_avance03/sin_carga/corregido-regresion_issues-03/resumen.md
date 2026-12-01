# Resultados de verificación — repeticiones_avance03/sin_carga/corregido-regresion_issues-03

**Resultado global: PASS** · 3 PASS · 0 FAIL · 0 ERROR · 0 SKIP · 14.6 s

## Versión
```
Commit: 2f6e906ba276d12218d5dbe9c4b3a42b45522070
Rama: test/73-evidencia-despues
Cambios sin commit en src/: no
```

## Entorno
```
Fecha (UTC): 2026-12-01T05:15:47.135648+00:00
Distribución: Kali GNU/Linux Rolling
Kernel: Linux 6.18.33.2-microsoft-standard-WSL2 (x86_64)
Python: 3.12.15 (/home/edson/porter/.venv/bin/python)
SQLite: 3.53.1
CPUs: 12
Usuario: edson (uid 1000)
```

## Comando
```
python verif/scripts/run_verificacion.py --run-id repeticiones_avance03/sin_carga/corregido-regresion_issues-03 --filtro regresion_issues
```

## Por caso de prueba

| Caso | Descripción | Requisitos | Pruebas | Resultado |
|---|---|---|---|---|
| TC-013 | Configuración y salud | RF-16, RF-24, RF-23, RNF-22, RNF-31 | 1 | PASS |
| TC-024 | Liberación de recursos bajo carga | RNF-33, RF-29, RNF-06, RNF-08 | 2 | PASS |

## Detalle de cada prueba

| Caso | Prueba | Resultado | Segundos | Detalle |
|---|---|---|---|---|
| TC-013 | `TC013SaludEnTransito.test_health_cuenta_los_trabajos_en_transito` | PASS | 3.61 |  |
| TC-024 | `TC024BaseOcupada.test_bloqueo_de_7s_no_marca_failed_un_trabajo_valido` | PASS | 7.47 |  |
| TC-024 | `TC024BaseOcupada.test_si_la_base_no_responde_el_cupo_se_libera` | PASS | 3.52 |  |

## Archivos de esta carpeta

- `salida_pruebas.txt`: salida completa de la ejecución.
- `resultados.json`: los mismos resultados en formato máquina.
- `servicios.tar.gz`: por cada servicio que levantó cada prueba, su `data/jobrunner.log` (bitácora), `data/jobs.db` (base), `data/output/` (salidas) y `servicio_salida.txt` (lo que imprimió el servicio). Se abre con `tar xzf servicios.tar.gz`.
- `version.txt`, `entorno.txt`, `configuracion.txt`, `comando.txt`.
