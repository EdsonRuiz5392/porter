# Resultados de verificación — repeticiones_avance03/sin_carga/corregido-tc009-01

**Resultado global: PASS** · 15 PASS · 0 FAIL · 0 ERROR · 0 SKIP · 21.8 s

## Versión
```
Commit: 2f6e906ba276d12218d5dbe9c4b3a42b45522070
Rama: test/73-evidencia-despues
Cambios sin commit en src/: no
```

## Entorno
```
Fecha (UTC): 2026-12-01T05:16:09.028885+00:00
Distribución: Kali GNU/Linux Rolling
Kernel: Linux 6.18.33.2-microsoft-standard-WSL2 (x86_64)
Python: 3.12.15 (/home/edson/porter/.venv/bin/python)
SQLite: 3.53.1
CPUs: 12
Usuario: edson (uid 1000)
```

## Comando
```
python verif/scripts/run_verificacion.py --run-id repeticiones_avance03/sin_carga/corregido-tc009-01 --filtro tc009
```

## Por caso de prueba

| Caso | Descripción | Requisitos | Pruebas | Resultado |
|---|---|---|---|---|
| TC-005 | Cancelar en cola y en ejecución | RF-10, RNF-30 | 1 | PASS |
| TC-007 | Reinicio y recuperación | RF-12, RF-13, RNF-10, RNF-11, RNF-30, RNF-31, RF-27 | 1 | PASS |
| TC-009 | Cierre controlado | RF-15, RNF-25, RNF-30 | 7 | PASS |
| TC-013 | Configuración y salud | RF-16, RF-24, RF-23, RNF-22, RNF-31 | 4 | PASS |
| TC-015 | Ayuda y códigos de salida del CLI | RF-17, RNF-21 | 2 | PASS |

## Detalle de cada prueba

| Caso | Prueba | Resultado | Segundos | Detalle |
|---|---|---|---|---|
| TC-005 | `TC005CancelacionDescendientes.test_descendiente_con_setsid_tambien_se_termina` | PASS | 0.36 |  |
| TC-007 | `TC007CaidaEnArranque.test_caida_durante_el_arranque_no_ejecuta_el_trabajo_dos_veces` | PASS | 1.71 |  |
| TC-009 | `TC009CierreConClientes.test_cierre_no_espera_a_clientes_ociosos` | PASS | 0.47 |  |
| TC-013 | `TC013SaludAmpliada.test_bitacora_registra_el_origen_de_cada_envio` | PASS | 0.12 |  |
| TC-013 | `TC013SaludAmpliada.test_errores_recientes_vencen_con_la_ventana` | PASS | 2.19 |  |
| TC-013 | `TC013SaludAmpliada.test_health_trae_configuracion_y_tiempo_activo` | PASS | 0.15 |  |
| TC-013 | `TC013SaludAmpliada.test_rechazos_por_validacion_se_registran` | PASS | 0.11 |  |
| TC-009 | `TC009CierreControlado.test_cierre_con_tiempo_limite` | PASS | 4.75 |  |
| TC-009 | `TC009CierreControlado.test_ctrl_c_hace_el_mismo_cierre_controlado` | PASS | 2.37 |  |
| TC-009 | `TC009CierreControlado.test_durante_el_cierre_no_acepta_nuevos` | PASS | 3.41 |  |
| TC-009 | `TC009CierreControlado.test_puerto_ocupado` | PASS | 0.36 |  |
| TC-009 | `TC009CierreControlado.test_sigterm_con_servicio_ocioso` | PASS | 0.22 |  |
| TC-009 | `TC009SenalDuranteElArranque.test_sigterm_durante_el_arranque_hace_cierre_controlado` | PASS | 2.22 |  |
| TC-015 | `TC015TiempoDeEsperaDelCliente.test_el_cliente_espera_mas_que_el_servicio` | PASS | 0.04 |  |
| TC-015 | `TC015TiempoDeEsperaDelCliente.test_tiempo_agotado_avisa_que_pudo_haberse_aceptado` | PASS | 3.33 |  |

## Archivos de esta carpeta

- `salida_pruebas.txt`: salida completa de la ejecución.
- `resultados.json`: los mismos resultados en formato máquina.
- `servicios.tar.gz`: por cada servicio que levantó cada prueba, su `data/jobrunner.log` (bitácora), `data/jobs.db` (base), `data/output/` (salidas) y `servicio_salida.txt` (lo que imprimió el servicio). Se abre con `tar xzf servicios.tar.gz`.
- `version.txt`, `entorno.txt`, `configuracion.txt`, `comando.txt`.
