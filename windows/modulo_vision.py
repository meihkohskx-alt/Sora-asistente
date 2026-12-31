# -*- coding: utf-8 -*-
"""Captura del monitor principal con selección de área opcional."""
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
    from win32com.shell import shell
    return shell.SHGetFolderPath(0, 16, None, 0)


def _grim(ruta, area=None):
    from PIL import ImageGrab
    captura = ImageGrab.grab()
    if area:
        import cv2
        import numpy as np
        titulo = "Sora - selecciona un area y pulsa Enter"
        try:
            x, y, w, h = cv2.selectROI(titulo, cv2.cvtColor(np.array(captura), cv2.COLOR_RGB2BGR))
        finally:
            cv2.destroyWindow(titulo)
        if not w or not h:
            return False
        captura = captura.crop((x, y, x+w, y+h))
    captura.save(ruta)
    return True


def _describir_pantalla(p, hablar, ctx):
    client = ctx.get("gemini_client")
    if not PIL_DISPONIBLE:
        hablar("Señor, necesito la librería Pillow para poder procesar mis ojos.")
        return
    if not client:
        hablar("Señor, mi conexión visual con Gemini está interrumpida. Revise su GEMINI_API_KEY.")
        return

    pregunta = a_texto(p.get("pregunta"))
    hablar("Observando la pantalla, un segundo...")
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as archivo:
        temp = archivo.name
    try:
        if not _grim(temp) or not os.path.exists(temp):
            hablar("Señor, no pude acceder a su pantalla.")
            return
        with Image.open(temp) as imagen:
            captura = imagen.copy()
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
    area = p.get("area") in (True, "true", "True", "si", "sí")
    try:
        nombre = f"Captura_Sora_{datetime.now().strftime('%Y%m%d_%H%M%S')}.png"
        ruta = os.path.join(obtener_ruta_escritorio(), nombre)
        if _grim(ruta, area):
            hablar("Hecho, señor. He guardado la captura en su escritorio.")
            return os.path.isfile(ruta)
        else:
            hablar("Señor, tuve un problema al guardar la captura.")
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
