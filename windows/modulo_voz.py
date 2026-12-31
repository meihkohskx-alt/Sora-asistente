# -*- coding: utf-8 -*-
"""Voz expresiva de Sora con Gemini TTS: cada frase se actúa según su ánimo.

Devuelve None si no puede (sin clave, sin cuota, sin internet) y sora.py usa entonces Edge TTS.
.env:  SORA_VOZ_MOTOR=auto|edge   SORA_VOZ_GEMINI=Despina (o Gacrux, Sulafat... o un id voice_...)
       SORA_VOZ_MODELO=gemini-3.8-flash-lite-tts (o gemini-3.8-flash-tts: más actuada y más lenta)
"""
import base64
import datetime
import os
import random
import re
import time
from zoneinfo import ZoneInfo

import requests

import modulo_animo
import modulo_cerebro

MOTOR = os.getenv("SORA_VOZ_MOTOR", "auto").strip().lower()
VOZ = os.getenv("SORA_VOZ_GEMINI", "Despina").strip()
MODELO = os.getenv("SORA_VOZ_MODELO", "gemini-3.8-flash-lite-tts").strip()
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
_BASE = "snobbish old-fashioned aristocratic young woman, Latin American Spanish, ceremonious diction, lively, "
_bloqueado_hasta = 0.0

# ánimo -> (cómo actuar, sonido opcional al empezar)
ESTILOS = {
    "altiva": ("slow, amused, teasing, dry sarcasm, a hint of a smirk", "<chuckle>"),
    "encantada": ("delighted, bright, laughing easily", "<giggle>"),
    "curiosa": ("curious, leaning in, gossiping, rising intonation", ""),
    "aburrida": ("bored, theatrical, drawn-out words", "<sigh>"),
    "soñolienta": ("sleepy, languid, slightly grumpy, soft", "<yawn>"),
    "sonrojada": ("shy, flustered, quiet and hesitant", "<breath>"),
    "sorprendida": ("surprised, quick, wide-eyed", "<gasp>"),
    "celosa": ("cold, overly polite, controlled", ""),
    "guantes": ("very calm, low, icy, deliberate, no humor", ""),
    "apenada": ("subdued, hurt but hiding it", "<sigh>"),
    "atenta": ("warm, gentle, caring, unhurried", ""),
}


def peticion(texto, estado):
    estilo, sonido = ESTILOS.get(estado, ESTILOS["altiva"])
    if sonido and random.random() < 0.3:          # de vez en cuando, para que no sea un tic
        texto = f"{sonido} {texto}"
    voz = {"voice": VOZ} if VOZ.startswith("voice") else {"prebuiltVoiceConfig": {"voiceName": VOZ}}
    return {"contents": [{"role": "user", "parts": [{"text": texto, "speechMetadata": {"style": _BASE + estilo}}]}],
            "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": voz}}}


def _espera_429(cuerpo):
    """(segundos a esperar, motivo). La cuota diaria se renueva a medianoche del Pacífico."""
    if "PerDay" in cuerpo or "per_day" in cuerpo:
        ahora = datetime.datetime.now(ZoneInfo("America/Los_Angeles"))
        manana = datetime.datetime.combine(ahora.date() + datetime.timedelta(days=1),
                                           datetime.time(), ahora.tzinfo)
        return manana.timestamp() - ahora.timestamp(), "cuota diaria agotada"
    m = re.search(r'"retryDelay":\s*"(\d+(?:\.\d+)?)s"', cuerpo)
    return (float(m[1]) + 1 if m else 60), "límite por minuto"


def generar(texto, ruta):
    """Escribe un WAV en `ruta`. True si lo logró."""
    global _bloqueado_hasta
    clave = modulo_cerebro.KEYS.get("gemini")
    if MOTOR == "edge" or not clave or time.time() < _bloqueado_hasta:
        return False
    inicio = time.monotonic()
    try:
        r = requests.post(URL.format(MODELO), headers={"x-goog-api-key": clave},
                          json=peticion(texto, modulo_animo.estado()), timeout=(4, 20))
        if r.status_code == 200:
            audio = base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
            with open(ruta, "wb") as f:
                f.write(audio)
            print(f"[Voz] Gemini • {VOZ} • {time.monotonic() - inicio:.2f} s")
            return True
        if r.status_code == 429:
            espera, motivo = _espera_429(r.text)
            _bloqueado_hasta = time.time() + espera
            hasta = time.strftime("%d/%m a las %H:%M", time.localtime(_bloqueado_hasta))
            print(f"[Voz] Gemini: {motivo}; uso Edge hasta el {hasta}.")
        elif r.status_code < 500:
            _bloqueado_hasta = float("inf")
            print(f"[Voz] Gemini rechazó la petición (HTTP {r.status_code}): {r.text[:200]}. Uso Edge.")
        else:
            _bloqueado_hasta = time.time() + 30
    except (requests.RequestException, OSError, ValueError, KeyError, IndexError) as e:
        _bloqueado_hasta = time.time() + 60
        print(f"[Voz] Gemini falló ({type(e).__name__}); uso Edge durante 1 minuto.")
    return False
