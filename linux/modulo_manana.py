"""Resumen solicitado o al iniciar Sora una vez al día, si se configura."""
import datetime
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import requests

import modulo_calendario
import modulo_google
import modulo_productividad
from modulo_agente import activo, modulo_activo

MARCA = Path.home() / ".local/state/sora/ultimo-resumen"


def clima():
    latitud = float(os.getenv("SORA_LATITUD", "20.97"))
    longitud = float(os.getenv("SORA_LONGITUD", "-89.62"))
    respuesta = requests.get("https://api.open-meteo.com/v1/forecast", params={
        "latitude":latitud, "longitude":longitud, "timezone":"auto", "forecast_days":1,
        "daily":"temperature_2m_max,temperature_2m_min,precipitation_probability_max"}, timeout=7)
    respuesta.raise_for_status()
    d = respuesta.json()["daily"]
    return (f"Hoy, entre {round(d['temperature_2m_min'][0])} y {round(d['temperature_2m_max'][0])} grados. "
            f"Probabilidad de lluvia del {d['precipitation_probability_max'][0]} por ciento.")


def noticias():
    respuesta = requests.get("https://news.google.com/rss?hl=es-419&gl=MX&ceid=MX:es-419", timeout=7)
    respuesta.raise_for_status()
    titulos = [t.text[:180] for t in ET.fromstring(respuesta.content).findall("./channel/item/title")[:3] if t.text]
    return "Titulares de México. " + ". ".join(titulos) if titulos else "No encontré titulares."


def resumen(p, hablar, ctx):
    if not activo("RESUMEN"):
        hablar("El resumen está desactivado.")
        return False
    fuentes = (("el clima", clima, None), ("la agenda", modulo_calendario._consultar, "calendario"),
               ("los correos", modulo_productividad._correo_resumen, "productividad"),
               ("las noticias", noticias, None))
    for nombre, consulta, grupo in fuentes:
        if not activo("RESUMEN"):
            return False
        if not modulo_activo(grupo):
            continue
        try:
            if grupo is None:
                hablar(consulta())
            elif os.path.isfile(modulo_google.TOKEN):
                consulta({"cantidad":3}, hablar, dict(ctx, sin_autorizar=True))
            else:
                hablar(f"Para consultar {nombre} falta vincular Google.")
        except Exception:
            hablar(f"Hoy no pude consultar {nombre}.")
    return True


def al_iniciar(hablar, ctx):
    if not activo("RESUMEN") or os.getenv("SORA_RESUMEN_INICIO") != "1":
        return
    ahora = datetime.datetime.now()
    if not 6 <= ahora.hour < 12:
        return
    hoy = ahora.date().isoformat()
    try:
        if MARCA.exists() and MARCA.read_text() == hoy:
            return
        MARCA.parent.mkdir(parents=True, exist_ok=True)
        MARCA.write_text(hoy)
        resumen({}, hablar, ctx)
    except OSError:
        print("[Resumen] No pude registrar el inicio.")


HABILIDADES = {"resumen_matutino":{"desc":"Resumen de hoy con clima, agenda, correos sin leer y noticias.", "fn":resumen}}
