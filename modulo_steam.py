"""Catálogo de Steam y solicitudes al cliente local. Sin compras ni acceso a cookies."""
import os
import re
import shutil
import subprocess
from pathlib import Path

import requests

from modulo_utilidades import consulta
from sora_comun import entorno_limpio, lanzar, normalizar

_TIENDA = "https://store.steampowered.com/api/"
_BIBLIOTECA = "https://api.steampowered.com/IPlayerService/GetOwnedGames/v1/"


def _id(valor):
    return type(valor) is int and 0 < valor < 2**32


def buscar(titulo):
    """Cada AppID conserva su propia opción, incluso si comparte nombre con un paquete."""
    termino = normalizar(titulo)
    alias = re.sub(r"\b(vtuber|v tube) studio\b", "vtube studio", termino)
    encontrados = {}
    disponible = False
    for variante in dict.fromkeys((alias, termino)):
        try:
            datos = consulta(_TIENDA + "storesearch/", term=variante, l="spanish", cc="MX")
        except (requests.RequestException, ValueError):
            continue
        if not isinstance(datos, dict) or not isinstance(datos.get("items"), list):
            continue
        disponible = True
        for item in datos["items"]:
            if not isinstance(item, dict) or item.get("type") != "app" or not _id(item.get("id")):
                continue
            nombre = item.get("name")
            if not isinstance(nombre, str) or not nombre.strip():
                continue
            app = item["id"]
            encontrados[app] = dict(nombre=" ".join(nombre.split()), desc=f"Steam AppID {app}",
                                    fuentes={"steam": {"id": app}})
    if not disponible:
        raise ConnectionError("Steam no respondió")
    return sorted(encontrados.values(), key=lambda g: normalizar(g["nombre"]) not in (alias, termino))[:6]


def _cliente():
    if shutil.which("steam"):
        return ["steam"]
    if shutil.which("flatpak"):
        try:
            if subprocess.run(["flatpak", "info", "com.valvesoftware.Steam"], timeout=4,
                              env=entorno_limpio(), capture_output=True).returncode == 0:
                return ["flatpak", "run", "com.valvesoftware.Steam"]
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


class ErrorSteam(Exception):
    """Mensaje apto para el usuario, sin datos de la petición."""


def directorio(cliente):
    if not cliente:
        raise ErrorSteam("No encontré el cliente de Steam.")
    base = "~/.steam/steam" if cliente == ["steam"] else "~/.var/app/com.valvesoftware.Steam/.local/share/Steam"
    return Path(base).expanduser()


def _cuenta(cliente):
    try:
        usuarios = (directorio(cliente) / "config/loginusers.vdf").read_text()
    except (OSError, UnicodeError):
        raise ErrorSteam("No pude identificar la cuenta. Inicie sesión en Steam.") from None
    cuentas = re.findall(r'"([0-9]{17})"\s*\{([^{}]*)\}', usuarios)
    if len(cuentas) == 1:
        return cuentas[0][0]
    recientes = [uid for uid, datos in cuentas if re.search(r'"MostRecent"\s*"1"', datos, re.I)]
    if len(recientes) != 1:
        raise ErrorSteam("No pude distinguir la cuenta activa. Revise la sesión de Steam.")
    return recientes[0]


def _api(url, cuenta, **params):
    clave = os.getenv("STEAM_WEB_API_KEY", "").strip()
    if not clave:
        raise ErrorSteam("Falta configurar STEAM_WEB_API_KEY.")
    if cuenta is not None:
        params["steamid"] = cuenta
    try:
        r = requests.get(url, headers={"x-webapi-key": clave}, params=params,
                         timeout=(3, 8), allow_redirects=False)
        if r.status_code == 400 and "GetPlayerAchievements" in url:
            raise ErrorSteam("Steam no ofrece estadísticas de logros para ese juego en esta cuenta.")
        if r.status_code in (401, 403):
            raise ErrorSteam("Steam denegó la consulta. Revise la clave y la privacidad del perfil.")
        if r.status_code != 200:
            raise ErrorSteam(f"Steam no pudo completar la consulta (HTTP {r.status_code}).")
        datos = r.json()
    except (requests.RequestException, ValueError, OSError):
        raise ErrorSteam("No pude conectar con Steam o leer su respuesta.") from None
    if not isinstance(datos, dict):
        raise ErrorSteam("Steam devolvió una respuesta incompleta.")
    return datos


def _biblioteca(cuenta):
    datos = _api(_BIBLIOTECA, cuenta, include_played_free_games=1, include_appinfo=1).get("response")
    if not isinstance(datos, dict) or type(datos.get("game_count")) is not int:
        raise ErrorSteam("Steam no mostró la biblioteca. Revise la privacidad de los detalles de juegos.")
    juegos = datos.get("games", [])
    if (not isinstance(juegos, list) or datos["game_count"] != len(juegos)
            or any(not isinstance(j, dict) or not _id(j.get("appid")) for j in juegos)):
        raise ErrorSteam("La respuesta de la biblioteca está incompleta.")
    return juegos


def _licencia(app, cliente):
    try:
        juegos = _biblioteca(_cuenta(cliente))
    except ErrorSteam:
        return None
    return any(j["appid"] == app for j in juegos) if juegos else None


def solicitar(grupo, hablar):
    app = grupo["fuentes"]["steam"]["id"]
    nombre = grupo["nombre"]
    if not _id(app):
        hablar("La opción de Steam no es válida. Repita la búsqueda.")
        return False
    cliente = _cliente()
    if not cliente:
        hablar("No encontré el cliente de Steam. Instálelo e inicie sesión para continuar.")
        return False
    try:
        ficha = consulta(_TIENDA + "appdetails", appids=app, l="spanish", cc="MX")[str(app)]["data"]
        if ficha["steam_appid"] != app or normalizar(ficha["name"]) != normalizar(nombre):
            raise ValueError
        descriptores = ficha.get("content_descriptors", {}).get("ids", [])
        if int(ficha.get("required_age") or 0) >= 18 or 3 in descriptores:
            hablar("No puedo solicitar la descarga de este contenido para adultos.")
            return False
        if ficha["release_date"]["coming_soon"]:
            hablar(f"{nombre} aún no está disponible para descarga en Steam.")
            return False
        gratis = ficha["is_free"]
        if not isinstance(gratis, bool):
            raise ValueError
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        hablar("No pude verificar la ficha de Steam. Vuelva a buscar el título más tarde.")
        return False

    # Un complemento gratuito también puede requerir una licencia del título base.
    if ficha.get("type") == "dlc":
        base = str((ficha.get("fullgame") or {}).get("appid", ""))
        if not re.fullmatch(r"[1-9][0-9]{0,9}", base) or _licencia(int(base), cliente) is not True:
            hablar("No pude confirmar que tenga el título base de este complemento. Revíselo en Steam.")
            return False
    permiso = gratis or _licencia(app, cliente)
    if permiso is False and ficha.get("type") == "game":
        hablar(f"{nombre} no figura en la biblioteca consultada. Si no tiene otra licencia, "
               "deberá comprarlo usted en Steam. No realicé ninguna compra.")
        return False
    if not permiso:
        abierto = lanzar(cliente + ["steam://open/games"])
        hablar("No pude confirmar la licencia. " + ("Revise su biblioteca en Steam." if abierto else
                                                   "No pude abrir Steam. Revise su sesión."))
        return False
    if not lanzar(cliente + [f"steam://install/{app}"]):
        hablar("No pude abrir Steam para solicitar la instalación.")
        return False
    hablar(f"Envié a Steam la solicitud para instalar {nombre}. Confirme el diálogo si aparece "
           "y verifique el progreso en Descargas de Steam.")
    return True


def orden(frase):
    """Solo peticiones explícitas de lectura de la biblioteca personal."""
    texto = re.sub(r" (?:en|de) steam$", "", normalizar(frase).strip(" ¡!¿?.,"))
    patrones = {
        "cantidad": r"cuantos juegos tengo(?: en mi biblioteca)?",
        "recientes": r"(?:que juegos (?:he jugado|jugue) (?:recientemente|ultimamente|en las ultimas dos semanas)|mis juegos recientes)",
        "favorito": r"(?:cual es mi juego mas jugado|a que juego (?:le )?he jugado mas|mi juego mas jugado)",
        "recomendar": r"recomiendame (?:algo|un juego) de mi biblioteca",
        "horas": r"cuantas horas (?:llevo jugando|he jugado|tengo|llevo)(?: a| en)? (.+)",
        "logros": r"(?:que|cuantos) logros me faltan(?: (?:en|de|para) (.+))?",
    }
    for accion, patron in patrones.items():
        m = re.fullmatch(patron, texto)
        if m:
            return "steam_consulta", {"accion": accion, "juego": m[1] if m.groups() else ""}
    return None


def _tiempo(minutos):
    horas, resto = divmod(minutos, 60)
    return f"{horas} h {resto} min" if horas else f"{resto} min"


def _titulo(juego):
    return juego.get("name") or f"AppID {juego['appid']}"


def _resolver(juegos, nombre, cuenta, ctx):
    if nombre in ("", "este juego", "ese juego", "el", "este", "ese"):
        anterior = ctx.get("_ultimo_juego_steam")
        if not anterior or anterior[0] != cuenta:
            raise ErrorSteam("¿De qué juego de Steam quiere que consulte los datos?")
        nombre = str(anterior[1])
    def clave(valor):
        return re.sub(r"[^\w]", "", normalizar(valor))

    texto = clave(nombre)
    if not texto:
        raise ErrorSteam("Indique un nombre de juego o su AppID.")
    opciones = [j for j in juegos if str(j["appid"]) == nombre or clave(_titulo(j)) == texto]
    if not opciones:
        opciones = [j for j in juegos if texto in clave(_titulo(j))]
    if not opciones:
        raise ErrorSteam("No encontré ese título en la biblioteca visible de Steam.")
    if len(opciones) > 1:
        raise ErrorSteam("Hay varias coincidencias. Indique el título completo o el AppID. " +
                         ", ".join(f"{_titulo(j)} ({j['appid']})" for j in opciones[:5]))
    return opciones[0]


def _logros(cuenta, juego, ctx):
    datos = _api("https://api.steampowered.com/ISteamUserStats/GetPlayerAchievements/v1/",
                 cuenta, appid=juego["appid"], l="spanish").get("playerstats")
    lista = datos.get("achievements") if isinstance(datos, dict) and datos.get("success") else None
    if not isinstance(lista, list) or not lista:
        raise ErrorSteam("Steam no mostró logros para ese título. Puede que no tenga logros o sean privados.")
    if any(not isinstance(a, dict) or a.get("achieved") not in (0, 1) for a in lista):
        raise ErrorSteam("Steam devolvió datos de logros incompletos.")
    pendientes = [a.get("name") or a.get("apiname") or "Logro oculto" for a in lista if not a["achieved"]]
    titulo = _titulo(juego)
    if not pendientes:
        return f"Ya obtuvo los {len(lista)} logros de {titulo}."
    resumen = f"En {titulo} le faltan {len(pendientes)} de {len(lista)} logros."
    if len(pendientes) > 4 and ctx.get("mostrar"):
        ctx["mostrar"](resumen + "\n" + "\n".join(pendientes))
    return resumen + " " + ", ".join(pendientes[:4]) + "."


def _responder(accion, nombre, ctx):
    cuenta = _cuenta(_cliente())
    juegos = _biblioteca(cuenta)
    if accion == "cantidad":
        return f"Steam muestra {len(juegos)} títulos en su biblioteca, incluidos los gratuitos jugados."
    if not juegos:
        raise ErrorSteam("Steam no muestra juegos en esta biblioteca.")
    if accion == "recientes":
        recientes = sorted((j for j in juegos if type(j.get("playtime_2weeks")) is int and j["playtime_2weeks"] > 0),
                           key=lambda j: j.get("rtime_last_played", 0), reverse=True)
        if not recientes:
            return "Steam no registra partidas en las últimas dos semanas."
        filas = [f"{_titulo(j)} ({_tiempo(j['playtime_2weeks'])})" for j in recientes]
        if len(filas) > 5 and ctx.get("mostrar"):
            ctx["mostrar"]("\n".join(filas))
        return "En las últimas dos semanas jugó a " + ", ".join(filas[:5]) + "."
    if accion in ("horas", "favorito", "recomendar"):
        juegos = [j for j in juegos if type(j.get("playtime_forever")) is int and j["playtime_forever"] >= 0]
        if not juegos:
            raise ErrorSteam("Steam no mostró el tiempo de juego.")
    if accion == "favorito":
        juego = max(juegos, key=lambda j: j["playtime_forever"])
        if not juego["playtime_forever"]:
            return "Steam aún no registra tiempo de juego."
        respuesta = f"Su título más jugado es {_titulo(juego)}, con {_tiempo(juego['playtime_forever'])}."
    elif accion == "recomendar":
        candidatos = [j for j in juegos if not {3, 4, 5}.intersection(j.get("content_descriptorids") or [])]
        if not candidatos:
            raise ErrorSteam("No encontré una recomendación adecuada en su biblioteca.")
        juego = min(candidatos, key=lambda j: (j.get("playtime_2weeks", 0), j["playtime_forever"]))
        razon = "aún no registra tiempo de juego" if not juego["playtime_forever"] else (
            "no lo ha jugado en las últimas dos semanas" if not juego.get("playtime_2weeks")
            else "es de los que menos tiempo ha jugado últimamente")
        respuesta = f"Le recomiendo {_titulo(juego)} porque {razon}."
    elif accion in ("horas", "logros"):
        juego = _resolver(juegos, nombre, cuenta, ctx)
        respuesta = (_logros(cuenta, juego, ctx) if accion == "logros" else
                     f"En {_titulo(juego)} lleva {_tiempo(juego['playtime_forever'])}.")
    else:
        raise ErrorSteam("No reconocí la consulta de Steam.")
    ctx["_ultimo_juego_steam"] = (cuenta, juego["appid"])
    return respuesta


def consultar_biblioteca(p, hablar, ctx):
    if ctx.get("chat_telegram") or ctx.get("sin_autorizar"):
        return False
    try:
        hablar(_responder(p["accion"], normalizar(p.get("juego")), ctx))
    except ErrorSteam as exc:
        hablar(str(exc))
        return False
    return True


HABILIDADES = {
    "steam_consulta": {
        "desc": "Consulta explícita de la biblioteca personal de Steam, sin modificarla.",
        "params": {"accion": "cantidad | horas | recientes | logros | recomendar | favorito",
                   "juego": "título o AppID para horas y logros"},
        "fn": consultar_biblioteca,
    }
}
