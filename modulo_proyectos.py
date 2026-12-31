# -*- coding: utf-8 -*-
"""Proyectos: crear carpetas y archivos, abrir el gestor de archivos y trabajar "encerrada" en un proyecto.

CÓMO FUNCIONA
  * Sin proyecto activo: crear_carpeta / crear_archivo crean en la carpeta personal (o donde se indique
    con `ubicacion`) y, al terminar, abren Dolphin en ese lugar con lo creado ya seleccionado.
  * "Vamos a trabajar en un proyecto": crea la carpeta del proyecto (en la carpeta personal o donde se
    indique; si ya existe, la retoma) y la deja ACTIVA. Mientras esté activa:
        - todo lo que se cree (carpetas, archivos, carpeta con archivo, archivo dentro de carpeta,
          código escrito por modulo_codigo) va SOLO dentro del proyecto; lo que apunte afuera se rechaza;
        - "entra a la carpeta X" / "sal de la carpeta" se mueven DENTRO del proyecto; en la raíz,
          "sal de la carpeta" responde que ya se está en el límite del proyecto;
        - solo "salir del proyecto" (o equivalente) termina el modo proyecto;
        - la terminal de Sora arranca en la carpeta actual del proyecto y pide confirmación si un comando
          intenta crear/mover/entrar a algo fuera de él (ver aviso_si_sale).
  * El proyecto activo se guarda en proyecto_activo.json, así que sobrevive a un reinicio de Sora.

  * SIN proyecto también se puede "entrar a una carpeta" (carpeta_abrir): Sora la busca (carpeta personal,
    Documentos, /mnt...), abre el gestor de archivos DENTRO de ella y la recuerda como carpeta actual para lo
    siguiente que se cree. No es un proyecto: no encierra nada. Acepta "la carpeta del portapapeles".

En .env (opcional):  SORA_ABRIR_GESTOR=0  desactiva que se abra Dolphin tras crear cosas.
"""
import difflib
import json
import os
import re
import shlex
import shutil
import subprocess
import threading
import time
import urllib.parse

from sora_comun import a_texto, normalizar, ruta, lanzar, dispatch, ventanas, es_ventana_sora

HOME = os.path.expanduser("~")
ARCHIVO_ESTADO = ruta("proyecto_activo.json")
ABRIR_GESTOR = os.getenv("SORA_ABRIR_GESTOR", "1") != "0"

_lock = threading.RLock()
_estado = None                      # {"nombre", "raiz", "actual"} o None
_libre = None                       # carpeta "suelta" actual (sin proyecto); solo en memoria
_ultimo_gestor = {"carpeta": None, "t": 0.0}

_IGNORAR = {".git", "node_modules", "__pycache__", ".venv", ".integraciones", "venv", ".idea", ".vscode", "dist", "build", ".cache"}


# ==========================================
# ESTADO (persistente)
# ==========================================
def _guardar_estado():
    try:
        if _estado is None:
            if os.path.exists(ARCHIVO_ESTADO):
                os.remove(ARCHIVO_ESTADO)
            return
        tmp = ARCHIVO_ESTADO + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_estado, f, ensure_ascii=False, indent=2)
        os.replace(tmp, ARCHIVO_ESTADO)
    except OSError as e:
        print(f"[Proyectos] No pude guardar el estado: {e}")


def _cargar_estado():
    global _estado
    try:
        with open(ARCHIVO_ESTADO, "r", encoding="utf-8") as f:
            d = json.load(f)
        raiz = d.get("raiz")
        if raiz and os.path.isdir(raiz):
            actual = d.get("actual") or raiz
            _estado = {"nombre": d.get("nombre") or os.path.basename(raiz), "raiz": raiz,
                       "actual": actual if _dentro(actual, raiz) and os.path.isdir(actual) else raiz}
            print(f"[Proyectos] Proyecto activo recuperado: {_estado['nombre']} ({_estado['raiz']})")
    except (OSError, ValueError, AttributeError):
        _estado = None


def _dentro(path, raiz):
    r, b = os.path.realpath(path), os.path.realpath(raiz)
    return r == b or r.startswith(b + os.sep)


def activo():
    return _estado is not None


def nombre_proyecto():
    return _estado["nombre"] if _estado else None


def raiz_proyecto():
    return _estado["raiz"] if _estado else None


def directorio_actual():
    """Carpeta actual: la del proyecto activo, o la carpeta suelta a la que se entró (sin proyecto); si no, None.
    La terminal de Sora arranca aquí, así que 'borra X' / 'crea X' actúan en la carpeta donde estamos."""
    return _estado["actual"] if _estado else _libre


def carpeta_trabajo():
    """Carpeta donde se está trabajando: la del proyecto activo, o la carpeta suelta a la que se entró; si no, None."""
    return _estado["actual"] if _estado else _libre


def fijar_directorio(path):
    """La terminal terminó en `path`: con proyecto se acepta solo si sigue dentro de él; sin proyecto, si hay
    carpeta suelta, la sigue (un `cd` la mueve). True si se aceptó."""
    global _libre
    with _lock:
        if not _estado and _libre and path and os.path.isdir(path):
            _libre = os.path.realpath(path)
            return True
        if _estado and path and os.path.isdir(path) and _dentro(path, _estado["raiz"]):
            _estado["actual"] = os.path.realpath(path)
            _guardar_estado()
            return True
    return False


def _rel(path):
    """Ubicación legible dentro del proyecto."""
    r = os.path.relpath(path, _estado["raiz"])
    return "la raíz del proyecto" if r == "." else f"la carpeta {_voz(r)}"


def texto_contexto():
    """Lo que se le añade al contexto del 'cerebro' para que sepa si hay un proyecto activo."""
    if not _estado:
        if _libre:
            return (f"\n\nCARPETA ACTUAL (sin proyecto): {_libre}. Lo que se cree sin indicar ubicación va ahí. "
                    "Para entrar a otra carpeta usa carpeta_abrir; NO uses proyecto_iniciar salvo que el señor diga 'proyecto'.")
        return ""
    rel = os.path.relpath(_estado["actual"], _estado["raiz"])
    donde = "en la raíz" if rel == "." else f"dentro de la subcarpeta '{rel}'"
    return (f"\n\nPROYECTO ACTIVO: '{_estado['nombre']}' ({_estado['raiz']}). El señor está {donde}. "
            "Mientras haya proyecto activo, TODO lo que se cree va solo dentro de él (usa crear_carpeta / crear_archivo / "
            "codigo_escribir, nunca terminal_ejecutar para crear). Solo 'salir del proyecto' lo termina.")


def resumen_arbol(maximo=40):
    """Lista breve de archivos del proyecto (para darle contexto al modelo que escribe código)."""
    if not _estado:
        return ""
    salida = []
    raiz = _estado["raiz"]
    for dirpath, dirs, files in os.walk(raiz):
        dirs[:] = sorted(d for d in dirs if d not in _IGNORAR)
        prof = os.path.relpath(dirpath, raiz).count(os.sep) if dirpath != raiz else 0
        if prof >= 3:
            dirs[:] = []
        for n in sorted(files):
            salida.append(os.path.relpath(os.path.join(dirpath, n), raiz))
            if len(salida) >= maximo:
                return "\n".join(salida)
    return "\n".join(salida)


# ==========================================
# RUTAS SEGURAS
# ==========================================
def _voz(texto):
    """Para decirlo en voz alta: sin guiones bajos (el TTS los lee como 'guion bajo')."""
    return str(texto).replace("_", " ")


def _limpiar_parte(parte):
    parte = re.sub(r"[\x00-\x1f\\]", "", parte).strip()
    return re.sub(r"\s+", "_", parte)


def resolver(nombre, base=None):
    """Convierte `nombre` en una ruta absoluta respetando el proyecto activo.
    Devuelve (ruta, None) o (None, motivo) con motivo 'vacio' | 'fuera'."""
    nombre = a_texto(nombre)
    if not nombre:
        return None, "vacio"
    base = base or (_estado["actual"] if _estado else (_libre or HOME))
    if nombre.startswith("~"):
        nombre = os.path.expanduser(nombre)
    if os.path.isabs(nombre):
        candidata = os.path.normpath(nombre)
    else:
        partes, actual = [], base
        for cruda in nombre.replace("\\", "/").split("/"):
            literal = re.sub(r"[\x00-\x1f]", "", cruda).strip()
            # si ya existe con espacios, se respeta; lo nuevo se crea con guiones bajos
            p = literal if literal and os.path.exists(os.path.join(actual, literal)) else _limpiar_parte(cruda)
            if p and p != ".":
                partes.append(p)
                actual = os.path.join(actual, p)
        if not partes:
            return None, "vacio"
        candidata = os.path.normpath(os.path.join(base, *partes))
    if _estado and not _dentro(candidata, _estado["raiz"]):
        return None, "fuera"
    return candidata, None


def _texto_error(motivo, que=""):
    if motivo == "fuera" and _estado:
        return (f"Eso queda fuera del proyecto {_voz(_estado['nombre'])}, señor. Mientras trabajemos en él solo puedo crear dentro. "
                "Si quiere cambiar, dígame: salir del proyecto.")
    return "No entendí el nombre, señor. ¿Cómo se llamará?"


_XDG = {"documentos": "DOCUMENTS", "escritorio": "DESKTOP", "descargas": "DOWNLOAD", "imagenes": "PICTURES",
        "fotos": "PICTURES", "musica": "MUSIC", "videos": "VIDEOS"}
_NOMBRES_XDG = {"DOCUMENTS": ("Documents", "Documentos"), "DESKTOP": ("Desktop", "Escritorio"),
                "DOWNLOAD": ("Downloads", "Descargas"), "PICTURES": ("Pictures", "Imágenes", "Imagenes"),
                "MUSIC": ("Music", "Música", "Musica"), "VIDEOS": ("Videos", "Vídeos")}
_ALIAS_HOME = {"", "personal", "home", "casa", "inicio", "usuario", "mi carpeta", "carpeta personal"}


def _xdg_dir(clave):
    if shutil.which("xdg-user-dir"):
        r = subprocess.run(["xdg-user-dir", clave], capture_output=True, text=True)
        d = r.stdout.strip()
        if r.returncode == 0 and d and os.path.isdir(d) and os.path.realpath(d) != os.path.realpath(HOME):
            return d
    for nombre in _NOMBRES_XDG.get(clave, ()):          # sin xdg-user-dir: nombres habituales en inglés y español
        d = os.path.join(HOME, nombre)
        if os.path.isdir(d):
            return d
    return None


def _limpiar_lugar(texto):
    n = normalizar(texto)
    return re.sub(r"^((en|la|el|mi|carpeta|de|dentro|del)\s+)+", "", n).strip()


def resolver_ubicacion(texto):
    """'documentos', 'escritorio', '~/Programas', '/mnt/Progrmas', 'carpeta personal'... -> carpeta existente o None."""
    raw = a_texto(texto)
    if not raw:
        return HOME
    if raw.startswith(("~", "/")):
        d = os.path.expanduser(raw)
        return d if os.path.isdir(d) else None
    n = _limpiar_lugar(raw)
    if n in _ALIAS_HOME:
        return HOME
    if n in _XDG:
        return _xdg_dir(_XDG[n])          # None si esa carpeta no existe: nunca se cambia en silencio por la personal
    usuario = os.path.basename(HOME)
    for base in (HOME, "/mnt", f"/run/media/{usuario}"):
        try:
            for nombre in sorted(os.listdir(base)):
                completa = os.path.join(base, nombre)
                if os.path.isdir(completa) and normalizar(nombre).replace("_", " ") == n:
                    return completa
        except OSError:
            continue
    return None


def preparar_archivo(nombre, carpeta="", ubicacion=""):
    """(ruta_del_archivo, error_hablado). No crea nada. Respeta el proyecto activo."""
    base = None
    if a_texto(carpeta) and not a_texto(ubicacion) and not _estado:
        n = _limpiar_lugar(carpeta)
        if n in _XDG or (n in _ALIAS_HOME and n):        # "en la carpeta de documentos" = un lugar, no una carpeta nueva
            ubicacion, carpeta = carpeta, ""
    if a_texto(ubicacion):
        base = resolver_ubicacion(ubicacion)
        if not base:
            return None, f"No encontré la ubicación {a_texto(ubicacion)}, señor."
    directorio = base
    if a_texto(carpeta):
        directorio, motivo = resolver(carpeta, base)
        if not directorio:
            return None, _texto_error(motivo, carpeta)
    destino, motivo = resolver(nombre, directorio or base)
    if not destino:
        return None, _texto_error(motivo, nombre)
    if os.path.isdir(destino):
        return None, f"{os.path.basename(destino)} es una carpeta, señor, no un archivo."
    return destino, None


def localizar(nombre, solo_carpetas=False):
    """Busca `nombre` dentro del proyecto: primero en la carpeta actual, luego en todo el proyecto."""
    if not _estado:
        return []
    directa, _ = resolver(nombre)
    if directa and (os.path.isdir(directa) if solo_carpetas else os.path.isfile(directa)):
        return [directa]

    def clave(x):
        return normalizar(x).replace("_", " ")
    objetivo = clave(os.path.basename(a_texto(nombre).rstrip("/")))
    encontrados = []
    raiz = _estado["raiz"]
    for dirpath, dirs, files in os.walk(raiz):
        dirs[:] = [d for d in dirs if d not in _IGNORAR]
        if dirpath != raiz and os.path.relpath(dirpath, raiz).count(os.sep) >= 5:
            dirs[:] = []
        for n in (dirs if solo_carpetas else files):
            if clave(n) == objetivo:
                encontrados.append(os.path.join(dirpath, n))
        if len(encontrados) >= 5:
            break
    return encontrados


def _lugar(directorio):
    """Cómo decir en voz alta dónde quedó algo."""
    if _estado and _dentro(directorio, _estado["raiz"]):
        return _rel(directorio)
    if os.path.realpath(directorio) == os.path.realpath(HOME):
        return "su carpeta personal"
    return f"la carpeta {_voz(os.path.basename(directorio.rstrip('/')) or directorio)}"


# ==========================================
# GESTOR DE ARCHIVOS (Dolphin)
# ==========================================
def _gestor_es_dolphin():
    if not shutil.which("dolphin"):
        return False
    if not shutil.which("xdg-mime"):
        return True
    try:
        r = subprocess.run(["xdg-mime", "query", "default", "inode/directory"],
                           capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):
        return True
    predeterminado = r.stdout.strip().lower()
    return (not predeterminado) or "dolphin" in predeterminado


def _ventanas_dolphin():
    return [c for c in ventanas() if not es_ventana_sora(c) and "dolphin" in str(c.get("class", "")).lower()]


def abrir_en_gestor(destino, seleccionar=True, forzar=False):
    """Abre el gestor de archivos en el lugar donde se creó `destino`.
    seleccionar=True: abre la carpeta que lo contiene y lo deja seleccionado. False: abre `destino` (una carpeta).
    Si Dolphin ya muestra esa carpeta (hace menos de 2 min) no abre otra ventana: se actualiza solo.
    forzar=True (cuando el señor lo pidió expresamente): ignora SORA_ABRIR_GESTOR y esa deduplicación."""
    if not destino or not os.path.exists(destino) or (not ABRIR_GESTOR and not forzar):
        return
    es_carpeta = os.path.isdir(destino)
    carpeta = destino if (es_carpeta and not seleccionar) else os.path.dirname(destino)
    abiertas = _ventanas_dolphin()
    if not forzar and abiertas and _ultimo_gestor["carpeta"] == carpeta and time.time() - _ultimo_gestor["t"] < 120:
        return
    if _gestor_es_dolphin():
        argv = ["dolphin", "--select", destino] if seleccionar else ["dolphin", destino]
    else:
        argv = ["xdg-open", carpeta]
    if not abiertas:
        dispatch("workspace", "empty")        # igual que abrir_app: un entorno limpio para la ventana nueva
        time.sleep(0.35)
    lanzar(argv)
    _ultimo_gestor.update({"carpeta": carpeta, "t": time.time()})


# ==========================================
# HABILIDADES: PROYECTO
# ==========================================
_SIN_RAIZ = {"raiz", "inicio", "principal", "base", "la raiz", "raiz del proyecto", "el proyecto", "proyecto"}


def _nombre_de_carpeta(nombre):
    n = re.sub(r"[/\\]", "-", a_texto(nombre))
    n = _limpiar_parte(n)
    return "" if n in ("", ".", "..") else n


def _confirmar_cambio(p):
    if not _estado:
        return None
    nuevo = _nombre_de_carpeta(p.get("nombre"))
    if nuevo and nuevo != os.path.basename(_estado["raiz"]):
        return f"Señor, ahora estamos en el proyecto {_voz(_estado['nombre'])}. ¿Salgo de él y empiezo {_voz(nuevo)}?"
    return None


def _proyecto_iniciar(p, hablar, ctx):
    global _estado, _libre
    nombre = a_texto(p.get("nombre"))
    if _estado and not nombre:
        hablar(f"Ya estamos en el proyecto {_voz(_estado['nombre'])}, señor. Si quiere otro, dígame su nombre.")
        return False
    if not nombre and ctx.get("preguntar"):
        nombre = a_texto(ctx["preguntar"]("Con gusto, señor. ¿Cómo se llamará el proyecto?"))
    carpeta = _nombre_de_carpeta(nombre)
    if not carpeta:
        hablar("No logré entender el nombre, señor. Dígame: vamos a trabajar en el proyecto, y su nombre.")
        return False

    base = resolver_ubicacion(p.get("ubicacion"))
    if not base:
        hablar(f"No encontré la ubicación {a_texto(p.get('ubicacion'))}, señor. Dígame otra o la dejo en su carpeta personal.")
        return False
    raiz = os.path.join(base, carpeta)

    with _lock:
        if _estado and os.path.realpath(_estado["raiz"]) == os.path.realpath(raiz):
            _estado["actual"] = _estado["raiz"]
            _guardar_estado()
            hablar(f"Ya estamos en el proyecto {_voz(_estado['nombre'])}, señor. Volví a su raíz.")
            return True
        if os.path.exists(raiz) and not os.path.isdir(raiz):
            hablar(f"Ya existe un archivo llamado {carpeta} ahí, señor. Elija otro nombre para el proyecto.")
            return False
        existia = os.path.isdir(raiz)
        try:
            os.makedirs(raiz, exist_ok=True)
        except OSError as e:
            print(f"[Proyectos] {e}")
            hablar("No pude crear la carpeta del proyecto, señor. Revise los permisos de esa ubicación.")
            return False
        _estado = {"nombre": carpeta, "raiz": os.path.realpath(raiz), "actual": os.path.realpath(raiz)}
        _libre = None
        _guardar_estado()

    donde = _lugar(base) if not os.path.realpath(base) == os.path.realpath(HOME) else "su carpeta personal"
    if existia:
        hablar(f"Retomo el proyecto {_voz(carpeta)}, señor. Ya existía en {donde}; de aquí en adelante trabajo solo dentro de él.")
    else:
        hablar(f"Listo, señor. Creé el proyecto {_voz(carpeta)} en {donde} y trabajaré solo dentro de él hasta que me diga que salgamos.")
        abrir_en_gestor(raiz, seleccionar=False)
    return os.path.isdir(raiz)


def _proyecto_salir(p, hablar, ctx):
    global _estado
    with _lock:
        if not _estado:
            hablar("No hay ningún proyecto activo, señor.")
            return
        nombre = _estado["nombre"]
        _estado = None
        _guardar_estado()
    hablar(f"De acuerdo, señor. Salimos del proyecto {_voz(nombre)}. Su carpeta queda intacta y ya puedo crear cosas en cualquier lugar.")


def _entrar_en_proyecto(p, hablar, ctx):
    """Entra a una carpeta DENTRO del proyecto activo. True si cambió de carpeta."""
    destino = a_texto(p.get("carpeta"))
    if not destino:
        hablar("¿A qué carpeta desea entrar, señor?")
        return False
    if normalizar(destino) in _SIN_RAIZ:
        with _lock:
            _estado["actual"] = _estado["raiz"]
            _guardar_estado()
        hablar("Estamos en la raíz del proyecto, señor.")
        return True
    candidata, motivo = resolver(destino)
    if not candidata:
        hablar(_texto_error(motivo, destino))
        return False
    encontradas = localizar(destino, solo_carpetas=True)
    if not encontradas:
        hablar(f"No encontré la carpeta {destino} en el proyecto, señor. Puedo crearla si me lo pide.")
        return False
    if len(encontradas) > 1:
        opciones = ", ".join(_voz(os.path.relpath(c, _estado["raiz"])) for c in encontradas[:3])
        hablar(f"Hay varias carpetas con ese nombre: {opciones}. Dígame la ruta completa, señor.")
        return False
    with _lock:
        _estado["actual"] = os.path.realpath(encontradas[0])
        _guardar_estado()
    hablar(f"Entré a {_rel(_estado['actual'])}, señor.")
    return True


# ---- Entrar a una carpeta cualquiera (sin proyecto) ----
_BUSQUEDA_MAX_DIRS = 15000


def _clave_carpeta(texto):
    n = _limpiar_lugar(texto)
    n = re.sub(r"^(folder|directorio)\s+", "", n)
    return re.sub(r"\s+", " ", n.replace("_", " ").replace("-", " ")).strip()


def _leer_portapapeles():
    """Líneas útiles del portapapeles: texto, rutas o URIs file:// (Dolphin copia archivos y carpetas como uri-list)."""
    intentos = (["wl-paste", "-n", "--type", "text/uri-list"],
                ["wl-paste", "-n", "--type", "x-special/gnome-copied-files"],
                ["wl-paste", "-n", "--type", "text/plain"],
                ["wl-paste", "-n"],
                ["xclip", "-o", "-selection", "clipboard", "-t", "text/uri-list"],
                ["xclip", "-o", "-selection", "clipboard"],
                ["xsel", "-ob"])
    for cmd in intentos:
        if not shutil.which(cmd[0]):
            continue
        try:
            r = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        except (OSError, subprocess.SubprocessError):
            continue
        lineas = [l.strip() for l in r.stdout.replace("\x00", "\n").splitlines()
                  if l.strip() and not l.startswith("#") and l.strip().lower() not in ("copy", "cut")]
        if r.returncode == 0 and lineas:
            print(f"[Proyectos] Portapapeles ({' '.join(cmd[1:]) or cmd[0]}): {lineas[0][:120]}")
            return lineas
    print("[Proyectos] Portapapeles vacío o ilegible (¿está instalado wl-clipboard?)")
    return []


def _ruta_de_texto(texto):
    t = texto.strip().strip("\r").strip("\"'")
    if t.startswith("file://"):
        t = urllib.parse.unquote(t[7:])
    return os.path.expanduser(t)


def _recorrer_carpetas(raiz, prof_max):
    """Subcarpetas de `raiz` por niveles: (ruta, nombre, profundidad). Ignora ocultas y las de _IGNORAR."""
    cola, vistas = [(raiz, 0)], 0
    while cola:
        d, prof = cola.pop(0)
        try:
            with os.scandir(d) as it:
                entradas = sorted(it, key=lambda e: e.name)
        except OSError:
            continue
        for e in entradas:
            try:
                if not e.is_dir(follow_symlinks=False):
                    continue
            except OSError:
                continue
            if e.name.startswith(".") or e.name in _IGNORAR:
                continue
            vistas += 1
            if vistas > _BUSQUEDA_MAX_DIRS:
                return
            yield e.path, e.name, prof + 1
            if prof + 1 < prof_max:
                cola.append((e.path, prof + 1))


def _puntuar(q, n):
    if not q or not n:
        return 0
    if q == n:
        return 4
    pq, pn = set(q.split()), set(n.split())
    if pq <= pn:                                   # lo dicho está dentro del nombre real
        return 3
    if pn <= pq and (len(pn) >= 2 or len(n) >= 6):  # el nombre real está dentro de lo dicho ("... mod menu")
        return 2.5
    r = difflib.SequenceMatcher(None, q, n).ratio()
    return 2 if r >= 0.85 else (1 if r >= 0.75 else 0)


def _buscar_archivo_en(carpeta, archivo):
    """Archivo (por nombre con o sin extensión) dentro de `carpeta` (hasta 2 niveles), o None."""
    objetivo = _clave_carpeta(archivo)
    if not objetivo:
        return None
    for dirpath, dirs, files in os.walk(carpeta):
        dirs[:] = [d for d in dirs if d not in _IGNORAR and not d.startswith(".")]
        if os.path.relpath(dirpath, carpeta).count(os.sep) >= 2 and dirpath != carpeta:
            dirs[:] = []
        for n in sorted(files):
            if objetivo in (_clave_carpeta(n), _clave_carpeta(os.path.splitext(n)[0])):
                return os.path.join(dirpath, n)
    return None


def buscar_carpeta(nombre, ubicacion=""):
    """Encuentra una carpeta por nombre aproximado. -> dict con:
       ruta (o None), seleccion (archivo a dejar seleccionado), opciones (si es ambigua), aprox (bool), motivo."""
    raw = a_texto(nombre)
    if not raw:
        return {"ruta": None, "motivo": "vacio"}
    if "portapapeles" in normalizar(raw) or "clipboard" in normalizar(raw):
        lineas = _leer_portapapeles()
        if not lineas:
            return {"ruta": None, "motivo": "portapapeles"}
        for linea in lineas:
            p = _ruta_de_texto(linea)
            if os.path.isdir(p):
                return {"ruta": os.path.realpath(p)}
            if os.path.isfile(p):
                return {"ruta": os.path.dirname(os.path.realpath(p)), "seleccion": os.path.realpath(p)}
        raw = lineas[0]                                 # no era una ruta: se trata como un nombre
    if raw.startswith(("~", "/", "file://")):
        p = _ruta_de_texto(raw)
        if os.path.isdir(p):
            return {"ruta": os.path.realpath(p)}
        if os.path.isfile(p):
            return {"ruta": os.path.dirname(os.path.realpath(p)), "seleccion": os.path.realpath(p)}
        return {"ruta": None, "motivo": "no_encontrada"}

    if a_texto(ubicacion):
        base = resolver_ubicacion(ubicacion)
        if not base:
            return {"ruta": None, "motivo": "ubicacion"}
        raices = [base]
    else:
        base = None
        lugar = resolver_ubicacion(raw)                 # 'documentos', 'descargas', 'carpeta personal'...
        if lugar and (_clave_carpeta(raw) in _XDG or _clave_carpeta(raw) in _ALIAS_HOME):
            return {"ruta": os.path.realpath(lugar)}
        raices = [HOME, "/mnt", f"/run/media/{os.path.basename(HOME)}"]

    q = _clave_carpeta(raw)
    literal = _limpiar_lugar(raw)
    candidatas = []                                     # (puntaje, profundidad, ruta)
    for raiz in raices:
        if not os.path.isdir(raiz):
            continue
        prof_max = 3 if raiz == HOME or base else 2
        for ruta_c, nom, prof in _recorrer_carpetas(raiz, prof_max):
            pt = _puntuar(q, _clave_carpeta(nom))
            if pt >= 1:
                if normalizar(nom) == literal:           # igual de literal (con sus espacios/guiones): gana al "parecido"
                    pt += 0.5
                candidatas.append((pt, prof, os.path.realpath(ruta_c)))
    if not candidatas:
        return {"ruta": None, "motivo": "no_encontrada"}
    mejor = max(c[0] for c in candidatas)
    top = sorted({(c[1], sum(ch in "-_" for ch in os.path.basename(c[2])), c[2]) for c in candidatas if c[0] == mejor})
    otras = [t[2] for t in top[1:3] if t[0] == top[0][0]]  # empate real: se abre la más limpia y se avisa de las otras
    return {"ruta": top[0][2], "aprox": mejor < 3, "otras": otras}


_pendientes = {}                                      # opciones de un empate reciente: {"opciones": [...], "t": ...}


def _simbolo_de(ruta_c):
    n = os.path.basename(ruta_c)
    return "guiones" if "-" in n else ("guiones bajos" if "_" in n else "espacios")


def _elegir_pendiente(texto):
    """Tras un empate, 'la otra' / 'la segunda' / 'la de guiones' elige entre las opciones recientes (3 min)."""
    ops = _pendientes.get("opciones")
    if not ops or time.time() - _pendientes.get("t", 0) > 180:
        return None
    t = set(re.findall(r"\w+", normalizar(texto)))
    if len(t) > 5:
        return None
    if "otra" in t or "segunda" in t or "segundo" in t:
        return {"ruta": ops[1] if len(ops) > 1 else ops[0]}
    if "primera" in t or "primero" in t:
        return {"ruta": ops[0]}
    if "guion" in t or "guiones" in t or "-" in texto:
        for o in ops:
            if "-" in os.path.basename(o):
                return {"ruta": o}
    if "espacios" in t:
        for o in ops:
            if not any(ch in "-_" for ch in os.path.basename(o)):
                return {"ruta": o}
    return None


def _carpeta_abrir(p, hablar, ctx):
    """'Entra a la carpeta X': con proyecto activo se mueve dentro del proyecto; sin proyecto busca la carpeta
    donde esté, la deja como carpeta actual y abre el gestor de archivos DENTRO de ella."""
    global _libre
    if _estado:
        if _entrar_en_proyecto(p, hablar, ctx):
            abrir_en_gestor(_estado["actual"], seleccionar=False, forzar=True)
        return
    destino = a_texto(p.get("carpeta"))
    if not destino and ctx.get("preguntar"):
        destino = a_texto(ctx["preguntar"]("¿A qué carpeta desea entrar, señor?"))
    if not destino:
        hablar("No logré entender cuál carpeta, señor.")
        return
    r = _elegir_pendiente(destino) or buscar_carpeta(destino, p.get("ubicacion"))
    if not r.get("ruta"):
        motivo = r.get("motivo")
        if motivo == "portapapeles":
            hablar("No veo ninguna ruta en el portapapeles, señor. Cópiela otra vez o dígame el nombre de la carpeta.")
        elif motivo == "ubicacion":
            hablar(f"No encontré la ubicación {a_texto(p.get('ubicacion'))}, señor.")
        elif motivo == "ambigua":
            ops = ", ".join(_voz(os.path.relpath(o, HOME)) if _dentro(o, HOME) else _voz(o) for o in r["opciones"])
            hablar(f"Hay varias carpetas parecidas: {ops}. Dígame cuál, señor.")
        elif motivo == "vacio":
            hablar("No logré entender cuál carpeta, señor.")
        else:
            hablar(f"No encontré ninguna carpeta llamada {_voz(destino)}, señor. "
                   "Dígame dónde está o péguela en el portapapeles y la abro.")
        return
    carpeta = r["ruta"]
    _pendientes.clear()
    if r.get("otras"):
        _pendientes.update({"opciones": [carpeta] + r["otras"], "t": time.time()})
    seleccion = r.get("seleccion") or _buscar_archivo_en(carpeta, p.get("archivo"))
    with _lock:
        _libre = carpeta
    abrir_en_gestor(seleccion or carpeta, seleccionar=bool(seleccion), forzar=True)
    nombre = _voz(os.path.basename(carpeta.rstrip("/")) or carpeta)
    dicho = f"Entré a {nombre}, la más parecida a lo que pidió" if r.get("aprox") else f"Entré a {nombre}"
    hablar(f"{dicho}, señor, y abrí el gestor de archivos ahí"
           + (f", con {_voz(os.path.basename(seleccion))} seleccionado." if seleccion else ".")
           + " Lo que creemos a partir de ahora irá en esa carpeta, sin ser un proyecto."
           + (f" Había otra parecida, con {_simbolo_de(r['otras'][0])}; dígame 'la otra' si quería esa." if r.get("otras") else ""))


_proyecto_entrar = _carpeta_abrir


def _proyecto_subir(p, hablar, ctx):
    global _libre
    if not _estado:
        if not _libre:
            hablar("No hay ningún proyecto activo, señor.")
        elif os.path.realpath(_libre) in (os.path.realpath(HOME), os.sep):
            hablar("Ya estamos en su carpeta personal, señor; no subo más.")
        else:
            _libre = os.path.dirname(_libre)
            hablar(f"Subí a {_lugar(_libre)}, señor.")
        return
    with _lock:
        if os.path.realpath(_estado["actual"]) == os.path.realpath(_estado["raiz"]):
            hablar(f"Ya estamos en el límite del proyecto {_voz(_estado['nombre'])}, señor; no puedo subir más. "
                   "Si quiere terminar, dígame: salir del proyecto.")
            return
        _estado["actual"] = os.path.dirname(_estado["actual"])
        _guardar_estado()
    hablar(f"Subí a {_rel(_estado['actual'])}, señor.")


def _proyecto_estado(p, hablar, ctx):
    if not _estado:
        if _libre:
            hablar(f"No hay proyecto activo, señor, pero estamos en {_lugar(_libre)}.")
        else:
            hablar("No hay ningún proyecto activo, señor.")
        return
    try:
        contenido = sorted(os.listdir(_estado["actual"]))
    except OSError:
        contenido = []
    if ctx.get("mostrar"):
        ctx["mostrar"](f"Proyecto {_estado['nombre']} - {_estado['actual']}\n" +
                       ("\n".join(contenido[:40]) or "(vacía)"))
    hablar(f"Estamos en el proyecto {_voz(_estado['nombre'])}, señor, ahora en {_rel(_estado['actual'])}. "
           + (f"Aquí hay {len(contenido)} {'elemento' if len(contenido) == 1 else 'elementos'}." if contenido
              else "Esta carpeta está vacía."))


# ==========================================
# HABILIDADES: CREAR CARPETAS Y ARCHIVOS
# ==========================================
def _base_de(p):
    """Carpeta base de la orden: la indicada en `ubicacion`, o la predeterminada (proyecto/home)."""
    if a_texto(p.get("ubicacion")):
        base = resolver_ubicacion(p.get("ubicacion"))
        return base, (None if base else f"No encontré la ubicación {a_texto(p.get('ubicacion'))}, señor.")
    return None, None


def _crear_carpeta(p, hablar, ctx):
    nombre = a_texto(p.get("nombre"))
    base, err = _base_de(p)
    if err:
        hablar(err)
        return False
    carpeta, motivo = resolver(nombre, base)
    if not carpeta:
        hablar(_texto_error(motivo, nombre))
        return False
    if os.path.isfile(carpeta):
        hablar(f"Ya existe un archivo llamado {os.path.basename(carpeta)} ahí, señor.")
        return False
    archivo = a_texto(p.get("archivo"))
    ruta_archivo = None
    if archivo:
        ruta_archivo, motivo = resolver(archivo, carpeta)
        if not ruta_archivo:
            hablar(_texto_error(motivo, archivo))
            return False

    carpeta_existia = os.path.isdir(carpeta)
    try:
        os.makedirs(carpeta, exist_ok=True)
        archivo_nuevo = False
        if ruta_archivo:
            os.makedirs(os.path.dirname(ruta_archivo), exist_ok=True)
            if not os.path.exists(ruta_archivo):
                with open(ruta_archivo, "x", encoding="utf-8"):
                    pass
                archivo_nuevo = True
    except OSError as e:
        print(f"[Proyectos] {e}")
        hablar("No pude crearlo, señor. Puede que no tenga permisos en esa ubicación.")
        return False

    nombre_c, padre = os.path.basename(carpeta), os.path.dirname(carpeta)
    if ruta_archivo and archivo_nuevo:
        hablar(f"Listo, señor. {'Creé' if not carpeta_existia else 'Usé'} la carpeta {_voz(nombre_c)} en {_lugar(padre)} "
               f"con el archivo {os.path.basename(ruta_archivo)} dentro.")
        abrir_en_gestor(ruta_archivo)
    elif ruta_archivo:
        hablar(f"La carpeta {_voz(nombre_c)} y el archivo {os.path.basename(ruta_archivo)} ya existían, señor.")
    elif carpeta_existia:
        hablar(f"La carpeta {_voz(nombre_c)} ya existía en {_lugar(padre)}, señor.")
    else:
        hablar(f"Listo, señor. Creé la carpeta {_voz(nombre_c)} en {_lugar(padre)}.")
        abrir_en_gestor(carpeta)
    return os.path.isdir(carpeta) and (not ruta_archivo or os.path.isfile(ruta_archivo))


def _crear_archivo(p, hablar, ctx):
    nombre = a_texto(p.get("nombre"))
    destino, err = preparar_archivo(nombre, p.get("carpeta"), p.get("ubicacion"))
    if err:
        hablar(err)
        return False
    if os.path.exists(destino):
        hablar(f"El archivo {os.path.basename(destino)} ya existe en {_lugar(os.path.dirname(destino))}, señor; no lo sobrescribí.")
        return False
    contenido = a_texto(p.get("contenido"))
    if len(contenido) > 400 and os.path.splitext(destino)[1].lower() in _EXT_CODIGO:
        # El router redactó un programa entero dentro de crear_archivo: lo escribe mejor (y lo valida) el modelo de código.
        try:
            import modulo_codigo
            modulo_codigo._codigo_escribir(
                {"descripcion": "Programa completo para este archivo, partiendo de este borrador (corrígelo y complétalo "
                                f"si hace falta):\n{contenido[:6000]}",
                 "archivo": nombre, "carpeta": p.get("carpeta"), "ubicacion": p.get("ubicacion")}, hablar, ctx)
            return os.path.isfile(destino)
        except ImportError:
            pass
    carpeta_nueva = not os.path.isdir(os.path.dirname(destino))
    try:
        os.makedirs(os.path.dirname(destino), exist_ok=True)
        with open(destino, "x", encoding="utf-8") as f:
            f.write(contenido + ("\n" if contenido else ""))
    except OSError as e:
        print(f"[Proyectos] {e}")
        hablar("No pude crear el archivo, señor. Puede que no tenga permisos en esa ubicación.")
        return False
    if ctx.get("resultado_archivo"):
        with open(destino, encoding="utf-8") as creado:
            if creado.read() != contenido + ("\n" if contenido else ""):
                return False
        ctx["resultado_archivo"](destino)
        return True
    padre = os.path.dirname(destino)
    hablar(f"Listo, señor. Creé {os.path.basename(destino)} en {_lugar(padre)}"
           + (" y también la carpeta, que no existía." if carpeta_nueva else "."))
    abrir_en_gestor(destino)
    return os.path.isfile(destino)


# ==========================================
# TERMINAL: AVISO SI UN COMANDO SALE DEL PROYECTO
# ==========================================
_VERBOS_QUE_ESCRIBEN = re.compile(
    r"(?<![\w.-])(cd|pushd|mkdir|touch|cp|mv|tee|ln|install|rsync|unzip|tar|wget|curl|git\s+clone|cat\s*>)\b|>")
_RUTAS_LIBRES = ("/dev/null", "/tmp", "/dev/stdout", "/dev/stderr")


def aviso_si_sale(comando):
    """Si hay proyecto activo y el comando intenta crear/mover/entrar a algo FUERA de él, devuelve la pregunta
    de confirmación que debe hacerse en voz alta; si no, None. (Heurística: no sustituye a un sandbox.)"""
    if not _estado or not comando:
        return None
    if not _VERBOS_QUE_ESCRIBEN.search(comando):
        return None
    try:
        tokens = shlex.split(comando)
    except ValueError:
        tokens = comando.split()
    actual = _estado["actual"]
    sale = False
    for i, t in enumerate(tokens):
        t = t.lstrip("<>&0123456789") if t[:1] in "<>&" else t
        if t in ("cd", "pushd") and (i + 1 >= len(tokens) or tokens[i + 1] in (";", "&&", "||", "|")):
            sale = True                                   # `cd` solo = ir a la carpeta personal
            break
        if not (t.startswith(("/", "~")) or t == ".." or t.startswith("../") or "/../" in t):
            continue
        if t.startswith(_RUTAS_LIBRES):
            continue
        candidata = os.path.normpath(os.path.join(actual, os.path.expanduser(t)))
        if not _dentro(candidata, _estado["raiz"]):
            sale = True
            break
    if not sale:
        return None
    return (f"Señor, estamos dentro del proyecto {_voz(_estado['nombre'])} y ese comando toca algo fuera de él. "
            "¿Lo ejecuto de todos modos?")


# ==========================================
# REGISTRO
# ==========================================
_cargar_estado()

_EXT_CODIGO = {".py", ".js", ".ts", ".html", ".css", ".sh", ".fish", ".c", ".cpp", ".java", ".rs", ".go", ".lua",
               ".php", ".rb", ".sql", ".kt", ".cs"}

_UBICACION = ("(opcional) dónde crear si NO es la carpeta actual: 'documentos', 'escritorio', 'descargas', "
              "una ruta ('~/Programas', '/mnt/Progrmas'). Con un proyecto activo solo vale si está dentro de él")

HABILIDADES = {
    "proyecto_iniciar": {
        "desc": ("Empieza o retoma un PROYECTO de trabajo: crea su carpeta (en la carpeta personal o donde se indique; si ya "
                 "existe la retoma) y a partir de ahí todo lo que se cree va SOLO dentro de él. Para 'vamos a trabajar en un "
                 "proyecto', 'empecemos un proyecto llamado X', 'retoma el proyecto X'. SOLO si dice la palabra 'proyecto'; 'entra a la carpeta X' "
                 "NO es un proyecto (eso es carpeta_abrir). Sin nombre, Sora lo pregunta."),
        "params": {"nombre": "(opcional) nombre del proyecto",
                   "ubicacion": "(opcional) dónde crearlo; por defecto la carpeta personal"},
        "confirmar": _confirmar_cambio, "fn": _proyecto_iniciar},
    "proyecto_salir": {
        "desc": ("TERMINA el modo proyecto (Sora vuelve a poder crear en cualquier lugar). SOLO cuando diga claramente "
                 "'salir del proyecto', 'terminamos el proyecto', 'cierra el proyecto'. NUNCA para 'sal de la carpeta'."),
        "fn": _proyecto_salir},
    "carpeta_abrir": {
        "desc": ("Entra a una CARPETA existente y abre el gestor de archivos DENTRO de ella; la deja como carpeta actual para "
                 "crear o modificar cosas ahí SIN ser un proyecto. Para 'entra a la carpeta X', 'abre la carpeta X', 'vamos a la "
                 "carpeta X', 'métete en X', 'abre la carpeta que está en el portapapeles' (carpeta='portapapeles'). Busca en la "
                 "carpeta personal, Documentos, /mnt, etc., aunque el nombre no sea exacto. Nunca preguntes la ruta: búscala. "
                 "Funciona con o sin proyecto activo; con proyecto se mueve dentro de él. 'regresa a la raíz' = carpeta 'raiz'."),
        "params": {"carpeta": "nombre aproximado o ruta de la carpeta; 'portapapeles' si está copiada; 'raiz' dentro de un proyecto",
                   "archivo": "(opcional) archivo que hay dentro, si lo mencionó (ej. 'mvk'): queda seleccionado",
                   "ubicacion": "(opcional) dónde está la carpeta si lo dijo: 'documentos', 'escritorio', 'carpeta personal', una ruta"},
        "fn": _carpeta_abrir},
    "proyecto_entrar": {
        "desc": "Igual que carpeta_abrir (alias). Úsala solo si ya hay un proyecto activo; si no, prefiere carpeta_abrir.",
        "params": {"carpeta": "nombre o ruta de la carpeta, o 'raiz'", "archivo": "(opcional) archivo dentro de ella",
                   "ubicacion": "(opcional) dónde está"}, "fn": _carpeta_abrir},
    "proyecto_subir": {
        "desc": ("Sube UNA carpeta dentro del proyecto. Para 'sal de la carpeta', 'sube un nivel', 'regresa a la carpeta "
                 "anterior', 'sal de aquí'. Si ya está en la raíz, Sora dice que está en el límite del proyecto."),
        "fn": _proyecto_subir},
    "proyecto_estado": {
        "desc": "Dice en qué proyecto y carpeta estamos y qué hay ahí ('¿dónde estamos?', 'qué proyecto es', 'qué hay aquí').",
        "fn": _proyecto_estado},
    "crear_carpeta": {
        "desc": ("Crea una CARPETA (y opcionalmente un archivo dentro de ella) y abre el gestor de archivos ahí. Úsala SIEMPRE "
                 "para crear carpetas, nunca terminal_ejecutar. Con proyecto activo se crea dentro de la carpeta actual del "
                 "proyecto. 'Crea una carpeta con un archivo' = nombre + archivo."),
        "params": {"nombre": "nombre de la carpeta (puede ser una ruta relativa como 'src/utils')",
                   "archivo": "(opcional) archivo a crear dentro de la carpeta nueva, con extensión",
                   "ubicacion": _UBICACION},
        "confirmar": '¿Creo la carpeta solicitada en tu equipo?', "fn": _crear_carpeta},
    "crear_archivo": {
        "desc": ("Crea un ARCHIVO (vacío o con un texto corto) y abre el gestor de archivos ahí. Úsala SIEMPRE para crear "
                 "archivos, nunca terminal_ejecutar. 'Crea un archivo dentro de la carpeta X' = nombre + carpeta (si no existe, "
                 "se crea). Solo para archivos vacíos o con un texto CORTO: para escribir CÓDIGO usa codigo_escribir."),
        "params": {"nombre": "nombre del archivo CON extensión (ej. 'notas.txt', 'main.py')",
                   "carpeta": "(opcional) carpeta donde ponerlo, relativa a la actual",
                   "contenido": "(opcional) texto corto que debe contener",
                   "ubicacion": _UBICACION},
        "confirmar": '¿Creo el archivo solicitado en tu equipo?', "fn": _crear_archivo},
}
