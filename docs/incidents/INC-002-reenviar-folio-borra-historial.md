# INC-002 — Reenviar un folio borra el trabajo original del historial

| Campo | Contenido |
| --- | --- |
| Estado | Cerrado · corregido en el avance 2 (F8, decisión D3) |
| Severidad | Alta: se pierden datos ya guardados (RF-12) y los duplicados se tratan mal (RF-27) |
| Versión afectada | Avance 1 |
| Detectado por | Revisión del avance 1, al reenviar un `client_request_id` de un trabajo ya terminado |

## Síntomas
Se envía un trabajo con un `client_request_id` (folio). Cuando ya terminó, se envía otro con el mismo folio. El servicio responde con un ID nuevo, y al consultar el ID del primer trabajo responde `NOT_FOUND`.

## Evidencia
- `select count(*) from jobs` da 2 filas antes del reenvío y 2 después, aunque el reenvío creó un trabajo nuevo: entró una fila y salió otra.
- La bitácora conserva `CREATED`, `STARTED` y `SUCCEEDED` del primer ID, pero la base ya no tiene esa fila.
- No hubo ninguna excepción: el `except sqlite3.IntegrityError` de `save_job` nunca se activó.

## Hipótesis
| Hipótesis | Cómo se contrastó | Resultado |
| --- | --- | --- |
| H1. `load_job` busca mal | Consulta directa con `sqlite3`: la fila no existe | Descartada |
| H2. Algo borró la fila | El número de filas no subió al crear un trabajo nuevo | Confirmada |
| H3. Fue el `INSERT OR REPLACE` | Según la documentación de SQLite, ante una violación de `UNIQUE`, `REPLACE` borra la fila que estorba. Se reprodujo a mano en una tabla `(id, folio UNIQUE)`: tras insertar `(1,'f')` y `(2,'f')` solo queda `(2,'f')` | Confirmada |

## Caso mínimo
```
python3 -m src.cliente.cli submit --request-id f1 echo uno
python3 -m src.cliente.cli submit --request-id f1 ls      # ya terminó el anterior
python3 -m src.cliente.cli status ID_DEL_PRIMERO           # NOT_FOUND
```

## Causa raíz
`persistencia.save_job` usaba `INSERT OR REPLACE` para crear y para actualizar. `REPLACE` no se limita a la llave primaria: resuelve cualquier conflicto de unicidad borrando la fila existente. El trabajo nuevo chocaba por `client_request_id` con el viejo, y el viejo desaparecía. Además, `control.submit` solo reconocía como reintento un folio de un trabajo QUEUED o RUNNING.

## Corrección
- `persistencia.py`: `INSERT ... ON CONFLICT(id) DO UPDATE`, que solo actualiza ante un choque de `id` y lanza error ante uno de folio. Solo se actualizan estado, código de salida, PID y tiempos; el comando y el folio nunca se reescriben.
- `control.py`, regla D3 (ADR-007): un folio repetido con el mismo comando y argumentos devuelve el trabajo original en cualquier estado (`DUPLICATE` en la bitácora); con otro comando responde `REQUEST_ID_CONFLICT` y no crea nada.

## Regresión
`verif/scripts/test_tc016_tc018_saturacion_y_duplicados.py::TC018Duplicados` (TC-018):
- `test_a_reintento_mismo_folio_mismo_comando`: devuelve el original ya terminado y la base sigue con un solo trabajo.
- `test_c_mismo_folio_otro_comando_es_conflicto`: responde `REQUEST_ID_CONFLICT` y el original sigue intacto.
- `test_d_seis_envios_simultaneos_mismo_folio`: seis envíos a la vez con el mismo folio crean un solo trabajo.

Fallan con el avance 1 y pasan desde el avance 2.

## Riesgo residual
Sin folio no hay forma de distinguir un reintento de un trabajo nuevo, así que cada envío sin folio crea un trabajo. Es la semántica documentada en ADR-007.
