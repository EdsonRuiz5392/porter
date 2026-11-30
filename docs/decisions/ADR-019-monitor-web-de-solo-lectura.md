# ADR-019: Monitor web de solo lectura dentro del servicio (Python)

- Estado: Aceptado
- Fecha: 2026-11-30
- Requisitos relacionados: RF-14, RF-20, RF-24, RNF-08, RNF-12, RNF-13, RNF-15, RNF-25, RNF-26
- Relación con otros ADR: usa el filtro de red de ADR-013 (`comun/acceso_red.py`), el resumen de salud y los oyentes de la bitácora de ADR-017 y la salida por partes de ADR-015. Se arranca y se cierra con el ciclo de vida de ADR-011. Es una ampliación del alcance: se registra en CR-001.

## Contexto y problema
La especificación deja la interfaz web fuera del alcance base y pide que cualquier ampliación se documente como opcional, sin sustituir ni retrasar las funciones requeridas. Para la entrega final el profesor pidió, como obligatorio, un monitor web donde se vea en tiempo real la cola, los trabajos en ejecución y sus resultados.

El monitor no debe debilitar lo que ya se cumple:
1. **Restricción de red (RF-20, RNF-13, RNF-26):** no puede abrir una puerta que el servicio cierra.
2. **Robustez (RNF-08):** una falla del monitor no puede tumbar el servicio ni la bitácora.
3. **Cierre controlado (RNF-25):** las conexiones del navegador no pueden retrasar el apagado.
4. **Instalación desde un clon limpio:** no debe agregar dependencias externas.

## Alternativas consideradas

### Alternativa A: programa aparte que consulta al servicio por el protocolo TCP
- Descripción: un proceso independiente que cada pocos segundos manda `list` y `health` y sirve una página.
- Ventajas: aislado; si falla, el servicio ni se entera.
- Desventajas/riesgos: es un sondeo, no ve los eventos en el momento; `list` no se pagina (ADR-015), así que con muchos trabajos cada consulta es pesada; ocupa un lugar de `MAX_CLIENTS` (ADR-014); es otro proceso que arrancar y apagar en la demostración.

### Alternativa B: servidor HTTP mínimo dentro del mismo proceso, con eventos en vivo desde la bitácora
- Descripción: `asyncio.start_server` en un segundo puerto, en el mismo event loop del servicio. La bitácora entrega cada evento al monitor y este lo reenvía al navegador con Server-Sent Events (SSE).
- Ventajas: biblioteca estándar; los eventos llegan en cuanto ocurren; lee el estado directamente del control, sin pasar por el protocolo; aplica la misma función de red que el servicio.
- Desventajas/riesgos: comparte el proceso con el servicio, así que un error mal manejado podría afectarlo; ocupa un segundo puerto.

### Alternativa C: framework web (Flask, FastAPI) con WebSocket
- Ventajas: menos código HTTP propio; herramientas conocidas.
- Desventajas/riesgos: dependencias externas que complican instalar desde un clon limpio; otro servidor u otros hilos junto al event loop; más de lo necesario para una página de solo lectura.

## Decisión
**Alternativa B**, implementada en `src/servicio/monitor.py` (servidor) y `src/servicio/monitor_web/index.html` (página).

1. **Solo lectura.** Rutas, todas `GET`:
   - `/`: la página.
   - `/api/state`: contadores por estado, los 300 trabajos más recientes, el resumen de salud (`operacion.health_summary`) y los últimos eventos.
   - `/api/events?since=N`: flujo SSE de los eventos con número de secuencia mayor que `N`.
   - `/api/jobs/<id>/output?stream=stdout|stderr`: los últimos 64 KB de la salida, pedidos al control por partes (ADR-015).

   Cualquier otro método responde `405`. El monitor **no puede** enviar ni cancelar trabajos, así que no agrega ninguna forma nueva de controlar el servicio.
2. **Misma regla de red que el servicio.** Escucha en las mismas direcciones de `JOBRUNNER_HOST` y acepta solo IPs de `JOBRUNNER_ALLOWED_NETWORKS`, con `acceso_red.esta_permitida` (ADR-013). Una IP fuera de la lista recibe `403` antes de que se lea la solicitud.
3. **Configuración.** `JOBRUNNER_MONITOR_PORT`, por defecto `8080`; con `0` no se arranca. Si el puerto está ocupado, el servicio avisa en consola y **sigue funcionando sin monitor**: el monitor es una ampliación y no debe impedir las funciones requeridas.
4. **Eventos desde la bitácora.** `Bitacora.add_listener()` registra al monitor antes del primer evento, así que también ve `SERVICE_STARTED` y la recuperación. Si un oyente lanza una excepción, la bitácora la ignora y sigue escribiendo. `publish` usa `call_soon_threadsafe`, así que es seguro aunque la bitácora se llame desde otro hilo.
5. **Límites de memoria.** El monitor guarda los últimos 500 eventos. Cada navegador conectado tiene una cola de 1000 eventos; si se llena (cliente lento), se le desconecta y el navegador se reconecta solo con `since` para ponerse al día. Cada 15 s se manda un latido para que la conexión no se corte.
6. **Cabeceras de seguridad.** `Content-Security-Policy` que solo permite recursos del mismo origen, `X-Content-Type-Options: nosniff` y `Cache-Control: no-store`.
7. **Cierre.** Al apagar, `main.py` cancela la tarea del monitor y espera hasta 3 s; el monitor corta las conexiones SSE abiertas para no retrasar el cierre del servicio (ADR-011).

## Consecuencias
- Positivas: el estado se ve en tiempo real sin dependencias externas; la restricción de red es la misma que la del servicio, porque usa el mismo código; no ocupa lugares de `MAX_CLIENTS`; si el monitor no puede arrancar, el servicio sigue operando.
- Negativas: abre un segundo puerto; `/api/state` lee todos los trabajos en cada consulta, lo que con miles de trabajos se vuelve más lento; comparte el event loop, así que una consulta pesada retrasa un poco al servicio.
- Riesgos y mitigación:
  - Las conexiones del monitor no cuentan para `MAX_CLIENTS`. Una IP permitida podría abrir muchas conexiones SSE → mitigado por la lista de redes (solo equipos autorizados), las colas acotadas por cliente y el tiempo máximo de 10 s para recibir la solicitud.
  - Sin HTTPS ni contraseña, igual que el servicio. Cualquier equipo autorizado ve los comandos y su salida, la misma información que obtiene con `list` y `output` → aceptado en una red privada controlada (ADR-013). La página no muestra la configuración sensible (RNF-15).

## Evidencia / prueba
- La suite completa de `verif/scripts/` pasa con el monitor integrado, sin cambios en las pruebas.
- Comprobación manual (anotar el resultado en `verif/results/`):
  - Con el servicio arrancado, abrir `http://127.0.0.1:8080` y ver aparecer un trabajo enviado con `cli.py submit` en cola, en ejecución y en resultados.
  - Desde un equipo de la LAN incluido en `JOBRUNNER_ALLOWED_NETWORKS`, abrir el monitor con la IP del servidor.
  - Desde una IP no incluida, comprobar la respuesta `403`.
  - Con el puerto 8080 ocupado, comprobar que el servicio arranca, avisa y atiende clientes.
  - Apagar el servicio con el monitor abierto en el navegador y comprobar que cierra con código 0.
