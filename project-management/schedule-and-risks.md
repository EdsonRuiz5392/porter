# Hitos y registro de riesgos

**Última actualización:** 30 de noviembre de 2026.

## Hitos

| Hito | Contenido | Estado |
|---|---|---|
| Hito 0 | Inicio y línea base: estructura, roles e issues | Cerrado |
| Hito 1 (Avance 01) | Núcleo local: cola, subprocesos y captura de stdout y stderr | Cerrado |
| Hito 2 (Avance 02) | Concurrencia, límites, cancelación, persistencia y recuperación | Cerrado |
| Hito 3 | Operación remota privada en LAN o VPN y restricción de acceso | En integración (flujo de 14 PR) |
| Hito 4 | Candidato de entrega: pruebas automatizadas, verificación cruzada | En curso |
| Hito 5 | Aceptación final y defensa individual: 1 o 3 de diciembre | Pendiente |

## Registro de riesgos

| ID | Riesgo | Impacto | Estado | Responsable | Mitigación |
|---|---|---|---|---|---|
| R-01 | Carreras al actualizar el estado con solicitudes concurrentes (RF-26, RNF-27) | Alto | Mitigado | Dylan | Candado de admisión (ADR-006) y un único escritor del estado final (ADR-008). TC-016 y TC-017 |
| R-02 | Corrupción de la base ante cierres inesperados (RNF-28) | Crítico | Mitigado | Ángel | SQLite en modo WAL, transacciones y recuperación al arrancar (ADR-003, ADR-010). TC-022 |
| R-03 | Exposición en interfaces públicas (RNF-12, RNF-13, RNF-26) | Crítico | Mitigado | Juan | Escucha por defecto en `127.0.0.1`; rechaza direcciones y redes públicas al arrancar; `ACCESS_DENIED` a IPs no permitidas (ADR-013). TC-010 y TC-011 |
| R-04 | Procesos huérfanos tras una caída (RNF-30) | Crítico | Mitigado | Marcos | Grupo de procesos y marca de entorno por trabajo (ADR-008, ADR-016). TC-007 |
| R-05 | Cierre que no termina (RF-15) | Alto | Mitigado | Ángel | `JOBRUNNER_SHUTDOWN_TIMEOUT` y escalamiento (ADR-011). TC-009 |
| R-06 | `database is locked` bajo carga marcaba como fallidos trabajos válidos (#58) | Alto | Mitigado | Ángel | Espera de 15 s y cupo liberado siempre (ADR-018). Se confirma con las repeticiones con carga de `run_evidencia.py` |
| R-07 | `health` reportaba 0 y 0 con un trabajo en tránsito (#59) | Medio | Mitigado en código | Ángel | `starting` en `health` (ADR-017). Se cierra con el PR 9 del flujo |
| R-08 | Un proceso que se sale de su grupo con `setsid` quedaba sin control | Medio | Mitigado | Marcos | Marca `JOBRUNNER_JOB_ID` heredada por los descendientes (ADR-016) |
| R-09 | Clientes que retienen conexiones o saturan el servicio (RNF-29, RNF-33) | Alto | Mitigado | Ángel | Máximo de clientes y tiempos de espera (ADR-014). TC-016 y TC-024 |
| R-10 | El disco se llena porque no hay borrado automático | Bajo | Aceptado | Ángel | Limpieza manual documentada (ADR-012) |
| R-11 | Procesos del equipo: PR mezclados sin las aprobaciones de los demás y commits directos a `main` | Alto | **Abierto** | Todos | Desde ahora, 4 aprobaciones visibles antes de cada merge. Explicarlo con honestidad en la revisión |
| R-12 | Defensa individual: el código final llega en un paquete y cada quien debe poder explicar lo que subió | Alto | **Abierto** | Todos | Leer el módulo propio, su ADR y su caso de prueba; ensayo antes de la presentación |
| R-13 | Demostración entre dos equipos falla por la red del lugar (hotspot, IP que cambia, firewall) | Alto | **Abierto** | Juan | Probar antes en el hotspot; tener la configuración lista; VPN como respaldo (ADR-013) |
| R-14 | El monitor web expone información a la red | Medio | Mitigado | Dylan | Solo lectura, misma lista de redes permitidas, `403` al resto (ADR-019) |
| R-15 | Documentación atrasada respecto al código | Medio | En curso | Edson | Actualización de la entrega final; matriz y release notes con la corrida oficial |
| R-16 | Falta el Change Request del cliente y su análisis de impacto | Alto | **Abierto** | Ángel | Registrar en `docs/change-requests/` el cambio que pidió el cliente, con su análisis |
| D-01 | Dependencia de una red privada para probar el cliente remoto | Medio | Mitigado | Juan | Pruebas con direcciones `127.0.0.x` en un solo equipo y demostración en hotspot o VPN |
