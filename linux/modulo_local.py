"""Programas privados del proyecto. No cambia el PATH global de Sora."""
import atexit
import base64
import json
import os
from pathlib import Path
import select
import shutil
import subprocess
import threading

from sora_comun import entorno_limpio

BASE = Path(__file__).resolve().parent
RAIZ = BASE / ".integraciones"
USR = RAIZ / "local/usr"
PYTHON = RAIZ / "ia/bin/python"
_proceso = None
_lock = threading.Lock()


def programa(nombre):
    exe = USR / "bin" / nombre
    env = entorno_limpio()
    if nombre == "czkawka_cli":
        env.update(XDG_CACHE_HOME=str(RAIZ/"cache"), XDG_CONFIG_HOME=str(RAIZ/"config"))
    if shutil.which(nombre, path=env.get("PATH")):
        return nombre, env
    if exe.is_file():
        env["LD_LIBRARY_PATH"] = str(USR / "lib") + os.pathsep + env.get("LD_LIBRARY_PATH", "/usr/lib")
        env["QT_PLUGIN_PATH"] = str(USR / "lib/qt6/plugins")
        env["XDG_DATA_DIRS"] = str(USR / "share") + os.pathsep + env.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share")
        return str(exe), env
    return nombre, env


def cerrar():
    global _proceso
    if _proceso:
        if _proceso.poll() is None:
            _proceso.terminate()
            try:
                _proceso.wait(2)
            except subprocess.TimeoutExpired:
                _proceso.kill()
                _proceso.wait()
        _proceso.stdin.close()
        _proceso.stdout.close()
        _proceso = None


atexit.register(cerrar)


def inferir(op, valor):
    global _proceso
    wav = isinstance(valor, bytes)
    datos = {"op": op, "valor": base64.b64encode(valor).decode() if wav else valor,
             "wav": wav, "modelo": os.getenv("SORA_WHISPER_MODELO", "base")}
    with _lock:
        if not _proceso or _proceso.poll() is not None:
            cerrar()
            env = entorno_limpio()
            env.update(ARGOS_COMPUTE_TYPE="float32", HF_HOME=str(RAIZ/"hf"), HF_HUB_OFFLINE="1", OMP_NUM_THREADS="4",
                       XDG_DATA_HOME=str(RAIZ/"data"), XDG_CACHE_HOME=str(RAIZ/"cache"),
                       XDG_CONFIG_HOME=str(RAIZ/"config"))
            _proceso = subprocess.Popen([PYTHON, "-u", BASE/"sora_modelos.py"], env=env,
                                         stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         text=True, encoding="utf-8")
        _proceso.stdin.write(json.dumps(datos) + "\n")
        _proceso.stdin.flush()
        if not select.select([_proceso.stdout], [], [], 180)[0]:
            cerrar()
            raise TimeoutError(op)
        respuesta = json.loads(_proceso.stdout.readline())
        if "error" in respuesta:
            raise RuntimeError(respuesta["error"])
        return respuesta["texto"]


# Solo se gestionan los procesos iniciados en esta sesión de Sora.
_servicios = {}
_lock_registro = threading.RLock()


def iniciar_actividad(cierre, mostrar):
    """El inicio automático es independiente de la captura de pantalla."""
    if os.getenv("SORA_ACTIVITYWATCH_INICIO") != "1":
        return

    def arrancar():
        try:
            with _lock_registro:
                if cierre.is_set():
                    return
                registro("activitywatch", "iniciar")
            print("[ActivityWatch] Registro local de ventanas activo.", flush=True)
        except Exception as error:
            print("[ActivityWatch]", type(error).__name__, flush=True)
            if not cierre.is_set():
                mostrar("No pude iniciar ActivityWatch. Consulta el estado del historial.")

    hilo = threading.Thread(target=arrancar, daemon=True, name="sora-actividad")
    hilo.start()
    return hilo


def registros_activos():
    """Para el indicador del visor, sin sondear puertos durante cada fotograma."""
    return [etiqueta for nombre, etiqueta in (("screenpipe", "Pantalla"), ("activitywatch", "Ventanas"))
            if any(p.poll() is None for p in _servicios.get(nombre, ()))]


def detener(nombre):
    for proceso in reversed(_servicios.pop(nombre, [])):
        if proceso.poll() is None:
            proceso.terminate()
            try:
                proceso.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proceso.kill()
                proceso.wait()


@atexit.register
def cerrar_servicios():
    with _lock_registro:
        for nombre in list(_servicios):
            detener(nombre)


def registro(nombre, accion):
    with _lock_registro:
        return _registro(nombre, accion)


def _registro(nombre, accion):
    import socket
    import time
    env = entorno_limpio()
    if nombre == "screenpipe":
        carpeta = RAIZ / "screenpipe/bin"
        env.update(LD_LIBRARY_PATH=str(USR/"lib"), PATH=str(carpeta)+":"+env["PATH"],
                   TESSDATA_PREFIX=str(carpeta/"tessdata"))
        comandos = [[carpeta/"screenpipe", "record", "--disable-audio", "--disable-telemetry", "--api-auth=true",
                     "--disable-clipboard-capture=true", "--disable-keyboard-capture=true",
                     "--disable-click-capture", "--ignore-incognito-windows=true", "--use-pii-removal=true"]]
        puerto = 3030
    elif nombre == "activitywatch":
        carpeta = RAIZ / "activitywatch"
        comandos = [[carpeta/"aw-server-rust/aw-server-rust", "--host", "127.0.0.1", "--no-legacy-import"],
                    [carpeta/"aw-awatcher"]]
        puerto = 5600
    else:
        raise ValueError(nombre)
    def listo():
        with socket.socket() as conexion:
            conexion.settimeout(.3)
            return conexion.connect_ex(("127.0.0.1", puerto)) == 0

    if accion == "estado":
        if nombre in _servicios:
            if all(p.poll() is None for p in _servicios[nombre]) and listo():
                return "Registro activo en esta sesión de Sora."
            return "El registro se interrumpió. Puedes volver a iniciarlo."
        return "El puerto está ocupado por otro proceso." if listo() else "Registro inactivo."
    if accion == "detener":
        if nombre not in _servicios:
            return "Sora no inició ese registro en esta sesión."
        detener(nombre)
        return "Registro detenido."
    if accion != "iniciar":
        raise ValueError(accion)
    if nombre in _servicios:
        if all(p.poll() is None for p in _servicios[nombre]) and listo():
            return "El registro ya está activo."
        detener(nombre)

    if listo():
        raise RuntimeError("El puerto ya está ocupado.")
    _servicios[nombre] = []
    try:
        for i, comando in enumerate(comandos):
            proceso = subprocess.Popen(comando, env=env, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            _servicios[nombre].append(proceso)
            if i == 0:
                for _ in range(80):
                    if proceso.poll() is not None or listo():
                        break
                    time.sleep(.25)
            time.sleep(.5)
            if proceso.poll() is not None or not listo():
                raise RuntimeError("El servicio local no respondió.")
    except Exception:
        detener(nombre)
        raise
    return "El servicio local responde. El registro se detendrá al cerrar Sora."
