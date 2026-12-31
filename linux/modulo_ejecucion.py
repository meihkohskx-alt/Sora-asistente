# -*- coding: utf-8 -*-
"""Ejecución: probar el código, leer lo que sale mal y preparar sus dependencias.

QUÉ HACE
  * Ejecuta un archivo (.py .sh .js .fish) en su carpeta, con un tiempo máximo, y captura la salida.
    Un programa gráfico que sigue vivo al cumplirse el tiempo cuenta como "arrancó bien" y se cierra.
  * Entiende el resultado: ModuleNotFoundError (falta una librería), error en el código (traceback),
    o un programa que espera datos por teclado.
  * Las dependencias se solicitan por separado. Se usa el entorno virtual salvo petición
    explícita de instalación en el sistema. No se ejecuta pip global.
  * Antes de ejecutar avisa si el código tiene operaciones delicadas (borrar archivos, ejecutar comandos...).
  * Guarda versiones del proyecto con git.
"""
import ast
from pathlib import Path
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time

from sora_comun import a_int, a_texto, normalizar, ruta, entorno_limpio, abrir_url
import modulo_proyectos

HOME = os.path.expanduser("~")
SEGUNDOS_POR_DEFECTO = 8
LIMITE_SALIDA = 8000
VENV_COMPARTIDO = ruta("venv_codigo")

# import -> (nombre en pip, nombre en pacman o None)
CONOCIDAS = {
    "pygame": ("pygame", "python-pygame"), "numpy": ("numpy", "python-numpy"), "pandas": ("pandas", "python-pandas"),
    "matplotlib": ("matplotlib", "python-matplotlib"), "scipy": ("scipy", "python-scipy"),
    "requests": ("requests", "python-requests"), "PIL": ("pillow", "python-pillow"),
    "cv2": ("opencv-python", "python-opencv"), "yaml": ("pyyaml", "python-yaml"),
    "bs4": ("beautifulsoup4", "python-beautifulsoup4"), "dotenv": ("python-dotenv", "python-dotenv"),
    "sklearn": ("scikit-learn", "python-scikit-learn"), "flask": ("flask", "python-flask"),
    "fastapi": ("fastapi", "python-fastapi"), "uvicorn": ("uvicorn", "python-uvicorn"),
    "pydantic": ("pydantic", "python-pydantic"), "PyQt5": ("PyQt5", "python-pyqt5"),
    "PyQt6": ("PyQt6", "python-pyqt6"), "PySide6": ("PySide6", "pyside6"), "psutil": ("psutil", "python-psutil"),
    "pyperclip": ("pyperclip", "python-pyperclip"), "pynput": ("pynput", "python-pynput"),
    "rich": ("rich", "python-rich"), "tqdm": ("tqdm", "python-tqdm"), "colorama": ("colorama", "python-colorama"),
    "pytest": ("pytest", "python-pytest"), "openpyxl": ("openpyxl", "python-openpyxl"),
    "serial": ("pyserial", "python-pyserial"), "aiohttp": ("aiohttp", "python-aiohttp"),
    "httpx": ("httpx", "python-httpx"), "jinja2": ("jinja2", "python-jinja"), "click": ("click", "python-click"),
    "customtkinter": ("customtkinter", None), "pygame_gui": ("pygame-gui", None),
    "docx": ("python-docx", "python-docx"), "pptx": ("python-pptx", "python-pptx"),
    "reportlab": ("reportlab", "python-reportlab"), "ebooklib": ("EbookLib", None),
    "markdown": ("markdown", "python-markdown"), "lxml": ("lxml", "python-lxml"),
    "ytmusicapi": ("ytmusicapi", None), "pyttsx3": ("pyttsx3", None),
}
# solo existen como paquete del sistema (no se instalan con pip)
SOLO_SISTEMA = {"tkinter": "tk", "gi": "python-gobject"}

_RE_NOMBRE_PIP = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._\-\[\]]*$")      # sin '-' inicial: nada de opciones colándose

_EXT_EJECUTABLES = {".py", ".sh", ".js", ".fish"}


# ==========================================
# PYTHON, VENV E INSTALACIÓN
# ==========================================
def _python_sistema():
    """python3 del sistema (nunca el del venv de Sora)."""
    path = entorno_limpio().get("PATH")
    return shutil.which("python3", path=path) or shutil.which("python", path=path)


def buscar_venv(directorio):
    """.venv/venv más cercano subiendo desde `directorio` (sin salir del proyecto/home); si no, el compartido."""
    limite = os.path.realpath(modulo_proyectos.raiz_proyecto() or HOME)
    d = os.path.realpath(directorio)
    while True:
        for n in (".venv", "venv"):
            if os.path.isfile(os.path.join(d, n, "bin", "python")):
                return os.path.join(d, n)
        if d == limite or d == os.path.dirname(d):
            break
        d = os.path.dirname(d)
    if os.path.isfile(os.path.join(VENV_COMPARTIDO, "bin", "python")):
        return VENV_COMPARTIDO
    return None


def venv_destino():
    """Dónde se crearía un venv nuevo."""
    raiz = modulo_proyectos.raiz_proyecto()
    return os.path.join(raiz, ".venv") if raiz else VENV_COMPARTIDO


def python_de(directorio):
    """(ejecutable, venv|None) con el que debe correr un archivo de `directorio`."""
    v = buscar_venv(directorio)
    if v:
        return os.path.join(v, "bin", "python"), v
    return _python_sistema(), None


def _correr_simple(argv, timeout, env=None, cwd=None):
    """(returncode, texto) sin lanzar excepciones."""
    try:
        r = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=timeout,
                           stdin=subprocess.DEVNULL, env=env or entorno_limpio(), cwd=cwd)
        return r.returncode, ((r.stdout or "") + (r.stderr or "")).strip()
    except subprocess.TimeoutExpired:
        return -1, "tiempo agotado"
    except OSError as e:
        return -2, str(e)


def crear_venv(destino=None):
    """Crea el venv (con acceso a los paquetes del sistema, para ver tk/gobject/pacman). Devuelve la ruta o None."""
    destino = destino or venv_destino()
    py = _python_sistema()
    if not py:
        return None
    if os.path.isfile(os.path.join(destino, "bin", "python")):
        return destino
    rc, salida = _correr_simple([py, "-m", "venv", "--system-site-packages", destino], 180)
    if rc != 0:
        print(f"[Ejecución] No pude crear el venv: {salida[-300:]}")
        return None
    return destino


def _pip(venv, args, timeout=900):
    env = entorno_limpio()
    env["PIP_DISABLE_PIP_VERSION_CHECK"] = "1"
    return _correr_simple([os.path.join(venv, "bin", "python"), "-m", "pip", *args], timeout, env=env)


def _anotar_requisito(pip_nombres):
    """Con proyecto activo, mantiene requirements.txt al día (solo nombres, sin versiones)."""
    raiz = modulo_proyectos.raiz_proyecto()
    if not raiz:
        return
    archivo = os.path.join(raiz, "requirements.txt")
    try:
        actuales = Path(archivo).read_text(encoding="utf-8").splitlines() if os.path.exists(archivo) else []
        claves = {re.split(r"[<>=!~\[ ]", l, 1)[0].strip().lower() for l in actuales if l.strip()}
        nuevos = [n for n in pip_nombres if n.lower() not in claves]
        if nuevos:
            with open(archivo, "a", encoding="utf-8") as f:
                if actuales and not Path(archivo).read_text(encoding="utf-8").endswith("\n"):
                    f.write("\n")
                f.write("\n".join(nuevos) + "\n")
    except OSError as e:
        print(f"[Ejecución] No pude actualizar requirements.txt: {e}")


def _hay_sudo():
    try:
        import modulo_terminal
        return bool(shutil.which("sudo")) and bool(getattr(modulo_terminal, "SUDO_PASSWORD", None) or
                                                    getattr(modulo_terminal, "_SUDO_PASSWORD", None))
    except Exception:
        return False


def _pacman_tiene(paquete):
    return shutil.which("pacman") is not None and _correr_simple(["pacman", "-Si", paquete], 20)[0] == 0


def _pacman_instalar(paquetes):
    """sudo pacman -S con el 'shim' de sudo de modulo_terminal. (ok, texto)."""
    if not shutil.which("pacman"):
        return False, "pacman no está disponible"
    try:
        import modulo_terminal
        env = modulo_terminal._entorno()
    except Exception:
        env = entorno_limpio()
    rc, salida = _correr_simple(["sudo", "pacman", "-S", "--needed", "--noconfirm", *paquetes], 900, env=env)
    return rc == 0, salida[-400:]


def _modo(donde):
    """'venv' | 'sistema' según lo pedido o la política por defecto."""
    d = normalizar(donde)
    if d in ("sistema", "global", "pacman", "general", "en el sistema"):
        return "sistema"
    if d in ("venv", "entorno", "proyecto", "entorno virtual", "env", "virtual"):
        return "venv"
    return "venv"


def instalar_modulos(modulos, hablar, donde=None, directorio=None):
    """Instala librerías de Python por su nombre de IMPORT (cv2, PIL, pygame...). Solo conocidas, salvo que
    `modulos` ya traiga nombres pip validados con prefijo 'pip:'.
    Devuelve {"instaladas": [...], "fallidas": [...], "donde": "venv"|"sistema"|None, "venv": ruta|None}."""
    res = {"instaladas": [], "fallidas": [], "donde": None, "venv": None}
    modo = _modo(donde)
    sistema_pk, pip_pk = [], []                     # paquetes de pacman / nombres de pip
    for m in modulos:
        if m in SOLO_SISTEMA:
            sistema_pk.append((m, SOLO_SISTEMA[m]))
        elif m.startswith("pip:"):
            nombre = m[4:]
            if _RE_NOMBRE_PIP.match(nombre):
                pip_pk.append((nombre, nombre, None))
            else:
                res["fallidas"].append(nombre)
        elif m in CONOCIDAS:
            pip_pk.append((m, *CONOCIDAS[m]))
        else:
            res["fallidas"].append(m)

    if modo == "sistema":
        # lo que tenga paquete en pacman va por pacman; el resto cae a pip en un venv
        for etiqueta, pip, pac in list(pip_pk):
            if pac and _pacman_tiene(pac):
                sistema_pk.append((etiqueta, pac))
                pip_pk.remove((etiqueta, pip, pac))
    if sistema_pk and not _hay_sudo():
        for etiqueta, _ in sistema_pk:
            res["fallidas"].append(etiqueta)
        hablar("Señor, para instalar en el sistema necesito la contraseña de sudo configurada en mi .env.")
        sistema_pk = []
    if sistema_pk:
        nombres = ", ".join(e for e, _ in sistema_pk)
        hablar(f"Instalando {nombres} en el sistema con pacman. Puede tardar un momento, señor.")
        ok, texto = _pacman_instalar(sorted({p for _, p in sistema_pk}))
        if ok:
            res["instaladas"] += [e for e, _ in sistema_pk]
            res["donde"] = "sistema"
        else:
            print(f"[Ejecución] pacman falló: {texto}")
            res["fallidas"] += [e for e, _ in sistema_pk]
    if pip_pk:
        venv = buscar_venv(directorio) if directorio else None
        if venv is None or (modo == "venv" and modulo_proyectos.activo() and
                            not venv.startswith(modulo_proyectos.raiz_proyecto() or "\0")):
            venv = crear_venv()
        if not venv:
            res["fallidas"] += [e for e, _, _ in pip_pk]
            hablar("No pude crear el entorno virtual, señor. Revise que python y venv estén instalados.")
        else:
            nombres = ", ".join(p for _, p, _ in pip_pk)
            donde_txt = "en el entorno del proyecto" if venv.startswith(modulo_proyectos.raiz_proyecto() or "\0") \
                else "en el entorno compartido de Sora"
            hablar(f"Instalando {nombres} {donde_txt}. Puede tardar un momento, señor.")
            rc, salida = _pip(venv, ["install", *[p for _, p, _ in pip_pk]])
            if rc == 0:
                res["instaladas"] += [e for e, _, _ in pip_pk]
                res["donde"] = res["donde"] or "venv"
                res["venv"] = venv
                _anotar_requisito([p for _, p, _ in pip_pk])
            else:
                print(f"[Ejecución] pip falló:\n{salida[-800:]}")
                res["fallidas"] += [e for e, _, _ in pip_pk]
    return res


# ==========================================
# ANALIZAR EL CÓDIGO
# ==========================================
def _es_local(nombre, directorio):
    carpetas = {os.path.realpath(directorio)}
    raiz = modulo_proyectos.raiz_proyecto()
    if raiz:
        carpetas.add(os.path.realpath(raiz))
    for c in carpetas:
        if os.path.isfile(os.path.join(c, nombre + ".py")) or os.path.isdir(os.path.join(c, nombre)):
            return True
    return False


def modulos_externos(archivo):
    """Nombres de import de terceros que usa un .py (ni stdlib ni archivos locales)."""
    try:
        arbol = ast.parse(Path(archivo).read_text(encoding="utf-8"))
    except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
        return []
    nombres = set()
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            nombres.update(a.name.split(".")[0] for a in nodo.names)
        elif isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
            nombres.add(nodo.module.split(".")[0])
    directorio = os.path.dirname(os.path.abspath(archivo))
    stdlib = getattr(sys, "stdlib_module_names", set())
    return sorted(n for n in nombres if n not in stdlib and not _es_local(n, directorio))


_COMPROBAR = ("import importlib.util, json, sys\nfalta = []\nfor n in sys.argv[1:]:\n    try:\n"
              "        if importlib.util.find_spec(n) is None:\n            falta.append(n)\n"
              "    except Exception:\n        falta.append(n)\nprint(json.dumps(falta))")


def faltantes(archivo):
    """Librerías externas que usa el archivo y NO están disponibles en el Python con el que correría."""
    externos = modulos_externos(archivo)
    if not externos:
        return []
    py, _ = python_de(os.path.dirname(os.path.abspath(archivo)))
    if not py:
        return externos
    rc, salida = _correr_simple([py, "-c", _COMPROBAR, *externos], 30)
    try:
        return json.loads(salida.strip().splitlines()[-1])
    except (ValueError, IndexError):
        return []


def asegurar_dependencias(archivo, hablar, donde=None):
    """Instala (si son conocidas) lo que le falte a un .py. Devuelve
    {"instaladas", "fallidas", "desconocidas", "donde", "venv"}."""
    vacio = {"instaladas": [], "fallidas": [], "desconocidas": [], "donde": None, "venv": None}
    if not archivo.endswith(".py"):
        return vacio
    falta = faltantes(archivo)
    if not falta:
        return vacio
    conocidas = [m for m in falta if m in CONOCIDAS or m in SOLO_SISTEMA]
    desconocidas = [m for m in falta if m not in conocidas]
    res = instalar_modulos(conocidas, hablar, donde, os.path.dirname(os.path.abspath(archivo))) if conocidas else vacio
    res["desconocidas"] = desconocidas
    return res


def texto_dependencias(res, nombre_archivo):
    """Frase para decir en voz alta tras asegurar_dependencias."""
    partes = []
    if res.get("instaladas"):
        lista = ", ".join(res["instaladas"])
        if res.get("donde") == "sistema":
            partes.append(f"Instalé {lista} en el sistema.")
        elif res.get("venv"):
            partes.append(f"Instalé {lista} en el entorno virtual. Para ejecutarlo dígame: ejecuta {nombre_archivo}. "
                          "Si lo corre usted, use el Python de ese entorno.")
    if res.get("fallidas"):
        partes.append(f"No pude instalar {', '.join(res['fallidas'])}; el detalle quedó en la terminal de Sora.")
    if res.get("desconocidas"):
        partes.append(f"Usa {', '.join(res['desconocidas'])}, que no reconozco como librería habitual, así que no la instalé. "
                      "Si es correcta, dígame: instala y el nombre.")
    return " ".join(partes)


# ==========================================
# RIESGOS ANTES DE EJECUTAR
# ==========================================
_RIESGOS = {
    ".py": [(r"\bshutil\.rmtree\b|\bos\.(remove|unlink|rmdir|removedirs)\b|\.unlink\(|\.rmdir\(", "borrar archivos"),
            (r"\bos\.system\b|\bsubprocess\b|\bos\.popen\b|\bos\.exec\w*\b", "ejecutar comandos del sistema"),
            (r"\bsudo\b", "usar sudo"),
            (r"\bshutil\.move\b|\bos\.rename\b|\bos\.replace\b", "mover o renombrar archivos")],
    ".sh": [(r"\brm\b|\bshred\b", "borrar archivos"), (r"\bsudo\b", "usar sudo"),
            (r"\bdd\b|\bmkfs\b", "operaciones de disco"), (r"\bmv\b", "mover archivos"),
            (r"\bchmod\s+-R|\bchown\b", "cambiar permisos")],
    ".js": [(r"child_process", "ejecutar comandos del sistema"), (r"fs\.(rm|rmSync|unlink|unlinkSync|rmdir)", "borrar archivos")],
}
_RIESGOS[".fish"] = _RIESGOS[".sh"]


def riesgos_de(texto, extension):
    return sorted({desc for patron, desc in _RIESGOS.get(extension, []) if re.search(patron, texto)})


def riesgos_de_archivo(archivo):
    try:
        return riesgos_de(Path(archivo).read_text(encoding="utf-8"), os.path.splitext(archivo)[1].lower())
    except (OSError, UnicodeDecodeError):
        return []


# ==========================================
# EJECUTAR
# ==========================================
def _argv_para(archivo):
    ext = os.path.splitext(archivo)[1].lower()
    if ext == ".py":
        py, _ = python_de(os.path.dirname(os.path.abspath(archivo)))
        return [py, "-u", archivo] if py else None
    interpretes = {".sh": "bash", ".js": "node", ".fish": "fish"}
    exe = shutil.which(interpretes.get(ext, ""))
    return [exe, archivo] if exe else None


def ejecutar_archivo(archivo, segundos=SEGUNDOS_POR_DEFECTO, argumentos=None):
    """Ejecuta y devuelve {"rc", "salida", "vivo", "duracion", "error"}. Nunca lanza excepciones."""
    argv = _argv_para(archivo)
    if not argv:
        return {"rc": None, "salida": "", "vivo": False, "duracion": 0,
                "error": "No tengo con qué ejecutar ese tipo de archivo."}
    argv += list(argumentos or [])
    env = entorno_limpio()
    env["PYTHONUNBUFFERED"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    trozos, total = [], [0]
    inicio = time.time()
    try:
        proc = subprocess.Popen(argv, cwd=os.path.dirname(os.path.abspath(archivo)), env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                text=True, errors="replace", start_new_session=True)
    except OSError as e:
        return {"rc": None, "salida": "", "vivo": False, "duracion": 0, "error": str(e)}

    def leer():
        for linea in proc.stdout:
            if total[0] < LIMITE_SALIDA * 4:
                trozos.append(linea)
                total[0] += len(linea)
    hilo = threading.Thread(target=leer, daemon=True)
    hilo.start()
    vivo = False
    try:
        rc = proc.wait(timeout=max(1, segundos))
    except subprocess.TimeoutExpired:
        vivo, rc = True, None
        for senal in (signal.SIGTERM, signal.SIGKILL):
            try:
                os.killpg(proc.pid, senal)
            except (ProcessLookupError, PermissionError):
                break
            try:
                proc.wait(timeout=2)
                break
            except subprocess.TimeoutExpired:
                continue
    hilo.join(2)
    salida = "".join(trozos)
    if len(salida) > LIMITE_SALIDA:
        salida = "[...]\n" + salida[-LIMITE_SALIDA:]
    return {"rc": rc, "salida": salida.strip(), "vivo": vivo, "duracion": round(time.time() - inicio, 1), "error": None}


_RE_MODULO = re.compile(r"(?:ModuleNotFoundError|ImportError): No module named '([^']+)'")
_RE_ULTIMA = re.compile(r"^([\w.]*(?:Error|Exception|Exit|Interrupt)\b.*)$", re.M)


def clasificar(res):
    """('ok'|'modulo'|'entrada'|'error'|'no_ejecuta', detalle)."""
    if res.get("error"):
        return "no_ejecuta", res["error"]
    if res["vivo"] or res["rc"] == 0:
        return "ok", ""
    salida = res["salida"]
    m = _RE_MODULO.search(salida)
    if m:
        return "modulo", m.group(1).split(".")[0]
    coincidencias = _RE_ULTIMA.findall(salida)
    ultima = coincidencias[-1] if coincidencias else (salida.strip().splitlines() or ["terminó con error"])[-1]
    if ultima.startswith("EOFError") and "input" in salida:
        return "entrada", "pide datos por teclado"
    return "error", ultima.strip()[:300]


_RE_FRAME = re.compile(r'File "([^"]+)", line (\d+)')


def archivo_culpable(salida, por_defecto):
    """Último archivo del PROYECTO que aparece en el traceback (el error puede estar en otro módulo)."""
    base = os.path.realpath(modulo_proyectos.raiz_proyecto() or os.path.dirname(por_defecto))
    elegido = por_defecto
    for ruta_, _ in _RE_FRAME.findall(salida or ""):
        r = os.path.realpath(ruta_)
        if (r == base or r.startswith(base + os.sep)) and os.path.isfile(r) and "site-packages" not in r \
                and "/.venv/" not in r and "/venv/" not in r and r.endswith((".py", ".sh", ".js", ".fish")):
            elegido = r
    return elegido


def archivo_principal():
    """Archivo a ejecutar cuando no se dice cuál: main.py, app.py... o el .py más reciente del proyecto."""
    raiz = modulo_proyectos.raiz_proyecto()
    if not raiz:
        return None
    for nombre in ("main.py", "app.py", "run.py", "juego.py"):
        p = os.path.join(raiz, nombre)
        if os.path.isfile(p):
            return p
    mejor, mejor_t = None, 0
    for dirpath, dirs, files in os.walk(raiz):
        dirs[:] = [d for d in dirs if d not in modulo_proyectos._IGNORAR]
        for n in files:
            if n.endswith(".py"):
                t = os.path.getmtime(os.path.join(dirpath, n))
                if t > mejor_t:
                    mejor, mejor_t = os.path.join(dirpath, n), t
    return mejor


def resolver_archivo(archivo, carpeta=None, ubicacion=None):
    """(ruta, error_hablado) de un archivo EXISTENTE (busca en todo el proyecto si hay uno activo)."""
    archivo = a_texto(archivo)
    if not archivo:
        principal = archivo_principal()
        return (principal, None) if principal else (None, "¿Qué archivo, señor? No encuentro uno principal.")
    if modulo_proyectos.activo():
        encontrados = modulo_proyectos.localizar(archivo)
        if len(encontrados) > 1:
            raiz = modulo_proyectos.raiz_proyecto()
            opciones = ", ".join(os.path.relpath(e, raiz) for e in encontrados[:3])
            return None, f"Hay varios archivos con ese nombre: {opciones}. Dígame la ruta completa, señor."
        if encontrados:
            return encontrados[0], None
    destino, err = modulo_proyectos.preparar_archivo(archivo, carpeta, ubicacion)
    if err:
        return None, err
    if not os.path.isfile(destino):
        return None, f"No encontré el archivo {archivo}, señor."
    return destino, None


def _voz(t):
    return str(t).replace("_", " ")


def destino_ejecucion(p):
    return resolver_archivo(p.get("archivo"), p.get("carpeta"))


def revision_archivo(destino):
    ruta_real = os.path.realpath(destino)
    if not os.path.isfile(ruta_real):
        raise ValueError("Falta el archivo del proyecto.")
    with open(ruta_real, "rb") as f:
        estado = os.fstat(f.fileno())
        return ruta_real, estado.st_dev, estado.st_ino, hashlib.file_digest(f, "sha256").digest()


def revision_ejecucion(p):
    destino, error = destino_ejecucion(p)
    if error or not destino:
        raise ValueError(error or "Falta el archivo.")
    return revision_archivo(destino), json.dumps(p, sort_keys=True, ensure_ascii=False)


def _confirmar_ejecutar(p):
    destino, error = destino_ejecucion(p)
    if error or not destino:
        return None
    riesgos = riesgos_de_archivo(destino)
    imports = modulos_externos(destino) if destino.endswith(".py") else []
    nota = " Operaciones detectadas: " + ", ".join(riesgos) + "." if riesgos else ""
    if imports:
        nota += " Importaciones externas: " + ", ".join(sorted(imports)) + "."
    if p.get("argumentos"):
        nota += " Argumentos: " + json.dumps(p["argumentos"], ensure_ascii=False)
    return f"¿Autorizas ejecutar {os.path.realpath(destino)} con tus permisos?{nota} La instalación se pide por separado."


def _codigo_ejecutar(p, hablar, ctx):
    destino, err = destino_ejecucion(p)
    if err:
        hablar(err)
        return False
    nombre = os.path.basename(destino)
    if destino.endswith((".html", ".htm")):
        hablar(f"Abriendo {_voz(nombre)} en el navegador, señor.")
        abrir_url("file://" + destino)
        return
    segundos = max(2, min(a_int(p.get("segundos"), SEGUNDOS_POR_DEFECTO), 120))
    hablar(f"Ejecutando {_voz(nombre)}, señor.")
    res = ejecutar_archivo(destino, segundos, p.get("argumentos") if isinstance(p.get("argumentos"), list) else None)
    tipo, detalle = clasificar(res)
    if tipo == "ok":
        if res["vivo"]:
            hablar(f"{_voz(nombre)} arrancó bien y siguió funcionando; lo cerré a los {int(res['duracion'])} segundos, señor.")
        else:
            corta = res["salida"] if len(res["salida"]) <= 160 and "\n" not in res["salida"] else ""
            hablar(f"{_voz(nombre)} terminó sin errores en {res['duracion']} segundos, señor."
                   + (f" Mostró: {corta}" if corta else ""))
        if res["salida"] and ctx.get("mostrar"):
            ctx["mostrar"](f"Salida de {nombre}:\n{res['salida']}")
        return True
    if ctx.get("mostrar") and res["salida"]:
        ctx["mostrar"](f"Salida de {nombre}:\n{res['salida']}")
    if tipo == "modulo":
        hablar(f"Falta la librería {detalle}, señor. Dígame: instala {detalle}, y confirma la instalación por separado.")
    elif tipo == "entrada":
        hablar("El programa pide datos por teclado, así que no puedo probarlo solo, señor.")
    else:
        hablar(f"{_voz(nombre)} falló: {detalle}. Si quiere que lo repare, dígame: repara {nombre}.")
    return False


# ==========================================
# INSTALAR DEPENDENCIAS (a petición)
# ==========================================
def revision_instalacion(p):
    raiz = modulo_proyectos.raiz_proyecto()
    archivo = os.path.join(raiz, "requirements.txt") if raiz else None
    revision = None
    if not a_texto(p.get("nombre")):
        if not archivo or not os.path.isfile(archivo):
            archivo, _ = resolver_archivo(p.get("archivo"))
        if not archivo:
            raise ValueError("Indica el paquete que quieres instalar.")
        revision = revision_archivo(archivo)
    return raiz, modulo_proyectos.directorio_actual(), revision, _modo(p.get("donde")), json.dumps(p, sort_keys=True)


def _confirmar_instalacion(p):
    raiz, directorio, revision, modo, _ = revision_instalacion(p)
    origen = revision[0] if revision else a_texto(p.get("nombre"))
    alcance = "sistema con privilegios" if modo == "sistema" else "entorno virtual"
    if revision and os.path.basename(origen) == "requirements.txt":
        alcance = "entorno virtual del proyecto"
    return f"¿Instalo {origen} en el {alcance}? Carpeta: {raiz or directorio}."


def _dependencia_instalar(p, hablar, ctx):
    nombre = a_texto(p.get("nombre"))
    donde = p.get("donde")
    if not nombre:
        raiz = modulo_proyectos.raiz_proyecto()
        req = os.path.join(raiz, "requirements.txt") if raiz else None
        if req and os.path.isfile(req):
            venv = crear_venv()
            if not venv:
                hablar("No pude crear el entorno virtual, señor.")
                return
            hablar("Instalando las dependencias de requirements.txt en el entorno del proyecto, señor.")
            rc, salida = _pip(venv, ["install", "-r", req])
            hablar("Listo, señor. Dependencias instaladas." if rc == 0 else
                   "Algo falló al instalar las dependencias, señor. El detalle quedó en la terminal de Sora.")
            if rc != 0:
                print(f"[Ejecución] pip -r falló:\n{salida[-800:]}")
            return
        destino, err = resolver_archivo(p.get("archivo"))
        if err:
            hablar("¿Qué librería desea instalar, señor?")
            return
        dep = asegurar_dependencias(destino, hablar, donde)
        hablar(texto_dependencias(dep, os.path.basename(destino)) or "No le falta ninguna librería conocida, señor.")
        return
    pedidas = [x.strip() for x in re.split(r",| y | e ", nombre) if x.strip()]
    mods = []
    por_pip = {pip.lower(): imp for imp, (pip, _) in CONOCIDAS.items()}
    for x in pedidas:
        x = x.replace(" ", "-")
        if x in CONOCIDAS or x in SOLO_SISTEMA:
            mods.append(x)
        elif x.lower() in por_pip:
            mods.append(por_pip[x.lower()])
        elif _RE_NOMBRE_PIP.match(x):
            mods.append("pip:" + x)                 # lo pidió el señor por su nombre: se instala
        else:
            hablar(f"El nombre {x} no es válido para una librería, señor.")
            return
    res = instalar_modulos(mods, hablar, donde, modulo_proyectos.directorio_actual())
    if res["instaladas"]:
        hablar(f"Listo, señor. Instalé {', '.join(res['instaladas'])}"
               + (" en el sistema." if res["donde"] == "sistema" else " en el entorno virtual."))
    if res["fallidas"]:
        hablar(f"No pude instalar {', '.join(res['fallidas'])}, señor.")


# ==========================================
# VERSIONES (git)
# ==========================================
def _git(args, cwd):
    return _correr_simple(["git", "-c", "user.name=Sora", "-c", "user.email=sora@localhost", *args], 60, cwd=cwd)


def _guardar_version(p, hablar, ctx):
    raiz = modulo_proyectos.raiz_proyecto()
    if not raiz:
        hablar("Esto funciona dentro de un proyecto, señor. Dígame: vamos a trabajar en un proyecto.")
        return
    if not shutil.which("git"):
        hablar("Señor, necesito git instalado para guardar versiones.")
        return
    mensaje = a_texto(p.get("mensaje")) or "Versión guardada por Sora " + time.strftime("%Y-%m-%d %H:%M")
    nuevo = not os.path.isdir(os.path.join(raiz, ".git"))
    if nuevo:
        rc, _ = _git(["init", "-q"], raiz)
        if rc != 0:
            hablar("No pude iniciar el repositorio de git, señor.")
            return
        gi = os.path.join(raiz, ".gitignore")
        if not os.path.exists(gi):
            with open(gi, "w", encoding="utf-8") as f:
                f.write(".venv/\nvenv/\n__pycache__/\n*.pyc\n")
    _git(["add", "-A"], raiz)
    rc, salida = _git(["commit", "-q", "-m", mensaje], raiz)
    if rc == 0:
        hablar(("Inicié el control de versiones y " if nuevo else "") + "guardé una versión del proyecto, señor.")
    elif "nothing to commit" in salida or "nada para hacer commit" in salida.lower():
        hablar("No hay cambios nuevos desde la última versión guardada, señor.")
    else:
        print(f"[Ejecución] git commit: {salida}")
        hablar("No pude guardar la versión, señor. El detalle quedó en la terminal de Sora.")


HABILIDADES = {
    "codigo_ejecutar": {
        "desc": ("EJECUTA un programa (.py .sh .js) del proyecto, sin instalar paquetes y dice si "
                 "funciona o qué error da. HTML: lo abre en el navegador. Para 'ejecuta/corre/prueba calculadora.py', "
                 "'prueba el programa'. Sin nombre usa main.py o el .py más reciente."),
        "params": {"archivo": "(opcional) archivo a ejecutar",
                   "segundos": "(opcional) tiempo máximo antes de cerrarlo (programas gráficos); por defecto 8",
                   "carpeta": "(opcional) carpeta del archivo dentro del proyecto"},
        "confirmar": _confirmar_ejecutar, "revision": revision_ejecucion, "fn": _codigo_ejecutar},
    "dependencia_instalar": {
        "desc": ("Instala una librería de Python (pygame, numpy, requests...) en el .venv del proyecto o en el sistema (pacman). "
                 "Sin nombre instala lo que pida requirements.txt o lo que le falte al programa. NUNCA uses pip con terminal_ejecutar."),
        "params": {"nombre": "(opcional) librería(s) a instalar, ej. 'pygame'",
                   "archivo": "(opcional) programa a revisar si no hay requirements.txt",
                   "donde": "(opcional) venv | sistema (por defecto: venv)"},
        "confirmar": _confirmar_instalacion, "revision": revision_instalacion, "fn": _dependencia_instalar},
    "proyecto_guardar_version": {
        "desc": "Guarda una versión (commit de git) del proyecto activo para poder volver atrás. 'guarda una versión', 'haz un respaldo del proyecto'.",
        "params": {"mensaje": "(opcional) descripción de la versión"}, "fn": _guardar_version},
}
