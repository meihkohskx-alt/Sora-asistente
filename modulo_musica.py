# -*- coding: utf-8 -*-
"""Música: busca y REPRODUCE YouTube Music con la cuenta del señor, sin abrir ventanas (mpv + yt-dlp).

CÓMO FUNCIONA
  * Búsqueda: ytmusicapi (se instala sola en el venv de Sora) busca la canción en YouTube Music y da su videoId.
    No necesita clave de API. Sin ytmusicapi se busca directo con yt-dlp (ytsearch).
  * Reproducción: mpv --no-video + yt-dlp. Para que cuente como SU cuenta (su algoritmo, su historial, su lista de
    "Me gusta", contenido restringido) yt-dlp usa las cookies de su navegador (Brave por defecto) y marca lo escuchado
    como visto, así YouTube Music sigue aprendiendo de lo que Sora pone.
  * Tras la canción continúa con su "radio" (canciones similares), como haría YouTube Music, salvo que diga "solo esa".
  * "Pon mi música" (sin búsqueda) reproduce su lista "Me gusta" en orden aleatorio.
  * Todo el audio es de un mpv propio de Sora: pausa/siguiente/anterior/detener funcionan por su socket IPC.

CONFIGURACIÓN (.env junto a sora.py; todo opcional)
    SORA_YT_NAVEGADOR=brave          <- navegador del que se leen las cookies (brave, chromium, firefox...; "ninguno" = sin cuenta)
                                        también vale "brave:NombreDelPerfil" si usa varios perfiles
    SORA_YT_COOKIES=/ruta/cookies.txt <- alternativa: archivo de cookies exportado (formato Netscape); tiene prioridad
    SORA_YT_HISTORIAL=1              <- 0 para NO marcar lo reproducido en su historial
    SORA_YT_JS=node                  <- runtime de JavaScript que yt-dlp necesita para YouTube (node, deno...)
    SORA_YTM_AUTH=/ruta/browser.json <- (opcional) credenciales de ytmusicapi para que la búsqueda use su cuenta
Diagnóstico: lo que dice mpv/yt-dlp queda en ~/.cache/sora_mpv.log
"""
import importlib
import random
import re
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
import urllib.parse

from sora_comun import a_texto, normalizar, abrir_url, entorno_limpio

try:
    from dotenv import load_dotenv
    from sora_comun import ruta as _ruta
    load_dotenv(dotenv_path=_ruta(".env"))
except ImportError:
    pass

_SOCKET = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "sora_mpv.sock")
LOG_MPV = os.path.join(os.path.expanduser("~"), ".cache", "sora_mpv.log")
URL_FAVORITOS = "https://music.youtube.com/playlist?list=LM"      # "Me gusta" (privada: necesita las cookies)
_proc = None
_lock = threading.Lock()


def _si(v):
    return str(v).strip().lower() in ("true", "si", "sí", "1", "yes", "verdadero")


# ==========================================
# mpv: proceso e IPC
# ==========================================
def _mpv_activo():
    return _proc is not None and _proc.poll() is None


def _mpv_cmd(comando, timeout=2.0):
    """Envía un comando JSON IPC a mpv. Devuelve 'data' o None si falló."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(timeout)
            s.connect(_SOCKET)
            s.sendall((json.dumps({"command": comando}) + "\n").encode())
            lector = s.makefile("r", encoding="utf-8")
            for linea in lector:
                try:
                    r = json.loads(linea)
                except ValueError:
                    continue
                if "error" in r:                  # ignoramos los eventos intercalados
                    return r.get("data") if r["error"] == "success" else None
    except (OSError, socket.timeout):
        return None
    return None


def _ventana_youtube_music(reproductor, titulo, artista):
    """Respaldo para navegadores que omiten la URL de la sesión MPRIS."""
    from sora_comun import ventanas
    navegador = reproductor.split(".", 1)[0]
    nombres = [v.get("title", "").lower() for v in ventanas()
               if navegador in v.get("class", "").lower()]
    for nombre in nombres:
        if "youtube music" in nombre and titulo in nombre.split("youtube music", 1)[0]:
            return True
    # Brave a veces muestra solo el nombre del sitio en la pestaña.
    return bool(artista and len(nombres) == 1 and re.fullmatch(
        r"youtube music(?: [-—] (?:brave|chromium|google chrome|mozilla firefox))?", nombres[0]))


def _pista_musical(linea):
    """Solo activar el baile con indicios musicales positivos."""
    campos = [campo.strip().lower() for campo in linea.split("\t", 5)]
    if len(campos) != 6 or campos[0] != "playing":
        return False
    _, reproductor, url, artista, album, titulo = campos
    if "podcast" in url or "spotify:episode:" in url or "/episode/" in url:
        return False
    if re.search(r"\b(podcast|entrevista|tutorial|gameplay|noticiero|noticias|reacci[oó]n|reaction|how to)\b", titulo):
        return False
    if reproductor.startswith(("spotify", "strawberry", "rhythmbox", "audacious",
                               "clementine", "elisa", "lollypop", "youtube-music", "tidal")):
        return True
    if re.search(r"^https?://(?:music\.youtube\.com|open\.spotify\.com|soundcloud\.com|music\.apple\.com|(?:www\.)?deezer\.com|(?:[\w-]+\.)?bandcamp\.com)/", url):
        return True
    if re.search(r"\.(mp3|flac|opus|ogg|m4a|wav|aac|aiff)(?:[?#]|$)", url):
        return True
    if re.search(r"\.(mp4|mkv|webm|avi|mov)(?:[?#]|$)", url):
        return False

    # YouTube también publica el canal de los vídeos hablados como artista.
    if artista.endswith((" - topic", "vevo")) or re.search(
            r"\b(official (music video|audio|lyric video|video)|audio oficial|video oficial|"
            r"vídeo oficial|lyrics?|videoclip|remix|music video|visualizer)\b", titulo):
        return True
    if artista and album and album not in ("youtube", "youtube music", artista, titulo):
        return True
    navegador = reproductor.startswith(("brave", "chromium", "chrome", "firefox", "microsoft-edge",
                                         "vivaldi", "opera"))
    if navegador and not url and titulo:
        return album == "youtube music" or titulo.endswith(" - youtube music") or _ventana_youtube_music(reproductor, titulo, artista)
    return False


def musica_sonando():
    """Consulta el reproductor propio y las sesiones del escritorio sin capturar audio."""
    if (_mpv_activo() and _mpv_cmd(["get_property", "pause"], timeout=.25) is False
            and isinstance(_mpv_cmd(["get_property", "time-pos"], timeout=.25), (int, float))
            and not _mpv_cmd(["get_property", "paused-for-cache"], timeout=.25)):
        return True
    formato = "{{status}}\t{{playerName}}\t{{xesam:url}}\t{{artist}}\t{{album}}\t{{title}}"
    try:
        resultado = subprocess.run(
            ["playerctl", "--all-players", "metadata", "--format", formato],
            capture_output=True, text=True, errors="replace", timeout=.8)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return any(_pista_musical(linea) for linea in resultado.stdout.splitlines())


def _detener_fondo():
    global _proc
    with _lock:
        if _proc is not None:
            try:
                if _proc.poll() is None:
                    _proc.terminate()
                    try:
                        _proc.wait(timeout=2)
                    except subprocess.TimeoutExpired:
                        _proc.kill()
            except OSError:
                pass
            _proc = None
        try:
            os.remove(_SOCKET)
        except OSError:
            pass


COOKIES_POR_DEFECTO = os.path.join(os.path.expanduser("~"), ".config", "sora", "cookies.txt")


INSTRUCCIONES_COOKIES = f"""
[Música] Para usar su cuenta de YouTube hace falta un cookies.txt:
  1. En Brave instale la extensión «Get cookies.txt LOCALLY».
  2. Abra una ventana privada, inicie sesión en https://music.youtube.com y, en esa MISMA pestaña,
     vaya a https://www.youtube.com/robots.txt (así las cookies no se rotan después).
  3. Con la extensión pulse Export (formato Netscape) y guarde el archivo como:
       {COOKIES_POR_DEFECTO}
  4. Cierre la ventana privada y proteja el archivo:  chmod 600 {COOKIES_POR_DEFECTO}
"""


def _cookies_archivo():
    """cookies.txt: el de SORA_YT_COOKIES si existe, o ~/.config/sora/cookies.txt. None si no hay."""
    if os.getenv("SORA_YT_ORIGEN") == "navegador":
        return None
    archivo = os.getenv("SORA_YT_COOKIES", "").strip()
    for c in ((archivo,) if os.getenv("SORA_YT_ORIGEN") == "archivo" else (archivo, COOKIES_POR_DEFECTO)):
        c = os.path.expanduser(c)
        if c and os.path.isfile(c):
            return c
    return None


def _opciones_ytdl():
    """Opciones de yt-dlp para mpv: cuenta del señor (cookies), historial y runtime de JavaScript."""
    partes = []
    archivo = _cookies_archivo()
    if archivo:
        partes.append("cookies=" + archivo)
    else:
        nav = os.getenv("SORA_YT_NAVEGADOR", "brave").strip()
        if nav and nav.lower() != "ninguno":
            partes.append("cookies-from-browser=" + nav)
    if os.getenv("SORA_YT_HISTORIAL", "1") != "0":
        partes.append("mark-watched=")
    js = os.getenv("SORA_YT_JS", "node" if shutil.which("node") else "").strip()
    if js:
        partes.append("js-runtimes=" + js)
    return ",".join(partes)


def _args_ytdlp():
    """Mismas opciones que _opciones_ytdl pero como argumentos de línea de comandos de yt-dlp."""
    args = []
    archivo = _cookies_archivo()
    if archivo:
        args += ["--cookies", archivo]
    else:
        nav = os.getenv("SORA_YT_NAVEGADOR", "brave").strip()
        if nav and nav.lower() != "ninguno":
            args += ["--cookies-from-browser", nav]
    js = os.getenv("SORA_YT_JS", "node" if shutil.which("node") else "").strip()
    if js:
        args += ["--js-runtimes", js]
    return args


def _explicar_texto(texto):
    """Convierte un error de yt-dlp/mpv en algo útil para decir en voz alta."""
    c = (texto or "").lower()
    if "cannot decrypt" in c or "does not exist" in c:
        return ("Señor, YouTube no me reconoce como usted porque no puedo leer las cookies de Brave. Necesito un archivo "
                "cookies.txt en la carpeta punto config, sora. Le dejé los pasos en la terminal.")
    if "cookie" in c and any(w in c for w in ("could not", "cannot", "failed", "decrypt", "not find", "no such", "locked")):
        return ("Señor, no pude leer las cookies de Brave. Cierre Brave por un momento e inténtelo, o exporte un "
                "cookies.txt real y ponga su ruta en SORA_YT_COOKIES dentro del .env.")
    if "sign in" in c or "not a bot" in c or "login required" in c or "private" in c:
        return ("YouTube no me reconoce como usted, señor. Verifique que está dentro de su cuenta en Brave, "
                "o exporte un cookies.txt y póngalo en SORA_YT_COOKIES.")
    if "javascript runtime" in c or "n challenge" in c or "signature" in c or "ejs" in c:
        return ("A yt-dlp le falta resolver el JavaScript de YouTube, señor. Instale: sudo pacman -S deno yt-dlp-ejs.")
    if "unrecognized arguments" in c or "no such option" in c:
        return "Su yt-dlp no entiende alguna opción, señor. Actualícelo con: sudo pacman -S yt-dlp yt-dlp-ejs."
    if "timed out" in c or "tardó" in c:
        return "YouTube tardó demasiado en responder, señor. Inténtelo de nuevo."
    return "No pude reproducir ese audio, señor. El detalle quedó en la terminal y en ~/.cache/sora_mpv.log."


def _explicar_fallo():
    try:
        with open(LOG_MPV, "r", encoding="utf-8", errors="ignore") as f:
            cola = f.read()[-3000:]
    except OSError:
        cola = ""
    print(f"[Música] mpv falló. Final de {LOG_MPV}:\n{cola}")
    return _explicar_texto(cola)


def _ids_de_lista(url, maximo=300):
    """IDs de una lista de YouTube Music resueltos con yt-dlp y su cuenta. -> (ids, error_hablado)"""
    argv = ["yt-dlp", *_args_ytdlp(), "--flat-playlist", "--no-warnings", "--playlist-end", str(maximo),
            "--print", "%(id)s", url]
    print(f"[Música] {' '.join(argv)}")
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=90, env=entorno_limpio(),
                           stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return [], _explicar_texto("tardó")
    except OSError as e:
        print(f"[Música] No pude ejecutar yt-dlp: {e}")
        return [], "No pude ejecutar yt-dlp, señor."
    ids = [l.strip() for l in r.stdout.splitlines() if re.fullmatch(r"[\w-]{11}", l.strip())]
    if ids:
        return ids, None
    print(f"[Música] yt-dlp no devolvió canciones (código {r.returncode}):\n{(r.stderr or r.stdout)[-1500:]}")
    return [], _explicar_texto(r.stderr)


def _ids_personales():
    """Música de SU cuenta: lista Me gusta + historial reciente, mezclada. -> (ids, error_hablado)"""
    ids, error = _ids_de_lista("https://www.youtube.com/playlist?list=LM", 300)
    if len(ids) < 30:                                  # pocas o ninguna: se completa con su historial
        hist, error_h = _ids_de_lista(":ythistory", 150)
        ids += [i for i in hist if i not in ids]
        error = error if not ids else None
        error = error or error_h
    if not ids:
        return [], error
    random.shuffle(ids)
    return ids, None


def _vigilar(proceso, hablar, decir_titulo):
    """Da por iniciada la música solo cuando mpv ya está reproduciendo (time-pos numérico)."""
    limite = time.time() + 60
    while time.time() < limite:
        if _proc is not proceso:                  # el señor detuvo o cambió la música
            return
        if proceso.poll() is not None:
            hablar(_explicar_fallo())
            return
        pos = _mpv_cmd(["get_property", "time-pos"])
        if isinstance(pos, (int, float)):
            titulo = _mpv_cmd(["get_property", "media-title"])
            if decir_titulo and isinstance(titulo, str) and titulo:
                hablar(f"Reproduciendo: {titulo}")
            return
        time.sleep(1)
    if _proc is proceso:
        mensaje = _explicar_fallo()
        _detener_fondo()
        hablar("El audio no logró arrancar en un minuto, señor. " + mensaje)


def _barajar_cuando_cargue(proceso):
    """Cuando mpv expande la lista, la baraja y salta a una pista al azar."""
    limite = time.time() + 40
    while time.time() < limite and _proc is proceso and proceso.poll() is None:
        n = _mpv_cmd(["get_property", "playlist-count"])
        if isinstance(n, int) and n > 1:
            _mpv_cmd(["playlist-shuffle"])
            _mpv_cmd(["playlist-next"])
            return
        time.sleep(1)


def _iniciar_mpv(destinos, hablar, decir_titulo=True, mezclar=False):
    """Arranca el mpv propio de Sora con `destinos` (URLs o ytdl://...). True si lo lanzó."""
    global _proc
    if not shutil.which("mpv") or not shutil.which("yt-dlp"):
        hablar("Señor, necesito mpv y yt-dlp instalados: sudo pacman -S mpv yt-dlp.")
        return False
    _detener_fondo()
    argv = ["mpv", "--no-video", "--force-window=no", "--idle=no", "--msg-level=all=warn",
            "--ytdl-format=bestaudio/best", f"--input-ipc-server={_SOCKET}"]
    opciones = _opciones_ytdl()
    if opciones:
        argv.append(f"--ytdl-raw-options={opciones}")
    argv += list(destinos)
    print(f"[Música] {' '.join(argv)}")
    try:
        os.makedirs(os.path.dirname(LOG_MPV), exist_ok=True)
        with open(LOG_MPV, "w", encoding="utf-8") as log:
            proceso = subprocess.Popen(argv, stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                                       start_new_session=True, env=entorno_limpio())
    except OSError as e:
        print(f"[Error Música]: {e}")
        hablar("Hubo un problema al iniciar el reproductor, señor.")
        return False
    _proc = proceso
    threading.Thread(target=_vigilar, args=(proceso, hablar, decir_titulo), daemon=True).start()
    if mezclar:
        threading.Thread(target=_barajar_cuando_cargue, args=(proceso,), daemon=True).start()
    return True


# ==========================================
# BÚSQUEDA EN YOUTUBE MUSIC
# ==========================================
_ytm = None
_intento_pip = [False]


def _importar_ytmusicapi(hablar):
    try:
        import ytmusicapi  # noqa: F401
        return True
    except ImportError:
        pass
    # PEP 668: solo se instala si Sora corre dentro de un venv
    if _intento_pip[0] or sys.prefix == getattr(sys, "base_prefix", sys.prefix):
        return False
    _intento_pip[0] = True
    hablar("Instalando ytmusicapi en mi entorno para buscar canciones en YouTube Music. Un momento, señor.")
    try:
        r = subprocess.run([sys.executable, "-m", "pip", "install", "-q", "ytmusicapi"], capture_output=True,
                           text=True, timeout=300, env=entorno_limpio(), stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"[Música] pip falló: {e}")
        return False
    if r.returncode != 0:
        print(f"[Música] pip install ytmusicapi:\n{(r.stdout + r.stderr)[-600:]}")
        return False
    importlib.invalidate_caches()
    try:
        import ytmusicapi  # noqa: F401
        return True
    except ImportError:
        return False


def _cliente_ytm(hablar):
    global _ytm
    if _ytm is not None:
        return _ytm or None
    if not _importar_ytmusicapi(hablar):
        _ytm = False
        return None
    from ytmusicapi import YTMusic
    auth = os.path.expanduser(os.getenv("SORA_YTM_AUTH", "").strip())
    try:
        _ytm = YTMusic(auth) if auth and os.path.isfile(auth) else YTMusic()
    except Exception as e:
        print(f"[Música] No pude iniciar ytmusicapi: {e}")
        _ytm = False
        return None
    return _ytm


def _buscar_cancion(consulta, hablar):
    """{'id','titulo','artista'} de la mejor coincidencia en YouTube Music, o None."""
    yt = _cliente_ytm(hablar)
    if not yt:
        return None
    for filtro in ("songs", "videos"):
        try:
            for r in yt.search(consulta, filter=filtro, limit=5):
                if r.get("videoId"):
                    artista = ", ".join(a.get("name", "") for a in (r.get("artists") or []) if a.get("name"))
                    return {"id": r["videoId"], "titulo": r.get("title", ""), "artista": artista}
        except Exception as e:
            print(f"[Música] Búsqueda ({filtro}) falló: {e}")
    return None

def _radio_ids(vid, hablar, maximo=40):
    """IDs de canciones similares (la 'radio' de YouTube Music)."""
    yt = _cliente_ytm(hablar)
    if not yt:
        return []
    try:
        pl = yt.get_watch_playlist(videoId=vid, radio=True, limit=maximo)
        return [t["videoId"] for t in pl.get("tracks", []) if t.get("videoId") and t["videoId"] != vid]
    except Exception as e:
        print(f"[Música] No pude obtener la radio: {e}")
        return []


# ==========================================
# HABILIDADES
# ==========================================
def _musica_fondo(p, hablar, ctx):
    busqueda = a_texto(p.get("busqueda")) or "lofi hip hop radio"
    hablar(f"Preparando su música de fondo: {busqueda}. Un momento, señor.")
    _iniciar_mpv([f"ytdl://ytsearch10:{busqueda}"], hablar, decir_titulo=True)


def _parar_fondo_si_suena():
    if _mpv_activo():
        print("[Música] Detengo la música de fondo porque se abre contenido en el navegador.")
        _detener_fondo()


def _musica_youtube(p, hablar, ctx):
    busqueda = a_texto(p.get("busqueda"))

    if _si(p.get("ventana")):                         # solo si lo pidió: el comportamiento antiguo
        _parar_fondo_si_suena()
        if not busqueda:
            hablar("Abriendo su mezcla musical de favoritos, señor.")
            abrir_url("https://music.youtube.com/playlist?list=LM")
        else:
            hablar(f"Buscando {busqueda} en YouTube Music, señor.")
            abrir_url("https://music.youtube.com/search?q=" + urllib.parse.quote_plus(busqueda))
        return

    if not busqueda:
        hablar("Buscando música de su cuenta, un momento, señor.")
        ids, error = _ids_personales()
        if not ids:
            if "cookies" in (error or ""):
                print(INSTRUCCIONES_COOKIES)
            hablar(error)
            return
        hablar(f"Listo, señor. Pongo música de su cuenta en orden aleatorio.")
        _iniciar_mpv([f"https://music.youtube.com/watch?v={i}" for i in ids[:100]], hablar, decir_titulo=True)
        return

    cancion = _buscar_cancion(busqueda, hablar)
    if cancion:
        vid = cancion["id"]
        radio = not _si(p.get("solo_esa"))
        nombre = cancion["titulo"] + (f", de {cancion['artista']}" if cancion["artista"] else "")
        destinos = [f"https://music.youtube.com/watch?v={vid}"]
        if radio:
            similares = _radio_ids(vid, hablar)
            if similares:
                destinos += [f"https://music.youtube.com/watch?v={i}" for i in similares]
            else:   # respaldo: la lista RD, que requiere yes-playlist (ver abajo)
                destinos = [f"https://music.youtube.com/watch?v={vid}&list=RDAMVM{vid}"]
        hablar(f"Reproduciendo {nombre}, señor.")
        _iniciar_mpv(destinos, hablar, decir_titulo=False)
    else:
        hablar(f"No pude buscar en YouTube Music, señor; busco {busqueda} directamente en YouTube.")
        _iniciar_mpv([f"ytdl://ytsearch1:{busqueda}"], hablar, decir_titulo=True)


def _video_youtube(p, hablar, ctx):
    _parar_fondo_si_suena()
    busqueda = a_texto(p.get("busqueda"))
    if not busqueda:
        hablar("Abriendo YouTube, señor.")
        abrir_url("https://www.youtube.com")
    else:
        hablar(f"Buscando el video de {busqueda} en YouTube, señor.")
        abrir_url("https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(busqueda))


# ==========================================
# CONTROL (pausa, siguiente...)
# ==========================================
_ACCIONES = {
    "pausar": "pausar", "pausa": "pausar", "pause": "pausar",
    "reanudar": "reanudar", "continuar": "reanudar", "reanuda": "reanudar", "play": "reanudar", "resume": "reanudar",
    "siguiente": "siguiente", "next": "siguiente", "saltar": "siguiente",
    "anterior": "anterior", "previous": "anterior", "regresar": "anterior",
    "detener": "detener", "parar": "detener", "stop": "detener", "apagar": "detener", "cerrar": "detener",
}


def _musica_control(p, hablar, ctx):
    accion = _ACCIONES.get(normalizar(a_texto(p.get("accion"))))
    if not accion:
        hablar("No entendí qué hacer con la música, señor.")
        return

    usar_mpv = _mpv_activo()
    ya_en_pausa = False
    if usar_mpv and accion == "pausar" and _mpv_cmd(["get_property", "pause"]) is True:
        usar_mpv, ya_en_pausa = False, True

    if usar_mpv:
        if accion == "detener":
            _detener_fondo()
            hablar("Música detenida, señor.")
        elif accion == "pausar":
            _mpv_cmd(["set_property", "pause", True])
            hablar("Música en pausa, señor.")
        elif accion == "reanudar":
            _mpv_cmd(["set_property", "pause", False])
            hablar("Continuando la música, señor.")
        elif accion == "siguiente":
            _mpv_cmd(["playlist-next"])
            hablar("Saltando pista, señor.")
        else:
            _mpv_cmd(["playlist-prev"])
            hablar("Regresando a la pista anterior, señor.")
        return

    if not shutil.which("playerctl"):
        hablar("La música ya estaba en pausa, señor." if ya_en_pausa else
               "No hay música reproduciéndose y no tengo playerctl para controlar otros reproductores, señor.")
        return
    comando = {"pausar": "pause", "detener": "pause", "reanudar": "play",
               "siguiente": "next", "anterior": "previous"}[accion]
    r = subprocess.run(["playerctl", comando], capture_output=True, text=True)
    if r.returncode != 0:
        hablar("La música ya estaba en pausa y no encontré otro reproductor activo, señor." if ya_en_pausa
               else "No encontré ningún reproductor activo, señor.")
    else:
        hablar({"pause": "Hecho, señor.", "play": "Continuando, señor.",
                "next": "Saltando pista, señor.", "previous": "Regresando a la pista anterior, señor."}[comando])


HABILIDADES = {
    "musica_fondo": {
        "desc": ("Reproduce música de AMBIENTE o género (lofi, jazz, lluvia, 'para concentrarme/estudiar/trabajar/dormir') sin "
                 "abrir ventanas: una lista de resultados de YouTube. Úsala si pide 'de fondo' o un ambiente, no una canción concreta."),
        "params": {"busqueda": "qué reproducir (género o ambiente)"}, "fn": _musica_fondo},
    "musica_youtube": {
        "desc": ("BUSCA Y REPRODUCE una canción o artista de YouTube Music con la CUENTA del señor (su algoritmo e historial), "
                 "directamente y SIN abrir ventanas; luego sigue con canciones similares. Es la opción por defecto para 'pon/"
                 "reproduce <canción o artista>'. Sin búsqueda reproduce su lista de Me gusta en aleatorio ('pon mi música')."),
        "params": {"busqueda": "(opcional) canción y artista, ej. 'Snowman Sia'",
                   "solo_esa": "(opcional) true si quiere únicamente esa canción, sin continuar con similares",
                   "ventana": "(opcional) true SOLO si pide verla/abrirla en el navegador"},
        "fn": _musica_youtube},
    "video_youtube": {
        "desc": "Busca un VIDEO en YouTube (con imagen) en el navegador, o abre YouTube.",
        "params": {"busqueda": "(opcional) qué video buscar"}, "fn": _video_youtube},
    "musica_control": {
        "desc": "Controla la música que suena: pausar, reanudar, siguiente, anterior o detener.",
        "params": {"accion": "pausar | reanudar | siguiente | anterior | detener"}, "fn": _musica_control},
}
