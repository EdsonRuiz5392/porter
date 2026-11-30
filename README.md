# Porter (JobRunner)

Porter es un sistema para Linux que **ejecuta, administra, observa y controla trabajos**: recibe un comando, lo corre en segundo plano como un proceso separado, le da un identificador, y permite consultar su estado, listar los trabajos, ver su salida, cancelarlos y conocer su código de salida. Funciona con un **servicio** que se queda corriendo y un **cliente** de línea de comandos que le envía solicitudes, desde el mismo equipo o desde otro equipo de la red local o la VPN. Incluye un **monitor web** de solo lectura.

Proyecto de la materia Programación de Sistemas Avanzados, CUCEI, 2026B. "JobRunner" es el nombre de la especificación del cliente; **Porter** es el nombre de nuestra implementación.

## ¿Qué parte de esta guía leer?

| Si… | Lee |
|---|---|
| Ya usas Linux, Git y Python | [Guía rápida](#guía-rápida) |
| Es tu primera vez con una terminal o con estas herramientas | [Guía paso a paso](#guía-paso-a-paso) |
| Quieres entender cómo está hecho | [Cómo funciona por dentro](#cómo-funciona-por-dentro) y [Documentación](#documentación) |

Las dos guías llegan al mismo resultado; la segunda explica cada paso y qué deberías ver.

## Estado del proyecto

**Entrega final, en integración (30 de noviembre de 2026).** Se integra con el flujo de 14 PR de `project-management/` (issues #66 a #73 del milestone "Entrega final").

| Parte | Responsable | Qué hace en la entrega final |
|---|---|---|
| `src/comun/acceso_red.py`, `protocolo.py`, `src/servicio/entrada.py` | Juan | Escucha en LAN o VPN, rechaza IPs no permitidas, límites de clientes y tiempos de espera |
| `src/servicio/gestion_trabajos/cola.py`, `control.py` | Dylan | Cola, concurrencia, salida por partes, recuperación sin doble ejecución |
| `src/servicio/gestion_trabajos/launcher.py` | Marcos | Grupo de procesos y marca de entorno por trabajo |
| `src/cliente/cli.py` | Dylan y Marcos | Cliente remoto con `--host`, `--port` y `--timeout` |
| `src/servicio/persistencia.py`, `bitacora.py`, `operacion.py`, `main.py` | Ángel | Base ocupada, salud, arranque y cierre controlados |
| `src/servicio/monitor.py`, `monitor_web/` | Dylan y Ángel | Monitor web de solo lectura |
| Verificación (`verif/`) | Edson | 91 pruebas automatizadas, casos de prueba y evidencia antes y después |

**Verificación automatizada:**

| Corrida | Código | Resultado |
|---|---|---|
| [`2026-10-21_avance01-linea-base_bc113057`](verif/results/2026-10-21_avance01-linea-base_bc113057/resumen.md) | Avance 01 | 23 de 57 |
| [`2026-11-02_avance02-final`](verif/results/2026-11-02_avance02-final/resumen.md) | Avance 02 | 57 de 57 |
| [`antes_avance02`](verif/results/antes_avance02/resumen.md) | Avance 02 con las pruebas de la entrega final | 58 de 91 (línea base) |
| `despues_avance03` | Código final | Se genera con la corrida oficial (PR 14 del flujo) |

## Guía rápida

Para quien ya conoce Linux, Git y Python.

**Requisitos:** Linux (referencia: Ubuntu 24.04 LTS; también WSL2), Python 3.10 o superior, `git`, `python3-venv`. No requiere root para operar.

```bash
git clone https://github.com/EdsonRuiz5392/porter.git
cd porter
python3 -m venv .venv && source .venv/bin/activate
pip install -r src/requirements.txt
```

**Configuración** por variables de entorno `JOBRUNNER_*` (host, puerto, concurrencia, cola, tiempo de gracia, tiempo de cierre, directorio de datos, redes permitidas, tamaño máximo de mensaje). Los valores de ejemplo están en `src/.env.example`; para cargarlos en la terminal actual:

```bash
set -a; source src/.env.example; set +a
```

**Ejecución.** Servicio en una terminal, cliente en otra; ambas con el entorno virtual activo y las mismas variables cargadas, desde la raíz del repositorio:

```bash
python -m src.servicio.main
```

```bash
python -m src.cliente.cli submit sleep 30     # devuelve el ID del trabajo
python -m src.cliente.cli status <ID>         # estado, PID, tiempos y código de salida
python -m src.cliente.cli list --status FAILED  # lista, con filtro opcional
python -m src.cliente.cli cancel <ID>         # SIGTERM al grupo y, tras la gracia, SIGKILL
python -m src.cliente.cli output <ID> stderr  # salida capturada (stdout por defecto)
python -m src.cliente.cli health              # resumen de salud
python -m src.cliente.cli --host 192.168.43.10 list   # contra un servicio en otro equipo
python -m src.cliente.cli --help
```

El servicio se detiene con `Ctrl+C` o `kill -TERM` (cierre controlado, con límite de tiempo `JOBRUNNER_SHUTDOWN_TIMEOUT`). Los datos quedan en `JOBRUNNER_DATA_DIR`: `jobs.db` (SQLite), `jobrunner.log` (bitácora) y la salida de cada trabajo en `output/`. Para operar entre dos equipos, el servicio necesita `JOBRUNNER_HOST` con su IP de la red y `JOBRUNNER_ALLOWED_NETWORKS` con las IPs o la red autorizadas; nunca una red pública. Más detalle en la [guía de usuario](docs/user-guide/guia-usuario.md), sección 4.

**Pruebas, con un solo comando:**

```bash
python3 verif/scripts/run_verificacion.py
```

Corre 91 pruebas contra el servicio real, en unos 3 minutos, y guarda la evidencia en `verif/results/<run-id>/` (commit, entorno, comando, salida y resumen PASS/FAIL). Termina con código 0 si todo pasa y 1 si algo falla. Solo usa la biblioteca estándar. Para correr un grupo: `--filtro tc009`. La evidencia completa (antes, después y repeticiones con carga) se genera con `run_evidencia.py`, según `verif/scripts/README.md`. Los casos están en `verif/test-cases/`.

## Guía paso a paso

Para quien empieza desde cero. No necesitas saber programar para seguirla.

### Qué es Porter, en palabras simples

Imagina una oficina con una **ventanilla**. Tú entregas un encargo ("ejecuta este programa"), te dan un **número de folio** y te vas. Adentro, alguien hace el trabajo mientras tú sigues con lo tuyo. Después puedes volver a la ventanilla con tu folio y preguntar: ¿ya terminó?, ¿salió bien?, o pedir que lo cancelen.

- La oficina que se queda abierta es el **servicio**.
- La ventanilla desde la que pides cosas es el **cliente**.
- Cada encargo es un **trabajo**, y su folio es el **ID**.

### Palabras que vas a ver

| Palabra | Qué significa |
|---|---|
| Terminal | La ventana donde se escriben comandos en lugar de usar el ratón |
| Comando | Una instrucción escrita; se ejecuta al presionar Enter |
| Repositorio | La carpeta del proyecto, guardada en GitHub con todo su historial |
| Clonar | Descargar una copia del repositorio a tu computadora |
| Entorno virtual | Una "caja" aislada donde se instalan las herramientas del proyecto sin afectar al resto del sistema |
| Proceso | Un programa que está corriendo en este momento |
| Código de salida | El número con que un programa avisa cómo terminó: 0 significa "bien", cualquier otro significa "hubo un problema" |
| Variable de entorno | Un ajuste (por ejemplo, el puerto) que se le pasa al programa desde la terminal |

### Lo que necesitas

Una computadora con **Linux**. Si usas Windows, puedes instalar Ubuntu con WSL2 o usar una máquina virtual; el equipo usa Ubuntu 24.04. Abre una terminal y escribe los comandos uno por uno, presionando Enter después de cada uno.

### Paso 1 — Instalar las herramientas base

Solo la primera vez. Te pedirá tu contraseña; al escribirla no se ve nada, es normal.

```bash
sudo apt update && sudo apt install -y git python3 python3-venv
```

**Qué deberías ver:** muchas líneas de texto y, al final, de nuevo el símbolo `$` esperando otro comando.

### Paso 2 — Descargar el proyecto

```bash
git clone https://github.com/EdsonRuiz5392/porter.git
```

```bash
cd porter
```

El primer comando descarga el proyecto a una carpeta llamada `porter`; el segundo entra en ella. **Todos los pasos siguientes se hacen dentro de esa carpeta.**

### Paso 3 — Preparar el entorno del proyecto

```bash
python3 -m venv .venv
```

```bash
source .venv/bin/activate
```

```bash
pip install -r src/requirements.txt
```

El primero crea la "caja" aislada, el segundo entra en ella y el tercero instala lo que el proyecto necesita. **Qué deberías ver:** tu línea de comandos ahora empieza con `(.venv)`. Cada vez que abras una terminal nueva, repite el segundo comando.

### Paso 4 — Comprobar que todo quedó bien

```bash
python -m src.cliente.cli --help
```

**Qué deberías ver:** la lista de comandos disponibles (`submit`, `status`, `list`, `cancel`, `output` y `health`) y las opciones `--host`, `--port` y `--timeout`.

```bash
python3 verif/scripts/run_verificacion.py
```

Esto corre las pruebas automáticas del proyecto y tarda unos 3 minutos. **Qué deberías ver:** una lista de pruebas marcadas `ok` o `FAIL` y, al final, `Resultado global: PASS` o `FAIL` y la carpeta donde quedó guardado el resultado.

### Paso 5 — Encender el servicio

Carga la configuración de ejemplo y enciende el servicio:

```bash
set -a; source src/.env.example; set +a
```

```bash
python -m src.servicio.main
```

**Qué deberías ver:** la terminal se queda "ocupada", sin devolverte el `$`. Eso es correcto: el servicio está atendiendo. **No cierres esta terminal.**

> Si aparece `No se puede escuchar en…`, el puerto está ocupado. Si aparece `Configuración inválida`, revisa la variable que indica el mensaje.

### Paso 6 — Enviar tu primer trabajo

Abre **otra terminal**, entra a la carpeta y repite la preparación:

```bash
cd porter && source .venv/bin/activate && set -a && source src/.env.example && set +a
```

Envía un trabajo que simplemente espera 30 segundos:

```bash
python -m src.cliente.cli submit sleep 30
```

**Qué deberías ver:** un mensaje con el **ID** del trabajo. Cópialo.

Pregunta cómo va (cambia `ID` por el tuyo):

```bash
python -m src.cliente.cli status ID
```

Mira todos los trabajos:

```bash
python -m src.cliente.cli list
```

Cancela el trabajo antes de que termine:

```bash
python -m src.cliente.cli cancel ID
```

Para ver lo que imprimió un trabajo:

```bash
python -m src.cliente.cli submit echo hola
```

```bash
python -m src.cliente.cli output ID
```

Y para ver cómo está el servicio:

```bash
python -m src.cliente.cli health
```

### Paso 6b — Usarlo desde otra computadora

Si quieres mandar trabajos desde otra computadora de la misma red (por ejemplo, el hotspot de un celular), sigue la sección 4 de la [guía de usuario](docs/user-guide/guia-usuario.md). En resumen: el servicio se configura con su IP de la red y la lista de equipos permitidos, y desde la otra computadora se agrega `--host <IP del servidor>` antes de cada comando.

**Los estados posibles** de un trabajo:

| Estado | Significa |
|---|---|
| `QUEUED` | Está en la fila, esperando turno |
| `RUNNING` | Se está ejecutando |
| `SUCCEEDED` | Terminó bien (código de salida 0) |
| `FAILED` | Terminó con error, no se pudo lanzar, murió por una señal que nadie pidió, o el servicio se cayó mientras corría |
| `CANCELED` | Alguien lo canceló, o lo terminó el cierre del servicio |

### Paso 7 — Apagar

En la terminal del servicio, presiona `Ctrl+C`. El servicio deja de aceptar trabajos nuevos, espera a los que están corriendo (30 segundos por defecto), cancela los que sigan y se cierra. Los que estaban en la fila se ejecutan la próxima vez que lo enciendas.

### Si algo sale mal

| Lo que ves | Qué hacer |
|---|---|
| `command not found: python3` o `git` | Repite el Paso 1 |
| `ensurepip is not available` | `sudo apt install -y python3-venv` y repite el Paso 3 |
| `No se puede escuchar en…` | Otro programa usa ese puerto: cambia `JOBRUNNER_PORT` o detén el otro |
| `No module named src` | No estás en la carpeta del proyecto: `cd porter` |
| `Error de conexión con el servicio` | El servicio no está encendido, las dos terminales no cargaron la misma configuración (Paso 5), o desde otro equipo la IP o la red no son correctas |
| `[ACCESS_DENIED]` | Tu equipo no está en la lista de equipos permitidos del servidor |

## Cómo funciona por dentro

```
   Cliente (cli.py)
        │  mensaje por socket TCP en localhost
        ▼
   Entrada ──────────► Operación (configuración, cierre, salud)
        │
        ▼
   Control de trabajos ──► Cola (los que esperan)
        │        │
        │        └──────► Lanzador ──► procesos hijos, uno por trabajo
        ├──────► Persistencia (SQLite: estado, tiempos, código de salida)
        └──────► Bitácora (eventos con fecha e ID de trabajo)
```

El **recorrido de una solicitud**: el cliente arma un mensaje y lo envía, desde el mismo equipo o desde otro de la LAN o la VPN; el servicio revisa que la IP de origen esté permitida; `entrada` lo lee y lo valida; `control` valida, guarda el trabajo, lo encola y lo anota en la bitácora, todo con un candado para que dos envíos simultáneos no se estorben; cuando hay lugar, el `launcher` lo arranca en su **propio grupo de procesos**; al terminar, se registra su **código de salida** y su estado final. Una cancelación envía `SIGTERM` a todo el grupo y, si queda alguien vivo tras el tiempo de gracia, `SIGKILL`. Al reiniciar, se recupera el historial y se limpian los procesos que quedaron de una caída.

El detalle y las transiciones de estado válidas están en [arquitectura y estados](docs/technical-guide/arquitectura-y-estados.md).

## Estructura del repositorio

| Carpeta | Contenido |
|---|---|
| `src/cliente/` | Cliente de línea de comandos |
| `src/comun/` | Modelo de trabajo y protocolo de mensajes |
| `src/servicio/` | Servicio: entrada, operación, persistencia, bitácora y gestión de trabajos |
| `docs/decisions/` | Decisiones de arquitectura (ADR) |
| `docs/user-guide/` | Guía de usuario |
| `docs/technical-guide/` | Arquitectura y estados, contratos de interfaz, mapa de uso y módulos explicados |
| `docs/incidents/` | Incidentes técnicos |
| `docs/change-requests/` | Cambios pedidos por el cliente y su análisis de impacto |
| `docs/ai-usage/` | Registro del uso de herramientas de IA |
| `verif/verification-plan/` | Plan de verificación y matriz de trazabilidad |
| `verif/test-cases/` | Casos de prueba `TC-XXX` |
| `verif/scripts/` | Pruebas automatizadas y ejecutor (`run_verificacion.py`); la prueba de contratos está en `anteriores/` |
| `verif/results/` | Evidencia de cada corrida |
| `project-management/` | Roles, alcance, cronograma y minutas |

## Documentación

- **Guía de usuario: [`docs/user-guide/guia-usuario.md`](docs/user-guide/guia-usuario.md)**
- **Arquitectura y modelo de estados: [`docs/technical-guide/arquitectura-y-estados.md`](docs/technical-guide/arquitectura-y-estados.md)**
- Decisiones de arquitectura: [`docs/decisions/`](docs/decisions/)
- Incidentes técnicos: [`docs/incidents/`](docs/incidents/)
- Uso de IA: [`docs/ai-usage/`](docs/ai-usage/)
- Contratos entre módulos: [`docs/technical-guide/contratos-interfaces.md`](docs/technical-guide/contratos-interfaces.md)
- Módulos explicados en prosa: [`docs/technical-guide/modulos-explicados.md`](docs/technical-guide/modulos-explicados.md)
- Alcance del Avance 1: [`project-management/alcance-avance-1.md`](project-management/alcance-avance-1.md)
- Roles y responsabilidades: [`project-management/roles-matrix.md`](project-management/roles-matrix.md)
- Cronograma y actividad del proyecto: [`project-management/cronograma.md`](project-management/cronograma.md)
- Hitos y riesgos: [`project-management/schedule-and-risks.md`](project-management/schedule-and-risks.md)
- Minutas de las juntas: [`project-management/minutas/`](project-management/minutas/)
- Plan de verificación: [`verif/verification-plan/plan-verificacion.md`](verif/verification-plan/plan-verificacion.md)
- Matriz de trazabilidad: [`verif/verification-plan/traceability-matrix.md`](verif/verification-plan/traceability-matrix.md)
- Casos de prueba: [`verif/test-cases/`](verif/test-cases/)

## Equipo

| Integrante | Correo institucional | Área | Módulos |
|---|---|---|---|
| Dylan | `dylan.encina3006@alumnos.udg.mx` | Cliente y gestión de trabajos | `cli.py`, `control.py`, `cola.py` |
| Juan Zepeda | `juan.zepeda5221@alumnos.udg.mx` | Entrada y protocolo | `entrada.py`, `protocolo.py` |
| Ángel Vences | `angel.vences6219@alumnos.udg.mx` | Persistencia y operación; responsable de producto | `persistencia.py`, `bitacora.py`, `operacion.py` |
| Marcos Garcia | `albertodejesus.garcia@alumnos.udg.mx` | Lanzador de procesos | `launcher.py` |
| Edson Ruiz | `edson.ruiz5392@alumnos.udg.mx` | Verificación y trazabilidad; líder de verificación | Matriz, casos `TC-XXX` y scripts |

## Forma de trabajo

Issue asignado → rama propia → commits → pull request con `Closes #N` → aprobación de los otros cuatro integrantes → merge a `main` → issue cerrado. El avance se sigue en el [tablero del proyecto](https://github.com/users/EdsonRuiz5392/projects/1). La evidencia de cada prueba se guarda en `verif/results/`. El uso de herramientas de IA está permitido y se registra en `docs/ai-usage/`; el equipo es responsable de comprender, probar y defender todo lo entregado.
