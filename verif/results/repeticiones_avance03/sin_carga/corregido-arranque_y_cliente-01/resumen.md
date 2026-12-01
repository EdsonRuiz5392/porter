# Resultados de verificación — repeticiones_avance03/sin_carga/corregido-arranque_y_cliente-01

**Resultado global: PASS** · 3 PASS · 0 FAIL · 0 ERROR · 0 SKIP · 5.1 s

## Versión
```
Commit: 2f6e906ba276d12218d5dbe9c4b3a42b45522070
Rama: test/73-evidencia-despues
Cambios sin commit en src/: no
```

## Entorno
```
Fecha (UTC): 2026-12-01T05:17:40.056055+00:00
Distribución: Kali GNU/Linux Rolling
Kernel: Linux 6.18.33.2-microsoft-standard-WSL2 (x86_64)
Python: 3.12.15 (/home/edson/porter/.venv/bin/python)
SQLite: 3.53.1
CPUs: 12
Usuario: edson (uid 1000)
```

## Comando
```
python verif/scripts/run_verificacion.py --run-id repeticiones_avance03/sin_carga/corregido-arranque_y_cliente-01 --filtro arranque_y_cliente
```

## Por caso de prueba

| Caso | Descripción | Requisitos | Pruebas | Resultado |
|---|---|---|---|---|
| TC-009 | Cierre controlado | RF-15, RNF-25, RNF-30 | 1 | PASS |
| TC-015 | Ayuda y códigos de salida del CLI | RF-17, RNF-21 | 2 | PASS |

## Detalle de cada prueba

| Caso | Prueba | Resultado | Segundos | Detalle |
|---|---|---|---|---|
| TC-009 | `TC009SenalDuranteElArranque.test_sigterm_durante_el_arranque_hace_cierre_controlado` | PASS | 1.74 |  |
| TC-015 | `TC015TiempoDeEsperaDelCliente.test_el_cliente_espera_mas_que_el_servicio` | PASS | 0.04 |  |
| TC-015 | `TC015TiempoDeEsperaDelCliente.test_tiempo_agotado_avisa_que_pudo_haberse_aceptado` | PASS | 3.32 |  |

## Archivos de esta carpeta

- `salida_pruebas.txt`: salida completa de la ejecución.
- `resultados.json`: los mismos resultados en formato máquina.
- `servicios.tar.gz`: por cada servicio que levantó cada prueba, su `data/jobrunner.log` (bitácora), `data/jobs.db` (base), `data/output/` (salidas) y `servicio_salida.txt` (lo que imprimió el servicio). Se abre con `tar xzf servicios.tar.gz`.
- `version.txt`, `entorno.txt`, `configuracion.txt`, `comando.txt`.
