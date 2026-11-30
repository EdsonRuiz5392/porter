"""
Configuración, arranque/cierre ordenado, y resumen de salud del servicio.
Responsable: Ángel.
Ver docs/technical-guide/contratos-interfaces.md, sección 9.
RF que cubre: 15, 16, 20, 23, 24.
Avance 3: configuración de red validada (ADR-013), límites de clientes y
tiempos de espera (ADR-014) y resumen de salud ampliado (ADR-017).
"""

import asyncio
import os

from src.comun import acceso_red
from src.comun.protocolo import PROTOCOL_VERSION


def _numero(nombre: str, defecto, minimo, maximo=None, tipo=int, minimo_exclusivo=False):
    """Lee una variable numérica y termina con un mensaje claro si es inválida."""
    texto = os.getenv(nombre, str(defecto))
    try:
        valor = tipo(texto)
    except ValueError:
        raise SystemExit(f"[-] Configuración inválida: {nombre}={texto!r} debe ser un número.")
    fuera = valor <= minimo if minimo_exclusivo else valor < minimo
    if fuera or (maximo is not None and valor > maximo):
        if minimo_exclusivo:
            rango = f"mayor que {minimo}"
        else:
            rango = f"entre {minimo} y {maximo}" if maximo is not None else f"al menos {minimo}"
        raise SystemExit(f"[-] Configuración inválida: {nombre}={valor} debe ser {rango}.")
    return valor


def _lista_de_red(nombre: str, defecto: str, interpretar):
    """Lee una lista de direcciones o redes y termina con un mensaje claro si es inválida."""
    texto = os.getenv(nombre, defecto)
    try:
        return interpretar(texto)
    except ValueError as exc:
        raise SystemExit(f"[-] Configuración inválida: {nombre}={texto!r}: {exc}")


def load_config() -> dict:
    """
    Lee las variables de entorno (ver contratos-interfaces.md, sección 13) y
    regresa un diccionario con los valores ya convertidos al tipo correcto.
    Si un valor es inválido, el servicio no arranca y dice cuál y por qué.

    JOBRUNNER_HOST puede ser una lista: "127.0.0.1,192.168.43.10" escucha en
    localhost y en la IP del hotspot al mismo tiempo (ADR-013).
    """
    hosts = _lista_de_red("JOBRUNNER_HOST", "127.0.0.1", acceso_red.parse_hosts)
    redes = _lista_de_red("JOBRUNNER_ALLOWED_NETWORKS", "127.0.0.1,::1", acceso_red.parse_redes)

    return {
        "host": ",".join(hosts),                 # texto, para la bitácora
        "hosts": hosts,
        "port": _numero("JOBRUNNER_PORT", 9000, 1, 65535),
        "max_concurrency": _numero("JOBRUNNER_MAX_CONCURRENCY", 3, 1),
        "max_queue": _numero("JOBRUNNER_MAX_QUEUE", 100, 1),
        "grace_seconds": _numero("JOBRUNNER_GRACE_SECONDS", 5.0, 0, tipo=float),
        "data_dir": os.getenv("JOBRUNNER_DATA_DIR", "./data"),
        "allowed_networks": redes,
        "max_message_bytes": _numero("JOBRUNNER_MAX_MESSAGE_BYTES", 1048576, 4096),
        "shutdown_timeout": _numero("JOBRUNNER_SHUTDOWN_TIMEOUT", 30.0, 0, tipo=float),
        # ADR-014: límites de conexiones.
        "max_clients": _numero("JOBRUNNER_MAX_CLIENTS", 128, 1, 10000),
        "idle_timeout": _numero("JOBRUNNER_IDLE_TIMEOUT", 60.0, 0, tipo=float, minimo_exclusivo=True),
        "message_timeout": _numero("JOBRUNNER_MESSAGE_TIMEOUT", 10.0, 0, tipo=float, minimo_exclusivo=True),
        # ADR-017: qué tan "recientes" son los errores del resumen de salud.
        "error_window": _numero("JOBRUNNER_ERROR_WINDOW", 900.0, 1, tipo=float),
        # Monitor web en vivo (0 = desactivado). Escucha en JOBRUNNER_HOST y acepta
        # solo JOBRUNNER_ALLOWED_NETWORKS, igual que el servicio.
        "monitor_port": _numero("JOBRUNNER_MONITOR_PORT", 8080, 0, 65535),
    }


# Margen para que _run_job registre el estado final tras las señales.
_MARGEN_REGISTRO_S = 5.0


async def shutdown(job_manager, timeout: float) -> None:
    """
    Cierre controlado (RF-15, decisión D6):
      1. Deja de aceptar trabajos nuevos (submit responde SERVICE_CLOSING).
      2. Espera hasta `timeout` segundos a que los trabajos en curso terminen solos.
      3. Si alguno sigue, lo cancela con el escalamiento normal
         (SIGTERM -> grace_seconds -> SIGKILL); quedan CANCELED.
      4. Regresa. Los trabajos QUEUED se quedan en la base y corren al reiniciar.
    Tiempo máximo de cierre: timeout + grace_seconds + un margen pequeño.
    Las conexiones de red se cierran después, en main.py (servidor.cerrar()).
    """
    job_manager.stop_accepting()
    loop = asyncio.get_running_loop()

    limite = loop.time() + timeout
    while job_manager.in_progress_count() > 0 and loop.time() < limite:
        await asyncio.sleep(0.2)

    if job_manager.in_progress_count() > 0:
        await job_manager.cancel_all_running(
            "Cierre del servicio: se agotó JOBRUNNER_SHUTDOWN_TIMEOUT"
        )
        limite = loop.time() + _MARGEN_REGISTRO_S
        while job_manager.in_progress_count() > 0 and loop.time() < limite:
            await asyncio.sleep(0.1)


async def health_summary(job_manager, servidor=None) -> dict:
    """
    Arma el resumen que espera el mensaje "health_response" (RF-24).

    Los cuatro campos del avance 2 no cambian de nombre ni de significado,
    salvo recent_errors, que ahora cuenta solo los de la ventana
    error_window_s (ADR-017). Lo demás es nuevo y opcional para los clientes.

    ADR-017 (revisión 1): "queued" cuenta todo lo que la base reporta como
    QUEUED, incluidos los trabajos que ya salieron de la cola y aún no tienen
    proceso. "starting" dice cuántos de ellos están en esa ventana de arranque.
    """
    bitacora = job_manager.bitacora
    resumen = {
        "active": job_manager.is_accepting(),
        "running": job_manager.running_count(),
        "queued": job_manager.queued_count(),
        "starting": job_manager.starting_count(),
        "recent_errors": job_manager.recent_errors_count(),
        "recent_rejected": bitacora.rechazos_recientes(),
        "error_window_s": bitacora.ventana_errores,
        "last_errors": bitacora.ultimos_errores(5),
        "max_concurrency": job_manager.max_concurrency,
        "max_queue": job_manager.cola.max_size,
        "protocol_version": PROTOCOL_VERSION,
    }
    if servidor is not None:
        resumen.update({
            "uptime_s": round(servidor.tiempo_activo(), 1),
            "clients_connected": servidor.clientes_conectados(),
            "max_clients": servidor.max_clients,
            "listening": [f"{h}:{servidor.port}" for h in servidor.hosts],
        })
    return resumen


def check_rate_limit(current_count: int, max_allowed: int) -> bool:
    """True si current_count ya alcanzó (o pasó) max_allowed (RF-23, RNF-29)."""
    return current_count >= max_allowed