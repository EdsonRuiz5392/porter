"""
Interfaz de línea de comandos del cliente. Traduce lo que la persona escribió
en la terminal a un mensaje del protocolo, lo manda al servicio, y muestra la
respuesta de forma legible, por ejemplo:
    python -m src.cliente.cli submit sleep 5
    python -m src.cliente.cli --host 192.168.43.10 list
(sin comillas alrededor de "sleep 5": el comando y cada argumento van separados)
Responsable: Dylan.
Ver docs/technical-guide/contratos-interfaces.md, sección 10.
RF que cubre: 17, 18 (cliente remoto); además expone RF-09, 11, 24 y 27.

Avance 3: opciones --host, --port y --timeout; la salida se descarga por
partes (ADR-015); mensajes de ayuda para los errores de red nuevos.
ADR-018: el tiempo de espera por defecto es 30 s, más que lo que el servicio
puede esperar a la base de datos, y si se agota en submit o cancel se avisa que
el servicio pudo haber hecho el cambio de todos modos.
"""

import asyncio
import os
import sys

from src.comun import protocolo

# ADR-018: segundos que el cliente espera por defecto. Debe ser mayor que lo que
# el servicio puede tardar en guardar un envío con la base ocupada.
TIMEOUT_POR_DEFECTO = 30

AYUDA = """Uso: python -m src.cliente.cli [--host IP] [--port PUERTO] [--timeout SEG] <comando> [argumentos]

Comandos disponibles:
  submit [--request-id FOLIO] <comando> [args...]
                                 Enviar un trabajo. Con --request-id, reenviar el mismo
                                 folio con el mismo comando devuelve el trabajo original
                                 (útil si se cortó la conexión); con otro comando es error.
  status <job_id>                Estado, PID, tiempos y código de salida de un trabajo
  list [--status ESTADO]         Listar trabajos (ESTADO: QUEUED, RUNNING, SUCCEEDED,
                                 FAILED o CANCELED)
  cancel <job_id>                Cancelar un trabajo en cola o en ejecución
  output <job_id> [stdout|stderr]
                                 Ver la salida capturada (stdout por defecto), completa
                                 aunque mida varios MB
  health                         Resumen de salud del servicio

Opciones de conexión (van ANTES del comando):
  --host IP        Equipo donde corre el servicio (por defecto JOBRUNNER_HOST o 127.0.0.1).
                   En el hotspot, la IP del servidor (ej. 192.168.43.10); en la VPN, 10.8.0.1.
  --port PUERTO    Puerto del servicio (por defecto JOBRUNNER_PORT o 9000).
  --timeout SEG    Segundos máximos para conectar y para cada respuesta
                   (por defecto JOBRUNNER_TIMEOUT o 30).

Códigos de salida: 0 = éxito, 1 = error."""

OPCIONES_CONEXION = ("--host", "--port", "--timeout")


class ErrorUso(Exception):
    """Los argumentos de la terminal no tienen sentido."""


def _leer_configuracion_conexion() -> dict:
    """
    El CLI es un programa aparte del servicio, así que lee sus propias
    variables de entorno en vez de importar servicio.operacion.
    """
    host = os.getenv("JOBRUNNER_HOST", "127.0.0.1").split(",")[0].strip() or "127.0.0.1"
    if host in ("0.0.0.0", "::"):          # el servicio escucha en todas: localmente se usa loopback
        host = "127.0.0.1"
    return {
        "host": host,
        "port": os.getenv("JOBRUNNER_PORT", "9000"),
        # ADR-018: debe ser mayor que lo que el servicio puede tardar en guardar
        # un envío con la base ocupada (hasta 2 esperas de 15 s con --request-id).
        "timeout": os.getenv("JOBRUNNER_TIMEOUT", str(TIMEOUT_POR_DEFECTO)),
        "max_len": os.getenv("JOBRUNNER_MAX_MESSAGE_BYTES", "1048576"),
    }


def _separar_opciones(argv: list[str], conexion: dict) -> list[str]:
    """Quita --host/--port/--timeout del principio de argv y los guarda en conexion."""
    while argv and argv[0] in OPCIONES_CONEXION:
        opcion = argv[0]
        if len(argv) < 2 or not argv[1].strip():
            raise ErrorUso(f"{opcion} necesita un valor.")
        conexion[opcion[2:]] = argv[1].strip()
        argv = argv[2:]
    return argv


def _validar_conexion(conexion: dict) -> dict:
    try:
        port = int(conexion["port"])
        timeout = float(conexion["timeout"])
        max_len = int(conexion["max_len"])
    except ValueError:
        raise ErrorUso("--port, --timeout y JOBRUNNER_MAX_MESSAGE_BYTES deben ser números.") from None
    if not 1 <= port <= 65535:
        raise ErrorUso("el puerto debe estar entre 1 y 65535.")
    if timeout <= 0:
        raise ErrorUso("--timeout debe ser mayor que 0.")
    return {"host": conexion["host"], "port": port, "timeout": timeout, "max_len": max_len}


class Conexion:
    """Una conexión al servicio por la que se pueden mandar varias solicitudes seguidas."""

    def __init__(self, host: str, port: int, timeout: float, max_len: int):
        self.host, self.port, self.timeout, self.max_len = host, port, timeout, max_len
        self.reader = self.writer = None

    async def __aenter__(self):
        self.reader, self.writer = await asyncio.wait_for(
            asyncio.open_connection(self.host, self.port), self.timeout)
        return self

    async def __aexit__(self, *exc):
        self.writer.close()
        try:
            await self.writer.wait_closed()
        except (ConnectionError, OSError):
            pass

    async def pedir(self, mensaje: dict) -> dict:
        await protocolo.write_message(self.writer, mensaje, timeout=self.timeout)
        return await protocolo.read_message(self.reader, self.max_len, idle_timeout=self.timeout,
                                            message_timeout=self.timeout)


async def _enviar_solicitud(conexion: dict, mensaje: dict) -> dict:
    """Abre la conexión, manda el mensaje, lee la respuesta, y cierra."""
    async with Conexion(**conexion) as c:
        return await c.pedir(mensaje)


async def _descargar_salida(conexion: dict, mensaje: dict) -> dict:
    """
    ADR-015: pide la salida por partes por la misma conexión y la va
    imprimiendo, hasta que el servicio responde eof. Regresa la última
    respuesta (o el error).
    """
    async with Conexion(**conexion) as c:
        offset = 0
        while True:
            pedido = dict(mensaje, offset=offset, max_bytes=c.max_len)
            respuesta = await c.pedir(pedido)
            if respuesta.get("type") != "output_response":
                return respuesta
            sys.stdout.write(respuesta.get("content", ""))
            siguiente = respuesta.get("next_offset")
            # Un servicio del avance 2 no manda next_offset: ya mandó todo de una vez.
            if respuesta.get("eof", True) or siguiente is None or siguiente <= offset:
                sys.stdout.flush()
                return respuesta
            offset = siguiente


def _error(texto: str) -> int:
    print(f"[-] Error: {texto}")
    return 1


def _armar_mensaje(argv: list[str]) -> dict | int:
    """Convierte los argumentos de la terminal en el mensaje del protocolo (o un código de error)."""
    comando = argv[0]
    mensaje = {"version": protocolo.PROTOCOL_VERSION, "type": comando}

    if comando == "submit":
        resto = argv[1:]
        # Las opciones del CLI van ANTES del comando; todo lo que sigue al
        # comando se le pasa tal cual al trabajo.
        if resto and resto[0] == "--request-id":
            if len(resto) < 2 or not resto[1].strip():
                return _error("--request-id necesita un valor, ej. --request-id pedido-001.")
            mensaje["client_request_id"] = resto[1]
            resto = resto[2:]
        if not resto:
            return _error("falta especificar el comando a ejecutar. Ej.: submit sleep 5")
        mensaje["command"] = resto[0]
        mensaje["args"] = resto[1:]

    elif comando in ("status", "cancel"):
        if len(argv) < 2:
            return _error(f"falta especificar el ID del trabajo para '{comando}'.")
        mensaje["job_id"] = argv[1]

    elif comando == "output":
        if len(argv) < 2:
            return _error("falta especificar el ID del trabajo para 'output'.")
        mensaje["job_id"] = argv[1]
        mensaje["stream"] = argv[2] if len(argv) > 2 else "stdout"
        if mensaje["stream"] not in ("stdout", "stderr"):
            return _error("el flujo debe ser 'stdout' o 'stderr'.")

    elif comando == "list":
        if len(argv) > 1:
            if argv[1] != "--status" or len(argv) < 3:
                return _error("uso: list [--status ESTADO]")
            mensaje["status_filter"] = argv[2].upper()

    elif comando == "health":
        pass

    else:
        return _error(f"comando desconocido '{comando}'. Usa --help para ver la lista.")

    return mensaje


def _mostrar(comando: str, respuesta: dict) -> None:
    if comando == "submit":
        print(f"[+] Trabajo enviado. ID: {respuesta.get('job_id')} | Estado: {respuesta.get('status')}")
    elif comando == "status":
        job = respuesta.get("job", {})
        print(f"[*] ID: {job.get('id')}")
        print(f"    Comando:   {job.get('command')} {' '.join(job.get('args') or [])}")
        print(f"    Estado:    {job.get('status')} | Exit code: {job.get('exit_code')} | PID: {job.get('pid')}")
        print(f"    Recibido:  {job.get('submitted_at')}")
        print(f"    Inicio:    {job.get('started_at')}")
        print(f"    Fin:       {job.get('finished_at')}")
        if job.get("client_request_id"):
            print(f"    Folio:     {job.get('client_request_id')}")
    elif comando == "list":
        jobs = respuesta.get("jobs", [])
        print(f"[*] Trabajos registrados: {len(jobs)}")
        for job in jobs:
            print(f"    ID: {job.get('id')} | Comando: '{job.get('command')}' | Estado: {job.get('status')} | Exit code: {job.get('exit_code')}")
    elif comando == "cancel":
        print(f"[*] Cancelación procesada. ID: {respuesta.get('job_id')} | Resultado: {respuesta.get('result')}")
    elif comando == "output":
        pass                                   # ya se imprimió mientras se descargaba
    elif comando == "health":
        estado = "activo" if respuesta.get("active") else "cerrando"
        print(f"[*] Servicio {estado} | En ejecución: {respuesta.get('running')} | "
              f"En cola: {respuesta.get('queued')} | Errores recientes: {respuesta.get('recent_errors')}")
        if "max_concurrency" in respuesta:           # servicio del avance 3
            ventana = respuesta.get("error_window_s")
            minutos = f"{ventana / 60:g} min" if isinstance(ventana, (int, float)) else "?"
            print(f"    Límites: {respuesta.get('max_concurrency')} simultáneos | cola de "
                  f"{respuesta.get('max_queue')} | Clientes: {respuesta.get('clients_connected')}"
                  f"/{respuesta.get('max_clients')}")
            print(f"    Activo desde hace {respuesta.get('uptime_s')} s | Rechazos recientes: "
                  f"{respuesta.get('recent_rejected')} | Ventana de 'recientes': {minutos}")
            if respuesta.get("listening"):
                print(f"    Escuchando en: {', '.join(respuesta['listening'])}")
            for e in respuesta.get("last_errors") or []:
                print(f"    ! {e.get('at')} {e.get('event')} job={e.get('job_id') or '-'} {e.get('detail')}")


def _aviso_tiempo_agotado(mensaje: dict) -> list[str]:
    """
    ADR-018: que el cliente deje de esperar no significa que el servicio no
    haya hecho el cambio; puede estar esperando a la base y terminar después.
    """
    tipo = mensaje.get("type")
    if tipo == "submit":
        lineas = ["    El servicio pudo haber aceptado el trabajo de todos modos: revisa con 'list'",
                  "    antes de reenviarlo, para no ejecutarlo dos veces."]
        folio = mensaje.get("client_request_id")
        if folio:
            lineas.append(f"    Si lo reenvías, usa el mismo folio (--request-id {folio}): si ya se había")
            lineas.append("    aceptado, el servicio te devuelve el trabajo original en vez de crear otro.")
        return lineas
    if tipo == "cancel":
        return ["    El servicio pudo haber recibido la cancelación: revisa con "
                f"'status {mensaje.get('job_id')}'."]
    return []


SUGERENCIAS = {
    "ACCESS_DENIED": "Tu equipo no está en JOBRUNNER_ALLOWED_NETWORKS del servidor. "
                     "Revisa tu IP con 'hostname -I' y pide que la agreguen.",
    "TOO_MANY_CLIENTS": "El servicio está al límite de conexiones; espera unos segundos y reintenta.",
    "TIMEOUT": "El mensaje tardó demasiado en llegar; revisa la red y reintenta.",
}


def main() -> int:
    """Punto de entrada del CLI: lee argumentos, manda la solicitud, muestra la respuesta."""
    conexion = _leer_configuracion_conexion()
    try:
        argv = _separar_opciones(sys.argv[1:], conexion)
        if not argv or argv[0] in ("--help", "-h"):
            print(AYUDA)
            return 0
        conexion = _validar_conexion(conexion)
    except ErrorUso as exc:
        return _error(str(exc))

    mensaje = _armar_mensaje(argv)
    if isinstance(mensaje, int):
        return mensaje

    host, port = conexion["host"], conexion["port"]
    try:
        if mensaje["type"] == "output":
            respuesta = asyncio.run(_descargar_salida(conexion, mensaje))
        else:
            respuesta = asyncio.run(_enviar_solicitud(conexion, mensaje))
    except (asyncio.TimeoutError, protocolo.ClientIdleTimeout, protocolo.MessageTimeoutError):
        print(f"[-] Error de conexión: el servicio en {host}:{port} no respondió en {conexion['timeout']:g} s.")
        for linea in _aviso_tiempo_agotado(mensaje):
            print(linea)
        print("    Revisa que la IP sea la del servidor, que estés en la misma red (hotspot o VPN)")
        print("    y que el firewall del servidor permita el puerto.")
        return 1
    except (ConnectionError, OSError) as exc:
        print(f"[-] Error de conexión con el servicio en {host}:{port}: {exc}")
        print("    ¿Está corriendo? Inícialo con: python3 -m src.servicio.main")
        print("    Si está en otro equipo, usa --host con su IP y revisa que estén en la misma red.")
        return 1
    except (protocolo.ProtocolError, asyncio.IncompleteReadError) as exc:
        print(f"[-] Respuesta inválida del servicio: {exc}")
        return 1

    if respuesta.get("type") == "error":
        codigo = respuesta.get("code", "UNKNOWN")
        print(f"[-] Error del servidor [{codigo}]: {respuesta.get('message', 'sin descripción')}")
        if codigo in SUGERENCIAS:
            print(f"    {SUGERENCIAS[codigo]}")
        return 1

    _mostrar(mensaje["type"], respuesta)
    return 0


if __name__ == "__main__":
    sys.exit(main())
