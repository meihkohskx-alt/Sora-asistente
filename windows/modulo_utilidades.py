"""Consultas de compatibilidad y utilidades con órdenes explícitas."""
import re
import subprocess
import time
import requests

from modulo_agente import activo
from modulo_acompanante import archivo
from modulo_memoria import sensible
from sora_comun import normalizar

# Cada grupo se expresa respecto a una unidad base.
GRUPOS = (
    {"km":1000, "m":1, "cm":.01, "mm":.001, "mi":1609.344, "ft":.3048, "in":.0254},
    {"kg":1000, "g":1, "mg":.001, "lb":453.59237, "oz":28.349523125},
    {"l":1, "ml":.001, "gal":3.785411784},
    {"h":3600, "min":60, "s":1},
    {"km/h":1, "m/s":3.6, "mph":1.609344},
)
ALIAS = dict(zip("kilometro metro centimetro milimetro milla pie pulgada kilogramo kilo gramo libra litro hora minuto segundo".split(),
                 "km m cm mm mi ft in kg kg g lb l h min s".split()))
ALIAS.update({"pies":"ft","peso":"mxn","dolares":"usd","dolar":"usd","euro":"eur","yen":"jpy","yenes":"jpy","celsius":"c","fahrenheit":"f"})
MONEDAS = set("usd mxn eur cad jpy gbp brl aud chf krw cny inr sek nok dkk pln nzd hkd try idr zar sgd php".split())


def unidad(u):
    u = normalizar(u).strip("°")
    return ALIAS.get(u, ALIAS.get(u.removesuffix("s"), u))


def consulta(url, **params):
    r = requests.get(url, params=params, timeout=(3,6))
    r.raise_for_status()
    return r.json()


def convertir(numero, origen, destino):
    x = float(numero.replace(",","."))
    a,b = unidad(origen), unidad(destino)
    fecha = ""
    if {a,b} <= MONEDAS:
        y = x
        if a != b:
            datos = consulta("https://api.frankfurter.dev/v1/latest", base=a.upper(), symbols=b.upper())
            fecha = f" según Frankfurter del {datos['date']}"
            y *= datos["rates"][b.upper()]
        b = b.upper()
    elif {a,b} <= {"c","f","k"}:
        c = {"c":x,"f":(x-32)/1.8,"k":x-273.15}[a]
        y = {"c":c,"f":c*1.8+32,"k":c+273.15}[b]
        b = b.upper()
    else:
        grupo = next((g for g in GRUPOS if a in g and b in g),None)
        if not grupo:
            return "Esas unidades son incompatibles o no están disponibles."
        y = x*grupo[a]/grupo[b]
    return f"{y:.9g} {b}{fecha}."


def proton(juego):
    if re.fullmatch(r"[0-9]{1,10}", juego):
        app = int(juego)
    else:
        datos = consulta("https://store.steampowered.com/api/storesearch/", term=juego, l="english", cc="MX")
        ids = {int(i["id"]) for i in datos["items"] if i["type"]=="app" and normalizar(i["name"])==normalizar(juego)}
        if len(ids)!=1:
            return "No identifiqué el juego con certeza. Prueba con el número de aplicación de Steam."
        app = ids.pop()
    try:
        datos = consulta(f"https://www.protondb.com/api/v1/reports/summaries/{app}.json")
    except requests.HTTPError as exc:
        if exc.response.status_code == 404:
            return "ProtonDB no tiene un informe para este juego."
        raise
    niveles = {"native":"tiene versión nativa", "platinum":"suele funcionar sin ajustes",
               "gold":"suele funcionar con ajustes", "silver":"funciona con problemas",
               "bronze":"presenta problemas importantes", "borked":"no suele funcionar"}
    nivel = datos["tier"]
    if nivel not in niveles:
        return "ProtonDB no ofrece una clasificación concluyente."
    return f"Según ProtonDB, {juego} {niveles[nivel]} en Linux. Nivel {nivel}, con {datos['total']} informes. https://www.protondb.com/app/{app}"


def velocidad():
    tam = 5_000_000
    inicio = time.monotonic()
    with requests.get("https://speed.cloudflare.com/__down", params={"bytes":tam},
                      stream=True, timeout=(4,6)) as r:
        r.raise_for_status()
        recibidos = 0
        for bloque in r.iter_content(65536):
            recibidos += len(bloque)
            if recibidos > tam or time.monotonic()-inicio > 25:
                raise ValueError
    if recibidos != tam:
        raise ValueError
    return f"Descarga aproximada desde Cloudflare de {8*tam/1e6/(time.monotonic()-inicio):.1f} megabits por segundo."


def orden(cmd):
    for patron, op in (
        (r"(?:genera|crea) (?:un )?(?:c[oó]digo )?qr (?:para |de )?(.+)", "qr"),
        (r"(?:haz (?:una |la )?)?(?:prueba|test) de velocidad(?: de internet)?", "velocidad"),
        (r"(?:funciona|corre) (.{1,100}) en linux", "proton"),
        (r"(.{1,100}) (?:funciona|corre) en linux", "proton"),
        (r"(?:convierte |cu[aá]nto son |cu[aá]ntos son )?(-?\d{1,15}(?:[.,]\d+)?)\s*([a-záéíóú°/]+) (?:a|en) ([a-záéíóú°/]+)", "convertir"),
    ):
        frase = cmd.strip() if op=="qr" else cmd.strip(" ¿?¡!.")
        m = re.fullmatch(patron, frase, re.I)
        if m:
            return "utilidad", {"op":op, "args":m.groups()}


def control(p):
    op = p["op"]
    if op == "convertir":
        return "MONEDAS" if unidad(p["args"][1]) in MONEDAS else "UNIDADES"
    return {"qr":"QR", "proton":"PROTONDB", "velocidad":"VELOCIDAD"}[op]


def habilitada(p):
    return activo(control(p))


def ejecutar(p, hablar, ctx):
    op, args = p["op"], p["args"]
    if not habilitada(p) or sensible(" ".join(args)):
        hablar("La utilidad está desactivada o hay datos sensibles.")
        return False
    try:
        if op=="qr":
            ruta = archivo("qr", args[0])
            if ctx.get("mostrar"):
                ctx["mostrar"](ruta)
            hablar("Guardé el código QR en la carpeta local de Sora.")
        else:
            hablar({"velocidad":velocidad, "proton":proton, "convertir":convertir}[op](*args))
        return True
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        hablar("No pude verificar el resultado. Comprueba la conexión o la disponibilidad de la herramienta.")
        return False


HABILIDADES = {"utilidad":dict(desc="Utilidades por petición directa",params={},fn=ejecutar,
    confirmar=lambda p: "¿Descargo 5 MB de Cloudflare para medir la velocidad?" if p["op"]=="velocidad" and habilitada(p) else None)}
