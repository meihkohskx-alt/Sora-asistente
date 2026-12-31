"""Diagnóstico opcional de OpenANI-1. No se importa al iniciar Sora."""
import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import tempfile
import time

import psutil

import modulo_juego

from modulo_openani import PESOS, enviar, humanoide, recibir, validar


def comprobar_juegos():
    if modulo_juego.detectar():
        raise RuntimeError("Prueba suspendida por juego activo.")


def medir(proceso, huesos, audio, expresiones):
    stats = psutil.Process(proceso.pid)
    inicio = time.monotonic()
    enviar(proceso, type="init", version=1, bones=huesos)
    listo = recibir(proceso, 60, comprobar_juegos)
    if listo.get("type") != "ready" or not listo.get("speech_audio") or not listo.get("face"):
        raise ValueError("Falta el soporte de audio o cara.")
    print(f"Arranque {time.monotonic()-inicio:.2f} s. Huesos ofrecidos {len(huesos)}.", flush=True)
    cubiertos, canales = set(), set()
    aperturas = {}
    for etapa in ("reposo", "voz"):
        comprobar_juegos()
        base = 0 if etapa=="reposo" else 3000
        if etapa=="voz":
            enviar(proceso, type="speech", start_ms=base+400, wav_path=str(audio))
        stats.cpu_percent()
        t0 = time.monotonic()
        tiempos, rss, boca = [], [], []
        cabezas = set()
        for i in range(90):
            if i%15==0:
                comprobar_juegos()
            time.sleep(max(0, t0+i/30-time.monotonic()))
            ms = base+round(i*1000/30)
            t = time.monotonic()
            enviar(proceso, type="sample", time_ms=ms,
                   state=dict(pose="Front", activity="Idle", reaction="Neutral", contact=None))
            pose = recibir(proceso, 2, comprobar_juegos)
            tiempos.append(1000*(time.monotonic()-t))
            validar(pose, ms, huesos)
            cubiertos.update(pose["rotations"])
            if "head" in pose["rotations"]:
                cabezas.add(tuple(pose["rotations"]["head"]))
            cara = pose.get("face", {})
            canales.update(cara)
            boca.append(cara.get("jawOpen", 0))
            rss.append(stats.memory_info().rss/2**20)
        aperturas[etapa] = max(boca)
        print(f"{etapa} CPU {stats.cpu_percent()} % RSS máx {max(rss):.1f} MiB "
              f"p95 {sorted(tiempos)[85]:.2f} ms máximo {max(tiempos):.2f} ms "
              f"jawOpen máx {max(boca):.3f} poses de cabeza {len(cabezas)}", flush=True)
        if len(cabezas) < 2:
            raise ValueError("No se detectó movimiento de cabeza.")
    if aperturas["voz"] <= aperturas["reposo"]:
        raise ValueError("No se detectó apertura de boca al hablar.")
    enviar(proceso, type="speech_clear")
    enviar(proceso, type="stop")
    print("Huesos recibidos",len(cubiertos),"sin rotación",sorted(set(huesos)-cubiertos))
    print("Canales faciales observados",len(canales),"coincidencias literales",
          sorted(canales & set().union(*expresiones.values())))


def probar(carpeta, avatar):
    comprobar_juegos()
    huesos, expresiones = humanoide(avatar)
    for nombre, sha in PESOS.items():
        with (carpeta/nombre).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != sha:
                raise ValueError("Pesos distintos a los verificados.")
    with tempfile.TemporaryDirectory() as tmp:
        audio = Path(tmp)/"prueba.wav"
        subprocess.run(["espeak-ng","-v","es","-w",str(audio),
                        "Estoy probando el movimiento de la cara y de los brazos."],check=True,timeout=6)
        comprobar_juegos()
        entorno = dict(HOME=tmp, PATH="/usr/bin:/bin", OMP_NUM_THREADS="2", MKL_NUM_THREADS="2",
                       OPENBLAS_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="", OPENANI_HF_REPO="", PYTHONDONTWRITEBYTECODE="1")
        with subprocess.Popen([carpeta/"venv/Scripts/python.exe", carpeta/"openani_producer.py",
                               "--device","cpu","--seed","42","--avatar",avatar],
                              cwd=carpeta, env=entorno, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              text=True) as proceso:
            try:
                medir(proceso,huesos,audio,expresiones)
                if proceso.wait(timeout=5):
                    raise RuntimeError("El productor se cerró con errores.")
            finally:
                if proceso.poll() is None:
                    proceso.kill()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("carpeta",type=Path,help="Directorio de confianza con el productor, pesos y venv")
    args = parser.parse_args()
    try:
        probar(args.carpeta.resolve(), Path(__file__).resolve().parent/"assets/Sora.vrm")
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as error:
        parser.exit(1, f"OpenANI-1 · {error}\n")
