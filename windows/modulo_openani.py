"""Movimiento opcional para el visor. PyTorch vive solo en el proceso hijo."""
import hashlib
import json
import math
import os
from pathlib import Path
import struct
import subprocess
import tempfile
import threading
import time
import wave

PESOS = {
    "openani-1-body.safetensors": "9a330733a98e15427b430688c38ff455b664f8596bc8fffde66400d9f8a0cb9d",
    "openani-1-face.safetensors": "39acb93f580b53bbc3a4aee5ab0da9f5581f546c28b16de183697d751866b43c",
}


def leer_modelo(avatar):
    with avatar.open("rb") as f:
        cabecera = f.read(20)
        if len(cabecera) != 20:
            raise ValueError("Cabecera del avatar incompleta")
        magic, version, total, n, tipo = struct.unpack("<4sIII4s", cabecera)
        if total != os.fstat(f.fileno()).st_size or n > total - 20:
            raise ValueError("Archivo VRM incompleto")
        if (magic, version, tipo) != (b"glTF", 2, b"JSON") or n > 32*2**20:
            raise ValueError("Se esperaba un avatar GLB con metadatos VRM 1.0.")
        datos = json.loads(f.read(n))
    return datos


def validar_avatar(avatar):
    try:
        datos = leer_modelo(avatar)
        extensiones = datos["extensions"]
        if "VRMC_vrm" in extensiones:
            huesos = extensiones["VRMC_vrm"]["humanoid"]["humanBones"]
        else:
            huesos = {h["bone"]: h for h in extensiones["VRM"]["humanoid"]["humanBones"]}
        for nombre in ("hips", "spine", "head"):
            nodo = huesos[nombre]["node"]
            if not isinstance(nodo, int) or not 0 <= nodo < len(datos["nodes"]):
                raise ValueError
        for recurso in datos.get("images", []) + datos.get("buffers", []):
            if "uri" in recurso and not recurso["uri"].startswith("data:"):
                raise ValueError
    except (AttributeError, KeyError, TypeError, ValueError, RecursionError) as error:
        raise RuntimeError("Elige un archivo VRM humanoide válido con recursos integrados.") from error


def humanoide(avatar):
    vrm = leer_modelo(avatar)["extensions"]["VRMC_vrm"]
    return list(vrm["humanoid"]["humanBones"]), vrm.get("expressions", {})


def validar(pose, ms, huesos):
    rot = pose.get("rotations", {})
    if pose.get("type") != "pose" or pose.get("time_ms") != ms or not rot or not set(rot) <= set(huesos):
        raise ValueError("Pose sin correspondencia con el avatar o el reloj.")
    for q in rot.values():
        if len(q) != 4 or not math.isclose(math.hypot(*q), 1, abs_tol=.001):
            raise ValueError("Rotación no unitaria.")
    if not all(math.isfinite(x) for x in pose.get("face", {}).values()):
        raise ValueError("Peso facial no válido.")


def recibir(proceso, espera, comprobar=None):
    import queue
    cola = queue.Queue()
    def leer():
        cola.put(proceso.stdout.readline(16385))
    threading.Thread(target=leer, daemon=True).start()
    limite = time.monotonic()+espera
    while time.monotonic() < limite:
        try:
            linea = cola.get(timeout=.5)
        except queue.Empty:
            if comprobar:
                comprobar()
            continue
        if not linea or len(linea) > 16384:
            raise RuntimeError("Respuesta ausente o demasiado larga.")
        return json.loads(linea)
    raise TimeoutError("El productor no respondió a tiempo.")


def enviar(proceso, **datos):
    proceso.stdin.write(json.dumps(datos)+"\n")
    proceso.stdin.flush()


def directorio():
    datos = Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share")
    previa = datos/"sora/openani"
    local = Path(__file__).resolve().parent/".integraciones/openani"
    predeterminada = local if not previa.exists() and local.is_dir() else previa
    return Path(os.getenv("SORA_OPENANI_DIR") or predeterminada).expanduser().resolve()


def configurado():
    return os.getenv("SORA_OPENANI", "opcional").strip().lower()


def _comprobar_peso(carpeta):
    nombre = "openani-1-body.safetensors"
    with (carpeta/nombre).open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != PESOS[nombre]:
            raise ValueError("El modelo de movimiento no coincide con la versión verificada.")


def _abrir(carpeta, avatar, temporal):
    # El rostro y las vocales se siguen controlando desde el visor.
    from sora_comun import entorno_limpio
    entorno = entorno_limpio()
    entorno.update(HOME=temporal, OMP_NUM_THREADS="2", MKL_NUM_THREADS="2",
                   OPENBLAS_NUM_THREADS="1", CUDA_VISIBLE_DEVICES="", OPENANI_HF_REPO="",
                   PYTHONDONTWRITEBYTECODE="1")
    return subprocess.Popen(
        [carpeta/"venv/Scripts/python.exe", carpeta/"openani_producer.py", "--device", "cpu",
         "--avatar", avatar, "--face", Path(temporal)/"sin-cara.safetensors"],
        cwd=carpeta, env=entorno, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL, text=True)


class Movimiento:
    """Una sesión por activación. Solo el hilo productor escribe en su canal."""
    def __init__(self, avatar, pausado=False):
        self.avatar = avatar.resolve()
        self.carpeta = directorio()
        self.lock = threading.RLock()
        self.pausado = pausado
        self.cerrado = False
        modo = configurado()
        self.permitido = modo not in ("0", "false", "no", "off")
        self.elegido = modo in ("1", "true", "si", "on")
        self.estado = "normal" if self.permitido else "deshabilitado"
        self.proceso = self.sesion = self.pose = self._audio = None
        self._actualizar()

    def seleccionar(self, activo):
        with self.lock:
            if self.permitido and not self.cerrado:
                self.elegido = activo
                self._actualizar()

    def pausar(self, pausa):
        with self.lock:
            self.pausado = pausa
            self._actualizar()

    def cerrar(self):
        with self.lock:
            self.cerrado = True
            self._actualizar()

    def _actualizar(self):
        if not self.permitido:
            return
        if self.cerrado or self.pausado or not self.elegido:
            if self.sesion:
                self.sesion.set()
            self.sesion = self.pose = self._audio = None
            self.estado = "normal"
            proceso, self.proceso = self.proceso, None
            if proceso and proceso.poll() is None:
                # No esperar a la siguiente pose, ni al arranque de PyTorch.
                proceso.kill()
                try:
                    proceso.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    # El hilo del productor espera la salida sin bloquear la vigilancia de juegos.
                    print("[OpenANI] El proceso está tardando en salir.")
        elif not self.sesion:
            self.estado = "cargando"
            self.sesion = threading.Event()
            threading.Thread(target=self._ejecutar, args=(self.sesion,),
                             name="movimiento-openani", daemon=True).start()

    def audio(self, pcm):
        """PCM16 mono de la voz de Sora, o bytes vacíos al interrumpirla."""
        with self.lock:
            if self.estado == "activo":
                self._audio = pcm

    def _ejecutar(self, sesion):
        try:
            huesos, _ = humanoide(self.avatar)
            _comprobar_peso(self.carpeta)
            with tempfile.TemporaryDirectory(prefix="sora-ani-") as tmp:
                with self.lock:
                    if sesion.is_set():
                        return
                    proceso = self.proceso = _abrir(self.carpeta, self.avatar, tmp)
                with proceso:
                    try:
                        enviar(proceso, type="init", version=1, bones=huesos)
                        listo = recibir(proceso, 60)
                        if listo.get("type") != "ready" or not listo.get("speech_audio"):
                            raise ValueError("Protocolo incompatible")
                        self._animar(sesion, proceso, huesos, Path(tmp))
                    finally:
                        if proceso.poll() is None:
                            proceso.kill()
        except Exception as error:
            with self.lock:
                if self.sesion is sesion:
                    self.proceso = self.sesion = self.pose = self._audio = None
                    self.estado = "error"
                    self.elegido = False
                    print(f"[OpenANI] {type(error).__name__}. Continúo con el movimiento normal.")

    def _animar(self, sesion, proceso, huesos, tmp):
        inicio = time.monotonic()
        while not sesion.is_set():
            t = time.monotonic()
            ms = round((t-inicio)*1000)
            with self.lock:
                if self.sesion is not sesion:
                    return
                pcm, self._audio = self._audio, None
            if pcm:
                ruta = tmp/f"openani-speech-{ms}.wav"
                with wave.open(str(ruta), "wb") as wav:
                    wav.setparams((1, 2, 16000, 0, "NONE", ""))
                    wav.writeframes(pcm)
                enviar(proceso, type="speech", start_ms=ms, wav_path=str(ruta))
            elif pcm is not None:
                enviar(proceso, type="speech_clear")
            enviar(proceso, type="sample", time_ms=ms,
                   state=dict(pose="Front", activity="Idle", reaction="Neutral",
                              motion_preset="calm", contact=None))
            pose = recibir(proceso, 2)
            validar(pose, ms, huesos)
            with self.lock:
                if self.sesion is not sesion:
                    return
                self.pose = pose["rotations"]
                self.estado = "activo"
            sesion.wait(max(0, t+1/30-time.monotonic()))
