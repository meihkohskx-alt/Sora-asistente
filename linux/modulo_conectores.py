"""Integraciones opcionales. Las dependencias pesadas se cargan bajo demanda."""
import asyncio
import io
import json
import os
from pathlib import Path
import re
import subprocess
import threading
import time
from functools import lru_cache

import modulo_luces as luces
import modulo_local as local
import modulo_telefono as telefono
from sora_comun import normalizar


class Configuracion(Exception):
    pass


def variable(nombre):
    clave = "SORA_" + nombre
    valor = os.getenv(clave)
    if not valor:
        raise Configuracion("Falta configurar " + clave)
    return valor


def ejecutar(*args):
    exe, env = local.programa(args[0])
    return subprocess.run([exe, *args[1:]], env=env, capture_output=True, text=True, timeout=90,
                          check=True).stdout.strip() or "Operación completada."


def ruta(valor):
    archivo = Path(valor).expanduser().resolve(strict=True)
    if not archivo.is_file():
        raise Configuracion("Indica un archivo.")
    return str(archivo)


@lru_cache(maxsize=1)
def modelo():
    from faster_whisper import WhisperModel
    return WhisperModel(os.getenv("SORA_WHISPER_MODELO", "base"), device="cpu", compute_type="int8")


def transcribir(audio):
    if local.PYTHON.is_file():
        return local.inferir("whisper", audio)
    if isinstance(audio, bytes):
        audio = io.BytesIO(audio)
    segmentos, _ = modelo().transcribe(audio, language="es", beam_size=1)
    return " ".join(s.text.strip() for s in segmentos).strip()


@lru_cache(maxsize=1)
def manga():
    from manga_ocr import MangaOcr
    return MangaOcr()


def consultar(servicio, defecto, endpoint, **params):
    import requests
    base = os.getenv("SORA_" + servicio + "_URL", defecto)
    url = base.rstrip("/") + endpoint
    respuesta = requests.get(url, params=params, timeout=12, allow_redirects=False)
    if (servicio == "SCREENPIPE" and respuesta.status_code in (401, 403)
            and base.rstrip("/") == "http://127.0.0.1:3030"):
        carpeta = local.RAIZ / "screenpipe/bin"
        env = local.entorno_limpio()
        env["LD_LIBRARY_PATH"] = str(local.USR/"lib")
        token = subprocess.run([carpeta/"screenpipe", "auth", "token"], capture_output=True,
                               text=True, timeout=6, env=env, check=True).stdout.strip()
        if not token or len(token.splitlines()) != 1:
            raise Configuracion("No pude obtener autorización local de Screenpipe.")
        respuesta = requests.get(url, params=params, timeout=12, allow_redirects=False,
                                 headers={"Authorization": "Bearer " + token})
    respuesta.raise_for_status()
    return respuesta.json()


def buscar_pantalla(consulta):
    base = "http://127.0.0.1:3030"
    datos = consultar("SCREENPIPE", base, "/search", q=consulta, limit=5)
    resultados = []
    for entrada in datos["data"]:
        contenido = entrada["content"]
        texto = contenido.get("text") or contenido.get("transcription") or ""
        if texto.strip():
            resultados.append(texto[:500])
    if resultados or os.getenv("SORA_SCREENPIPE_URL", base).rstrip("/") != base:
        return "\n".join(resultados) or "Sin coincidencias."

    # Algunos escritorios guardan imágenes sin índice de texto. No leer rutas ajenas al historial.
    recientes = consultar("SCREENPIPE", base, "/search", content_type="ocr", limit=5)
    carpeta = (Path.home() / ".screenpipe/data").resolve()
    for entrada in recientes["data"][:5]:
        contenido = entrada["content"]
        if contenido.get("text") or not contenido.get("file_path"):
            continue
        imagen = Path(contenido["file_path"]).resolve()
        if not (imagen.is_relative_to(carpeta) and imagen.suffix.lower() in (".jpg", ".png", ".jpeg")
                and imagen.is_file()):
            continue
        try:
            texto = procesar("tesseract", str(imagen))
        except (OSError, subprocess.SubprocessError):
            continue
        pos = normalizar(texto).find(normalizar(consulta))
        if pos >= 0:
            resultados.append(texto[max(0,pos-140):pos+320])
            break
    return "\n".join(resultados) or "Sin coincidencias en el índice ni en las cinco capturas recientes."


def actividad():
    def pedir(endpoint):
        return consultar("ACTIVITYWATCH", "http://127.0.0.1:5600", "/api/0/buckets/" + endpoint)
    from urllib.parse import quote
    eventos = []
    for nombre, datos in pedir("").items():
        if datos.get("type") == "currentwindow":
            eventos.extend(pedir(quote(nombre, safe="") + "/events?limit=5"))
    recientes = sorted(eventos, key=lambda e: e["timestamp"], reverse=True)[:5]
    return "\n".join(f"{e['data']['app']} · {e['data'].get('title', '')}" for e in recientes) or "Sin ventanas recientes."


def _nombre_actividad(app):
    nombre = normalizar(app)
    if nombre in ("kritan", "crita", "krita", "org.kde.krita", "krita.exe"):
        return "Krita"
    if re.fullmatch(r"python(?:[23](?:[.]\d+)?)?(?:[.]exe)?|piton|paiton", nombre):
        return "Python"
    return app


def _uso_python(app, titulo):
    programa = normalizar(app)
    if _nombre_actividad(app) == "Python" or "pycharm" in programa or programa in ("idle","thonny","spyder"):
        return True
    if re.search(r"code|codium|zed|sublime|vim|emacs|kate|kitty|alacritty|terminal|konsole|wezterm|foot|ghostty|jupyter",programa):
        return bool(re.search(r"[.](?:pyw?|ipynb)\b|\b(?:i?python[23]?|jupyter)\b", normalizar(titulo)))
    return False


def tiempo_aplicaciones(valor):
    """Tiempo de ventana en primer plano. No presupone que el usuario estuviese presente."""
    from collections import defaultdict
    from datetime import datetime, timedelta, timezone
    from urllib.parse import quote
    dia, _, filtro = valor.partition(" ")
    filtros = [_nombre_actividad(x.strip()) for x in re.split(r" +(?:y|o) +|,",filtro) if x.strip()]
    fecha = datetime.now().date() - timedelta(days=int(dia == "ayer"))
    inicio = datetime.combine(fecha, datetime.min.time()).astimezone()
    fin = min((inicio + timedelta(days=1)), datetime.now().astimezone())
    base = "http://127.0.0.1:5600"
    ruta = "/api/0/buckets/"
    grupos = consultar("ACTIVITYWATCH", base, ruta)
    ventanas = [(k,v) for k,v in grupos.items() if v.get("type") == "currentwindow"]
    if not ventanas:
        return "Aún no hay ventanas registradas por ActivityWatch."
    rangos = defaultdict(list)
    for nombre, _ in ventanas:
        eventos = consultar("ACTIVITYWATCH", base, ruta + quote(nombre,safe="") + "/events",
                            start=inicio.astimezone(timezone.utc).isoformat(),
                            end=fin.astimezone(timezone.utc).isoformat(),limit=-1)
        for evento in eventos:
            app = str(evento["data"].get("app") or "Desconocida").strip()[:80]
            app = _nombre_actividad(app)
            if filtros:
                coincidencia = next((f for f in filtros if
                    (_uso_python(app,evento["data"].get("title","")) if f=="Python"
                     else normalizar(f) in normalizar(app))),None)
                if not coincidencia:
                    continue
                if coincidencia=="Python":
                    app = "Python"
            t = datetime.fromisoformat(evento["timestamp"]).timestamp()
            a,b = max(t,inicio.timestamp()), min(t+float(evento["duration"]),fin.timestamp())
            if b>a:
                rangos[app].append((a,b))
    totales = {}
    for app,intervalos in rangos.items():
        total = ultimo = 0
        for a,b in sorted(intervalos):
            total += max(0,b-max(ultimo,a))
            ultimo = max(ultimo,b)
        totales[app] = round(total)
    if not totales:
        return f"No hay tiempo registrado para {filtro or 'esa consulta'} de {dia}."
    def formato(segundos):
        h,m = divmod(segundos//60,60)
        return f"{h} h {m} min" if h else f"{m} min" if m else f"{segundos} s"
    nota = " Python es una estimación según las ventanas y los títulos." if "Python" in filtros else ""
    return f"Tiempo en primer plano de {dia} (puede incluir inactividad).{nota}\n" + "\n".join(
        f"{app} · {formato(seg)}" for app,seg in sorted(totales.items(),key=lambda x:-x[1])[:10])


def orden_historial(cmd):
    frase = normalizar(cmd).strip(" .!?¿¡")
    if frase in ("/historial","estado del historial","estado de los registros","estado de screenpipe y activitywatch"):
        return "estado_historial", {}
    servicio = re.fullmatch(r"(?:por favor )?(inicia|activa|enciende|deten|desactiva|apaga|para|estado de|esta activo) (?:el )?(screen ?pipe|activity ?watch|historial de pantalla|registro de (?:pantalla|ventanas|aplicaciones|actividad))",frase)
    if servicio:
        accion, objetivo = servicio.groups()
        nombre = "registro_pantalla" if "screen" in objetivo or "pantalla" in objetivo else "registro_ventanas"
        modo = "iniciar" if accion in ("inicia","activa","enciende") else "estado" if accion.startswith("est") else "detener"
        return nombre, {"accion":modo}
    if frase in ("ventanas recientes","que aplicaciones estaba usando","que ventanas tenia abiertas","que aplicaciones use recientemente"):
        return "ventanas_recientes", {}
    if re.fullmatch(r"(?:/actividad|(?:que aplicaciones use mas|cuanto tiempo use cada aplicacion|tiempo por aplicacion|resumen de actividad)(?: de)?)(?: hoy| ayer)?",frase):
        return "tiempo_por_aplicacion", {"dia":"ayer" if "ayer" in frase else "hoy"}
    m = re.fullmatch(r"(?:dime )?cuanto (?:tiempo |rato )?(?:use|utilice|pase en|(?:estuve|llevo|he estado|pase) (?:en|usando|utilizando|trabajando (?:con|en)|programando en)) (?:el )?(.+?)(?: (hoy|ayer))?",frase)
    if m and m[1] not in ("mi computadora","la computadora","mi pc","mi laptop","mi telefono","mi celular"):
        return "tiempo_por_aplicacion", {"dia":m[2] or "hoy","aplicacion":m[1]}
    m = re.fullmatch(r"(?:busca|encuentra) (?:en (?:mi |el )?(?:historial de pantalla|screen ?pipe)) (.+)",frase)
    if m:
        return "buscar_en_historial_pantalla", {"consulta":m[1].strip('"«»')}


def obs(accion):
    import obsws_python as obsws
    archivo = Path.home() / ".config/obs-studio/plugin_config/obs-websocket/config.json"
    config = json.loads(archivo.read_text()) if archivo.is_file() else {}
    puerto = int(os.getenv("SORA_OBS_PORT") or config.get("server_port", 4455))
    clave = os.getenv("SORA_OBS_PASSWORD") or config.get("server_password", "")
    try:
        cliente = obsws.ReqClient(host="127.0.0.1", port=puerto, password=clave, timeout=6)
    except ConnectionRefusedError as error:
        raise Configuracion("Abre OBS y comprueba que su servidor WebSocket esté activo.") from error
    try:
        if accion == "estado":
            return "Grabando" if cliente.get_record_status().output_active else "Grabación inactiva"
        if accion == "iniciar":
            cliente.start_record()
        elif accion == "detener":
            destino = Path(cliente.stop_record().output_path)
        else:
            raise Configuracion("Acción de OBS desconocida.")
        for _ in range(40):
            time.sleep(.2)
            activo = cliente.get_record_status().output_active
            if accion == "iniciar" and activo:
                return "Grabando"
            if accion == "detener" and not activo and destino.is_file() and destino.stat().st_size:
                return str(destino)
        raise Configuracion("OBS no confirmó el cambio a tiempo. Revisa su estado antes de repetirlo.")
    finally:
        cliente.disconnect()


async def discord_enviar(texto, archivo=None):
    import discord
    async with discord.Client(intents=discord.Intents.none()) as bot:
        await bot.login(variable("DISCORD_TOKEN"))
        try:
            canal = await bot.fetch_channel(int(variable("DISCORD_CANAL")))
        except discord.Forbidden as error:
            raise Configuracion("Discord no me deja ver el canal. Añade el bot al servidor y revisa el permiso Ver canal.") from error
        except discord.NotFound as error:
            raise Configuracion("Discord no encontró el canal. Revisa SORA_DISCORD_CANAL.") from error
        try:
            if archivo is None:
                await canal.send(texto, allowed_mentions=discord.AllowedMentions.none())
            else:
                adjunto = discord.File(str(archivo))
                try:
                    return await canal.send(file=adjunto, allowed_mentions=discord.AllowedMentions.none())
                finally:
                    adjunto.close()
        except discord.Forbidden as error:
            raise Configuracion("Revisa los permisos Enviar mensajes y Adjuntar archivos en ese canal.") from error
        except discord.HTTPException as error:
            if error.status == 413 or error.code == 40005:
                raise Configuracion("El archivo supera el límite de tamaño de Discord.") from error
            raise


_rpc = None
_lock = threading.Lock()


def presencia(texto):
    global _rpc
    from pypresence import Presence
    with _lock:
        if _rpc is None:
            _rpc = Presence(variable("DISCORD_APP"))
            _rpc.connect()
        try:
            if texto == "quitar":
                _rpc.clear()
                _rpc.close()
                _rpc = None
            else:
                _rpc.update(details=texto)
        except Exception:
            _rpc = None
            raise


async def kasa(accion):
    from kasa import Discover, Credentials
    cred = None
    if os.getenv("SORA_KASA_USER"):
        cred = Credentials(variable("KASA_USER"), variable("KASA_PASSWORD"))
    equipo = await Discover.discover_single(variable("KASA_HOST"), credentials=cred)
    if equipo is None:
        raise Configuracion("Kasa no respondió.")
    try:
        await equipo.update()
        if accion != "estado":
            await (equipo.turn_on() if accion == "encender" else equipo.turn_off())
            await equipo.update()
        return "Encendido" if equipo.is_on else "Apagado"
    finally:
        await equipo.disconnect()


def tuya(accion):
    import tinytuya
    equipo = tinytuya.OutletDevice(variable("TUYA_ID"), variable("TUYA_HOST"), variable("TUYA_KEY"))
    equipo.set_version(float(os.getenv("SORA_TUYA_VERSION", "3.3")))
    if accion != "estado":
        respuesta = equipo.set_status(accion == "encender", switch=1)
        if isinstance(respuesta, dict) and "Error" in respuesta:
            raise Configuracion("Tuya rechazó la orden.")
    estado = equipo.status().get("dps", {}).get("1")
    if not isinstance(estado, bool):
        raise Configuracion("Tuya no informó el estado del interruptor 1.")
    return "Encendido" if estado else "Apagado"


def ajedrez(texto, analizar):
    import chess
    import chess.engine
    tablero = chess.Board()
    for jugada in texto.split():
        tablero.push_san(jugada)
    if tablero.is_game_over():
        return "Resultado " + tablero.result()
    if not analizar:
        return tablero.fen() + "\nJugadas legales: " + ", ".join(tablero.san(m) for m in tablero.legal_moves)
    motor_local = local.RAIZ / "stockfish/stockfish-linux-x86-64-universal"
    exe = os.getenv("SORA_STOCKFISH", "stockfish")
    if exe == "stockfish" and motor_local.is_file():
        exe = str(motor_local)
    with chess.engine.SimpleEngine.popen_uci(exe, timeout=3.0) as motor:
        mejor = motor.play(tablero, chess.engine.Limit(time=1)).move
        return "Stockfish sugiere " + tablero.san(mejor)


def procesar(servicio, valor):
    if servicio in ("registro_pantalla", "registro_ventanas"):
        nombre = "screenpipe" if servicio == "registro_pantalla" else "activitywatch"
        return local.registro(nombre, valor)
    if servicio == "estado_historial":
        return "\n".join(f"{etiqueta} · {local.registro(nombre,'estado')}" for nombre,etiqueta in
                         (("screenpipe","Screenpipe"),("activitywatch","ActivityWatch")))
    if servicio == "tiempo_actividad":
        return tiempo_aplicaciones(valor)
    if servicio == "screenpipe":
        return buscar_pantalla(valor)
    if servicio == "activitywatch":
        return actividad()
    if servicio == "whisper":
        return transcribir(ruta(valor)) or "Sin voz detectable."
    if servicio == "manga":
        if local.PYTHON.is_file():
            return local.inferir("manga", ruta(valor))
        return manga()(ruta(valor))
    if servicio == "tesseract":
        idioma = os.getenv("SORA_OCR_LANG", "spa")
        datos = local.USR / "share/tessdata"
        opciones = ["--tessdata-dir", str(datos)] if idioma == "spa" and (datos/"spa.traineddata").is_file() else []
        return ejecutar("tesseract", ruta(valor), "stdout", "-l", idioma, *opciones)
    if servicio == "argos":
        if local.PYTHON.is_file():
            return local.inferir("argos", valor)
        import argostranslate.translate as traductor
        origen, destino, texto = valor.split(maxsplit=2)
        return traductor.translate(texto, origen, destino)
    if servicio == "kde":
        return telefono.control(valor)
    if servicio == "discord_archivo":
        archivo = telefono.resolver(valor)
        asyncio.run(asyncio.wait_for(discord_enviar(None, archivo), 90))
        return "Discord aceptó " + archivo.name + "."
    if servicio == "localsend":
        exe, env = local.programa("localsend")
        subprocess.Popen([exe, *([str(telefono.resolver(valor))] if valor else [])], env=env, start_new_session=True)
        return "Elige el destinatario en LocalSend."
    if servicio == "czkawka":
        carpeta = Path(valor).expanduser().resolve(strict=True)
        if not carpeta.is_dir():
            raise Configuracion("Indica una carpeta.")
        return ejecutar("czkawka_cli", "dup", "-d", str(carpeta))
    if servicio == "obs":
        return obs(valor)
    if servicio == "ntfy":
        import requests
        r = requests.post(variable("NTFY_URL"), data=valor.encode(), timeout=10, allow_redirects=False)
        if not 200 <= r.status_code < 300:
            raise Configuracion("ntfy rechazó el aviso.")
    elif servicio == "apprise":
        import apprise
        cliente = apprise.Apprise()
        if not cliente.add(variable("APPRISE_URL")) or not cliente.notify(title="Sora", body=valor):
            raise Configuracion("Falló el aviso de Apprise.")
    elif servicio == "discord":
        asyncio.run(asyncio.wait_for(discord_enviar(valor), 20))
    elif servicio == "presencia":
        presencia(valor)
    elif servicio == "kasa":
        return asyncio.run(asyncio.wait_for(kasa(valor), 20))
    elif servicio == "tuya":
        return tuya(valor)
    elif servicio == "omen":
        return luces.teclado([valor])
    elif servicio == "openrgb":
        return luces.aplicar(valor)
    elif servicio in ("ajedrez", "stockfish"):
        return ajedrez(valor, servicio == "stockfish")
    elif servicio == "catalogo":
        import requests
        url = "https://raw.githubusercontent.com/punkpeye/awesome-mcp-servers/main/README.md"
        copia = local.RAIZ / "catalogo.md"
        if copia.is_file():
            texto = copia.read_text()
        else:
            respuesta = requests.get(url, timeout=15)
            respuesta.raise_for_status()
            texto = respuesta.text
        return "\n".join(l[:350] for l in texto.splitlines()
                         if "](http" in l and valor.lower() in l.lower())[:3000] or "Sin coincidencias."
    else:
        raise Configuracion("Servicio desconocido.")
    return "Orden completada."


OPCIONES = {"registro_pantalla": "iniciar detener estado", "registro_ventanas": "iniciar detener estado", "obs": "estado iniciar detener", "kde": "listar estado reconectar ping bateria sonar notificaciones bloquear comandos cifrado montar carpeta", "omen": "estado rainbow encender apagar activar",
            "kasa": "estado encender apagar", "tuya": "estado encender apagar"}
AYUDA = ("screenpipe búsqueda, activitywatch, whisper audio, manga imagen, tesseract imagen, "
         "argos origen destino texto, localsend [archivo], czkawka carpeta, ntfy/apprise/discord mensaje, "
         "presencia texto o quitar, openrgb RRGGBB, ajedrez/stockfish [jugadas SAN], catalogo búsqueda MCP, "
         + ", ".join(k + " " + v.replace(" ", "/") for k, v in OPCIONES.items()))
SERVICIOS = set("estado_historial tiempo_actividad screenpipe activitywatch whisper manga tesseract argos localsend czkawka ntfy apprise discord discord_archivo presencia openrgb ajedrez stockfish catalogo".split()) | OPCIONES.keys()


_AVISO_MOVIL = re.compile(
    r"^(?:sora[, ]+)?(?:por favor[, ]+)?(?:env[ií]a|m[aá]nda)(?:me)?\s+"
    r"(?:(?:una?\s+)?(?:notificaci[oó]n|aviso|mensaje)\s+)?"
    r"(?:a mi|al|a mi propio)\s+(?:tel[eé]fono|celular|m[oó]vil)\s*"
    r"(?:(?:que diga|diciendo|con el texto)\b\s*:?\s*|:\s*)(?P<mensaje>.+)$",
    re.IGNORECASE | re.DOTALL,
)


def orden(cmd):
    frase = re.sub(r"^sora[, ]+", "", normalizar(cmd)).strip(" .!?¿¡")
    volumen = re.fullmatch(
        r"(?:(sube|baja|pon|ajusta) )?(?:el )?volumen (?:de mi|del) (?:telefono|celular|movil)"
        r"(?: (?:al?|en) (maximo|minimo|[0-9]{1,3})(?: ?%| por ciento)?)?", frase)
    if volumen:
        verbo, nivel = volumen.groups()
        if nivel is not None:
            valor = int(nivel) if nivel.isdigit() else (100 if nivel == "maximo" else 0)
            if valor > 100:
                return "aviso", "Indica un volumen entre 0 y 100."
        else:
            valor = {"sube":"subir", "baja":"bajar"}.get(verbo, "consultar")
        return "volumen_telefono", {"nivel":valor}
    destino = r"(?:a mi|al) (?:telefono|celular|movil)"
    verbo = r"(?:envia|eniva|manda|pasa|comparte)"
    if re.fullmatch(verbo + r"(?:me)? (?:esto|lo que copie|el portapapeles) " + destino, frase):
        return "enviar_al_telefono", {"tipo":"portapapeles"}
    if re.fullmatch(r"(?:(?:toma|haz|saca) una captura(?: de pantalla)? y " + verbo + r"la|"
                    + verbo + r"(?:me)? una captura(?: de pantalla)?) " + destino, frase):
        return "enviar_al_telefono", {"tipo":"captura"}
    aviso = _AVISO_MOVIL.fullmatch(cmd.strip())
    if aviso and aviso["mensaje"].strip():
        return "notificar_ntfy", {"mensaje": aviso["mensaje"].strip()}
    partes = cmd.strip().split(maxsplit=2)
    if len(partes) >= 2 and normalizar(partes[0]) == "mcp":
        params = {"servidor": normalizar(partes[1])}
        if len(partes) == 3:
            herramienta, _, datos = partes[2].partition(" ")
            try:
                argumentos = json.loads(datos or "{}")
                if not isinstance(argumentos, dict):
                    raise ValueError
            except ValueError:
                return "aviso", "Usa mcp servidor herramienta y un objeto JSON válido."
            params.update(herramienta=herramienta, argumentos=argumentos)
        return "mcp", params
    if partes and normalizar(partes[0]) == "conector":
        return "conector", {"servicio": normalizar(partes[1]) if len(partes)>1 else "ayuda",
                            "valor": partes[2] if len(partes)>2 else ""}


def confirmar(p):
    servicio = normalizar(p.get("servicio"))
    if servicio == "discord_archivo":
        return f"¿Adjunto {p.get('valor')} en el canal configurado de Discord?"
    if servicio == "kde":
        return f"¿Autorizas esta acción en tu teléfono? {p.get('valor')}"
    if servicio == "omen" and normalizar(p.get("valor")) == "activar":
        return "¿Autorizas sustituir hp_wmi por el controlador OMEN como administrador hasta reiniciar? También cambia el control de perfiles de energía."
    if servicio in ("estado_historial","tiempo_actividad"):
        return None
    if servicio == "screenpipe":
        return f"¿Busco «{p.get('valor')}» en el historial de pantalla y muestro los fragmentos en el chat sincronizado?"
    if servicio == "activitywatch":
        return "¿Muestro en el chat sincronizado las aplicaciones y los títulos de las últimas cinco ventanas?"
    if servicio in ("registro_pantalla", "registro_ventanas"):
        if p.get("valor") != "iniciar":
            return None
        datos = "capturas de la pantalla sin audio" if servicio == "registro_pantalla" else "aplicaciones y títulos de ventanas"
        return f"¿Inicio el registro local de {datos}? Se mantendrá activo hasta que lo detengas o cierres Sora."
    if servicio in SERVICIOS:
        return f"¿Autorizas usar {servicio} con {p.get('valor') or 'los ajustes locales'}?"


def usar(p, hablar, ctx):
    servicio = normalizar(p.get("servicio"))
    valor = str(p.get("valor") or "").strip()
    try:
        if servicio == "obs" and ctx.get("gestor_obs"):
            from modulo_obs import Pedido
            gestor = ctx["gestor_obs"]
            notificar = ctx.get("avisar_obs", hablar)
            canal = ctx.get("canal_obs","pc")
            if valor=="iniciar":
                hablar(gestor.iniciar(Pedido(),canal,notificar))
                return True
            if valor in ("estado","detener"):
                hablar(gestor.preparar("estado de obs" if valor=="estado" else "deten la grabacion",canal,notificar))
                return True
        if servicio in OPCIONES:
            valor = normalizar(valor)
            if valor not in OPCIONES[servicio].split():
                raise Configuracion("Elige entre " + OPCIONES[servicio])
        if servicio not in SERVICIOS:
            resultado = AYUDA
        else:
            if not valor and servicio not in ("estado_historial", "activitywatch", "ajedrez", "stockfish", "localsend"):
                raise Configuracion("Falta el valor. Escribe conector para ver la sintaxis.")
            if servicio == "openrgb" and "destino" in p:
                resultado = luces.aplicar(valor, p["destino"])
            else:
                resultado = procesar(servicio, valor)
        if servicio in ("screenpipe","activitywatch"):
            import modulo_memoria
            resultado = "\n".join("[contenido sensible omitido]" if modulo_memoria.sensible(linea) else linea
                                  for linea in resultado.splitlines())
            if ctx.get("mostrar") and not ctx.get("chat_telegram"):
                ctx["mostrar"](resultado[:12000])
                hablar("Consulta el resultado en el chat.")
                return True
        if ctx.get("mostrar") and len(resultado)>180:
            ctx["mostrar"](resultado[:12000])
            hablar("Consulta el resultado en el chat.")
        else:
            hablar(resultado[:600])
        return True
    except (Configuracion, luces.ErrorLuces, telefono.Aviso) as error:
        hablar(str(error))
    except ModuleNotFoundError as error:
        hablar("Falta instalar el módulo " + str(error.name))
    except FileNotFoundError as error:
        hablar("No encontré " + str(error.filename))
    except Exception as error:
        if servicio in ("activitywatch","tiempo_actividad","screenpipe"):
            nombre = "Screenpipe" if servicio=="screenpipe" else "ActivityWatch"
            hablar(f"No pude consultar {nombre}. Comprueba si está activo con «estado del historial».")
            return False
        hablar(f"Falló {servicio} ({type(error).__name__}). Revisa parámetros, permisos y conexión.")
    return False


# El atajo antiguo se conserva fuera del catálogo que recibe el modelo.
ATAJO = {"confirmar": confirmar, "fn": usar}
# Nombre de la habilidad, servicio interno, parámetros y finalidad.
FUNCIONES = {
    "estado_historial": ("estado_historial", {}, "Comprobar ambos registros sin iniciarlos"),
    "tiempo_por_aplicacion": ("tiempo_actividad", {"dia":"hoy/ayer","aplicacion":"nombre opcional"}, "Tiempo de cada app en primer plano según ActivityWatch"),
    "registro_pantalla": ("registro_pantalla", {"accion":"iniciar/detener/estado"}, "Solo si pide registrar historial de pantalla con Screenpipe sin audio"),
    "registro_ventanas": ("registro_ventanas", {"accion":"iniciar/detener/estado"}, "Solo si pide registrar actividad de ventanas con ActivityWatch"),
    "buscar_en_historial_pantalla": ("screenpipe", {"consulta":"texto"}, "Recuperar texto visto antes en pantalla sin audio"),
    "ventanas_recientes": ("activitywatch", {}, "Qué aplicaciones estaba usando"),
    "transcribir_audio": ("whisper", {"archivo":"ruta"}, "Pasar una grabación a texto"),
    "leer_manga": ("manga", {"imagen":"ruta"}, "Extraer japonés de viñetas"),
    "extraer_texto_imagen": ("tesseract", {"imagen":"ruta"}, "Copiar texto por OCR"),
    "traducir_local": ("argos", {"origen":"ISO", "destino":"ISO", "texto":"literal"}, "Traducir sin internet"),
    "telefono_vinculado": ("kde", {"accion":"listar/estado/reconectar/ping/bateria/sonar/notificaciones/bloquear/comandos/cifrado/montar/carpeta"}, "Consultar o controlar mi celular vinculado mediante KDE Connect"),
    "compartir_archivo_local": ("localsend", {"archivo":"ruta opcional"}, "Enviar por red local con LocalSend"),
    "buscar_duplicados": ("czkawka", {"carpeta":"ruta"}, "Detectar archivos repetidos sin borrar"),
    "grabacion_obs": ("obs", {"accion":"estado/iniciar/detener"}, "Grabar pantalla con OBS"),
    "notificar_ntfy": ("ntfy", {"mensaje":"literal"}, "Enviar notificación con texto a mi celular, teléfono o móvil por ntfy"),
    "notificar_apprise": ("apprise", {"mensaje":"literal"}, "Mandar aviso al destino configurado"),
    "archivo_discord": ("discord_archivo", {"archivo":"nombre o ruta"}, "Adjuntar un archivo al canal configurado de Discord"),
    "enviar_discord": ("discord", {"mensaje":"literal"}, "Publicar en el canal configurado"),
    "actividad_discord": ("presencia", {"estado":"texto o quitar"}, "Cambiar actividad visible"),
    "enchufe_kasa": ("kasa", {"accion":"estado/encender/apagar"}, "Controlar dispositivo Kasa"),
    "enchufe_tuya": ("tuya", {"accion":"estado/encender/apagar"}, "Controlar dispositivo Tuya"),
    "teclado_omen": ("omen", {"modo":"estado/rainbow/encender/apagar/activar"}, "Teclado HP OMEN. activar solo si pide activar el controlador de Linux"),
    "color_rgb": ("openrgb", {"color":"RRGGBB", "segunda_mitad":"RRGGBB opcional", "destino":"auto/integrado/externo opcional"}, "Luces del equipo o teclado. Para encender sin color usa FFFFFF"),
    "ajedrez_jugadas_legales": ("ajedrez", {"jugadas":"SAN opcional"}, "Mostrar posición y movimientos posibles"),
    "ajedrez_mejor_jugada": ("stockfish", {"jugadas":"SAN opcional"}, "Sugerir movimiento con Stockfish"),
    "buscar_servidores_mcp": ("catalogo", {"consulta":"texto"}, "Buscar herramientas en Awesome MCP Servers"),
}


def habilidad(servicio, campos, descripcion):
    def convertir(p):
        valores = []
        for clave, formato in campos.items():
            dato = p.get(clave, "")
            if not isinstance(dato, str) or (not dato.strip() and "opcional" not in formato):
                return None
            valores.append(dato.strip())
        if servicio == "tiempo_actividad" and valores[0] not in ("hoy","ayer"):
            return None
        if servicio == "openrgb":
            color, segunda, destino = valores
            if destino not in ("", "auto", "integrado", "externo"):
                return None
            return {"servicio": servicio, "valor": " ".join((color, segunda)).strip(), "destino": destino or "auto"}
        return {"servicio": servicio, "valor": " ".join(valores)}

    def preguntar(p):
        datos = convertir(p)
        if datos and servicio == "openrgb":
            return f"¿Aplico {datos['valor']} a las luces ({datos['destino']})?"
        return confirmar(datos) if datos else None

    def ejecutar_orden(p, hablar, ctx):
        datos = convertir(p)
        if datos is None:
            hablar("Necesito que indiques " + ", ".join(campos) + ".")
            return False
        return usar(datos, hablar, ctx)

    def validar(p):
        datos = convertir(p)
        if datos is None:
            return False
        if servicio in OPCIONES:
            return normalizar(datos["valor"]) in OPCIONES[servicio].split()
        if servicio == "openrgb":
            return bool(re.fullmatch(r"#?[a-fA-F0-9]{6}( #?[a-fA-F0-9]{6})?", datos["valor"]))
        return True

    return {"params": campos, "desc": descripcion, "confirmar": preguntar,
            "fn": ejecutar_orden, "siempre_visible": True, "validar": validar}


HABILIDADES = {nombre: habilidad(*datos) for nombre, datos in FUNCIONES.items()}
HABILIDADES["enviar_al_telefono"] = telefono.HABILIDAD
HABILIDADES["volumen_telefono"] = telefono.VOLUMEN
