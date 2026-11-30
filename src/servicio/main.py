"""
Punto de arranque real del servicio: arma todos los módulos con la
configuración cargada, recupera el historial (RF-13), pone a entrada.py a
escuchar conexiones, y maneja el cierre controlado (RF-15).

No implementa lógica de negocio propia — es solo el "ensamblador" que conecta
las piezas que los demás construyen. Responsable: Ángel (usa directamente
operacion.py).

Avance 3 (ADR-011, actualizado por ADR-013): el orden de arranque es
  1. configuración validada (incluida la de red),
  2. recuperación del historial SIN lanzar nada,
  3. abrir el puerto (si falla, se termina sin haber lanzado ningún trabajo),
  4. despachar los trabajos recuperados,
  5. atender conexiones hasta SIGINT/SIGTERM.
Los manejadores de SIGINT/SIGTERM se instalan antes del paso 1 (ADR-011, revisión 1).
"""

import asyncio
import os
import signal
from contextlib import suppress

from src.comun import acceso_red
from src.servicio import bitacora, entrada, monitor, operacion, persistencia
from src.servicio.gestion_trabajos import cola, control, launcher


async def arrancar() -> None:
    # RF-15: cierre controlado con SIGINT (Ctrl+C) o SIGTERM (kill -TERM).
    # Desde F4 los trabajos viven en su propio grupo de procesos, así que
    # Ctrl+C ya no les llega: ambas señales hacen exactamente el mismo cierre.
    # ADR-011 (revisión 1): los manejadores se instalan ANTES de todo lo demás.
    # Antes se instalaban después de abrir el puerto, y un SIGTERM que llegaba
    # en ese intervalo mataba el servicio sin cierre controlado (código -15).
    # Si la señal llega durante el arranque, el servicio termina de arrancar y
    # en seguida hace el cierre normal.
    loop = asyncio.get_running_loop()
    detener = asyncio.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        loop.add_signal_handler(sig, detener.set)

    config = operacion.load_config()
    os.makedirs(config["data_dir"], exist_ok=True)
    os.makedirs(f"{config['data_dir']}/output", exist_ok=True)

    p = persistencia.Persistencia(f"{config['data_dir']}/jobs.db")
    b = bitacora.Bitacora(f"{config['data_dir']}/jobrunner.log", ventana_errores=config["error_window"])
    c = cola.Cola(max_size=config["max_queue"])
    l = launcher.Launcher()

    ctrl = control.Control(
        cola=c,
        launcher=l,
        persistencia=p,
        bitacora=b,
        max_concurrency=config["max_concurrency"],
        grace_seconds=config["grace_seconds"],
        data_dir=config["data_dir"],
        max_respuesta_salida=config["max_message_bytes"],
    )

    # Monitor web en vivo: se enchufa a la bitácora ANTES de registrar nada,
    # para ver también SERVICE_STARTED y los eventos de la recuperación.
    mon = None
    if config["monitor_port"]:
        mon = monitor.Monitor(
            job_manager=ctrl, hosts=config["hosts"], port=config["monitor_port"],
            allowed_networks=config["allowed_networks"], config=config,
        )
        b.add_listener(mon.publish)

    redes = ",".join(str(r) for r in config["allowed_networks"])
    b.log_event(
        None, "SERVICE_STARTED",
        f"{config['host']}:{config['port']} redes={redes} concurrencia={config['max_concurrency']} "
        f"cola={config['max_queue']} grace={config['grace_seconds']}s "
        f"cierre={config['shutdown_timeout']}s clientes={config['max_clients']}",
    )
    if acceso_red.escucha_en_todas(config["hosts"]):
        b.log_event(None, "BIND_ALL_INTERFACES",
                    "Escucha en todas las interfaces; quién entra lo decide JOBRUNNER_ALLOWED_NETWORKS. "
                    "Preferible usar la IP de la red local o de la VPN (RNF-12).")

    # RF-13: recuperar el historial antes de aceptar conexiones nuevas, pero sin
    # lanzar nada todavía (defecto 6 del vol. 2).
    await ctrl.recover_on_startup(despachar=False)

    servidor = entrada.ServidorEntrada(
        job_manager=ctrl,
        hosts=config["hosts"],
        port=config["port"],
        allowed_networks=config["allowed_networks"],
        max_message_bytes=config["max_message_bytes"],
        max_clients=config["max_clients"],
        idle_timeout=config["idle_timeout"],
        message_timeout=config["message_timeout"],
    )
    try:
        await servidor.abrir()
    except OSError as exc:
        # F14: si no se puede escuchar, avisar y no arrancar. Los trabajos
        # recuperados siguen QUEUED en la base para el siguiente arranque.
        b.log_event(None, "SERVICE_ERROR", f"No se puede escuchar en {config['host']}:{config['port']}: {exc}")
        raise SystemExit(
            f"[-] No se puede escuchar en {config['host']}:{config['port']}: {exc.strerror or exc}. "
            "¿Hay otro servicio usando ese puerto, o la IP no es de este equipo? "
            "Cambia JOBRUNNER_PORT/JOBRUNNER_HOST o detén el otro proceso."
        )

    ctrl.iniciar_despacho()
    server_task = asyncio.create_task(servidor.servir())
    monitor_task = None
    if mon:
        mon.servidor = servidor
        monitor_task = asyncio.create_task(mon.serve())

    espera_senal = asyncio.create_task(detener.wait())
    # F14: si el servidor se cae, no quedarse dormido.
    hechas, _ = await asyncio.wait(
        {server_task, espera_senal}, return_when=asyncio.FIRST_COMPLETED
    )

    fallo_servidor = server_task in hechas
    if fallo_servidor:
        espera_senal.cancel()
        exc = None if server_task.cancelled() else server_task.exception()
        print(f"[-] El servidor de entrada se detuvo inesperadamente: {exc}")
        b.log_event(None, "SERVICE_ERROR", f"El servidor de entrada se detuvo: {exc}")

    b.log_event(None, "SHUTDOWN_STARTED", "Dejando de aceptar trabajos nuevos")
    await operacion.shutdown(ctrl, 0 if fallo_servidor else config["shutdown_timeout"])

    # RNF-25: cerrar el puerto y todas las conexiones de clientes. Primero las
    # conexiones: desde Python 3.12, serve_forever espera a que terminen todas
    # antes de devolver el control, y un cliente ocioso retrasaría el cierre.
    await servidor.cerrar()
    server_task.cancel()
    with suppress(asyncio.CancelledError, Exception):
        await asyncio.wait_for(server_task, 3)
    if monitor_task:
        monitor_task.cancel()
        with suppress(asyncio.CancelledError, Exception):
            await asyncio.wait_for(monitor_task, 3)
    b.log_event(None, "SERVICE_STOPPED", "Cierre completo")

    if fallo_servidor:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(arrancar())