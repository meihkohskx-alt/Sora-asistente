"""Muestra local del modo 4 sin servicios de voz externos ni entrada de micrófono."""
import os
import threading
import time
from pathlib import Path
from statistics import mean
from unittest.mock import patch

import psutil


def motores(pid):
    # Contar cada cliente DRM una vez aunque tenga varios descriptores.
    clientes = {}
    for archivo in Path(f"/proc/{pid}/fdinfo").glob("*"):
        try:
            datos = dict(linea.split(":\t", 1) for linea in archivo.read_text().splitlines() if ":\t" in linea)
            if "drm-engine-gfx" in datos:
                clientes[datos["drm-client-id"]] = int(datos["drm-engine-gfx"].split()[0])
        except (OSError, KeyError, ValueError):
            continue
    return sum(clientes.values())


def medir(visor, estado):
    principal = psutil.Process()
    grupos = [[principal], [visor, *visor.children(recursive=True)]]
    muestras = [[], []]
    for grupo in grupos:
        for proceso in grupo:
            proceso.cpu_percent()
    inicio = time.monotonic()
    gpu = [sum(motores(p.pid) for p in grupo) for grupo in grupos]
    for _ in range(12):
        time.sleep(.5)
        for grupo, serie in zip(grupos, muestras):
            vivos = [p for p in grupo if p.is_running()]
            serie.append((sum(p.cpu_percent() for p in vivos),
                          sum(p.memory_info().rss for p in vivos)/2**20))
    for nombre, grupo, serie, antes in zip(("Sora", "Visor"), grupos, muestras, gpu):
        despues = sum(motores(p.pid) for p in grupo)
        uso = (despues-antes)/1e7/(time.monotonic()-inicio)
        print(estado, nombre, "CPU %, RSS MiB", *(round(mean(v), 2) for v in zip(*serie)),
              "GFX %", round(uso, 2) if despues else "sin contador", flush=True)


def main():
    os.environ.update(SORA_MODO="4", SDL_AUDIODRIVER="dummy")
    with patch("speech_recognition.Microphone", return_value=None):
        import sora
    ventana = sora.modulo_vrm.iniciar(sora.ui)
    try:
        visor = psutil.Process(ventana.pid)
        time.sleep(10)
        if ventana.poll() is not None:
            raise RuntimeError("El visor no arrancó")
        medir(visor, "reposo")
        with patch.object(sora.modulo_voz, "generar", return_value=False):
            sora._estado_tts["caido_hasta"] = float("inf")
            @sora.modulo_metricas.turno()
            def hablar():
                sora.hablar("Estoy probando el movimiento de los labios y la voz local. " * 3)

            hilo = threading.Thread(target=hablar)
            hilo.start()
            time.sleep(1)
            medir(visor, "voz")
            if not hilo.is_alive():
                raise RuntimeError("La reproducción terminó antes que la muestra")
            hilo.join()
    finally:
        ventana.terminate()
        ventana.wait(timeout=5)


if __name__ == "__main__":
    main()
