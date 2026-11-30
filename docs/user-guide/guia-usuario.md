# Guía de usuario — Porter

Cómo instalar, configurar y usar Porter, en un solo equipo o entre varios equipos de una red local (LAN) o una VPN. El servicio **nunca** debe quedar expuesto directamente a Internet.

## 1. Requisitos

- Linux. Referencia: Ubuntu 24.04 LTS. También funciona en WSL2.
- Python 3.10 o superior y `git`.
- No requiere root.

## 2. Instalación

```bash
git clone https://github.com/EdsonRuiz5392/porter.git
cd porter
python3 -m venv .venv
source .venv/bin/activate
pip install -r src/requirements.txt
```

El servicio y el cliente solo usan la biblioteca estándar de Python; `requirements.txt` instala herramientas de prueba. Todos los comandos de esta guía se ejecutan desde la raíz del repositorio.

## 3. Uso en un solo equipo

Terminal 1, el servicio:

```bash
python -m src.servicio.main
```

Muestra en qué direcciones escucha y la terminal se queda ocupada.

Terminal 2, el cliente:

```bash
python -m src.cliente.cli submit sleep 30
```

Para detener el servicio, presiona `Ctrl+C` o envía `kill -TERM <PID>`. Las dos hacen el mismo cierre controlado:

1. Deja de aceptar trabajos nuevos; los envíos reciben `SERVICE_CLOSING` y las consultas siguen funcionando.
2. Espera hasta `JOBRUNNER_SHUTDOWN_TIMEOUT` segundos a que terminen los trabajos en curso.
3. Cancela los que sigan corriendo (quedan `CANCELED`).
4. Cierra el puerto y todas las conexiones de clientes.
5. Los trabajos `QUEUED` se conservan y se ejecutan en el siguiente arranque.

## 4. Uso entre dos equipos (LAN o VPN)

El servicio corre en un equipo (el **servidor**) y el cliente en otro (la **laptop**). Los dos deben estar en la misma red privada: el hotspot de un celular, una LAN o una VPN como WireGuard.

**En el servidor:**

1. Averigua su IP en esa red:
   ```bash
   hostname -I
   ```
2. Configura dónde escucha y quién puede entrar. Por ejemplo, con el servidor en `192.168.43.10` y la laptop en `192.168.43.23`:
   ```bash
   export JOBRUNNER_HOST=127.0.0.1,192.168.43.10
   export JOBRUNNER_ALLOWED_NETWORKS=127.0.0.1,192.168.43.23/32
   ```
3. Arranca el servicio:
   ```bash
   python -m src.servicio.main
   ```

**En la laptop**, con el mismo repositorio instalado:

```bash
python -m src.cliente.cli --host 192.168.43.10 submit echo "hola remoto"
python -m src.cliente.cli --host 192.168.43.10 list
python -m src.cliente.cli --host 192.168.43.10 health
```

Las operaciones y sus respuestas son las mismas que en local.

| Red | `JOBRUNNER_HOST` | `JOBRUNNER_ALLOWED_NETWORKS` |
|---|---|---|
| Solo este equipo | `127.0.0.1` (por defecto) | `127.0.0.1,::1` (por defecto) |
| Hotspot o LAN | `127.0.0.1,<IP del servidor>` | `127.0.0.1,<IP de cada laptop>/32` o la red, por ejemplo `192.168.43.0/24` |
| VPN WireGuard | `127.0.0.1,10.8.0.1` | `127.0.0.1,10.8.0.0/24` |

**Reglas de seguridad:**
- El servicio **no arranca** si en `JOBRUNNER_HOST` o `JOBRUNNER_ALLOWED_NETWORKS` aparece una dirección o red pública de Internet.
- Un equipo que no está en la lista recibe `ACCESS_DENIED`, y el intento queda en la bitácora con su IP.
- `0.0.0.0` (todas las interfaces) se permite, pero queda advertido en la bitácora (`BIND_ALL_INTERFACES`). Es preferible usar la IP de la red local o de la VPN.
- Si el cliente está en el **mismo** equipo pero se conecta a la IP de la LAN, su dirección de origen es esa IP, no `127.0.0.1`: inclúyela en la lista o usa `--host 127.0.0.1`.
- Como defensa adicional, se recomienda que el firewall del servidor solo abra el puerto para la red autorizada.

## 5. Comandos del cliente

En esta tabla, `porter` significa `python -m src.cliente.cli`.

| Comando | Qué hace |
|---|---|
| `porter --help` | Muestra la ayuda |
| `porter submit sleep 30` | Envía un trabajo y devuelve su ID |
| `porter submit --request-id FOLIO echo hola` | Envía un trabajo con folio, para poder reintentar sin duplicarlo |
| `porter status <ID>` | Estado, PID, tiempos, código de salida y folio |
| `porter list` | Lista todos los trabajos |
| `porter list --status FAILED` | Lista solo los de un estado |
| `porter cancel <ID>` | Cancela un trabajo en cola o en ejecución |
| `porter output <ID>` | Muestra la salida estándar completa, aunque mida varios MB |
| `porter output <ID> stderr` | Muestra la salida de error |
| `porter health` | Resumen de salud del servicio |

**Opciones de conexión** (van **antes** del comando):

| Opción | Por defecto | Para qué |
|---|---|---|
| `--host IP` | `JOBRUNNER_HOST` o `127.0.0.1` | Equipo donde corre el servicio |
| `--port PUERTO` | `JOBRUNNER_PORT` o `9000` | Puerto del servicio |
| `--timeout SEG` | `JOBRUNNER_TIMEOUT` o `30` | Espera máxima para conectar y para cada respuesta |

**Importante:** el comando y sus argumentos van separados. Escribe `submit sleep 30`, no `submit "sleep 30"`. Para varias órdenes o una tubería, usa bash: `porter submit bash -c "ls | wc -l"`.

El cliente termina con código **0** si la operación salió bien y con **1** si hubo un error.

**Si se agota el tiempo de espera** en un `submit` o un `cancel`, el servicio pudo haber hecho el cambio de todos modos. Revisa con `list` o `status` antes de repetir, o reenvía con el mismo `--request-id`.

## 6. Monitor web

El servicio incluye una página de **solo lectura** con la cola, los trabajos en ejecución, los resultados, la salud y la salida de cada trabajo, que se actualiza en vivo.

- Ábrela en el navegador en `http://<IP del servidor>:<JOBRUNNER_MONITOR_PORT>/`.
- Escucha en las mismas direcciones que el servicio y solo acepta las IPs de `JOBRUNNER_ALLOWED_NETWORKS`; a las demás les responde `403`.
- No permite enviar ni cancelar trabajos.
- Con `JOBRUNNER_MONITOR_PORT=0` se desactiva. Si su puerto está ocupado, el servicio avisa y sigue funcionando sin monitor.

## 7. Estados de un trabajo

| Estado | Significa |
|---|---|
| `QUEUED` | Espera un lugar para ejecutarse, o está arrancando |
| `RUNNING` | Se está ejecutando |
| `SUCCEEDED` | Terminó con código 0 |
| `FAILED` | Terminó con código distinto de 0, no se pudo lanzar, murió por una señal que nadie pidió o se interrumpió por una caída del servicio |
| `CANCELED` | Alguien pidió cancelarlo, o lo terminó el cierre del servicio |

| Código de salida | Significa |
|---|---|
| `0` | Terminó bien |
| Positivo | El programa terminó con ese código de error |
| Negativo | Murió por esa señal: `-15` es SIGTERM y `-9` es SIGKILL |
| `-1` | Porter no pudo lanzarlo o capturarlo, o quedó interrumpido por una caída. La bitácora dice cuál fue |
| Vacío | Todavía no termina, o se canceló antes de ejecutarse |

## 8. Cancelar, duplicados y reinicios

**Cancelar.** En cola, se retira y nunca se ejecuta. En ejecución, Porter envía SIGTERM a todos los procesos del trabajo, incluidos los que se separaron de su grupo, y SIGKILL si siguen vivos tras `JOBRUNNER_GRACE_SECONDS`. Si ya terminó, responde `ALREADY_FINISHED`.

**Folio (`--request-id`).** Mismo folio con el mismo comando: devuelve el trabajo original, sin ejecutar nada. Mismo folio con otro comando: error `REQUEST_ID_CONFLICT`. Sin folio, siempre se crea un trabajo nuevo.

**Reinicio o caída.** Al arrancar, Porter recupera su base de datos:

| Estado guardado | Qué pasa |
|---|---|
| `SUCCEEDED`, `FAILED`, `CANCELED` | Se conserva |
| `QUEUED` | Vuelve a la cola en su orden original y se ejecuta, después de abrir el puerto |
| `QUEUED` que estaba arrancando, o `RUNNING` | Se terminan sus procesos si siguen vivos; queda `FAILED -1` con el evento `INTERRUPTED`. No se vuelve a ejecutar, porque repetir un comando no siempre es seguro |

## 9. Configuración

Para cargar los valores de ejemplo en la terminal actual:

```bash
set -a; source src/.env.example; set +a
```

| Variable | Por defecto | Qué controla |
|---|---|---|
| `JOBRUNNER_HOST` | `127.0.0.1` | Dónde escucha; puede ser una lista separada por comas |
| `JOBRUNNER_PORT` | `9000` | Puerto del servicio |
| `JOBRUNNER_ALLOWED_NETWORKS` | `127.0.0.1,::1` | IPs o redes CIDR que pueden conectarse |
| `JOBRUNNER_MAX_CLIENTS` | `128` | Conexiones simultáneas; la siguiente recibe `TOO_MANY_CLIENTS` |
| `JOBRUNNER_IDLE_TIMEOUT` | `60` | Segundos que un cliente puede estar sin mandar nada |
| `JOBRUNNER_MESSAGE_TIMEOUT` | `10` | Segundos para que un mensaje empezado llegue completo |
| `JOBRUNNER_MAX_MESSAGE_BYTES` | `1048576` | Tamaño máximo de un mensaje |
| `JOBRUNNER_MAX_CONCURRENCY` | `3` | Trabajos simultáneos |
| `JOBRUNNER_MAX_QUEUE` | `100` | Lugares en la cola |
| `JOBRUNNER_GRACE_SECONDS` | `5` | Espera entre SIGTERM y SIGKILL |
| `JOBRUNNER_SHUTDOWN_TIMEOUT` | `30` | Espera máxima al cerrar antes de cancelar |
| `JOBRUNNER_DATA_DIR` | `./data` | Carpeta de datos |
| `JOBRUNNER_ERROR_WINDOW` | `900` | Segundos que un error cuenta como "reciente" en `health` |
| `JOBRUNNER_MONITOR_PORT` | ver `src/.env.example` | Puerto del monitor web; `0` lo desactiva |
| `JOBRUNNER_TIMEOUT` | `30` | Solo el cliente: espera máxima por respuesta |

Si un valor es inválido, el servicio no arranca y dice cuál variable falló y por qué.

## 10. Dónde quedan los datos

Dentro de `JOBRUNNER_DATA_DIR`:

| Archivo | Contenido |
|---|---|
| `jobs.db` (y `-wal`, `-shm`) | Base de datos SQLite con los trabajos |
| `jobrunner.log` | Bitácora: una línea por evento, con fecha UTC, ID de trabajo, evento y detalle |
| `output/<ID>.stdout.log` y `.stderr.log` | Salida de cada trabajo |

**Limpieza.** Porter no borra nada por sí solo. Detén el servicio con cierre controlado y borra la carpeta de datos **completa**; nunca solo `jobs.db`.

## 11. Mensajes de error frecuentes

| Mensaje | Causa | Qué hacer |
|---|---|---|
| `Error de conexión con el servicio` | El servicio está apagado, la IP o el puerto no coinciden, o no están en la misma red | Revisa `--host` y `--port`, la red y el firewall |
| `no respondió en N s` | El servicio no contestó a tiempo | Revisa la red. Si era `submit` o `cancel`, consulta `list` antes de repetir |
| `[ACCESS_DENIED]` | Tu equipo no está en `JOBRUNNER_ALLOWED_NETWORKS` del servidor | Pide que agreguen tu IP |
| `[TOO_MANY_CLIENTS]` | El servicio está al límite de conexiones | Espera unos segundos y reintenta |
| `[TIMEOUT]` | El mensaje no llegó completo a tiempo | Revisa la red y reintenta |
| `[QUEUE_FULL]` | La cola está llena; el trabajo no se aceptó | Reintenta más tarde o sube `JOBRUNNER_MAX_QUEUE` |
| `[SERVICE_CLOSING]` | El servicio se está cerrando | Espera a que reinicie |
| `[INVALID_REQUEST]` | La solicitud está mal formada | Revisa el comando con `--help` |
| `[NOT_FOUND]` | No existe un trabajo con ese ID | Revisa el ID con `list` |
| `[REQUEST_ID_CONFLICT]` | El folio ya se usó con otro comando | Usa otro folio |
| `[VERSION_UNSUPPORTED]` | Versión de protocolo incompatible | Usa el cliente de esta versión |
| `Configuración inválida` | Una variable tiene un valor no permitido o una red pública | Corrige la variable que indica el mensaje |
| `No se puede escuchar en` | El puerto está ocupado o la IP no es de este equipo | Cambia `JOBRUNNER_PORT` o `JOBRUNNER_HOST` |

## 12. Límites conocidos

- **Trabajos interactivos:** no están soportados; el trabajo recibe una entrada vacía.
- **Autenticación:** el acceso se controla por la IP de origen, no por usuario o contraseña. En una red compartida, la VPN agrega la identificación de cada equipo.
- **Disco:** los datos crecen sin límite hasta que se limpian a mano.
- **Hora:** las fechas de la bitácora y de los trabajos están en UTC.
