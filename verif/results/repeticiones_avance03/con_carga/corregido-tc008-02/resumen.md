# Resultados de verificación — repeticiones_avance03/con_carga/corregido-tc008-02

**Resultado global: PASS** · 4 PASS · 0 FAIL · 0 ERROR · 0 SKIP · 63.1 s

## Versión
```
Commit: 2f6e906ba276d12218d5dbe9c4b3a42b45522070
Rama: test/73-evidencia-despues
Cambios sin commit en src/: no
```

## Entorno
```
Fecha (UTC): 2026-12-01T05:27:21.937043+00:00
Distribución: Kali GNU/Linux Rolling
Kernel: Linux 6.18.33.2-microsoft-standard-WSL2 (x86_64)
Python: 3.12.15 (/home/edson/porter/.venv/bin/python)
SQLite: 3.53.1
CPUs: 12
Usuario: edson (uid 1000)
```

## Comando
```
python verif/scripts/run_verificacion.py --run-id repeticiones_avance03/con_carga/corregido-tc008-02 --filtro tc008
```

## Por caso de prueba

| Caso | Descripción | Requisitos | Pruebas | Resultado |
|---|---|---|---|---|
| TC-008 | Aislamiento de fallo | RNF-08, RNF-09 | 1 | PASS |
| TC-020 | Terminación inesperada del hijo | RF-29, RNF-30 | 2 | PASS |
| TC-024 | Liberación de recursos bajo carga | RNF-33, RF-29, RNF-06, RNF-08 | 1 | PASS |

## Detalle de cada prueba

| Caso | Prueba | Resultado | Segundos | Detalle |
|---|---|---|---|---|
| TC-008 | `TC008Aislamiento.test_un_trabajo_que_falla_no_afecta_a_otros` | PASS | 3.35 |  |
| TC-020 | `TC020MuerteInesperada.test_falla_de_captura_no_deja_procesos_ni_descuadra_el_limite` | PASS | 3.31 |  |
| TC-020 | `TC020MuerteInesperada.test_senal_externa_queda_failed_con_diagnostico` | PASS | 2.64 |  |
| TC-024 | `TC024RecursosBajoCarga.test_cuatro_lotes_de_90_sin_fugas` | PASS | 53.76 |  |

## Archivos de esta carpeta

- `salida_pruebas.txt`: salida completa de la ejecución.
- `resultados.json`: los mismos resultados en formato máquina.
- `servicios.tar.gz`: por cada servicio que levantó cada prueba, su `data/jobrunner.log` (bitácora), `data/jobs.db` (base), `data/output/` (salidas) y `servicio_salida.txt` (lo que imprimió el servicio). Se abre con `tar xzf servicios.tar.gz`.
- `version.txt`, `entorno.txt`, `configuracion.txt`, `comando.txt`.
