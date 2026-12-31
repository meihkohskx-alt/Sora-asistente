# -*- coding: utf-8 -*-
"""Utilidades compartidas por todos los módulos de Sora.

Aquí viven las funciones que antes estaban copiadas en varios módulos:
normalizar texto, convertir parámetros que llegan del "cerebro", hablar con
Hyprland, lanzar programas de forma segura, etc.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unicodedata

NOMBRE = "Sora"
TITULO_VENTANA = "Sora"          # título de la ventana de Tkinter (la regla de Hyprland la usa)
CARPETA = os.path.dirname(os.path.abspath(__file__))


def modo_interfaz(valor):
    """Los tres modos disponibles en el menú y en la línea de comandos."""
    return str(valor) if str(valor) in ("1", "2", "3") else None


def guardar_json_atomico(archivo, datos):
    """Conserva el estado anterior si falla la escritura o el reemplazo."""
    carpeta = os.path.dirname(os.path.abspath(archivo))
    temporal = tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=carpeta, delete=False)
    try:
        with temporal:
            json.dump(datos, temporal, ensure_ascii=False, allow_nan=False)
        os.replace(temporal.name, archivo)
    except BaseException:
        os.unlink(temporal.name)
        raise


def ruta(nombre):
    """Ruta absoluta de un archivo que vive junto a sora.py (no depende del directorio actual)."""
    return os.path.join(CARPETA, nombre)


# ==========================================
# TEXTO Y NÚMEROS
# ==========================================
def normalizar(texto):
    """Minúsculas, sin tildes y con espacios simples. Sirve para comparar comandos."""
    t = unicodedata.normalize("NFD", str(texto or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", t).strip()


_NUMEROS = {
    "cero": 0, "primer": 1, "primero": 1, "uno": 1, "una": 1, "un": 1,
    "segundo": 2, "dos": 2, "tercer": 3, "tercero": 3, "tres": 3,
    "cuarto": 4, "cuatro": 4, "quinto": 5, "cinco": 5, "sexto": 6, "seis": 6,
    "septimo": 7, "siete": 7, "octavo": 8, "ocho": 8, "noveno": 9, "nueve": 9,
    "decimo": 10, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14,
    "quince": 15, "veinte": 20, "treinta": 30, "cuarenta": 40, "cincuenta": 50,
    "sesenta": 60, "setenta": 70, "ochenta": 80, "noventa": 90, "cien": 100, "ciento": 100,
}


def extraer_numero(texto):
    """Primer número del texto: '45%' -> 45, 'el segundo' -> 2. None si no hay."""
    t = normalizar(texto)
    m = re.search(r"\d+", t)
    if m:
        return int(m.group())
    for palabra in t.split():
        if palabra in _NUMEROS:
            return _NUMEROS[palabra]
    return None


def a_int(valor, defecto=None):
    """Convierte lo que mande el modelo (5, 5.0, "5", "cinco", None) en int."""
    if valor is None or isinstance(valor, bool):
        return defecto
    if isinstance(valor, (int, float)):
        return int(round(valor))
    n = extraer_numero(str(valor))
    return n if n is not None else defecto


def a_texto(valor):
    """Siempre devuelve un str (nunca None)."""
    return "" if valor is None else str(valor).strip()


# ==========================================
# NOMBRE DE LA ASISTENTE
# ==========================================
VARIANTES_NOMBRE = ["sora", "zora", "shora", "sara", "soda", "zorra", "tora", "flora", "zona", "ciel"]
_VARIANTES = "|".join(VARIANTES_NOMBRE)
_NOMBRE_INICIO = re.compile(rf"^\W*((?:(?:oye|hey|ok|okay|hola)\b[\s,]*)?)(?:{_VARIANTES})\b[\s,.:;!?]*", re.I)
_NOMBRE_FINAL = re.compile(rf"(?:,\s*(?:{_VARIANTES})|\s+sora)\W*$", re.I)


def detectar_nombre(texto):
    """(la_llamaron, orden). Las variantes solo cuentan como nombre al principio (o al final tras una coma),
    para no comerse palabras de la orden como "la carpeta flora" o "la zona horaria"."""
    texto = (texto or "").strip()
    m = _NOMBRE_INICIO.match(texto)
    if m:
        saludo, resto = m.group(1), texto[m.end():]
        if saludo.strip(" ,").lower() == "hola" or not resto:
            resto = f"{saludo} {resto}"
        return True, resto.strip(" ,.;:¡!¿?")
    m = _NOMBRE_FINAL.search(texto)
    if m:
        return True, texto[:m.start()].strip(" ,.;:¡!¿?")
    return bool(re.search(r"\bsora\b", texto, re.I)), texto


_DESPEDIDA = re.compile(
    r"(?:(?:bueno|ok|ya|vale|sora|gracias) )*"
    r"(?:adios|hasta luego|hasta manana|duermete|nos vemos(?: (?:luego|manana|pronto))?)"
    r"(?: (?:sora|senor|por favor|que descanses))*")


def es_despedida(texto):
    """Solo si TODA la frase es una despedida ("dile nos vemos a Ana" es una orden)."""
    frase = " ".join(re.findall(r"\w+", normalizar(texto)))
    return bool(_DESPEDIDA.fullmatch(frase))


# ==========================================
# HYPRLAND
# ==========================================
import win_escritorios


def hyprctl(*args, timeout=3):
    datos = hyprctl_json(*args)
    if datos is not None:
        return subprocess.CompletedProcess(args, 0, json.dumps(datos), "")


def hyprctl_json(*args):
    try:
        return win_escritorios.consulta(args[0])
    except Exception as error:
        print("[Windows]", error)


def dispatch(*args):
    try:
        return "ok" if win_escritorios.ejecutar(*args) else ""
    except Exception as error:
        print("[Escritorios]", error)
        return ""


def ventanas():
    v = hyprctl_json("clients")
    return v if isinstance(v, list) else []


def es_ventana_sora(c):
    # "sora-vrm" es la clase del visor del modo 3 (ventana.py)
    return (any(c.get(k) in (TITULO_VENTANA, "Sora VRM") for k in ("title", "initialTitle"))
            or any(c.get(k) == "sora-vrm" for k in ("class", "initialClass")))


def espacio_activo():
    """dict {'id':..,'name':..} del workspace activo, o None."""
    v = hyprctl_json("activeworkspace")
    return v if isinstance(v, dict) else None


def ir_a_espacio(espacio):
    """Va a un workspace por id o por nombre ('name:Sora')."""
    return dispatch("workspace", str(espacio))


def monitor_enfocado():
    mons = hyprctl_json("monitors") or []
    for m in mons:
        if m.get("focused"):
            return m
    return mons[0] if mons else None


# Nombres "humanos" -> fragmentos de la clase de ventana que usan los programas reales.
ALIAS_APPS = {
    "navegador": ["brave", "firefox", "chrom", "zen", "vivaldi", "librewolf"],
    "brave": ["brave"], "chrome": ["chrome", "chromium"], "google chrome": ["chrome"],
    "firefox": ["firefox"], "internet": ["brave", "firefox", "chrom"],
    "discord": ["discord", "vesktop", "legcord"],
    "archivos": ["dolphin", "thunar", "nautilus", "nemo", "pcmanfm", "files"],
    "explorador": ["dolphin", "thunar", "nautilus", "nemo", "pcmanfm"],
    "gestor de archivos": ["dolphin", "thunar", "nautilus", "nemo", "pcmanfm"],
    "explorador de archivos": ["dolphin", "thunar", "nautilus", "nemo", "pcmanfm"],
    "terminal": ["kitty", "foot", "alacritty", "konsole", "wezterm", "ghostty"],
    "bloc de notas": ["kate", "gedit", "texteditor", "mousepad"],
    "notas": ["kate", "gedit", "texteditor", "mousepad"],
    "calculadora": ["kcalc", "calculator", "galculator"],
    "steam": ["steam"], "spotify": ["spotify"], "krita": ["krita"],
}


ALIAS_APPS.update({"explorador": ["explorer"], "archivos": ["explorer"], "bloc de notas": ["notepad"],
                   "terminal": ["windowsterminal", "powershell"], "navegador": ["msedge", "firefox", "chrome"]})


def buscar_ventanas(nombre):
    """Ventanas abiertas (excepto la de Sora) cuya clase/título coincide con 'nombre'."""
    n = normalizar(nombre)
    if not n:
        return []
    claves = set(ALIAS_APPS.get(n, [])) | {n, n.replace(" ", "")}
    resultado = []
    for c in ventanas():
        if es_ventana_sora(c):
            continue
        campos = normalizar(" ".join(str(c.get(k, "")) for k in
                                      ("class", "initialClass", "title", "initialTitle")))
        campos_sin_espacios = campos.replace(" ", "")
        if any(k and len(k) >= 3 and (k in campos or k in campos_sin_espacios) for k in claves):
            resultado.append(c)
    return resultado


# ==========================================
# ENTORNO LIMPIO PARA LOS PROGRAMAS QUE SORA LANZA
# ==========================================
def _secretos():
    """Incluye también claves cargadas desde el llavero o solo para la sesión."""
    try:
        with open(ruta(".env"), encoding="utf-8") as f:
            texto = f.read()
    except OSError:
        texto = ""
    nombres = re.findall(r"^\s*(?:export\s+)?(\w+)\s*=", texto, re.M)
    return {n for n in nombres if re.search(r"KEY|TOKEN|PASSWORD|SECRET", n)} | {
        n for n in os.environ if n.endswith(("_API_KEY", "_TOKEN", "_PASSWORD", "_SECRET"))
    } | {"SORA_SUDO_PASSWORD","SORA_TUYA_KEY","SORA_NTFY_URL","SORA_APPRISE_URL","SORA_KASA_USER"}


def entorno_limpio():
    """Copia de os.environ SIN lo que Sora hereda de su entorno virtual de Python.

    Por qué hace falta: al importar cv2, OpenCV pone QT_QPA_PLATFORM_PLUGIN_PATH apuntando a sus
    plugins de Qt (los del venv). Cualquier programa Qt lanzado desde Sora (Krita...) los heredaba y
    moría con 'Could not load the Qt platform plugin xcb'. Además el PATH llevaba el bin del venv:
    por eso Lutris (script con #!/usr/bin/env python3) usaba el Python del venv y fallaba con
    "No module named 'lutris'".
    """
    env = dict(os.environ)
    prefijo = sys.prefix if sys.prefix != getattr(sys, "base_prefix", sys.prefix) else None
    venv_activo = os.environ.get("VIRTUAL_ENV")

    def del_venv(valor):
        v = valor or ""
        return bool((prefijo and prefijo in v) or (venv_activo and venv_activo in v)
                    or "/cv2/" in v or "site-packages" in v)

    for var in ("QT_QPA_PLATFORM_PLUGIN_PATH", "QT_PLUGIN_PATH", "QT_QPA_FONTDIR"):
        if del_venv(env.get(var)):
            env.pop(var, None)
    for var in ("PYTHONPATH", "PYTHONHOME", "VIRTUAL_ENV", "VIRTUAL_ENV_PROMPT",
                "OPENCV_LOG_LEVEL", "OPENCV_VIDEOIO_DEBUG", "PYTHONUNBUFFERED"):
        env.pop(var, None)
    for var in _secretos():                      # los programas lanzados no ven claves ni contraseñas
        env.pop(var, None)
    for var in ("PATH", "LD_LIBRARY_PATH"):
        if env.get(var):
            partes = [p for p in env[var].split(os.pathsep) if p and not del_venv(os.path.realpath(p) + "/")]
            if partes:
                env[var] = os.pathsep.join(partes)
            else:
                env.pop(var, None)
    return env


# Nombres que se dicen en español -> palabras que usan los .desktop / paquetes (en inglés)
SINONIMOS_APPS = {
    "calculadora": ["calculator", "calc"],
    "navegador": ["web browser", "browser"], "navegador web": ["web browser", "browser"],
    "editor de texto": ["text editor"], "bloc de notas": ["text editor", "notepad"], "notas": ["text editor", "notes"],
    "reproductor de video": ["video player", "media player"], "reproductor de videos": ["video player", "media player"],
    "reproductor de musica": ["music player", "audio player"], "reproductor": ["media player"],
    "editor de video": ["video editor"], "editor de videos": ["video editor"],
    "editor de imagenes": ["image editor", "raster graphics"], "editor de fotos": ["image editor", "photo"],
    "visor de imagenes": ["image viewer"], "visor de fotos": ["image viewer"],
    "gestor de archivos": ["file manager"], "explorador de archivos": ["file manager"], "archivos": ["file manager", "files"],
    "monitor del sistema": ["system monitor"], "administrador de tareas": ["system monitor"],
    "grabador de pantalla": ["screen recorder", "screencast"], "captura de pantalla": ["screenshot"],
    "visor de pdf": ["pdf viewer", "document viewer"], "lector de pdf": ["pdf viewer", "document viewer"],
    "hoja de calculo": ["spreadsheet"], "procesador de texto": ["word processor"],
    "cliente de correo": ["mail client", "email"], "correo": ["mail client", "email"],
    "dibujo": ["drawing", "paint"], "pintura": ["painting", "paint"],
    "juegos": ["games", "game launcher"], "videojuegos": ["games", "game launcher"],
    "configuracion": ["settings"], "ajustes": ["settings"], "tienda de aplicaciones": ["software", "app store"],
    "traductor": ["translator"], "reloj": ["clock"], "calendario": ["calendar"], "camara": ["camera", "webcam"],
    "descargas": ["download manager", "torrent"], "torrent": ["torrent", "bittorrent"],
}


def variantes_busqueda(nombre):
    """[nombre normalizado, sinónimos en inglés...] para buscar apps o paquetes."""
    n = normalizar(nombre)
    n = re.sub(r"^(la|el|los|las|un|una|mi|mis|el programa|la aplicacion|la app|programa|aplicacion)\s+", "", n)
    out = [n] if n else []
    for s in SINONIMOS_APPS.get(n, []):
        if s not in out:
            out.append(s)
    return out


# ==========================================
# TERMINAL (emulador real del señor)
# ==========================================
# nombre -> argumentos que van ANTES del programa a ejecutar
_TERMINALES = [("kitty", []), ("foot", []), ("alacritty", ["-e"]), ("wezterm", ["start", "--"]),
               ("ghostty", ["-e"]), ("konsole", ["-e"]), ("gnome-terminal", ["--"]), ("xterm", ["-e"])]


def terminal_emulador():
    return "powershell.exe"


def comando_en_terminal(argv, mantener=False):
    return list(argv)


def lanzar(argv, env=None, cwd=None):
    """Lanza un programa desligado de Sora y con el entorno LIMPIO (ver entorno_limpio)."""
    try:
        if argv[0] == "xdg-open":
            argv = ["explorer.exe", argv[1]]
        subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         stdin=subprocess.DEVNULL,
                         env=env if env is not None else entorno_limpio(), cwd=cwd)
        return True
    except (OSError, ValueError) as e:
        print(f"[lanzar {argv}]: {e}")
        return False


def abrir_url(url):
    """Abre una URL http(s) en el navegador predeterminado."""
    if not re.match(r"^https?://", url or ""):
        return False
    return lanzar(["xdg-open", url])


def terminar_arbol(proceso):
    import psutil
    if proceso.poll() is not None:
        return
    try:
        hijos = psutil.Process(proceso.pid).children(recursive=True)
    except psutil.Error:
        hijos = []
    proceso.kill()
    for hijo in reversed(hijos):
        try:
            hijo.kill()
        except psutil.Error:
            pass
    proceso.wait(timeout=5)


def abrir_regular(ruta):
    """Abrir sin seguir el punto de reanálisis final y validar el mismo handle."""
    import msvcrt
    import stat
    import win32file
    import win32con
    handle = win32file.CreateFile(str(ruta), win32con.GENERIC_READ, win32con.FILE_SHARE_READ,
                                  None, win32con.OPEN_EXISTING, win32con.FILE_FLAG_OPEN_REPARSE_POINT, None)
    try:
        if win32file.GetFileInformationByHandle(handle)[0] & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise OSError("No se permiten enlaces.")
        fd = msvcrt.open_osfhandle(handle.Detach(), os.O_RDONLY | os.O_BINARY)
    finally:
        if handle:
            handle.Close()
    archivo = os.fdopen(fd, "rb")
    if not stat.S_ISREG(os.fstat(fd).st_mode):
        archivo.close()
        raise OSError("Se requiere un archivo regular.")
    return archivo
