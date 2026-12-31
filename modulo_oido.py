"""Procesamiento local de audio mono PCM16 a 16 kHz."""
import json
import os
import subprocess
import sys
import threading
from functools import lru_cache
from pathlib import Path

import sora_comun

MODELOS = Path(sys.prefix) / "share/sora"
PERFIL = Path.home() / ".local/share/sora/voz.json"
_avisos = set()


def activo(nombre, defecto=True):
    return os.getenv("SORA_" + nombre, "1" if defecto else "0").strip().lower() in ("1", "true", "si", "sí", "on")


def aviso(mensaje):
    if mensaje not in _avisos:
        _avisos.add(mensaje)
        print("[Oído]", mensaje)


@lru_cache(maxsize=1)
def silero():
    import onnxruntime as ort
    ort.disable_telemetry_events()
    opciones = ort.SessionOptions()
    opciones.intra_op_num_threads = opciones.inter_op_num_threads = 1
    return ort.InferenceSession(str(MODELOS / "silero_vad.onnx"), opciones,
                                providers=["CPUExecutionProvider"])


def hay_voz(pcm, minimo=4):
    import numpy as np
    modelo = silero()
    muestras = np.frombuffer(pcm, dtype="<i2").astype(np.float32) / 32768
    muestras = np.pad(muestras, (64, -len(muestras) % 512))
    estado = np.zeros((2, 1, 128), dtype=np.float32)
    frecuencia = np.array(16000, dtype=np.int64)
    consecutivos = 0
    for i in range(0, len(muestras)-64, 512):
        salida, estado = modelo.run(None, {"input": muestras[None, i:i+576],
                                           "state": estado, "sr": frecuencia})
        consecutivos = consecutivos + 1 if salida.item() >= .5 else 0
        if consecutivos >= minimo:
            return True
    return False


@lru_cache(maxsize=1)
def modelo_es():
    import vosk
    vosk.SetLogLevel(-1)
    return vosk.Model(str(MODELOS / "vosk-model-small-es-0.42"))


@lru_cache(maxsize=1)
def modelo_voz():
    import vosk
    return vosk.SpkModel(str(MODELOS / "vosk-model-spk-0.4"))


def local(pcm, locutor=False, despertar=False):
    import vosk
    if despertar:
        # Dar alternativas al decodificador evita forzar todos los sonidos a un nombre.
        palabras = ["sora", "sara", "soda", "tora", "flora", "enciende", "la",
                    "luz", "es", "ya", "horaria", "dime", "abre", "calculadora",
                    "hola", "oye", "hora", "ahora", "[unk]"]
        lector = vosk.KaldiRecognizer(modelo_es(), 16000, json.dumps(palabras))
    else:
        lector = vosk.KaldiRecognizer(modelo_es(), 16000)
    if locutor:
        lector.SetSpkModel(modelo_voz())
    lector.AcceptWaveform(pcm)
    return json.loads(lector.FinalResult())


def vector(datos):
    import numpy as np
    v = np.asarray(datos.get("spk", []), dtype=float)
    if v.shape != (128,) or not np.isfinite(v).all() or not np.linalg.norm(v):
        raise ValueError("Muestra insuficiente")
    return v / np.linalg.norm(v)


def coincide(datos):
    if "spk" not in datos:
        return False
    archivo = PERFIL
    if "SORA_RECONOCER_VOZ" not in os.environ and activo("RECONOCER_MEI", False) and not archivo.exists():
        archivo = archivo.with_name("voz-mei.json")
    perfil = json.loads(archivo.read_text())
    umbral = float(os.getenv("SORA_UMBRAL_VOZ", "0.55"))
    return float(vector(datos) @ vector(perfil)) >= max(0., min(1., umbral))


def permitir(audio, dormida):
    despertar = dormida and activo("ACTIVACION_LOCAL", False)
    verificar = activo("RECONOCER_VOZ", activo("RECONOCER_MEI", False))
    if not (activo("VAD") or despertar or verificar):
        return True
    try:
        pcm = audio.get_raw_data(convert_rate=16000, convert_width=2)
    except Exception:
        aviso("No pude convertir el audio.")
        return not (despertar or verificar)
    if activo("VAD"):
        try:
            if not hay_voz(pcm):
                return False
        except Exception:
            aviso("Silero no disponible. Mantengo el filtro de duración.")
    if despertar or verificar:
        try:
            datos = local(pcm, verificar, despertar)
            if despertar and not llamada(datos["text"]):
                return False
            if verificar and not coincide(datos):
                return False
        except Exception:
            aviso("Revisa Vosk y el perfil de voz. No enviaré el audio a la nube.")
            return False
    return True


def llamada(texto):
    return sora_comun.detectar_nombre(texto)[0]


def registrar():
    import numpy as np
    import speech_recognition as sr
    lector = sr.Recognizer()
    muestras = []
    for frase in ("Sora, dime qué tiempo hará mañana por la tarde.",
                  "Me gustaría escuchar un resumen de las noticias de hoy.",
                  "Por favor, recuérdame que revise mis tareas cuando vuelva."):
        input(f"Pulsa Intro y lee en voz alta «{frase}» ")
        with sr.Microphone() as fuente:
            audio = lector.listen(fuente, timeout=8, phrase_time_limit=10)
        datos = local(audio.get_raw_data(convert_rate=16000, convert_width=2), True)
        muestras.append(vector(datos))
    PERFIL.parent.mkdir(parents=True, exist_ok=True)
    import tempfile
    with tempfile.NamedTemporaryFile(mode="w", dir=PERFIL.parent, delete=False) as archivo:
        json.dump({"spk": np.mean(muestras, axis=0).tolist()}, archivo)
    os.replace(archivo.name, PERFIL)
    print("Perfil guardado en", PERFIL)


if __name__ == "__main__" and sys.argv[1:] == ["registrar"]:
    try:
        registrar()
    except Exception as error:
        print("No se guardó el perfil. Comprueba el micrófono y repite frases completas.", type(error).__name__)
        sys.exit(1)


def microfono_silenciado():
    """Consulta WirePlumber sin cambiar el estado del dispositivo."""
    try:
        estado = subprocess.run(["wpctl","get-volume","@DEFAULT_AUDIO_SOURCE@"],
                                capture_output=True, text=True, timeout=1, check=True)
        return "[MUTED]" in estado.stdout
    except (OSError, subprocess.SubprocessError):
        return None


def fuente_aec():
    """Solo acepta el par predeterminado de un mismo module-echo-cancel."""
    def pactl(*args):
        return subprocess.check_output(["pactl", *args], timeout=1,
                                       stderr=subprocess.DEVNULL, text=True).strip()

    entrada = pactl("get-default-source")
    salida = pactl("get-default-sink")
    for modulo in json.loads(pactl("-f", "json", "list", "modules")):
        if modulo["name"] != "module-echo-cancel":
            continue
        import shlex
        opciones = dict(arg.split("=", 1) for arg in shlex.split(modulo["argument"]) if "=" in arg)
        if (opciones.get("source_name") == entrada and opciones.get("sink_name") == salida
                and opciones.get("aec_method", "webrtc") == "webrtc"
                and os.getenv("PULSE_SINK", salida) == salida):
            return entrada
    return None


def monitor(panel, cancelar, fin):
    """Detecta habla sobre la reproducción. Nunca transcribe este canal."""
    import select
    proceso = None
    try:
        fuente = fuente_aec()
        if not fuente or fin.is_set():
            return
        proceso = subprocess.Popen(["parec", "--device=" + fuente, "--raw", "--format=s16le",
                                    "--rate=16000", "--channels=1", "--latency-msec=40"],
                                   stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        bloque = bytearray()
        while not fin.is_set() and panel.microfono_activo:
            if not select.select([proceso.stdout], [], [], .1)[0]:
                continue
            datos = os.read(proceso.stdout.fileno(), 4096)
            if not datos:
                break
            bloque.extend(datos)
            if len(bloque) >= 16384:
                if hay_voz(bloque, minimo=8):
                    cancelar.set()
                    break
                del bloque[:8192]
    except Exception:
        aviso("Interrupción no disponible. Mantengo la escucha por turnos.")
    finally:
        if proceso is not None:
            proceso.terminate()
            proceso.wait()
            proceso.stdout.close()


def iniciar_monitor(panel, cancelar, fin):
    if activo("INTERRUMPIR") and panel.microfono_activo and activo("VAD"):
        threading.Thread(target=monitor, args=(panel, cancelar, fin), daemon=True).start()
