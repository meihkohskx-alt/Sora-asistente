# -*- coding: utf-8 -*-
"""Fondos: Sora controla los fondos de pantalla animados (mpvpaper) por voz.

NO reemplaza nada de lo que ya tienes (wallpaper.lua, Super+Tab, los selectores, los colores dinámicos): habla con
mpvpaper por el mismo socket (/tmp/mpvpaper.sock) y usa los mismos archivos de estado, así que todo sigue en armonía:
  * ~/.cache/last-wallpaper   -> se actualiza en cada cambio (el fondo que cargará la laptop al encender)
  * ~/.cache/mpvpaper-index   -> se sincroniza, así Super+Tab continúa desde el fondo que Sora puso
  * wallpaper-colors.py sync  -> se llama tras cada cambio (solo actúa si tus colores dinámicos están activos)

HABILIDADES
  fondo_cambiar       aleatorio, siguiente (como Super+Tab), anterior, favorito, por nombre, claro/oscuro; N veces seguidas
  fondo_automatico    cambio automático: cada X tiempo, o cada vez que termine el video (o cada N repeticiones);
                      aleatorio / en orden / solo favoritos; opcional según la hora del día
  fondo_marcar        favorito, quitar favorito, excluir ("no quiero ver más este"), volver a permitir
  fondo_info          qué fondo hay, favoritos, excluidos, resumen, estado del cambio automático
  fondo_video         pausar, reanudar, reiniciar el video, velocidad
  fondo_colores       activar/desactivar los colores dinámicos del sistema (lo mismo que Super+Espacio)
  fondo_reiniciar     vuelve a lanzar mpvpaper si se cerró

AJUSTES (opcionales, en .env junto a sora.py)
    SORA_FONDOS_DIR=/ruta/a/fondos     <- por defecto ~/Videos/Wallpapers
    SORA_FONDOS_SOCKET=/tmp/mpvpaper.sock

El módulo nunca borra archivos: "excluir" solo lo saca de la rotación de Sora.
"""
import difflib
import json
import os
import random
import re
import shutil
import socket
import subprocess
import threading
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor

try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))
except ImportError:
    pass

HOME = os.path.expanduser("~")
DIR_FONDOS = os.path.normpath(os.getenv("SORA_FONDOS_DIR", os.path.join(HOME, "Videos", "Wallpapers")))
SOCKET = os.getenv("SORA_FONDOS_SOCKET", "/tmp/mpvpaper.sock")
ARCHIVO_ULTIMO = os.path.join(HOME, ".cache", "last-wallpaper")
ARCHIVO_INDICE = os.path.join(HOME, ".cache", "mpvpaper-index")
SCRIPT_COLORES = os.path.join(HOME, ".config", "hypr", "scripts", "wallpaper-colors.py")
LOG_MPVPAPER = os.path.join(HOME, ".cache", "mpvpaper.log")
ARCHIVO_ESTADO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fondos_estado.json")
# Las mismas opciones con las que wallpaper.lua lanza mpvpaper
OPCIONES_MPV = f"no-audio --loop-file --hwdec --input-ipc-server={SOCKET}"

EXT_VIDEO = (".mp4", ".mkv", ".webm", ".mov", ".gif")
EXT_IMAGEN = (".png", ".jpg", ".jpeg")
INCLUIR_IMAGENES = True          # el selector también lista imágenes; ponga False para rotar solo videos

PAUSA_ENTRE_CAMBIOS = 1.0        # segundos entre cambios cuando pide "cambia tres fondos"
MIN_INTERVALO = 10               # el cambio automático por tiempo no baja de esto
MARGEN_FIN = 0.6                 # se cambia faltando este tiempo para que acabe el video (sin mostrar el reinicio)
SEG_IMAGEN = 300                 # una imagen fija se cambia cada tanto en el modo "al terminar el video"
HORA_DIA = (7, 19)               # de 7:00 a 18:59 "claros"; el resto "oscuros" (modo según la hora)
PORCION_BRILLO = 0.4             # "claros" = el 40 % más brillante de su colección; "oscuros" = el 40 % más oscuro
MAX_HISTORIAL = 40

_lock_ipc = threading.Lock()
_lock_estado = threading.RLock()
_estado = None
_auto = {"hilo": None, "parar": None, "cfg": None, "cambios": 0, "t_cambio": 0.0}


# ==========================================
# UTILIDADES DE TEXTO
# ==========================================
def _norm(t):
    t = unicodedata.normalize("NFKD", str(t or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", t.lower()).strip()


def _txt(v):
    return "" if v is None else str(v).strip()


_NUMEROS = {"un": 1, "uno": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
            "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "quince": 15, "veinte": 20,
            "treinta": 30, "cuarenta": 40, "cincuenta": 50, "sesenta": 60}


def _numero(v, defecto=None):
    """Número (decimal) dentro de un valor: 3, '3', 'tres', '1.5'. `defecto` si no hay."""
    if isinstance(v, bool):
        return defecto
    if isinstance(v, (int, float)):
        return float(v)
    t = _norm(v)
    m = re.search(r"\d+(?:[.,]\d+)?", t)
    if m:
        return float(m.group(0).replace(",", "."))
    for palabra in t.split():
        if palabra in _NUMEROS:
            return float(_NUMEROS[palabra])
    return defecto


def _entero(v, defecto):
    n = _numero(v, None)
    return defecto if n is None else int(n)


def _clamp(v, minimo, maximo):
    return max(minimo, min(maximo, v))


def _si(v):
    if isinstance(v, bool):
        return v
    return _norm(v) in ("true", "si", "yes", "1", "verdadero", "claro", "activar", "activado")


def _segundos(cada, unidad=""):
    """'10 minutos', 'cada hora', 'media hora', ('5', 'segundos')... -> segundos (o None)."""
    t = _norm(f"{cada} {unidad}")
    if not t:
        return None
    if "media hora" in t:
        return 1800.0
    if "cuarto de hora" in t:
        return 900.0
    n = _numero(t, None)
    if re.search(r"\bhoras?\b|\bhrs?\b|\bh\b", t):
        mult = 3600
    elif "min" in t:
        mult = 60
    elif "seg" in t or re.search(r"\bs\b", t):
        mult = 1
    else:
        mult = 60 if n is not None else None       # "cada 10" -> se asume minutos
    if mult is None:
        return None
    return (1.0 if n is None else n) * mult


def _fmt_seg(s):
    s = int(round(s))
    if s < 60:
        return f"{s} segundo{'s' if s != 1 else ''}"
    if s < 3600:
        m, r = divmod(s, 60)
        txt = f"{m} minuto{'s' if m != 1 else ''}"
        return txt + (f" y {r} segundos" if r else "")
    h, r = divmod(s, 3600)
    m = r // 60
    txt = f"{h} hora{'s' if h != 1 else ''}"
    return txt + (f" y {m} minutos" if m else "")


def _pl(n, sing, plur):
    return f"{n} {sing if n == 1 else plur}"


def _n(path):
    """Nombre de un fondo para decirlo en voz alta."""
    base = os.path.splitext(os.path.basename(path))[0]
    return re.sub(r"\s+", " ", re.sub(r"[_\-.]+", " ", base)).strip()[:60]


# ==========================================
# ESTADO PERSISTENTE (favoritos, excluidos, historial, brillo)
# ==========================================
def _vacio():
    return {"favoritos": [], "excluidos": [], "historial": [], "brillo": {}, "auto": None}


def _est():
    global _estado
    with _lock_estado:
        if _estado is None:
            base = _vacio()
            try:
                with open(ARCHIVO_ESTADO, encoding="utf-8") as f:
                    datos = json.load(f)
                base.update({k: v for k, v in datos.items() if k in base})
            except (OSError, ValueError):
                pass
            _estado = base
        return _estado


def _guardar():
    with _lock_estado:
        try:
            tmp = ARCHIVO_ESTADO + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(_estado, f, ensure_ascii=False, indent=1)
            os.replace(tmp, ARCHIVO_ESTADO)
        except OSError as e:
            print(f"[Fondos] No pude guardar el estado: {e}")


def _rel(path):
    return os.path.relpath(path, DIR_FONDOS)


def _abs(rel):
    return os.path.normpath(os.path.join(DIR_FONDOS, rel))


# ==========================================
# HABLAR CON MPVPAPER
# ==========================================
def _mpv(*cmd, timeout=1.5):
    """Envía un comando a mpvpaper. Devuelve (ok, dato)."""
    with _lock_ipc:
        try:
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.settimeout(timeout)
                s.connect(SOCKET)
                s.sendall((json.dumps({"command": list(cmd)}) + "\n").encode())
                buf = b""
                while True:
                    chunk = s.recv(4096)
                    if not chunk:
                        return False, None
                    buf += chunk
                    while b"\n" in buf:
                        linea, buf = buf.split(b"\n", 1)
                        try:
                            msg = json.loads(linea)
                        except ValueError:
                            continue
                        if "error" in msg:                  # los eventos de mpv no traen "error"
                            return msg["error"] == "success", msg.get("data")
        except OSError:
            return False, None


def _prop(nombre):
    ok, dato = _mpv("get_property", nombre)
    return dato if ok else None


def _ruta_actual():
    r = _prop("path")
    return os.path.normpath(r) if isinstance(r, str) and r else None


def _actual():
    """Fondo actual: lo que reproduce mpvpaper o, si no responde, el último guardado."""
    r = _ruta_actual()
    if r:
        return r
    try:
        with open(ARCHIVO_ULTIMO, encoding="utf-8") as f:
            r = f.read().strip()
        return os.path.normpath(r) if r else None
    except OSError:
        return None


def _mpvpaper_activo():
    try:
        return subprocess.run(["pgrep", "-x", "mpvpaper"], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return True       # sin pgrep no se puede saber: no se intenta relanzar


def _lanzar_mpvpaper(path):
    """Arranca mpvpaper igual que wallpaper.lua. True si el socket responde."""
    if not shutil.which("mpvpaper"):
        return False
    try:
        os.remove(SOCKET)
    except OSError:
        pass
    env = {k: v for k, v in os.environ.items() if k != "LD_PRELOAD"}
    try:
        os.makedirs(os.path.dirname(LOG_MPVPAPER), exist_ok=True)
        with open(LOG_MPVPAPER, "a") as log:
            subprocess.Popen(["mpvpaper", "-o", OPCIONES_MPV, "*", path], stdin=subprocess.DEVNULL,
                             stdout=log, stderr=log, start_new_session=True, env=env)
    except OSError as e:
        print(f"[Fondos] No pude lanzar mpvpaper: {e}")
        return False
    for _ in range(40):
        time.sleep(0.25)
        if _mpv("get_property", "mpv-version")[0]:
            return True
    return False


# ==========================================
# BIBLIOTECA DE FONDOS
# ==========================================
def _listar():
    exts = EXT_VIDEO + (EXT_IMAGEN if INCLUIR_IMAGENES else ())
    encontrados = []
    for raiz, _, archivos in os.walk(DIR_FONDOS):
        for f in archivos:
            if f.lower().endswith(exts):
                encontrados.append(os.path.normpath(os.path.join(raiz, f)))
    return sorted(encontrados, key=lambda p: os.path.basename(p).lower())


def _orden_ciclo():
    """Los mismos archivos y en el mismo orden que usa mpvpaper-cycle.sh (Super+Tab)."""
    cmd = ('find "$WD" -maxdepth 1 -type f \\( -iname "*.mp4" -o -iname "*.webm" -o -iname "*.mkv" \\) | sort')
    try:
        r = subprocess.run(["bash", "-c", cmd], env={**os.environ, "WD": DIR_FONDOS}, capture_output=True,
                           text=True, timeout=10, stdin=subprocess.DEVNULL)
        return [os.path.normpath(l) for l in r.stdout.splitlines() if l.strip()]
    except (OSError, subprocess.TimeoutExpired):
        return []


def _orden_biblioteca(todos):
    """Primero el orden de Super+Tab; después el resto (subcarpetas, imágenes) por nombre."""
    conjunto = set(todos)
    ciclo = [p for p in _orden_ciclo() if p in conjunto]
    vistos = set(ciclo)
    return ciclo + [p for p in todos if p not in vistos]


def _medir_brillo(path):
    """Brillo medio (0-255) de un fotograma representativo, o None."""
    for ss in ("1", "0"):
        try:
            r = subprocess.run(["ffmpeg", "-v", "error", "-ss", ss, "-i", path, "-frames:v", "1",
                                "-vf", "thumbnail=30,scale=16:16,format=gray", "-f", "rawvideo", "-"],
                               capture_output=True, timeout=40, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if r.returncode == 0 and len(r.stdout) >= 256:
            return sum(r.stdout[:256]) / 256.0
    return None


def _asegurar_brillo(paths, hablar=None):
    """Brillo de cada fondo (con caché en el estado). Devuelve {ruta: brillo}."""
    est = _est()
    res, faltan = {}, []
    with _lock_estado:
        for p in paths:
            try:
                mt = os.path.getmtime(p)
            except OSError:
                continue
            ent = est["brillo"].get(_rel(p))
            if ent and abs(ent[1] - mt) < 1:
                res[p] = ent[0]
            else:
                faltan.append((p, mt))
    if faltan:
        if hablar and len(faltan) > 6:
            hablar("Estoy midiendo el brillo de sus fondos por primera vez, señor. Tardo unos segundos.")
        with ThreadPoolExecutor(max_workers=3) as pool:
            for (p, mt), lum in zip(faltan, pool.map(lambda x: _medir_brillo(x[0]), faltan)):
                if lum is not None:
                    res[p] = lum
                    with _lock_estado:
                        est["brillo"][_rel(p)] = [lum, mt]
        _guardar()
    return res


def _brillo_por_hora():
    return "claro" if HORA_DIA[0] <= time.localtime().tm_hour < HORA_DIA[1] else "oscuro"


def _brillo_pedido(v):
    """'claro' | 'oscuro' | None. Acepta 'de noche', 'segun la hora'..."""
    t = _norm(v)
    if not t:
        return None
    if "hora" in t:
        return "hora"
    if "oscur" in t or "noche" in t:
        return "oscuro"
    if "clar" in t or "dia" in t:
        return "claro"
    return None


def _filtrar_nombre(paths, filtro):
    tokens = [t for t in _norm(filtro).split() if t not in _VACIAS]
    if not tokens:
        return paths
    exactos = [p for p in paths if all(t in _norm(_n(p) + " " + os.path.basename(p)) for t in tokens)]
    return exactos or _buscar(filtro, paths)     # si no hay exactos, búsqueda aproximada

def _candidatos(brillo=None, solo_favoritos=False, hablar=None, filtro=""):
    todos = _listar()
    excl = set(_est()["excluidos"])
    base = [p for p in todos if _rel(p) not in excl]
    if filtro:
        base = _filtrar_nombre(base, filtro)
    c = base
    if solo_favoritos:
        fav = set(_est()["favoritos"])
        c = [p for p in c if _rel(p) in fav]
    if brillo == "hora":
        brillo = _brillo_por_hora()
    if brillo in ("claro", "oscuro") and c:
        lum = _asegurar_brillo(base, hablar)
        medidos = sorted((p for p in base if p in lum), key=lambda p: lum[p])
        if medidos:
            k = max(1, int(len(medidos) * PORCION_BRILLO))
            grupo = set(medidos[:k] if brillo == "oscuro" else medidos[-k:])
            filtrados = [p for p in c if p in grupo]
            if filtrados:
                c = filtrados
    return c


def _aleatorio(c, actual):
    hist = _est()["historial"]
    recientes = {_abs(r) for r in hist[-min(len(c) // 2, 12):]} if hist else set()
    pool = [p for p in c if p not in recientes and p != actual] or [p for p in c if p != actual] or c
    return random.choice(pool)


def _vecino(c, actual, paso):
    orden = [p for p in _orden_biblioteca(_listar()) if p in set(c)]
    if not orden:
        return None
    if actual in orden:
        return orden[(orden.index(actual) + paso) % len(orden)]
    return orden[0] if paso > 0 else orden[-1]


_VACIAS = {"el", "la", "los", "las", "de", "del", "un", "una", "uno", "fondo", "fondos", "wallpaper", "con", "que",
           "tenga", "tema", "en", "y", "ese", "este", "ponme", "pon"}


def _buscar(consulta, base):
    """Fondos de `base` que mejor coinciden con lo dicho (tolera errores del reconocimiento de voz)."""
    tokens = [t for t in _norm(consulta).split() if t not in _VACIAS] or _norm(consulta).split()
    if not tokens:
        return []
    puntuados = []
    for p in base:
        nombre = _norm(_n(p))
        palabras = nombre.split()
        aciertos = sum(1 for t in tokens if t in nombre or any(
            difflib.SequenceMatcher(None, t, w).ratio() >= 0.8 for w in palabras))
        puntuados.append((aciertos / len(tokens), p))
    mejor = max((s for s, _ in puntuados), default=0)
    return [p for s, p in puntuados if s == mejor] if mejor >= 0.5 else []


# ==========================================
# APLICAR UN FONDO
# ==========================================
_col = {"path": None, "hilo": None}
_lock_col = threading.Lock()


def _sincronizar_colores(path):
    """wallpaper-colors.py sync, en segundo plano y sin amontonar ejecuciones si se cambia muy seguido."""
    if not os.path.isfile(SCRIPT_COLORES):
        return
    with _lock_col:
        _col["path"] = path
        if _col["hilo"] is not None:
            return                       # el hilo en curso recogerá la ruta más reciente
        _col["hilo"] = threading.Thread(target=_bucle_colores, daemon=True, name="sora-fondos-colores")
        _col["hilo"].start()


def _bucle_colores():
    time.sleep(0.8)                      # deja que mpv empiece a reproducir el nuevo fondo
    while True:
        with _lock_col:
            p = _col["path"]
            _col["path"] = None
            if p is None:
                _col["hilo"] = None
                return
        try:
            subprocess.run([SCRIPT_COLORES, "sync", p], timeout=200, stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except (OSError, subprocess.TimeoutExpired):
            pass


def _sincronizar_indice(path):
    """Que Super+Tab continúe desde este fondo."""
    lista = _orden_ciclo()
    if path in lista:
        try:
            os.makedirs(os.path.dirname(ARCHIVO_INDICE), exist_ok=True)
            with open(ARCHIVO_INDICE, "w") as f:
                f.write(str(lista.index(path)))
        except OSError:
            pass


def _poner(path, historial=True, colores=True, lanzar=False):
    """Pone `path` de fondo. Devuelve 'ok', 'lanzado' (tuvo que arrancar mpvpaper) o None si falló."""
    path = os.path.normpath(path)
    if not os.path.isfile(path):
        return None
    previo = _ruta_actual()
    ok, _ = _mpv("loadfile", path, "replace")
    resultado = "ok"
    if not ok:
        if lanzar and not _mpvpaper_activo() and _lanzar_mpvpaper(path):
            resultado = "lanzado"
        else:
            return None
    try:
        os.makedirs(os.path.dirname(ARCHIVO_ULTIMO), exist_ok=True)
        with open(ARCHIVO_ULTIMO, "w", encoding="utf-8") as f:
            f.write(path)
    except OSError:
        pass
    if historial:
        with _lock_estado:
            h = _est()["historial"]
            for ruta in (previo, path):
                if ruta and (not h or h[-1] != _rel(ruta)):
                    h.append(_rel(ruta))
            del h[:-MAX_HISTORIAL]
        _guardar()
    _sincronizar_indice(path)
    if colores:
        _sincronizar_colores(path)
    return resultado


def _aplicar(path, hablar, **kw):
    r = _poner(path, lanzar=True, **kw)
    if r == "lanzado":
        hablar("El fondo animado no estaba en marcha, así que lo inicié, señor.")
    elif r is None:
        hablar("No logro comunicarme con el fondo animado, señor. Dígame «reinicia el fondo animado» e intento de nuevo.")
    return r is not None


# ==========================================
# CAMBIAR
# ==========================================
def _modo(v):
    m = _norm(v)
    if any(w in m for w in ("aleator", "azar", "random", "sorpres")):
        return "aleatorio"
    if any(w in m for w in ("anterior", "atras", "previo", "regres", "vuelve")):
        return "anterior"
    if "favorit" in m:
        return "favorito"
    if any(w in m for w in ("siguiente", "next", "adelante", "secuenc")):
        return "siguiente"
    return ""


def _retroceder(hablar):
    actual = _ruta_actual()
    with _lock_estado:
        h = _est()["historial"]
        if actual and h and h[-1] == _rel(actual):
            h.pop()
        while h and (not os.path.isfile(_abs(h[-1])) or (actual and _abs(h[-1]) == actual)):
            h.pop()
        destino = _abs(h[-1]) if h else None
    if not destino:
        _guardar()
        hablar("No tengo registrado un fondo anterior, señor.")
        return
    if _aplicar(destino, hablar, historial=False):
        _guardar()
        hablar(f"Volví a {_n(destino)}, señor.")


def _fondo_cambiar(p, hablar, ctx):
    if not os.path.isdir(DIR_FONDOS):
        hablar("No encuentro la carpeta de fondos, señor.")
        return
    nombre = _txt(p.get("nombre"))
    modo = "nombre" if nombre else (_modo(p.get("modo")) or "siguiente")
    brillo = _brillo_pedido(p.get("brillo"))
    veces = _clamp(_entero(p.get("veces"), 1), 1, 30)
    pausa = _clamp(_numero(p.get("pausa"), PAUSA_ENTRE_CAMBIOS), 0.3, 15)

    if modo == "anterior":
        _retroceder(hablar)
        return

    if modo == "nombre":
        coincidencias = _buscar(nombre, _listar())
        if not coincidencias:
            hablar(f"No encontré ningún fondo parecido a {nombre}, señor.")
            return
        elegido = random.choice(coincidencias)
        if _aplicar(elegido, hablar):
            extra = f" Había {len(coincidencias)} que coincidían; escogí uno." if len(coincidencias) > 1 else ""
            hablar(f"Puse {_n(elegido)}, señor.{extra}")
        return

    actual = _actual()
    elegido = None
    for i in range(veces):
        c = _candidatos(brillo=brillo, solo_favoritos=(modo == "favorito"), hablar=hablar)
        if not c:
            hablar("Aún no tiene fondos favoritos, señor. Dígame «marca este fondo como favorito»."
                   if modo == "favorito" else "No encuentro fondos para rotar, señor.")
            return
        elegido = _aleatorio(c, actual) if modo in ("aleatorio", "favorito") else _vecino(c, actual, +1)
        if not elegido or not _aplicar(elegido, hablar, colores=(i == veces - 1)):
            return
        actual = elegido
        if i < veces - 1:
            time.sleep(pausa)

    etiqueta = {"aleatorio": "aleatorio", "favorito": "favorito", "siguiente": "siguiente"}[modo]
    if brillo:
        etiqueta += " " + ("de noche" if brillo == "oscuro" else "de día" if brillo == "claro" else "según la hora")
    if veces > 1:
        hablar(f"Listo, señor. Cambié {veces} veces y me quedé en {_n(elegido)}.")
    else:
        hablar(f"Pasé al siguiente fondo, {_n(elegido)}." if modo == "siguiente" else f"Elegí un fondo {etiqueta}, {_n(elegido)}.")


# ==========================================
# CAMBIO AUTOMÁTICO
# ==========================================
def _describir_auto(cfg):
    if cfg["disparador"] == "tiempo":
        cuando = f"cada {_fmt_seg(cfg['segundos'])}"
    elif cfg["repeticiones"] <= 1:
        cuando = "cada vez que termine el video"
    else:
        cuando = f"cada {cfg['repeticiones']} repeticiones del video"
    modo = {"aleatorio": "al azar", "secuencial": "en orden", "favoritos": "solo entre sus favoritos"}[cfg["modo"]]
    extra = ""
    if cfg.get("brillo") == "hora":
        extra = ", claros de día y oscuros de noche"
    elif cfg.get("brillo"):
        extra = f", solo {'claros' if cfg['brillo'] == 'claro' else 'oscuros'}"
    if cfg.get("filtro"):
        extra += f", solo los que tengan «{cfg['filtro']}» en el nombre"
    return f"{cuando}, {modo}{extra}"


def _elegir_para(cfg, actual):
    c = _candidatos(brillo=cfg.get("brillo"), solo_favoritos=(cfg["modo"] == "favoritos"),
                    filtro=cfg.get("filtro", ""))
    if not c:
        c = _candidatos()
    if not c:
        return None
    return _vecino(c, actual, +1) if cfg["modo"] == "secuencial" else _aleatorio(c, actual)


def _auto_terminar(parar):
    """Marca el cambio automático como detenido (si sigue siendo este mismo)."""
    if _auto["parar"] is parar:
        _auto["hilo"] = None
        _auto["cfg"] = None
        with _lock_estado:
            _est()["auto"] = None
        _guardar()


def _auto_bucle(cfg, parar, hablar):
    ref, pasadas, ult_pos, fallos = None, 0, None, 0
    t_ini = time.monotonic()
    while not parar.is_set():
        espera = 1.0
        try:
            ahora = time.monotonic()
            toca = False
            actual = _ruta_actual()
            if actual and actual != ref:           # cambió el fondo (nosotros, Super+Tab, un selector): se reinicia la cuenta
                ref, t_ini, pasadas, ult_pos = actual, ahora, 0, None
                _auto["t_cambio"] = ahora

            if cfg["disparador"] == "tiempo":
                toca = actual is not None and ahora - t_ini >= cfg["segundos"]
                espera = _clamp(cfg["segundos"] - (ahora - t_ini), 0.2, 1.0)
            else:
                espera = 0.25
                if actual and actual.lower().endswith(EXT_IMAGEN):
                    toca = ahora - t_ini >= SEG_IMAGEN
                elif actual:
                    pos, dur = _prop("time-pos"), _prop("duration")
                    if isinstance(pos, (int, float)) and isinstance(dur, (int, float)) and dur > 1:
                        if ult_pos is not None and pos < ult_pos - 0.5:
                            pasadas += 1            # el video dio una vuelta completa
                        ult_pos = pos
                        reps = cfg["repeticiones"]
                        toca = pasadas >= reps or (pasadas + 1 >= reps and dur - pos <= MARGEN_FIN)

            if toca:
                nuevo = _elegir_para(cfg, actual)
                if nuevo and _poner(nuevo) is not None:
                    fallos = 0
                    _auto["cambios"] += 1
                    ref, t_ini, pasadas, ult_pos = nuevo, time.monotonic(), 0, None
                    _auto["t_cambio"] = t_ini
                    limite = cfg.get("cambios") or 0
                    if limite and _auto["cambios"] >= limite:
                        _auto_terminar(parar)
                        hablar(f"Señor, ya hice {_pl(limite, 'cambio', 'cambios')} de fondo, como me pidió; dejo de cambiarlos solo.")
                        return
                    espera = 1.5                    # deja que mpv cargue antes de volver a mirar
                else:
                    fallos += 1
                    espera = 5.0
                    if fallos >= 3:
                        _auto_terminar(parar)
                        hablar("Detuve el cambio automático de fondos porque el fondo animado no responde, señor.")
                        return
        except Exception as e:                       # el hilo nunca debe morir por un fallo suelto
            print(f"[Fondos] Error en el cambio automático: {e}")
            espera = 3.0
        parar.wait(espera)


def _auto_iniciar(cfg, hablar):
    _auto_detener()
    parar = threading.Event()
    hilo = threading.Thread(target=_auto_bucle, args=(cfg, parar, hablar), daemon=True, name="sora-fondos-auto")
    _auto.update(hilo=hilo, parar=parar, cfg=cfg, cambios=0, t_cambio=time.monotonic())
    with _lock_estado:
        _est()["auto"] = cfg if cfg.get("permanente") else None
    _guardar()
    hilo.start()


def _auto_detener():
    if _auto["hilo"] is None:
        return False
    _auto["parar"].set()
    _auto["hilo"] = None
    _auto["cfg"] = None
    with _lock_estado:
        _est()["auto"] = None
    _guardar()
    return True


def _leer_frecuencia(texto, unidad=""):
    """('video', repeticiones) | ('tiempo', segundos) | None, a partir de lo que dijo."""
    t = _norm(texto)
    if re.search(r"termin|acab|final|video|veces", t) and not re.search(r"\b(segundo|minuto|hora)", t):
        return ("video", max(1, _entero(texto, 1)) if re.search(r"\bveces\b|\bvez\b", t) and _numero(t) else 1)
    s = _segundos(texto, unidad)
    return ("tiempo", s) if s else None


def _fondo_automatico(p, hablar, ctx):
    ctx = ctx or {}
    accion = _norm(p.get("accion"))
    if any(w in accion for w in ("deten", "para", "apag", "cancel", "desactiv", "stop", "quita", "termina")):
        hablar("Listo, señor. Ya no cambiaré el fondo automáticamente." if _auto_detener()
               else "El cambio automático de fondos no estaba activo, señor.")
        return
    if any(w in accion for w in ("estado", "info", "como va", "esta")):
        _decir_auto(hablar)
        return

    if not os.path.isdir(DIR_FONDOS):
        hablar("No encuentro la carpeta de fondos, señor.")
        return
    modo_t = _norm(p.get("modo"))
    modo = ("favoritos" if "favorit" in modo_t else
            "secuencial" if any(w in modo_t for w in ("secuenc", "orden", "siguiente")) else "aleatorio")
    cfg = {"modo": modo, "brillo": _brillo_pedido(p.get("brillo")), "repeticiones": 1,
           "cambios": _clamp(_entero(p.get("cambios"), 0), 0, 10000), "permanente": _si(p.get("permanente"))}
    cfg["filtro"] = _txt(p.get("nombre") or p.get("filtro"))

    freq = None
    if _si(p.get("al_terminar")):
        freq = ("video", _clamp(_entero(p.get("repeticiones"), 1), 1, 50))
    elif _txt(p.get("cada")):
        freq = _leer_frecuencia(_txt(p.get("cada")), _txt(p.get("unidad")))
        if freq and freq[0] == "video":
            freq = ("video", _clamp(_entero(p.get("repeticiones"), freq[1]), 1, 50))
    if freq is None and ctx.get("preguntar"):
        resp = ctx["preguntar"]("¿Cada cuánto quiere que cambie el fondo, señor? Dígame un tiempo, como cada diez "
                                "minutos, o cada vez que termine el video.")
        freq = _leer_frecuencia(resp or "")
    if freq is None:
        hablar("No logré entender cada cuánto, señor. Pídamelo de nuevo, por ejemplo: cambia el fondo cada diez minutos.")
        return

    aviso = ""
    if freq[0] == "tiempo":
        seg = freq[1]
        if seg < MIN_INTERVALO:
            seg, aviso = MIN_INTERVALO, f" Lo dejé en {MIN_INTERVALO} segundos, que es lo mínimo."
        cfg.update(disparador="tiempo", segundos=float(seg))
    else:
        cfg.update(disparador="video", repeticiones=int(freq[1]))

    if cfg["modo"] == "favoritos" and not _est()["favoritos"]:
        hablar("Aún no tiene fondos favoritos, señor; primero márquelos y luego se lo configuro.")
        return
    if cfg["filtro"]:
        coinciden = len(_candidatos(filtro=cfg["filtro"]))
        if coinciden == 0:
            hablar(f"No tengo ningún fondo con {cfg['filtro']} en su nombre, señor.")
            return
        print(f"[Fondos] filtro={cfg['filtro']!r} coinciden={coinciden} params={p}")
        if coinciden == 1:
            unico = _candidatos(filtro=cfg["filtro"])[0]
            if _aplicar(unico, hablar):
                hablar(f"Solo hay un fondo con {cfg['filtro']} en su nombre, señor: {_n(unico)}. "
                       "Lo puse; no hace falta rotar.")
            return
    _auto_iniciar(cfg, hablar)
    limite = f" Me detendré tras {cfg['cambios']} cambios." if cfg["cambios"] else ""
    fijo = " Lo recordaré aunque me reinicie." if cfg["permanente"] else ""
    hablar(f"Listo, señor. Cambiaré el fondo {_describir_auto(cfg)}.{aviso}{limite}{fijo}")


def _decir_auto(hablar):
    cfg = _auto["cfg"]
    if _auto["hilo"] is None or not cfg:
        hablar("El cambio automático de fondos está apagado, señor.")
        return
    txt = f"Estoy cambiando el fondo {_describir_auto(cfg)}. Llevo {_pl(_auto['cambios'], 'cambio', 'cambios')}."
    if cfg["disparador"] == "tiempo":
        falta = cfg["segundos"] - (time.monotonic() - _auto["t_cambio"])
        txt += f" El próximo es en {_fmt_seg(max(falta, 1))}."
    hablar(txt)


# ==========================================
# FAVORITOS Y EXCLUIDOS
# ==========================================
def _fondo_marcar(p, hablar, ctx):
    marca = _norm(p.get("marca"))
    nombre = _txt(p.get("nombre"))
    if any(w in marca for w in ("excl", "no quiero", "ocult", "bloque", "descart")):
        accion = "excluir"
    elif any(w in marca for w in ("permit", "mostrar", "reactiv", "incluir", "volver")):
        accion = "permitir"
    elif any(w in marca for w in ("quit", "desmarc", "saca", "borra")) and "favorit" in marca:
        accion = "quitar_fav"
    elif "favorit" in marca or "agreg" in marca or "guarda" in marca:
        accion = "favorito"
    else:
        hablar("¿Desea marcarlo como favorito o excluirlo de la rotación, señor?")
        return
    est = _est()

    if accion == "permitir" and _norm(nombre) in ("todos", "todo", "todos los fondos"):
        with _lock_estado:
            n = len(est["excluidos"])
            est["excluidos"].clear()
        _guardar()
        hablar(f"Listo, señor. Volví a permitir {_pl(n, 'fondo', 'fondos')}." if n else "No había ningún fondo excluido, señor.")
        return

    if nombre:
        if accion == "permitir":
            base = [_abs(r) for r in est["excluidos"]]
        elif accion == "quitar_fav":
            base = [_abs(r) for r in est["favoritos"]]
        else:
            base = _listar()
        encontrados = _buscar(nombre, [b for b in base if os.path.isfile(b)])
        if not encontrados:
            hablar(f"No encontré ningún fondo como {nombre}, señor.")
            return
        if len(encontrados) > 1:
            hablar("Hay varios que coinciden: " + ", ".join(_n(x) for x in encontrados[:4]) +
                   ". Dígame cuál, señor.")
            return
        destino = encontrados[0]
    else:
        destino = _actual()
        if not destino:
            hablar("No sé cuál es el fondo actual, señor.")
            return
    r, nom = _rel(destino), _n(destino)

    with _lock_estado:
        if accion == "favorito":
            ya = r in est["favoritos"]
            if not ya:
                est["favoritos"].append(r)
            if r in est["excluidos"]:
                est["excluidos"].remove(r)
        elif accion == "quitar_fav":
            ya = r not in est["favoritos"]
            if not ya:
                est["favoritos"].remove(r)
        elif accion == "excluir":
            ya = r in est["excluidos"]
            if not ya:
                est["excluidos"].append(r)
            if r in est["favoritos"]:
                est["favoritos"].remove(r)
        else:
            ya = r not in est["excluidos"]
            if not ya:
                est["excluidos"].remove(r)
    _guardar()

    if accion == "favorito":
        hablar(f"{nom} ya era favorito, señor." if ya else f"Listo, señor. {nom} es ahora uno de sus favoritos.")
    elif accion == "quitar_fav":
        hablar(f"{nom} no era favorito, señor." if ya else f"Listo, señor. Quité {nom} de sus favoritos.")
    elif accion == "permitir":
        hablar(f"{nom} no estaba excluido, señor." if ya else f"Listo, señor. {nom} vuelve a la rotación.")
    else:
        hablar(f"Listo, señor. No volveré a ponerle {nom}; no lo borré, solo lo saqué de mi rotación.")
        if _actual() == destino:
            c = _candidatos()
            if c:
                _aplicar(_aleatorio(c, destino), hablar)


# ==========================================
# INFORMACIÓN
# ==========================================
def _fondo_info(p, hablar, ctx):
    ctx = ctx or {}
    q = _norm(p.get("consulta"))
    est = _est()
    if "favorit" in q:
        favs = [_n(_abs(r)) for r in est["favoritos"] if os.path.isfile(_abs(r))]
        if not favs:
            hablar("Aún no tiene fondos favoritos, señor.")
            return
        if ctx.get("mostrar"):
            ctx["mostrar"]("Fondos favoritos:\n" + "\n".join(favs))
        hablar(f"Tiene {_pl(len(favs), 'favorito', 'favoritos')}: " + ", ".join(favs[:5]) + ("… Los demás están en el chat." if len(favs) > 5 else "."))
    elif "excl" in q:
        ex = [_n(_abs(r)) for r in est["excluidos"] if os.path.isfile(_abs(r))]
        if not ex:
            hablar("No tiene ningún fondo excluido, señor.")
            return
        if ctx.get("mostrar"):
            ctx["mostrar"]("Fondos excluidos:\n" + "\n".join(ex))
        hablar(f"Tiene {_pl(len(ex), 'excluido', 'excluidos')}: " + ", ".join(ex[:5]) + ("… Los demás están en el chat." if len(ex) > 5 else "."))
    elif "autom" in q:
        _decir_auto(hablar)
    elif any(w in q for w in ("resumen", "cuant", "estadist", "total")):
        todos = _listar()
        hablar(f"Tiene {_pl(len(todos), 'fondo', 'fondos')}, {_pl(len(est['favoritos']), 'favorito', 'favoritos')} y "
               f"{_pl(len(est['excluidos']), 'excluido', 'excluidos')}, señor. "
               + ("El cambio automático está activo." if _auto["hilo"] else "El cambio automático está apagado."))
    else:
        actual = _actual()
        if not actual:
            hablar("No sé qué fondo tiene puesto, señor.")
            return
        extra = " Es uno de sus favoritos." if _rel(actual) in est["favoritos"] else ""
        hablar(f"Tiene puesto {_n(actual)}, señor.{extra}")


# ==========================================
# VIDEO, COLORES, REINICIO
# ==========================================
def _fondo_video(p, hablar, ctx):
    a = _norm(p.get("accion"))
    vel = _txt(p.get("velocidad"))
    if vel or "veloc" in a or any(w in a for w in ("lento", "rapido", "acelera", "normal")):
        v = _norm(vel or a)
        actual = _prop("speed")
        actual = float(actual) if isinstance(actual, (int, float)) else 1.0
        if "mas lento" in v or "lento" in v or "despacio" in v or "frena" in v:
            nueva = actual * 0.75 if not _numero(v) else _numero(v)
        elif "mas rapido" in v or "rapido" in v or "acelera" in v:
            nueva = actual * 1.25 if not _numero(v) else _numero(v)
        elif "normal" in v:
            nueva = 1.0
        else:
            nueva = _numero(v, None)
        if nueva is None:
            hablar("¿A qué velocidad lo quiere, señor?")
            return
        nueva = round(_clamp(nueva, 0.25, 3.0), 2)
        ok, _ = _mpv("set_property", "speed", nueva)
        hablar(f"Listo, señor. El fondo va a velocidad {nueva}." if ok else "No logro comunicarme con el fondo animado, señor.")
        return
    if any(w in a for w in ("pausa", "deten", "congela", "pausar")):
        ok, _ = _mpv("set_property", "pause", True)
        hablar("Fondo en pausa, señor." if ok else "No logro comunicarme con el fondo animado, señor.")
    elif any(w in a for w in ("reanud", "continu", "play", "reproduc", "mueve", "activa")):
        ok, _ = _mpv("set_property", "pause", False)
        hablar("Fondo en movimiento, señor." if ok else "No logro comunicarme con el fondo animado, señor.")
    elif any(w in a for w in ("reinici", "empez", "inicio", "comienzo", "desde cero")):
        ok, _ = _mpv("seek", 0, "absolute")
        hablar("Reinicié el video del fondo, señor." if ok else "No logro comunicarme con el fondo animado, señor.")
    else:
        hablar("¿Qué desea hacer con el video del fondo, señor: pausarlo, reanudarlo, reiniciarlo o cambiar su velocidad?")


def _fondo_colores(p, hablar, ctx):
    if not os.path.isfile(SCRIPT_COLORES):
        hablar("No encuentro el script de colores dinámicos, señor.")
        return
    a = _norm(p.get("accion"))
    if any(w in a for w in ("estado", "esta", "info")):
        try:
            r = subprocess.run([SCRIPT_COLORES, "status"], capture_output=True, text=True, timeout=10,
                               stdin=subprocess.DEVNULL)
            hablar(f"Los colores dinámicos están {r.stdout.strip() or 'en un estado desconocido'}, señor.")
        except (OSError, subprocess.TimeoutExpired):
            hablar("No pude consultar los colores dinámicos, señor.")
        return
    if any(w in a for w in ("desactiv", "apag", "quita")):
        arg, frase = "off", "Desactivando los colores dinámicos y restaurando los anteriores"
    elif any(w in a for w in ("activ", "enciend", "prende", "pon")):
        arg, frase = "on", "Activando los colores dinámicos"
    else:
        arg, frase = "toggle", "Alternando los colores dinámicos"
    try:
        subprocess.Popen([SCRIPT_COLORES, arg], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, start_new_session=True)
        hablar(f"{frase}, señor. Le avisará una notificación cuando termine.")
    except OSError:
        hablar("No pude ejecutar el script de colores dinámicos, señor.")


def _fondo_reiniciar(p, hablar, ctx):
    forzar = _si(p.get("forzar"))
    if _mpv("get_property", "mpv-version")[0] and not forzar:
        hablar("El fondo animado ya está funcionando, señor. Si quiere que lo reinicie igualmente, dígame «fuerza el reinicio».")
        return
    if forzar:
        try:
            subprocess.run(["pkill", "-x", "mpvpaper"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            pass
        time.sleep(1.0)
    destino = _actual()
    if not destino or not os.path.isfile(destino):
        c = _candidatos()
        destino = random.choice(c) if c else None
    if not destino:
        hablar("No tengo ningún fondo con qué iniciarlo, señor.")
        return
    hablar("Iniciando el fondo animado, señor.")
    if _lanzar_mpvpaper(destino):
        _poner(destino, historial=False, colores=True)
        hablar(f"Listo, señor. Está puesto {_n(destino)}.")
    else:
        hablar("No logré iniciar mpvpaper, señor. Revise ~/.cache/mpvpaper.log.")


# ==========================================
# CICLO DE VIDA (lo llama sora.py)
# ==========================================
def iniciar(hablar=None):
    """Retoma el cambio automático si se dejó como permanente. Llamar una vez al arrancar Sora."""
    cfg = _est().get("auto")
    if isinstance(cfg, dict) and cfg.get("disparador") in ("tiempo", "video") and hablar:
        _auto_iniciar(cfg, hablar)


def limpiar():
    """Detiene el hilo del cambio automático al cerrar Sora (conserva lo permanente para el próximo arranque)."""
    if _auto["parar"] is not None:
        _auto["parar"].set()


HABILIDADES = {
    "fondo_cambiar": {
        "desc": ("Cambia el FONDO DE PANTALLA ANIMADO (mpvpaper): 'pon un fondo aleatorio', 'cambia el fondo', 'cambia tres "
                 "fondos' (cambia varias veces seguidas, como pulsar Super+Tab, y se queda en el último), 'siguiente fondo', "
                 "'vuelve al fondo anterior', 'pon uno de mis favoritos', 'ponme el de lluvia' (por nombre), 'un fondo oscuro/"
                 "claro/de noche'. SIEMPRE esta habilidad para fondos de pantalla o wallpapers."),
        "params": {"modo": "(opcional) 'siguiente' (como Super+Tab; por defecto si solo dice 'cambia el fondo'), 'aleatorio' "
                           "(si dice aleatorio, al azar, cualquiera, sorpréndeme), 'anterior', 'favorito'",
                   "veces": "(opcional) cuántas veces cambiar seguidas, número; por defecto 1",
                   "nombre": "(opcional) nombre o palabras del fondo que quiere, ej. 'lluvia', 'cyberpunk'",
                   "brillo": "(opcional) 'claro', 'oscuro' o 'hora' (claros de día y oscuros de noche)",
                   "pausa": "(opcional) segundos entre cambios cuando son varios, por defecto 1"},
        "fn": _fondo_cambiar},
    "fondo_automatico": {
        "desc": ("Activa, detiene o consulta el CAMBIO AUTOMÁTICO del fondo de pantalla animado: 'cambia el fondo cada 10 "
                 "minutos', 'cambia de fondo cada vez que termine el video', 'cada dos repeticiones', 'deja de cambiar el "
                 "fondo solo', 'cambia aleatoriamente cada hora entre mis favoritos', 'claros de día y oscuros de noche'."),
        "params": {"accion": "'iniciar' (por defecto), 'detener' o 'estado'",
                   "cada": "(opcional) cada cuánto, tal como lo dijo: '10 minutos', 'media hora', '30 segundos'",
                   "unidad": "(opcional) segundos | minutos | horas, si 'cada' trae solo el número",
                   "al_terminar": "(opcional) true si quiere que cambie cada vez que termine el video del fondo",
                   "repeticiones": "(opcional) con al_terminar: tras cuántas repeticiones del video cambiar; por defecto 1",
                   "modo": "(opcional) 'aleatorio' (por defecto), 'secuencial' (en orden) o 'favoritos'",
                   "brillo": "(opcional) 'claro', 'oscuro' u 'hora' (claros de día, oscuros de noche)",
                   "cambios": "(opcional) detenerse tras este número de cambios",
                   "permanente": "(opcional) true si dijo que lo recuerde siempre / cada vez que encienda",
                   "nombre": "(opcional) cambiar SOLO entre los fondos cuyo nombre contenga esta palabra, ej. 'elaina'"},
        "fn": _fondo_automatico},
    "fondo_marcar": {
        "desc": ("Marca fondos de pantalla: 'este fondo es favorito', 'quítalo de favoritos', 'no quiero ver más este fondo' "
                 "(lo excluye de la rotación de Sora, sin borrarlo), 'vuelve a permitir ese fondo'."),
        "params": {"marca": "'favorito', 'quitar_favorito', 'excluir' o 'permitir'",
                   "nombre": "(opcional) nombre del fondo; si falta se usa el actual. Con 'permitir' puede ser 'todos'"},
        "fn": _fondo_marcar},
    "fondo_info": {
        "desc": ("Informa sobre los fondos de pantalla: 'qué fondo tengo puesto', 'cuántos fondos tengo', 'lista mis "
                 "favoritos', 'qué fondos excluí', 'cómo va el cambio automático'."),
        "params": {"consulta": "(opcional) 'actual' (por defecto), 'favoritos', 'excluidos', 'resumen' o 'automatico'"},
        "fn": _fondo_info},
    "fondo_video": {
        "desc": ("Controla el VIDEO del fondo animado: 'pausa el fondo', 'reanuda el fondo', 'reinicia el video del fondo', "
                 "'pon el fondo más lento/más rápido', 'velocidad normal'."),
        "params": {"accion": "'pausar', 'reanudar', 'reiniciar' o 'velocidad'",
                   "velocidad": "(opcional) número (1 = normal, 0.5 = mitad) o 'más lento', 'más rápido', 'normal'"},
        "fn": _fondo_video},
    "fondo_colores": {
        "desc": ("Activa o desactiva los COLORES DINÁMICOS del sistema que se adaptan al fondo animado (lo mismo que "
                 "Super+Espacio): 'activa los colores dinámicos', 'desactiva los colores del fondo', 'están activos los colores'."),
        "params": {"accion": "'activar', 'desactivar', 'alternar' (por defecto) o 'estado'"},
        "fn": _fondo_colores},
    "fondo_reiniciar": {
        "desc": "Vuelve a iniciar el fondo animado (mpvpaper) si se cerró o no responde: 'reinicia el fondo animado', 'el fondo se quedó negro'.",
        "params": {"forzar": "(opcional) true para cerrarlo y abrirlo de nuevo aunque esté funcionando"},
        "fn": _fondo_reiniciar},
}
