# Incidentes técnicos

Cada incidente registra síntomas, evidencia, hipótesis, causa, corrección y prueba de regresión (doc 04).

| ID | Título | Estado | Issues | ADR |
|---|---|---|---|---|
| [INC-001](INC-001-trabajos-fantasma-cola-llena.md) | La cola llena con envíos simultáneos crea trabajos fantasma | Cerrado | #35, #36 | ADR-006 |
| [INC-002](INC-002-reenviar-folio-borra-historial.md) | Reenviar un folio borra el trabajo original del historial | Cerrado | — | ADR-007 |
| [INC-003](INC-003-doble-ejecucion-caida-en-arranque.md) | Un trabajo se ejecuta dos veces si el servicio cae mientras lo arranca | Cerrado | #69 | ADR-016 |

## Defectos registrados como issues

Defectos encontrados en las pruebas que se corrigen sin un documento de incidente propio. La decisión y la evidencia estan en el ADR correspondiente.

| Issue | Síntoma | Dónde se observó | Estado | ADR |
|---|---|---|---|---|
| #58 | Trabajos válidos terminan `FAILED -1` con `database is locked` | Kali en WSL2, con carga | Cerrado | Pendiente |
| #59 | `health` reporta 0 y 0 con un trabajo en tránsito, y TC-022 lee un `QUEUED` transitorio | Kali en WSL2 | En corrección | Pendiente |
| #71 | Un SIGTERM durante el arranque termina el servicio con `-15`, sin cierre controlado; los trabajos recuperados se lanzaban antes de abrir el puerto | TC-009 | En corrección | ADR-011 (rev. 1: Pendiente), ADR-014 |
