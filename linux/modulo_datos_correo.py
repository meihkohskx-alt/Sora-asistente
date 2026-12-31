"""Consultas informativas del chat de Gmail. Sin acceso al catálogo de acciones."""
from datetime import datetime, timedelta
import os
import re
from zoneinfo import ZoneInfo

import requests

from sora_comun import normalizar

DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
MESES = "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split()
CLIMA = re.compile(r"\b(?:clima|tiempo (?:hace|hay)|pronostico (?:del tiempo|meteorologico)|llover\w*|lloviendo|llueve|"
                   r"lluvia|paraguas|temperatura|cuantos grados|nevar\w*|(?:hace|hara) (?:frio|calor)|(?:llevar|necesito|llevo|salgo con) (?:un |una )?(?:abrigo|chaqueta|sueter|chamarra))\b")
TEORIA = re.compile(r"\b(?:cambio climatico|clima (?:laboral|organizacional|tropical)|"
                    r"cpu|gpu|procesador|computadora|horno|corporal|fiebre|cocina|espacio|"
                    r"promedio anual|historia|diferencias?|diferencian|significa|definicion|"
                    r"escribe|poema|cancion|traduce|metafora|opinas|prefieres|te encanta|te agrada|"
                    r"clima de trabajo|clima social|clima politico|lluvia de (?:ideas|estrellas)|"
                    r"por que|como se (?:forma|produce|mide)|que es (?:el |la |un |una )?|te gusta)\b")
CIUDAD = re.compile(r"[a-záéíóúüñàèìòùçâêîôûäëïößãõ][a-záéíóúüñàèìòùçâêîôûäëïößãõ .'’\-]{1,59}",re.I)


UNIDAD = re.compile(r"^(?:segundos?|minutos?|horas?|formato)\b")


def _lugar(texto):
    for m in re.finditer(r"\b(?:en|para|de)\s+", texto, re.I):
        resto = re.split(r"[,?!¡¿;\n]", texto[m.end():], maxsplit=1)[0]
        ciudad = re.split(r"\s+(?:hoy|esta|ahora|mañana|pasado|el |por |a las |para |en |y |que |va |este )",
                          resto, maxsplit=1, flags=re.I)[0].strip(" .")
        if CIUDAD.fullmatch(ciudad) and not UNIDAD.match(normalizar(ciudad)) and not re.match(
                r"^(?:hoy|manana|pasado|ahi|aqui|mi|tu|la|el|esta|este|lluvia|tiempo|que|noche|dia|temperatura)\b",
                normalizar(ciudad)):
            return ciudad
    return ""


def detectar(texto, historial):
    f = normalizar(texto).strip(" .,!¡¿?")
    if TEORIA.search(f) or re.search(r"\b(?:tiempo (?:tarda|lleva|dura)|cuanto tiempo)\b", f):
        return ""
    if re.fullmatch(r"(?:dime |me dices |sabes )?(?:que dia (?:es|estamos)|que fecha es|a que fecha estamos|"
                    r"cual es la fecha|la fecha|fecha)(?: de)?(?: hoy)?", f):
        return "fecha"
    if re.search(r"\b(?:que hora (?:es|tienen)|que horas son|hora (?:actual )?(?:de|en))\b", f) and (
            _lugar(texto) or re.search(r"\bsegundos?\b", f)):
        return "hora"
    if re.search(r"\b(?:que tiempo (?:hace|hay|hara|tendremos)|como esta el tiempo|pronostico (?:de|para) (?:hoy|manana))\b", f):
        return "clima"
    if CLIMA.search(f) or re.fullmatch(r"(?:y |el |del |como esta el )?(?:tiempo|clima)(?: de hoy)?", f):
        return "clima"
    if historial and re.fullmatch(r"(?:y )?(?:manana|pasado manana|ahora|el (?:lunes|martes|miercoles|jueves|viernes|sabado|domingo)|en [a-z -]{2,45}|para manana|esta noche)", f):
        anterior = historial[-1]
        if f in ("y ahora", "ahora") and re.search(r"\b\d\d:\d\d:\d\d\b", anterior.get("respuesta", "")):
            return "hora"
        tema = detectar(anterior["pregunta"], [])
        if tema in ("clima","hora"):
            return tema
        if "probabilidad de lluvia" in anterior.get("respuesta",""):
            return "clima"
    return ""


def _get(url, **params):
    r = requests.get(url, params=params, timeout=5, allow_redirects=False)
    r.raise_for_status()
    return r.json()


def _fecha(d):
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month-1]} de {d.year}"


def _estado(codigo):
    if codigo == 0:
        return "cielo despejado"
    if codigo in (1, 2, 3):
        return ("cielo casi despejado", "cielo parcialmente nublado", "cielo cubierto")[codigo-1]
    if codigo in (45, 48):
        return "niebla"
    if 51 <= codigo <= 57:
        return "llovizna"
    if 61 <= codigo <= 67 or 80 <= codigo <= 82:
        return "lluvia"
    if 71 <= codigo <= 77 or codigo in (85, 86):
        return "nieve"
    if codigo >= 95:
        return "tormenta"
    return ""


def consultar(tipo, texto, historial, ahora, ciudad="", *, publico=False):
    if tipo == "fecha":
        return f"Hoy es {_fecha(ahora)}. Hasta una vampira necesita calendario."
    if tipo not in ("clima", "hora"):
        return ""
    if not (isinstance(ciudad, str) and CIUDAD.fullmatch(ciudad)
            and not UNIDAD.match(normalizar(ciudad)) and normalizar(ciudad) in normalizar(texto)):
        ciudad = _lugar(texto)
    f = normalizar(texto)
    segundos = re.search(r"\bsegundos?\b", f) or (
        historial and f.strip(" .¿?") in ("y ahora", "ahora")
        and re.search(r"\b\d\d:\d\d:\d\d\b", historial[-1].get("respuesta", "")))
    formato = "%H:%M:%S" if segundos else "%H:%M"
    if not ciudad and historial and re.match(r"^[¿¡ ]*(?:y |alli|ahi|manana|pasado manana|entonces|ahora)", f):
        for turno in reversed(historial):
            if detectar(turno["pregunta"], []) != tipo:
                continue
            ciudad = _lugar(turno["pregunta"])
            if ciudad:
                break
    try:
        if ciudad:
            resultados = _get("https://geocoding-api.open-meteo.com/v1/search",
                              name=ciudad, count=5, language="es").get("results", [])
            if not resultados:
                return "¿Me precisas la ciudad y el país? No encontré ese lugar en el mapa."
            # La localidad mejor clasificada por el geocodificador, salvo país o región explícitos.
            lugar = resultados[0]
            for resultado in resultados:
                regiones = (resultado.get("country"), resultado.get("admin1"))
                if any(region and re.search(r"\b"+re.escape(normalizar(region))+r"\b", f)
                       and normalizar(region) not in normalizar(ciudad) for region in regiones):
                    lugar = resultado
                    break
            zona = lugar["timezone"]
            nombre = ", ".join(filter(None, [lugar["name"], lugar.get("country")]))
            if tipo == "hora":
                local = ahora.astimezone(ZoneInfo(zona))
                return f"En {nombre} son las {local:{formato}} del {_fecha(local)}."
            lat, lon = lugar["latitude"], lugar["longitude"]
        else:
            if tipo == "hora":
                return f"Mi reloj marca las {ahora:{formato}}" + (" UTC." if publico else ".")
            if publico or re.search(r"\b(?:mi ciudad|donde estoy|mi ubicacion|mi zona)\b", f):
                return "¿En qué ciudad quieres que consulte el clima?"
            lat, lon = float(os.getenv("SORA_LATITUD", "20.97")), float(os.getenv("SORA_LONGITUD", "-89.62"))
            nombre, zona = "la zona configurada", "auto"
        datos = _get("https://api.open-meteo.com/v1/forecast", latitude=lat, longitude=lon,
                     timezone=zona, current="temperature_2m,weather_code",
                     daily="temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                     forecast_days=7)
        dias, actual = datos["daily"], datos["current"]
        base = datetime.fromisoformat(dias["time"][0])
        indice = 2 if "pasado manana" in f else int(bool(re.search(r"(?<!la )\bmanana\b",f)))
        for i, dia in enumerate(DIAS):
            if re.search(r"\b"+normalizar(dia)+r"\b", f):
                indice = (i-base.weekday()) % 7
                break
        if re.search(r"\b(?:ayer|semana pasada|mes que viene|proximo mes|ano pasado)\b", f):
            return "Mi pronóstico abarca los próximos siete días. ¿Qué día de esta semana te interesa?"
        lineas = [f"En {nombre}"]
        if not indice:
            estado = _estado(actual["weather_code"])
            lineas[0] += f" hay {actual['temperature_2m']:g} °C" + (f" y {estado}" if estado else "")
        if indice:
            lineas[0] = f"Este es mi pronóstico para {nombre}."
        else:
            lineas[0] += "."
        varios = re.search(r"\b(?:semana|proximos dias|estos dias|hoy y manana)\b", f)
        indices = range(2 if "hoy y manana" in f else 7) if varios else [indice]
        for i in indices:
            dia = base + timedelta(days=i)
            lluvia = dias["precipitation_probability_max"][i]
            dato = f"{DIAS[dia.weekday()].capitalize()} {dia.day}, de {dias['temperature_2m_min'][i]:g} a {dias['temperature_2m_max'][i]:g} °C"
            if lluvia is not None:
                dato += f", con {lluvia} % de probabilidad de lluvia"
            lineas.append(dato+".")
        if not varios and re.search(r"\b(?:abrigo|chaqueta|sueter|chamarra)\b", f):
            minima = dias["temperature_2m_min"][indice]
            lineas.append("Yo llevaría abrigo." if minima < 15 else "Yo elegiría una capa ligera.")
        if not varios and lluvia is not None and lluvia >= 50:
            lineas.append("Yo llevaría paraguas. El terciopelo mojado es una tragedia.")
        return ("\n" if varios else " ").join(lineas)
    except (requests.RequestException, KeyError, IndexError, ValueError, TypeError, OSError) as error:
        print("[Gmail] Consulta meteorológica u horaria fallida", type(error).__name__)
        if tipo == "hora":
            return "No pude comprobar la zona horaria de esa ciudad."
        return "No conseguí consultar el tiempo en este momento. Prefiero no inventarte el dato."
