"""
La puerta del servicio: acepta conexiones, valida acceso de red, y conecta lo
que llega con gestion_trabajos.control (traduciendo mensajes de red a
llamadas de función, y de vuelta).
Responsable: Juan.
Ver docs/technical-guide/contratos-interfaces.md, sección 6.
Se apoya en: ADR-004 (framing/protocolo), ADR-001 (servidor asyncio),
ADR-013 (redes permitidas), ADR-014 (límites y tiempos de espera),
ADR-015 (salida por partes).
RF que cubre: 18, 19, 20, 21, 22, 23, 28. RNF: 08, 13, 14, 24, 25, 29.

Avance 3: el servidor pasa a ser una clase (ServidorEntrada) para poder
abrir el puerto ANTES de despachar los trabajos recuperados, llevar la cuenta
de clientes conectados y cerrar todas las conexiones al apagar.
"""

import asyncio
import time
from contextlib import suppress

from src.comun import acceso_red, protocolo
from src.comun.protocolo import (
    ERROR_ACCESS_DENIED,
    ERROR_INTERNAL,
    ERROR_INVALID_REQUEST,
    ERROR_NOT_FOUND,
    ERROR_RESPONSE_TOO_LARGE,
    ERROR_TOO_MANY_CLIENTS,
    ERROR_VERSION_UNSUPPORTED,
)
from src.servicio import operacion
from src.servicio.gestion_trabajos.control import ControlError

# Cuánto se espera, después de mandar un rechazo, a que el cliente lo lea y
# cierre. Si se cerrara de inmediato con datos sin leer, el kernel manda un
# RST y el cliente podría perder el mensaje de error.
_ESPERA_TRAS_RECHAZO_S = 1.0
_MAX_DETALLE_BITACORA = 200


def _error(code: str, message: str) -> dict:
    """Arma un mensaje tipo 'error' con el esquema exacto del protocolo."""
    return {
        "type": "error",
        "version": protocolo.PROTOCOL_VERSION,
        "code": code,
        "message": message,
    }


def _job_a_dict(job) -> dict:
    return {
        "id": job.id,
        "command": job.command,
        "args": job.args,
        "status": job.status.value,
        "client_request_id": job.client_request_id,
        "pid": job.pid,
        "submitted_at": job.submitted_at,
        "started_at": job.started_at,
        "finished_at": job.finished_at,
        "exit_code": job.exit_code,
    }


class ServidorEntrada:
    """Servidor TCP asíncrono de JobRunner: una tarea por cliente (ADR-001)."""

    def __init__(self, job_manager, hosts: list[str], port: int, allowed_networks: list,
                 max_message_bytes: int, max_clients: int = 128, idle_timeout: float | None = 60.0,
                 message_timeout: float | None = 10.0):
        self.job_manager = job_manager
        self.bitacora = job_manager.bitacora
        self.hosts = hosts
        self.port = port
        self.redes = allowed_networks
        self.max_message_bytes = max_message_bytes
        self.max_clients = max_clients
        self.idle_timeout = idle_timeout
        self.message_timeout = message_timeout
        self._server = None                                 # asyncio.Server, al abrir
        self._clientes: set[asyncio.StreamWriter] = set()
        self._inicio = time.monotonic()

    # ------------------------------------------------------------------ ciclo de vida

    async def abrir(self) -> None:
        """
        Abre el puerto en todas las direcciones de self.hosts. Si no se puede
        (puerto ocupado, IP que no es de este equipo), lanza OSError y no se
        acepta ninguna conexión.
        """
        self._server = await asyncio.start_server(self._on_connect, self.hosts, self.port)
        self._inicio = time.monotonic()
        direcciones = ", ".join(str(s.getsockname()[:2]) for s in self._server.sockets)
        print(f"[*] Servidor de entrada activo en {direcciones}")

    async def servir(self) -> None:
        """Atiende conexiones hasta que se cancele la tarea."""
        await self._server.serve_forever()

    async def cerrar(self, espera: float = 2.0) -> None:
        """
        RNF-25: deja de escuchar, cierra todas las conexiones abiertas y espera
        (con límite) a que sus tareas terminen. Se llama después del cierre de
        trabajos, así que las consultas siguen funcionando mientras éste dura.
        """
        if self._server is not None:
            self._server.close()
        for writer in list(self._clientes):
            writer.close()
        limite = time.monotonic() + espera
        while self._clientes and time.monotonic() < limite:
            await asyncio.sleep(0.05)
        if self._server is not None:
            with suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self._server.wait_closed(), max(0.1, limite - time.monotonic()))

    def clientes_conectados(self) -> int:
        return len(self._clientes)

    def tiempo_activo(self) -> float:
        return time.monotonic() - self._inicio

    # ------------------------------------------------------------------ conexiones

    async def _rechazar(self, reader, writer, codigo: str, mensaje: str) -> None:
        """Manda un error, avisa que ya no se escribirá más y cierra sin perder el mensaje."""
        try:
            await protocolo.write_message(writer, _error(codigo, mensaje), timeout=_ESPERA_TRAS_RECHAZO_S)
            if writer.can_write_eof():
                writer.write_eof()
            with suppress(asyncio.TimeoutError):
                await asyncio.wait_for(reader.read(65536), _ESPERA_TRAS_RECHAZO_S)
        except (ConnectionError, asyncio.TimeoutError, OSError):
            pass
        finally:
            writer.close()
            with suppress(Exception):
                await writer.wait_closed()

    async def _on_connect(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        peer = writer.get_extra_info("peername") or ("?", 0)
        ip = acceso_red.normalizar(peer[0])
        origen = f"{ip if ip is not None else peer[0]}:{peer[1]}"

        # 1. ¿Está autorizada esta dirección? (RF-20, RNF-13)
        if not acceso_red.esta_permitida(peer[0], self.redes):
            self.bitacora.log_event(None, "ACCESS_DENIED",
                                    f"origen={origen}: la dirección no está en JOBRUNNER_ALLOWED_NETWORKS")
            await self._rechazar(reader, writer, ERROR_ACCESS_DENIED,
                                 "Acceso denegado: tu dirección no está autorizada para usar este servicio. "
                                 "Pide al administrador que la agregue a la lista de redes permitidas.")
            return

        # 2. ¿Hay lugar? (RNF-29: rechazo explícito al llegar al límite de clientes)
        if operacion.check_rate_limit(len(self._clientes), self.max_clients):
            self.bitacora.log_event(None, "CLIENT_REJECTED",
                                    f"origen={origen}: {len(self._clientes)}/{self.max_clients} clientes conectados")
            await self._rechazar(reader, writer, ERROR_TOO_MANY_CLIENTS,
                                 f"El servicio ya atiende {self.max_clients} conexiones; intenta de nuevo en unos segundos.")
            return

        self._clientes.add(writer)
        try:
            await self.handle_client(reader, writer, origen)
        finally:
            self._clientes.discard(writer)

    async def handle_client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter,
                            origen: str) -> None:
        """
        Atiende a un cliente mientras la conexión siga abierta: lee un mensaje,
        lo rutea a la función de job_manager (u operacion, para "health") que le
        corresponde, y manda la respuesta. Ninguna solicitud inválida, mensaje
        demasiado grande, cliente lento o desconexión debe tumbar el servicio (RNF-08).
        """
        try:
            while True:
                try:
                    message = await protocolo.read_message(
                        reader, self.max_message_bytes, self.idle_timeout, self.message_timeout)
                except protocolo.ClientIdleTimeout:
                    # ADR-014: libera el lugar de un cliente que no manda nada.
                    self.bitacora.log_event(None, "CLIENT_TIMEOUT",
                                            f"origen={origen}: {self.idle_timeout:g} s sin enviar nada")
                    break
                except protocolo.ProtocolError as exc:
                    # F15 (RF-21, RNF-21): responder con un error antes de cerrar,
                    # en vez de cortar la conexión sin explicación. Se cierra porque
                    # tras un mensaje inválido el flujo de bytes ya no es confiable.
                    self.bitacora.log_event(None, "PROTOCOL_ERROR", f"origen={origen}: {exc}")
                    with suppress(ConnectionError, asyncio.TimeoutError):
                        await protocolo.write_message(
                            writer, _error(exc.code, f"{exc} Se cerrará la conexión."),
                            timeout=self.message_timeout)
                    break
                except (asyncio.IncompleteReadError, ConnectionError):
                    break  # el cliente se fue (RF-22 / RF-28)

                response = await self._atender(message, origen)

                try:
                    await self._responder(writer, response)
                except (ConnectionError, asyncio.TimeoutError):
                    # El cliente se fue (o no lee) antes de recibir la respuesta
                    # (RF-28): la operación YA se aplicó; ver decisión D10.
                    break
        finally:
            writer.close()
            with suppress(Exception):
                await writer.wait_closed()

    async def _responder(self, writer, response: dict) -> None:
        try:
            await protocolo.write_message(writer, response, timeout=self.message_timeout,
                                          max_len=self.max_message_bytes)
        except protocolo.ResponseTooLargeError as exc:
            self.bitacora.log_event(None, "INTERNAL_ERROR", f"Respuesta {response.get('type')}: {exc}")
            sugerencia = ("Usa un filtro (list --status ...)" if response.get("type") == "list_response"
                          else "Pide la salida por partes con un limit menor")
            await protocolo.write_message(writer, _error(ERROR_RESPONSE_TOO_LARGE, f"{exc} {sugerencia}."),
                                          timeout=self.message_timeout)

    # ------------------------------------------------------------------ operaciones

    async def _atender(self, message: dict, origen: str) -> dict:
        """Traduce un mensaje ya leído a la llamada correspondiente y arma la respuesta."""
        if message.get("version") != protocolo.PROTOCOL_VERSION:
            return _error(ERROR_VERSION_UNSUPPORTED,
                          f"Versión de protocolo no soportada; este servicio usa la {protocolo.PROTOCOL_VERSION}.")

        msg_type = message.get("type")
        jm = self.job_manager
        try:
            if msg_type == "submit":
                job = await jm.submit(
                    command=message.get("command"),
                    args=message.get("args", []),
                    client_request_id=message.get("client_request_id"),
                    origen=origen,
                )
                return {"type": "submit_response", "version": protocolo.PROTOCOL_VERSION,
                        "ok": True, "job_id": job.id, "status": job.status.value}

            if msg_type == "status":
                job = await jm.get(message.get("job_id"))
                if not job:
                    return _error(ERROR_NOT_FOUND, "Trabajo no encontrado.")
                return {"type": "status_response", "version": protocolo.PROTOCOL_VERSION,
                        "job": _job_a_dict(job)}

            if msg_type == "list":
                jobs = await jm.list(message.get("status_filter"))
                return {"type": "list_response", "version": protocolo.PROTOCOL_VERSION,
                        "jobs": [{"id": j.id, "command": j.command, "status": j.status.value,
                                  "exit_code": j.exit_code} for j in jobs]}

            if msg_type == "cancel":
                resultado = await jm.request_cancel(message.get("job_id"))
                if resultado == "NOT_FOUND":
                    return _error(ERROR_NOT_FOUND, "Trabajo no encontrado.")
                return {"type": "cancel_response", "version": protocolo.PROTOCOL_VERSION,
                        "job_id": message.get("job_id"), "result": resultado}

            if msg_type == "output":
                stream = message.get("stream", "stdout")
                parte = await jm.get_output(message.get("job_id"), stream,
                                            offset=message.get("offset", 0),
                                            limit=message.get("limit"),
                                            max_bytes=message.get("max_bytes"))
                if parte is None:
                    return _error(ERROR_NOT_FOUND, "Trabajo no encontrado.")
                return {"type": "output_response", "version": protocolo.PROTOCOL_VERSION,
                        "job_id": message.get("job_id"), "stream": stream, **parte}

            if msg_type == "health":
                return {"type": "health_response", "version": protocolo.PROTOCOL_VERSION,
                        **await operacion.health_summary(jm, self)}

            return _error(ERROR_INVALID_REQUEST, f"Tipo de mensaje desconocido: {str(msg_type)[:50]!r}")

        except ControlError as exc:
            if exc.code == ERROR_INVALID_REQUEST:
                # Defecto 3 del vol. 2 (RF-23): también se registran los rechazos por validación.
                self.bitacora.log_event(None, "REJECTED",
                                        f"INVALID_REQUEST ({str(msg_type)[:20]}) origen={origen}: "
                                        f"{str(exc)[:_MAX_DETALLE_BITACORA]}")
            return _error(exc.code, str(exc))
        except Exception as exc:
            self.bitacora.log_event(None, "INTERNAL_ERROR", f"{str(msg_type)[:20]}: {exc}")
            return _error(ERROR_INTERNAL, f"Error interno: {exc}")
