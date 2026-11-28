"""
Monitor web en tiempo real (Avance 3).

Cada evento que el servicio ya escribe en la bitácora (CREATED, STARTED,
SUCCEEDED, FAILED, CANCELED...) se transmite también a una página web.

Rutas (solo lectura, sin dependencias externas):
  GET /                          la página del monitor
  GET /api/state                 foto actual: contadores, trabajos, salud, eventos recientes
  GET /api/events?since=N        flujo en vivo (Server-Sent Events) de eventos con seq > N
  GET /api/jobs/<id>/output      salida del trabajo (?stream=stdout|stderr), últimos 64 KB

Seguridad: escucha en las mismas direcciones que el servicio (JOBRUNNER_HOST,
127.0.0.1 por defecto), acepta solo IPs de JOBRUNNER_ALLOWED_NETWORKS (misma
función que el servicio: comun/acceso_red.py) y no permite ninguna acción (no
cancela ni envía trabajos). Si el puerto está ocupado, avisa y el servicio
sigue sin monitor.
"""

import asyncio
import json
import re
import time
from collections import deque
from contextlib import suppress
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

from src.comun import acceso_red
from src.servicio import operacion

_PAGINA = Path(__file__).with_name("monitor_web") / "index.html"
_MAX_EVENTOS = 500          # historial en memoria para quien se conecta tarde
_MAX_TRABAJOS = 300         # trabajos más recientes que se mandan a la página
_MAX_SALIDA = 64 * 1024     # bytes de salida que se muestran
_LATIDO_S = 15              # "sigo vivo" para que nadie corte la conexión en vivo
_RE_SALIDA = re.compile(r"^/api/jobs/([0-9a-fA-F-]{8,64})/output$")

_ESTADOS = ("QUEUED", "RUNNING", "SUCCEEDED", "FAILED", "CANCELED")


def _ahora_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Monitor:
    def __init__(self, job_manager, hosts: list[str], port: int, allowed_networks: list, config: dict):
        self.jm = job_manager
        self.hosts = hosts
        self.port = port
        self.config = config
        self.servidor = None                 # main.py lo asigna: da clientes conectados, etc.
        self._redes = allowed_networks       # ya validadas por acceso_red.parse_redes
        self._clientes: set[asyncio.Task] = set()
        self._eventos: deque[dict] = deque(maxlen=_MAX_EVENTOS)
        self._seq = 0
        self._suscriptores: set[asyncio.Queue] = set()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._inicio = time.monotonic()

    # ------------------------------------------------------------ eventos
    def _permitido(self, ip: str | None) -> bool:
        return bool(ip) and acceso_red.esta_permitida(ip, self._redes)

    def publish(self, evento: dict) -> None:
        """Lo llama la bitácora por cada evento. Seguro desde cualquier hilo."""
        loop = self._loop
        if loop is None:
            self._registrar(evento)          # aún sin servidor: solo se guarda
            return
        try:
            loop.call_soon_threadsafe(self._registrar, evento)
        except RuntimeError:
            pass                              # el loop ya se cerró

    def _registrar(self, evento: dict) -> None:
        self._seq += 1
        evento = {"seq": self._seq, **evento}
        self._eventos.append(evento)
        for cola in list(self._suscriptores):
            try:
                cola.put_nowait(evento)
            except asyncio.QueueFull:
                self._suscriptores.discard(cola)   # cliente lento: que reconecte y se ponga al día

    # -------------------------------------------------------------- estado
    async def _estado(self) -> dict:
        trabajos = await self.jm.list()
        conteo = {e: 0 for e in _ESTADOS}
        for j in trabajos:
            conteo[j.status.value] = conteo.get(j.status.value, 0) + 1
        recientes = sorted(trabajos, key=lambda j: j.submitted_at or "", reverse=True)[:_MAX_TRABAJOS]
        salud = await operacion.health_summary(self.jm, self.servidor)
        return {
            "now": _ahora_iso(),
            "uptime_s": salud.get("uptime_s", round(time.monotonic() - self._inicio, 1)),
            "accepting": salud["active"],
            "max_concurrency": salud["max_concurrency"],
            "max_queue": salud["max_queue"],
            "queued": salud["queued"],
            "starting": salud["starting"],
            "running": salud["running"],
            "recent_errors": salud["recent_errors"],
            "recent_rejected": salud["recent_rejected"],
            "error_window_s": salud["error_window_s"],
            "last_errors": salud["last_errors"],
            "clients_connected": salud.get("clients_connected"),
            "max_clients": salud.get("max_clients"),
            "listening": salud.get("listening"),
            "counts": conteo,
            "total": len(trabajos),
            "last_seq": self._seq,
            "events": list(self._eventos)[-200:],
            "jobs": [
                {
                    "id": j.id, "command": j.command, "args": j.args, "status": j.status.value,
                    "client_request_id": j.client_request_id, "pid": j.pid,
                    "submitted_at": j.submitted_at, "started_at": j.started_at,
                    "finished_at": j.finished_at, "exit_code": j.exit_code,
                }
                for j in recientes
            ],
        }

    # ----------------------------------------------------------- servidor
    async def serve(self) -> None:
        self._loop = asyncio.get_running_loop()
        # Una sola dirección o varias (JOBRUNNER_HOST admite lista).
        escucha = self.hosts[0] if len(self.hosts) == 1 else self.hosts
        try:
            server = await asyncio.start_server(self._atender, escucha, self.port)
        except OSError as exc:
            print(f"[!] Monitor web desactivado: no se pudo usar {','.join(self.hosts)}:{self.port} "
                  f"({exc.strerror or exc}). Cambia JOBRUNNER_MONITOR_PORT (0 = sin monitor). "
                  "El servicio sigue funcionando.")
            return
        direcciones = ", ".join(f"http://{h}:{self.port}" for h in self.hosts)
        print(f"[*] Monitor web en {direcciones}")
        self._registrar({"ts": _ahora_iso(), "job_id": None, "event": "MONITOR_STARTED", "detail": direcciones})
        try:
            await server.serve_forever()
        finally:
            # Cierre limpio: cortar las conexiones en vivo para no retrasar el apagado del servicio.
            server.close()
            for tarea in list(self._clientes):
                tarea.cancel()
            with suppress(Exception):
                await asyncio.wait_for(server.wait_closed(), 2)

    async def _atender(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        tarea = asyncio.current_task()
        self._clientes.add(tarea)
        try:
            peer = writer.get_extra_info("peername")
            if not self._permitido(peer[0] if peer else None):
                await self._responder(writer, 403, "Prohibido: tu IP no está en JOBRUNNER_ALLOWED_NETWORKS.")
                return
            try:
                linea = await asyncio.wait_for(reader.readline(), 10)
                for _ in range(100):                       # cabeceras: se leen y se ignoran
                    h = await asyncio.wait_for(reader.readline(), 10)
                    if h in (b"\r\n", b"\n", b""):
                        break
                partes = linea.decode("latin-1").split()
            except (asyncio.TimeoutError, ValueError, asyncio.LimitOverrunError):
                return
            if len(partes) < 2 or partes[0] != "GET":
                await self._responder(writer, 405, "Solo GET.")
                return
            url = urlsplit(partes[1])
            ruta, consulta = url.path, parse_qs(url.query)

            if ruta == "/":
                await self._responder(writer, 200, _PAGINA.read_bytes(), "text/html; charset=utf-8")
            elif ruta == "/api/state":
                await self._json(writer, await self._estado())
            elif ruta == "/api/events":
                await self._sse(writer, consulta)
            else:
                m = _RE_SALIDA.match(ruta)
                if m:
                    await self._salida(writer, m.group(1), (consulta.get("stream") or ["stdout"])[0])
                else:
                    await self._responder(writer, 404, "No encontrado.")
        except ConnectionError:
            pass                                           # el navegador se fue: normal
        except asyncio.CancelledError:
            raise
        except Exception as exc:                           # nada de aquí debe tumbar el servicio
            with suppress(Exception):
                await self._responder(writer, 500, f"Error interno del monitor: {exc}")
        finally:
            self._clientes.discard(tarea)
            with suppress(Exception):
                writer.close()
                await writer.wait_closed()

    # ---------------------------------------------------------- respuestas
    async def _responder(self, writer, codigo: int, cuerpo, tipo: str = "text/plain; charset=utf-8") -> None:
        if isinstance(cuerpo, str):
            cuerpo = cuerpo.encode("utf-8")
        razones = {200: "OK", 403: "Forbidden", 404: "Not Found", 405: "Method Not Allowed",
                   400: "Bad Request", 500: "Internal Server Error"}
        cabecera = (
            f"HTTP/1.1 {codigo} {razones.get(codigo, 'OK')}\r\n"
            f"Content-Type: {tipo}\r\nContent-Length: {len(cuerpo)}\r\n"
            "Cache-Control: no-store\r\nX-Content-Type-Options: nosniff\r\n"
            "Content-Security-Policy: default-src 'self'; script-src 'unsafe-inline'; "
            "style-src 'unsafe-inline'; img-src data:; connect-src 'self'\r\n"
            "Connection: close\r\n\r\n"
        ).encode("latin-1")
        writer.write(cabecera + cuerpo)
        await writer.drain()

    async def _json(self, writer, datos) -> None:
        await self._responder(writer, 200, json.dumps(datos, ensure_ascii=False), "application/json; charset=utf-8")

    async def _salida(self, writer, job_id: str, stream: str) -> None:
        """Últimos _MAX_SALIDA bytes de la salida (la API del control entrega la salida por partes)."""
        try:
            medida = await self.jm.get_output(job_id, stream, offset=0, limit=1)
            if medida is None:
                await self._responder(writer, 404, "Trabajo no encontrado.")
                return
            total = medida["total_size"]
            inicio = max(0, total - _MAX_SALIDA)
            parte = await self.jm.get_output(job_id, stream, offset=inicio, limit=_MAX_SALIDA)
        except Exception as exc:
            await self._responder(writer, 400, str(exc))
            return
        if parte is None:
            await self._responder(writer, 404, "Trabajo no encontrado.")
            return
        await self._json(writer, {
            "job_id": job_id, "stream": stream, "content": parte["content"],
            "truncated": inicio > 0 or not parte["eof"], "total_size": total,
        })

    async def _sse(self, writer, consulta) -> None:
        """Flujo en vivo. Primero se ponen al día los eventos con seq > since, luego los nuevos."""
        try:
            since = int((consulta.get("since") or ["0"])[0])
        except ValueError:
            since = 0
        cola: asyncio.Queue = asyncio.Queue(maxsize=1000)
        pendientes = [e for e in self._eventos if e["seq"] > since]
        self._suscriptores.add(cola)                       # se suscribe ANTES de enviar: sin huecos
        try:
            writer.write((
                "HTTP/1.1 200 OK\r\nContent-Type: text/event-stream; charset=utf-8\r\n"
                "Cache-Control: no-store\r\nX-Accel-Buffering: no\r\nConnection: keep-alive\r\n\r\n"
                "retry: 2000\n\n"
            ).encode("latin-1"))
            ultimo = since
            for e in pendientes:
                writer.write(self._formato_sse(e))
                ultimo = e["seq"]
            await writer.drain()
            while True:
                try:
                    e = await asyncio.wait_for(cola.get(), _LATIDO_S)
                except asyncio.TimeoutError:
                    writer.write(b": latido\n\n")
                    await writer.drain()
                    continue
                if e["seq"] <= ultimo:
                    continue
                ultimo = e["seq"]
                writer.write(self._formato_sse(e))
                await writer.drain()
        except (ConnectionError, asyncio.CancelledError):
            pass
        finally:
            self._suscriptores.discard(cola)

    @staticmethod
    def _formato_sse(evento: dict) -> bytes:
        return f"id: {evento['seq']}\nevent: job\ndata: {json.dumps(evento, ensure_ascii=False)}\n\n".encode("utf-8")
