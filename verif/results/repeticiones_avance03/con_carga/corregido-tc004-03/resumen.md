# Resultados de verificación — repeticiones_avance03/con_carga/corregido-tc004-03

**Resultado global: PASS** · 6 PASS · 0 FAIL · 0 ERROR · 0 SKIP · 83.2 s

## Versión
```
Commit: 2f6e906ba276d12218d5dbe9c4b3a42b45522070
Rama: test/73-evidencia-despues
Cambios sin commit en src/: no
```

## Entorno
```
Fecha (UTC): 2026-12-01T05:25:17.985183+00:00
Distribución: Kali GNU/Linux Rolling
Kernel: Linux 6.18.33.2-microsoft-standard-WSL2 (x86_64)
Python: 3.12.15 (/home/edson/porter/.venv/bin/python)
SQLite: 3.53.1
CPUs: 12
Usuario: edson (uid 1000)
```

## Comando
```
python verif/scripts/run_verificacion.py --run-id repeticiones_avance03/con_carga/corregido-tc004-03 --filtro tc004
```

## Por caso de prueba

| Caso | Descripción | Requisitos | Pruebas | Resultado |
|---|---|---|---|---|
| TC-004 | Consultar y listar | RF-08, RF-09, RNF-05 | 3 | PASS |
| TC-013 | Configuración y salud | RF-16, RF-24, RF-23, RNF-22, RNF-31 | 3 | PASS |

## Detalle de cada prueba

| Caso | Prueba | Resultado | Segundos | Detalle |
|---|---|---|---|---|
| TC-004 | `TC004Consultas.test_rnf05_consulta_en_menos_de_un_segundo_con_100_trabajos` | PASS | 13.15 |  |
| TC-004 | `TC004Consultas.test_rnf06_500_registros_sin_perdida_tras_reinicio` | PASS | 63.43 |  |
| TC-004 | `TC004Consultas.test_status_list_y_filtro` | PASS | 1.41 |  |
| TC-013 | `TC013ConfiguracionYSalud.test_configuracion_invalida_no_arranca` | PASS | 2.94 |  |
| TC-013 | `TC013ConfiguracionYSalud.test_configuracion_se_registra_al_arrancar` | PASS | 0.53 |  |
| TC-013 | `TC013ConfiguracionYSalud.test_health` | PASS | 1.74 |  |

## Archivos de esta carpeta

- `salida_pruebas.txt`: salida completa de la ejecución.
- `resultados.json`: los mismos resultados en formato máquina.
- `servicios.tar.gz`: por cada servicio que levantó cada prueba, su `data/jobrunner.log` (bitácora), `data/jobs.db` (base), `data/output/` (salidas) y `servicio_salida.txt` (lo que imprimió el servicio). Se abre con `tar xzf servicios.tar.gz`.
- `version.txt`, `entorno.txt`, `configuracion.txt`, `comando.txt`.
