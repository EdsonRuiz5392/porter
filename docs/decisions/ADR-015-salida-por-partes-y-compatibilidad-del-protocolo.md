# ADR-015: Recuperación de la salida por partes y compatibilidad del protocolo (Python)

- Estado: Aceptado
- Fecha: 2026-11-30
- Requisitos relacionados: RF-11, RF-18, RNF-14, RNF-24, RNF-32
- Relación con otros ADR: **amplía ADR-004** (el framing no cambia; se agregan campos opcionales y códigos de error). Usa la captura en bytes de ADR-009.

## Contexto y problema
El comando `output` mandaba el archivo completo en una sola respuesta. Con una salida de más de 1 MiB (`JOBRUNNER_MAX_MESSAGE_BYTES`) el cliente rechazaba la respuesta (`El mensaje anuncia 3600126 bytes, el máximo permitido es 1048576`), así que RF-11 ("permitir su consulta") no se cumplía para salidas grandes (comprobado con el avance 2). El mismo problema puede darse con un `list` de miles de trabajos.

También hay que fijar una regla de compatibilidad (RNF-32): los cambios del avance 3 no deberían romper a un cliente del avance 2.

## Alternativas consideradas

### Alternativa A: subir el máximo de mensaje
- Desventajas/riesgos: solo mueve el límite; un mensaje grande se guarda completo en memoria en ambos lados; debilita la protección de RNF-14.

### Alternativa B: truncar la salida
- Ventajas: trivial.
- Desventajas/riesgos: el usuario nunca ve el resto; no cumple RF-11.

### Alternativa C: paginación con `offset`/`limit` sobre el archivo
- Descripción: el cliente pide desde el byte `offset`; el servicio responde una parte y dice dónde sigue (`next_offset`) y si ya llegó al final (`eof`).
- Ventajas: memoria acotada en ambos lados; un cliente puede reanudar; compatible hacia atrás si los campos son opcionales; sirve también para ver la salida de un trabajo que sigue corriendo.
- Desventajas/riesgos: varias idas y vueltas para salidas grandes; cuidar no partir caracteres UTF-8.

### Alternativa D: varias tramas por respuesta (*streaming*)
- Desventajas/riesgos: rompe la regla de "una solicitud, una respuesta" del protocolo; un cliente del avance 2 se desincronizaría.

## Decisión
**Alternativa C**.

**Solicitud `output`** (campos nuevos, todos opcionales):

| Campo | Defecto | Significado |
|---|---|---|
| `offset` | 0 | Byte del archivo donde empieza la parte |
| `limit` | sin límite | Máximo de bytes del archivo a leer |
| `max_bytes` | máximo del servicio | Lo máximo que el *cliente* acepta por mensaje (≥ 4096) |

**Respuesta `output_response`** (campos nuevos): `offset`, `next_offset`, `total_size`, `eof` (llegó al final del archivo actual) y `finished` (el trabajo ya terminó). `content` sigue siendo texto.

**Reglas del servicio (`control.get_output`):**
1. Lee a lo más `min(limit, presupuesto)` bytes, donde el presupuesto es el máximo de mensaje del servicio y del cliente, menos 1 KiB para el resto de la respuesta.
2. Si no es el final del archivo, recorta para **no partir un carácter UTF-8** (de 1 a 4 bytes); si los bytes no son UTF-8 válido (salida binaria), no recorta y los bytes inválidos se ven como `�`, igual que antes (ADR-009).
3. Si al escaparse como JSON el texto no cabe (comillas, caracteres de control, no ASCII), achica la parte hasta que quepa.
4. `offset`, `limit` y `max_bytes` deben ser enteros (un booleano de JSON no cuenta); si no, `INVALID_REQUEST`.

**Cliente (`cli.py output`)**: pide las partes por la misma conexión y las va imprimiendo hasta `eof`. Con un servicio del avance 2 (que no manda `next_offset`) imprime la única respuesta.

**Cualquier respuesta demasiado grande** (por ejemplo, un `list` enorme) ya no se manda rota: el servicio responde `RESPONSE_TOO_LARGE` con una sugerencia (usar `--status`) y registra `INTERNAL_ERROR`.

**Regla de compatibilidad (RNF-32).** El protocolo sigue en la **versión 1**, porque todos los cambios son *aditivos*: campos opcionales nuevos en solicitudes, campos nuevos en respuestas y códigos de error nuevos (`ACCESS_DENIED`, `TOO_MANY_CLIENTS`, `TIMEOUT`, `RESPONSE_TOO_LARGE`). Un cliente debe ignorar los campos que no conoce. Se subirá a la versión 2 solo si un cambio altera el significado de un campo existente, quita un campo o cambia el framing; en ese caso el servicio sigue rechazando con `VERSION_UNSUPPORTED` lo que no entienda.

`JOBRUNNER_MAX_MESSAGE_BYTES` pasa a tener un mínimo de 4096 (antes 1024), para que siempre quepa una parte útil más el resto de la respuesta.

## Consecuencias
- Positivas: RF-11 se cumple para cualquier tamaño (probado con 3.2 MB); el consumo de memoria por respuesta queda acotado; los clientes del avance 2 siguen funcionando con salidas chicas; la salida de un trabajo en curso se puede seguir pidiendo desde `next_offset`.
- Negativas: una salida de 3 MB requiere unas 4 solicitudes por la misma conexión (con el máximo por defecto); un cliente del avance 2 con una salida grande solo recibe la primera parte (antes no recibía nada).
- Riesgos y mitigación: si el archivo cambia entre partes (trabajo en curso), `total_size` puede crecer; el cliente sigue hasta `eof` del momento. `list` no se pagina todavía: con el máximo por defecto el límite práctico es de varios miles de trabajos → si algún cliente lo necesita, se agregará `limit`/`offset` a `list` con la misma regla aditiva.

## Evidencia / prueba
`verif/scripts/test_tc006_salida_por_partes_avance03.py`: salida de 3.2 MB con caracteres de 2 y 3 bytes reconstruida por partes con el mismo SHA-256; `cli output` descarga todo; `offset`/`limit` pequeños y valores inválidos; compatibilidad sin `offset`. Siguen pasando las pruebas de TC-006 del avance 2 (línea de 200 000 caracteres, bytes que no son texto, salida visible mientras corre).
