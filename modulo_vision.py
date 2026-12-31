# -*- coding: utf-8 -*-
"""Visión: describir lo que hay en pantalla (Gemini) y tomar capturas (grim).

Mejoras:
  * Modelo de Gemini actual (gemini-1.5-flash ya no existe) tomado de modulo_cerebro.
  * Captura solo el monitor enfocado (grim sin -o junta TODOS los monitores en una imagen enorme).
  * Se puede preguntar algo concreto sobre la pantalla ("¿qué error sale ahí?").
  * Capturas con selección de área (grim + slurp).
"""
import os
import shutil
import subprocess
import tempfile
from datetime import datetime

from sora_comun import a_texto, monitor_enfocado
import modulo_cerebro

try:
    from PIL import Image
    PIL_DISPONIBLE = True
except ImportError:
    PIL_DISPONIBLE = False


def obtener_ruta_escritorio():
    """Carpeta del escritorio (respeta el nombre localizado si existe)."""
    if shutil.which("xdg-user-dir"):
        r = subprocess.run(["xdg-user-dir", "DESKTOP"], capture_output=True, text=True)
        ruta = r.stdout.strip()
        if r.returncode == 0 and ruta and os.path.isdir(ruta) and ruta != os.path.expanduser("~"):
            return ruta
    home = os.path.expanduser("~")
    for nombre in ("Desktop", "Escritorio"):
        if os.path.isdir(os.path.join(home, nombre)):
            return os.path.join(home, nombre)
    ruta = os.path.join(home, "Desktop")
    os.makedirs(ruta, exist_ok=True)
    return ruta


def _grim(ruta, area=None):
    argv = ["grim"]
    if area:
        argv += ["-g", area]
    else:
        mon = monitor_enfocado()
        if mon and mon.get("name"):
            argv += ["-o", mon["name"]]
    argv.append(ruta)
    return subprocess.run(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0


def _describir_pantalla(p, hablar, ctx):
    client = ctx.get("gemini_client")
    if not PIL_DISPONIBLE:
        hablar("Señor, necesito la librería Pillow para poder procesar mis ojos.")
        return
    if not shutil.which("grim"):
        hablar("Señor, necesito el programa grim instalado para capturar la pantalla en Wayland.")
        return
    if not client:
        hablar("Señor, mi conexión visual con Gemini está interrumpida. Revise su GEMINI_API_KEY.")
        return

    pregunta = a_texto(p.get("pregunta"))
    hablar("Observando la pantalla, un segundo...")
    temp = os.path.join(tempfile.gettempdir(), "sora_vision_tmp.png")
    try:
        if not _grim(temp) or not os.path.exists(temp):
            hablar("Señor, no pude acceder a su pantalla con grim.")
            return
        captura = Image.open(temp)
        captura.thumbnail((1280, 1280))
        instruccion = ("Eres Sora, asistente personal por voz. Respondes en español, de forma breve (máximo 4 oraciones), "
                       "sin markdown ni listas, para ser leído en voz alta. ")
        instruccion += (f"Mira esta captura de pantalla de la computadora del señor y responde: {pregunta}" if pregunta
                        else "Describe de forma breve y útil lo que ves en esta captura de pantalla.")
        respuesta = client.models.generate_content(model=modulo_cerebro.GEMINI_MODEL,
                                                   contents=[instruccion, captura])
        texto = (respuesta.text or "").strip()
        hablar(texto if texto else "Señor, no logré distinguir nada claro en la pantalla.")
    except Exception as e:
        print(f"[Error de Visión]: {e}")
        hablar("Lo siento señor, mi vista se nubló al procesar la imagen.")
    finally:
        try:
            os.remove(temp)
        except OSError:
            pass


def _captura_pantalla(p, hablar, ctx):
    if not shutil.which("grim"):
        hablar("Señor, no encontré el programa grim para realizar la captura.")
        return False
    area = None
    if p.get("area") in (True, "true", "True", "si", "sí"):
        if not shutil.which("slurp"):
            hablar("Señor, para elegir un área necesito slurp instalado.")
            return False
        hablar("Seleccione el área con el ratón, señor.")
        r = subprocess.run(["slurp"], capture_output=True, text=True)
        area = r.stdout.strip()
        if r.returncode != 0 or not area:
            hablar("Captura cancelada, señor.")
            return False
    try:
        nombre = f"Captura_Sora_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        ruta = os.path.join(obtener_ruta_escritorio(), nombre)
        if _grim(ruta, area):
            hablar("Hecho, señor. He guardado la captura en su escritorio.")
            return os.path.isfile(ruta)
        else:
            hablar("Señor, tuve un problema al ejecutar grim para la captura.")
    except Exception as e:
        print(f"[Error de Captura]: {e}")
        hablar("Tuve un inconveniente al guardar la captura, señor.")
    return False


HABILIDADES = {
    "describir_pantalla": {
        "desc": ("Mira la pantalla (visión por IA) y dice qué hay, o responde una pregunta sobre lo que se ve "
                 "('qué ves', 'mira esto', 'qué dice este error', 'lee lo que aparece')."),
        "params": {"pregunta": "(opcional) qué quiere saber de la pantalla; vacío = describirla"},
        "confirmar": '¿Capturo tu pantalla y envío la imagen a Gemini para describirla?', "fn": _describir_pantalla},
    "captura_pantalla": {
        "desc": "Guarda una captura de pantalla (screenshot) en el escritorio.",
        "params": {"area": "(opcional) true si quiere elegir una zona con el ratón"}, "confirmar": '¿Guardo una captura de pantalla en tu equipo?', "fn": _captura_pantalla},
}
