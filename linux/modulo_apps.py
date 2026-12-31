# -*- coding: utf-8 -*-
"""Aplicaciones: abrir CUALQUIER programa instalado, cerrarlo de verdad, y ver qué consume recursos.

Qué cambió respecto a la versión anterior:

ABRIR
  * No hay que listar programas en el código: se indexan TODOS los .desktop del sistema (XDG_DATA_DIRS,
    Flatpak, ~/.local) con su nombre, nombre en español, GenericName, Keywords y descripción, y se busca
    por coincidencia exacta, parcial, por sinónimos en español ("calculadora" -> Calculator) y por
    parecido (errores de dictado). Si no hay .desktop, se busca el binario en el PATH (incluso uno con
    nombre parecido). El índice se reconstruye solo cuando se instala o quita algo.
  * Los programas se lanzan con el entorno LIMPIO (sin lo que hereda Sora del venv). Eso arregla:
      - Krita (Flatpak): "Could not load the Qt platform plugin xcb" (OpenCV exporta QT_QPA_PLATFORM_PLUGIN_PATH).
      - Lutris: "No module named 'lutris'" (el PATH llevaba el python del venv).
  * Programas de terminal (fish, btop, nvim, yazi...) se abren dentro de una ventana de terminal; antes
    `abre fish` ejecutaba fish sin terminal, salía con código 0 y no pasaba nada.
  * Para saber si la app arrancó se comparan las ventanas antes/después (ya no depende de adivinar la clase).
  * Si el programa no está instalado, Sora lo busca en pacman / AUR / Flatpak y ofrece instalarlo.

CERRAR
  * Cerrar la ventana NO termina el proceso (Steam, Discord y muchos otros se quedan en la bandeja). Ahora:
      1. se cierra la ventana con calma (la app puede pedir guardar cambios);
      2. si quedan procesos de esa app, se localizan con psutil (lo mismo que muestra btop: btop es una
         interfaz interactiva y no se puede "leer" desde un programa, pero lee exactamente los mismos
         datos de /proc) por nombre, ejecutable, línea de comandos, PID de su ventana y descendientes;
      3. se les envía SIGTERM, se espera, y a los que sigan vivos SIGKILL.
  * Nunca toca a Sora, a la terminal donde corre Sora, ni a Hyprland, systemd, dbus, pipewire...
  * Si la app sigue con una ventana abierta (p. ej. "¿guardar cambios?") NO la mata: avisa. "Fuerza el
    cierre de X" salta la cortesía y va directo a SIGKILL.
"""
import difflib
import json
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import threading
import time

from sora_comun import (a_int, a_texto, normalizar, hyprctl, dispatch, ventanas, es_ventana_sora, espacio_activo,
                        ir_a_espacio, buscar_ventanas, lanzar, entorno_limpio, variantes_busqueda,
                        comando_en_terminal, ALIAS_APPS, CARPETA)

try:
    import psutil
    PSUTIL_DISPONIBLE = True
except ImportError:
    PSUTIL_DISPONIBLE = False

# OPCIONAL: atajos con un comando propio. Ya NO hace falta poner aquí los programas: se descubren solos.
# Úselo solo si quiere forzar un comando concreto (flags, perfil, etc.).
MIS_APLICACIONES = {
    "navegador": "brave --new-window",
    "brave": "brave --new-window",
    "chrome": "google-chrome-stable --new-window",
    "google chrome": "google-chrome-stable --new-window",
}

# Programas que viven DENTRO de una terminal (no tienen ventana propia)
CLI_EN_TERMINAL = {
    "fish", "bash", "zsh", "sh", "nu", "xonsh", "btop", "htop", "top", "btm", "bottom", "bpytop", "glances",
    "nvtop", "nvim", "vim", "vi", "nano", "micro", "helix", "hx", "emacs", "yazi", "ranger", "mc", "lf", "nnn",
    "tmux", "zellij", "screen", "ncdu", "gdu", "cmus", "ncmpcpp", "neofetch", "fastfetch", "weechat", "irssi",
    "lazygit", "lazydocker", "k9s", "tig", "ipython", "python", "python3", "node", "irb", "lua", "man", "less",
}

CARPETAS_XDG = {"documentos": "DOCUMENTS", "descargas": "DOWNLOAD", "escritorio": "DESKTOP",
                "imagenes": "PICTURES", "fotos": "PICTURES", "musica": "MUSIC", "videos": "VIDEOS"}
EXPLORADOR = {"archivos", "explorador", "gestor", "gestor de archivos", "explorador de archivos",
              "mis archivos", "carpetas", "carpeta personal", "home"}

_ws_antes_de_minimizar = None


# ==========================================
# ÍNDICE DE APLICACIONES INSTALADAS (.desktop)
# ==========================================
_indice = None
_firma_indice = None
_lock_indice = threading.Lock()


def _carpetas_desktop():
    home = os.path.expanduser("~")
    dirs = os.environ.get("XDG_DATA_DIRS", "/usr/local/share:/usr/share").split(":")
    carpetas = [os.path.join(d, "applications") for d in dirs if d]
    carpetas += [os.path.join(os.environ.get("XDG_DATA_HOME", os.path.join(home, ".local/share")), "applications"),
                 "/var/lib/flatpak/exports/share/applications",
                 os.path.join(home, ".local/share/flatpak/exports/share/applications"),
                 "/var/lib/snapd/desktop/applications", "/usr/share/applications", "/usr/local/share/applications"]
    vistas, unicas = set(), []
    for c in carpetas:
        c = os.path.normpath(c)
        if c not in vistas and os.path.isdir(c):
            vistas.add(c)
            unicas.append(c)
    return unicas


def _firma():
    firma = []
    for c in _carpetas_desktop():
        try:
            firma.append((c, os.stat(c).st_mtime_ns))
        except OSError:
            pass
    return tuple(firma)


def invalidar_indice():
    """Fuerza reconstruir el índice (se llama tras instalar o quitar programas)."""
    global _indice
    _indice = None


def _leer_desktop(ruta):
    datos, dentro = {}, False
    try:
        with open(ruta, "r", encoding="utf-8", errors="ignore") as f:
            for linea in f:
                linea = linea.strip()
                if linea.startswith("["):
                    dentro = (linea == "[Desktop Entry]")
                elif dentro and "=" in linea and not linea.startswith("#"):
                    k, v = linea.split("=", 1)
                    datos.setdefault(k.strip(), v.strip())
    except OSError:
        return None
    if datos.get("Type") != "Application" or datos.get("NoDisplay") == "true" or datos.get("Hidden") == "true":
        return None
    return datos


def _localizados(d, base):
    """Valores de 'Base' y de todas sus traducciones 'Base[es]', 'Base[es_MX]'..."""
    return [v for k, v in d.items() if k == base or k.startswith(base + "[")]


def _construir_indice():
    indice, vistos = [], set()
    for carpeta in _carpetas_desktop():
        try:
            archivos = sorted(os.listdir(carpeta))
        except OSError:
            continue
        for archivo in archivos:
            if not archivo.endswith(".desktop") or archivo in vistos:
                continue
            d = _leer_desktop(os.path.join(carpeta, archivo))
            if not d or not d.get("Exec") or not d.get("Name"):
                continue
            vistos.add(archivo)
            stem = archivo[:-8]
            nombres = {normalizar(v) for v in _localizados(d, "Name")}
            nombres |= {normalizar(stem.split(".")[-1]), normalizar(stem)}
            genericos = {normalizar(v) for v in _localizados(d, "GenericName")}
            for v in _localizados(d, "Keywords"):
                genericos |= {normalizar(x) for x in v.split(";") if x.strip()}
            comentario = " ".join(normalizar(v) for v in _localizados(d, "Comment"))

            # nombres con los que aparece el PROCESO (sirve para cerrarlo)
            procesos = set()
            try:
                partes = shlex.split(d["Exec"])
            except ValueError:
                partes = d["Exec"].split()
            for tok in partes:
                if tok.startswith("--command="):
                    procesos.add(tok.split("=", 1)[1].lower())
                elif re.match(r"^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+){2,}$", tok):          # id de Flatpak: org.kde.krita
                    procesos.add(tok.split(".")[-1].lower())
                    procesos.add(tok.lower())
            binario = os.path.basename(partes[0]).lower() if partes else ""
            if binario and binario not in ("flatpak", "env", "sh", "bash", "snap", "gtk-launch", "xdg-open"):
                procesos.add(binario)
            procesos.add(normalizar(d["Name"]).replace(" ", ""))
            procesos.add(normalizar(stem.split(".")[-1]))

            indice.append({"nombre": d["Name"], "nombres": {n for n in nombres if n}, "genericos": {g for g in genericos if g},
                           "comentario": comentario, "exec": d["Exec"], "terminal": d.get("Terminal") == "true",
                           "id": stem, "procesos": {x for x in procesos if x and len(x) >= 3}})
    return indice


def _obtener_indice():
    global _indice, _firma_indice
    with _lock_indice:
        firma = _firma()
        if _indice is None or firma != _firma_indice:
            _indice = _construir_indice()
            _firma_indice = firma
        return _indice


def _puntaje(app, n):
    """Qué tan bien coincide la consulta normalizada `n` con una app (0 = nada, 4 = nombre exacto)."""
    if n in app["nombres"]:
        return 4.0
    mejor = 0.0
    if len(n) >= 3:
        for c in app["nombres"]:
            if len(c) >= 3 and (c.startswith(n) or n.startswith(c)):
                mejor = max(mejor, 2.5 + min(len(n), len(c)) / max(len(n), len(c)))
            elif n in c:
                mejor = max(mejor, 2.0)
        if n in app["genericos"]:
            mejor = max(mejor, 1.8)
        elif any(n in g for g in app["genericos"]):
            mejor = max(mejor, 1.4)
        if len(n) >= 5 and n in app["comentario"]:
            mejor = max(mejor, 1.0)
    if mejor == 0.0:
        for c in app["nombres"]:
            r = difflib.SequenceMatcher(None, n, c).ratio()
            if r >= 0.82:
                mejor = max(mejor, r)
    return mejor


def _argv_de_exec(exec_line, terminal=False):
    """Convierte la línea Exec= de un .desktop en una lista de argumentos ejecutable."""
    try:
        partes = shlex.split(exec_line)
    except ValueError:
        return None
    argv = [re.sub(r"%[a-zA-Z]", "", x.replace("%%", "\0")).replace("\0", "%") for x in partes]
    argv = [x for x in argv if x and x not in ("@@", "@@u")]            # marcadores de Flatpak sin archivos
    if terminal and argv:
        t = comando_en_terminal(argv)
        return t or argv
    return argv or None


_binarios = None


def _binarios_en_path():
    global _binarios
    if _binarios is None:
        nombres = set()
        for d in os.environ.get("PATH", "").split(":"):
            try:
                for f in os.listdir(d):
                    if os.access(os.path.join(d, f), os.X_OK):
                        nombres.add(f)
            except OSError:
                continue
        _binarios = nombres
    return _binarios


def resolver_app(nombre):
    """Busca un programa por su nombre hablado. Devuelve un dict o None:
       {argv, nombre, origen, cli, procesos, puntaje}"""
    variantes = variantes_busqueda(nombre)
    if not variantes:
        return None
    n = variantes[0]

    # 1) atajo propio del señor (opcional)
    if n in MIS_APLICACIONES:
        argv = shlex.split(MIS_APLICACIONES[n])
        if shutil.which(argv[0]):
            return {"argv": argv, "nombre": nombre, "origen": "atajo", "cli": False,
                    "procesos": {argv[0].lower()}, "puntaje": 4.0}

    # 2) cualquier .desktop del sistema
    mejor, puntaje = None, 0.0
    for app in _obtener_indice():
        for i, v in enumerate(variantes):
            s = _puntaje(app, v) * (1.0 if i == 0 else 0.95)
            if s > puntaje or (s == puntaje and mejor and len(app["nombre"]) < len(mejor["nombre"])):
                mejor, puntaje = app, s
    if mejor and puntaje >= 0.82:
        argv = _argv_de_exec(mejor["exec"], mejor["terminal"])
        if argv:
            return {"argv": argv, "nombre": mejor["nombre"], "origen": "desktop", "cli": mejor["terminal"],
                    "procesos": set(mejor["procesos"]), "puntaje": puntaje}

    # 3) un binario con ese nombre en el PATH
    for v in variantes:
        for cand in (v.replace(" ", "-"), v.replace(" ", "")):
            if re.match(r"^[\w.+-]+$", cand) and shutil.which(cand):
                return {"argv": [cand], "nombre": nombre, "origen": "binario", "cli": cand in CLI_EN_TERMINAL,
                        "procesos": {cand.lower()}, "puntaje": 3.0}
    # 4) un binario de nombre parecido (errores de dictado: "firefx" -> firefox)
    base = n.replace(" ", "")
    if len(base) >= 4:
        cercano = difflib.get_close_matches(base, _binarios_en_path(), n=1, cutoff=0.86)
        if cercano:
            c = cercano[0]
            return {"argv": [c], "nombre": c, "origen": "binario", "cli": c in CLI_EN_TERMINAL,
                    "procesos": {c.lower()}, "puntaje": 1.0}
    return None


# ==========================================
# LANZAR VIGILANDO QUE LA APP REALMENTE ARRANQUE
# ==========================================
def _lanzar_vigilado(argv, nombre, claves, hablar, reintentar_en_terminal=False):
    """Lanza la app con entorno limpio y, en segundo plano, comprueba que aparezca una ventana nueva.
    Avisa si muere con error. Si era un programa de terminal sin .desktop (sale con código 0 y sin ventana),
    lo reabre dentro de una terminal."""
    antes = {c.get("address") for c in ventanas()}
    try:
        errores = tempfile.TemporaryFile()
        proc = subprocess.Popen(argv, stdout=subprocess.DEVNULL, stderr=errores, stdin=subprocess.DEVNULL,
                                start_new_session=True, env=entorno_limpio())
    except (OSError, ValueError) as e:
        print(f"[Apps] No pude lanzar {argv}: {e}")
        return False

    def vigilar():
        limite = time.time() + 15
        while time.time() < limite:
            time.sleep(1)
            if any(c.get("address") not in antes and not es_ventana_sora(c) for c in ventanas()):
                return
            if proc.poll() is not None:
                if proc.returncode != 0:
                    errores.seek(0)
                    detalle = errores.read().decode(errors="ignore")[-600:].strip()
                    print(f"[Apps] {argv[0]} terminó con código {proc.returncode} al iniciar.\n{detalle}")
                    hablar(f"{nombre} se cerró con un error al abrirse, señor. Dejé el detalle en la consola.")
                    return
                # Código 0 y sin ventana nueva: ¿ya estaba abierta (la app solo la trajo al frente)?
                if any(buscar_ventanas(k) for k in claves):
                    return
                if reintentar_en_terminal:
                    t = comando_en_terminal(argv)
                    if t:
                        print(f"[Apps] {argv[0]} es un programa de terminal; lo abro en una terminal.")
                        lanzar(t)
                        return
        clases = sorted({c.get("class", "?") for c in ventanas() if not es_ventana_sora(c)})
        print(f"[Apps] Lancé {argv} pero en 15 s no apareció ninguna ventana nueva. Ventanas abiertas (clase): "
              f"{clases}. Proceso {'sigue vivo' if proc.poll() is None else 'terminado (código ' + str(proc.returncode) + ')'}.")

    threading.Thread(target=vigilar, daemon=True).start()
    return True


# ==========================================
# PROCESOS (lo mismo que muestra btop, vía psutil)
# ==========================================
_PROTEGIDOS = {"systemd", "init", "hyprland", ".hyprland-wrapped", "start-hyprland", "wireplumber", "pipewire",
               "pipewire-pulse", "sddm", "gdm", "lightdm", "login", "agetty", "xwayland", "polkitd"}
_PROTEGIDOS_PREFIJO = ("systemd", "xdg-desktop-portal", "polkit", "dbus-")


def _ancestros_de_sora():
    pids = {os.getpid()}
    if PSUTIL_DISPONIBLE:
        try:
            pids |= {p.pid for p in psutil.Process().parents()}
        except psutil.Error:
            pass
    return pids


def _es_protegido(p, propios):
    try:
        if p.pid in propios:
            return True
        nombre = (p.name() or "").lower()
        if nombre in _PROTEGIDOS or nombre.startswith(_PROTEGIDOS_PREFIJO):
            return True
        if nombre.startswith("python") and CARPETA in " ".join(p.cmdline()):      # el propio Sora
            return True
    except psutil.Error:
        return True
    return False


def _claves_de(objetivo, app):
    n = normalizar(objetivo)
    claves = {n, n.replace(" ", "")} | set(ALIAS_APPS.get(n, []))
    if app and app.get("puntaje", 0) >= 2.5:
        claves |= app["procesos"]
    return {k for k in claves if k and len(k) >= 3}


def _procesos_de(claves, pids_ventana=()):
    """Procesos del usuario que pertenecen a la app: por PID de ventana, nombre, ejecutable o línea de comandos."""
    if not PSUTIL_DISPONIBLE:
        return []
    propios, uid, hallados = _ancestros_de_sora(), os.getuid(), {}
    for p in psutil.process_iter(["pid", "name", "exe", "cmdline", "uids"]):
        info = p.info
        try:
            if not info.get("uids") or info["uids"].real != uid:
                continue
            nombre = (info.get("name") or "").lower()
            exe = os.path.basename(info.get("exe") or "").lower()
            args = [os.path.basename(a).lower() for a in (info.get("cmdline") or [])[:4]]
            acierto = info["pid"] in pids_ventana
            for k in claves:
                if (nombre == k or exe == k or k in args
                        or (len(k) >= 4 and (nombre.startswith(k) or exe.startswith(k)))):
                    acierto = True
                    break
            if acierto and not _es_protegido(p, propios):
                hallados[p.pid] = p
        except psutil.Error:
            continue
    return list(hallados.values())


def _terminar(procs, forzar=False):
    """SIGTERM (o SIGKILL si forzar) al árbol completo; espera y remata con SIGKILL. -> (terminados, vivos)."""
    propios = _ancestros_de_sora()
    todos = {}
    for p in procs:
        try:
            todos[p.pid] = p
            for h in p.children(recursive=True):
                if not _es_protegido(h, propios):
                    todos[h.pid] = h
        except psutil.Error:
            continue
    lista = list(todos.values())
    for p in lista:
        try:
            p.kill() if forzar else p.terminate()
        except psutil.Error:
            pass
    _, vivos = psutil.wait_procs(lista, timeout=1.0 if forzar else 3.0)
    for p in vivos:
        try:
            p.kill()
        except psutil.Error:
            pass
    _, vivos = psutil.wait_procs(vivos, timeout=2.0)
    return len(lista) - len(vivos), len(vivos)


# ==========================================
# HABILIDADES
# ==========================================
def _abrir_carpeta(clave_xdg):
    ruta = None
    if shutil.which("xdg-user-dir"):
        r = subprocess.run(["xdg-user-dir", clave_xdg], capture_output=True, text=True)
        ruta = r.stdout.strip() if r.returncode == 0 else None
    return ruta or os.path.expanduser("~")


def _abrir_app(p, hablar, ctx):
    objetivo = a_texto(p.get("app"))
    n = normalizar(objetivo)
    if not n:
        hablar("¿Qué desea que abra, señor?")
        return False

    # Si en realidad es una página web conocida, delegamos.
    import modulo_web
    if n.replace(" ", "") in modulo_web.SITIOS:
        return modulo_web._abrir_pagina({"destino": n}, hablar, ctx)

    entorno = normalizar(a_texto(p.get("entorno")) or "nuevo")
    if entorno in ("compartido", "juntos"):
        destino, donde = "name:Compartido", "el entorno compartido"
    elif entorno in ("actual", "este", "aqui"):
        destino, donde = None, "este entorno"
    else:
        destino, donde = "empty", "un nuevo entorno limpio"

    claves = {n, n.replace(" ", "")}
    reintentar = False
    es_carpeta = n in EXPLORADOR or n in CARPETAS_XDG
    if es_carpeta:
        ruta = os.path.expanduser("~") if n in EXPLORADOR else _abrir_carpeta(CARPETAS_XDG[n])
        argv, nombre = ["xdg-open", ruta], ("el gestor de archivos" if n in EXPLORADOR else f"su carpeta de {n}")
    else:
        app = resolver_app(objetivo)
        if n in ("minecraft", "polylauncher") and (not app or n not in normalizar(app["nombre"])):
            alternativo = resolver_app("polymc")
            if alternativo and normalizar(alternativo["nombre"]) == "polymc":
                app = alternativo
        if not app:
            hablar(f"No encontré {objetivo}. Si quieres buscar paquetes, dime busca paquetes de {objetivo}.")
            return False
        argv, nombre = app["argv"], app["nombre"]
        claves |= {k for k in app["procesos"]} | {normalizar(nombre)}
        if app["cli"] and app["origen"] != "desktop":      # programa de terminal sin .desktop
            argv = comando_en_terminal(argv) or argv
        reintentar = app["origen"] == "binario" and not app["cli"]
        if app["origen"] == "binario" and app["puntaje"] < 3.0:
            hablar(f"No hay nada con ese nombre exacto; creo que se refiere a {nombre}.")

    if destino:
        dispatch("workspace", destino)
        time.sleep(0.35)       # da tiempo a que cambie el entorno antes de que nazca la ventana
    ok = lanzar(argv) if es_carpeta else _lanzar_vigilado(argv, nombre, claves, hablar, reintentar)
    hablar(f"Abriendo {nombre}." if ok else f"No pude iniciar {nombre}.")
    return bool(ok)


def _ventanas_de(objetivo, claves):
    vistas, res = set(), []
    for k in [objetivo, *sorted(claves)]:
        for c in buscar_ventanas(k):
            if c.get("address") not in vistas:
                vistas.add(c.get("address"))
                res.append(c)
    return res


def _cerrar_app(p, hablar, ctx):
    objetivo = a_texto(p.get("app"))
    forzar = str(p.get("forzar")).lower() in ("true", "si", "sí", "1")
    n = normalizar(objetivo)
    if n in ("", "ventana", "ventana actual", "ventana activa", "esta ventana", "esto", "actual", "esta"):
        activa = None
        r = hyprctl("activewindow", "-j")
        if r and r.stdout.strip():
            try:
                activa = json.loads(r.stdout)
            except ValueError:
                pass
        if activa and activa.get("address") and not es_ventana_sora(activa):
            dispatch("closewindow", f"address:{activa['address']}")
            hablar("Ventana cerrada, señor.")
        else:
            hablar("No hay ninguna ventana que pueda cerrar, señor. Si quiere que me cierre yo, dígame: cierra a Sora.")
        return

    app = resolver_app(objetivo)
    claves = _claves_de(objetivo, app)
    propios = _ancestros_de_sora()
    todas = _ventanas_de(objetivo, claves)
    ventanas_app = [c for c in todas if c.get("pid") not in propios]
    protegida = len(todas) - len(ventanas_app)

    if not ventanas_app and not _procesos_de(claves):
        # El alias usado al abrir puede corresponder al lanzador. Solo pedir el
        # cierre normal de su ventana, sin ampliar el alcance de un cierre forzado.
        if not forzar and not protegida and n in ("minecraft", "polylauncher"):
            lanzadores = [v for v in ventanas() if normalizar(v.get("class")) in
                          ("org.polymc.polymc", "polymc") and v.get("address") and v.get("pid") not in propios]
            if len(lanzadores) == 1:
                resultado = dispatch("closewindow", f"address:{lanzadores[0]['address']}")
                hablar("Pedí cerrar PolyMC, el lanzador de Minecraft." if resultado == "ok"
                       else "Hyprland no confirmó la solicitud de cierre de PolyMC.")
                return
        if protegida:
            hablar(f"Lo único abierto de {objetivo} es la terminal donde corro, señor; no la voy a cerrar.")
        else:
            clases = sorted({c.get("class", "?") for c in ventanas() if not es_ventana_sora(c)})
            print(f"[Apps] No encontré '{objetivo}' (claves {sorted(claves)}). Ventanas abiertas (clase): {clases}")
            hablar(f"No encontré {objetivo} abierto, señor.")
        return

    if not forzar and ventanas_app:
        direcciones = {c["address"] for c in ventanas_app}
        for c in ventanas_app:
            dispatch("closewindow", f"address:{c['address']}")
        limite = time.time() + 3
        while time.time() < limite and any(c.get("address") in direcciones for c in ventanas()):
            time.sleep(0.3)
        if any(c.get("address") in direcciones for c in ventanas()):
            hablar(f"{objetivo.capitalize()} sigue abierto, señor; seguramente pide confirmar algo en pantalla, "
                   f"como guardar cambios. Si quiere cerrarlo a la fuerza, dígame: fuerza el cierre de {objetivo}.")
            return
        time.sleep(0.8)                         # tiempo a que salga solo antes de buscar restos

    pids_ventana = {c["pid"] for c in ventanas_app if c.get("pid")} if forzar else set()
    if not PSUTIL_DISPONIBLE:
        hablar(f"Cerré las ventanas de {objetivo}, señor. Para terminar también sus procesos necesito psutil.")
        return
    procs = _procesos_de(claves, pids_ventana)
    if not procs:
        hablar(f"{objetivo.capitalize()} cerrado, señor.")
        return
    terminados, vivos = _terminar(procs, forzar)
    print(f"[Apps] Cierre de '{objetivo}': {terminados} procesos terminados, {vivos} siguen vivos.")
    if vivos:
        hablar(f"Cerré {objetivo}, señor, pero {vivos} procesos se resisten a terminar.")
    else:
        hablar(f"{objetivo.capitalize()} cerrado por completo, señor.")


def _cerrar_todo(p, hablar, ctx):
    hablar("Cerrando todas las ventanas, señor. Mi sistema seguirá aquí con usted.")
    propios = _ancestros_de_sora()
    for c in ventanas():
        if not es_ventana_sora(c) and c.get("pid") not in propios:
            dispatch("closewindow", f"address:{c['address']}")


def _minimizar_todo(p, hablar, ctx):
    global _ws_antes_de_minimizar
    activo = espacio_activo()
    if activo and activo.get("name") != "Sora":
        _ws_antes_de_minimizar = activo.get("name") or activo.get("id")
    dispatch("workspace", "empty")
    time.sleep(0.3)
    restaurar = ctx.get("restaurar_sora")
    if restaurar:
        restaurar()
    hablar("Hecho, señor. Limpiando el espacio de trabajo.")


def _restaurar(p, hablar, ctx):
    global _ws_antes_de_minimizar
    if _ws_antes_de_minimizar is not None:
        ir_a_espacio(_ws_antes_de_minimizar)
        _ws_antes_de_minimizar = None
    else:
        dispatch("workspace", "previous")
    time.sleep(0.3)
    hablar("Ventanas restauradas a su vista, señor.")


def _apps_instaladas(p, hablar, ctx):
    filtro = normalizar(a_texto(p.get("filtro")))
    indice = _obtener_indice()
    if filtro:
        variantes = variantes_busqueda(filtro)
        coinc = [a for a in indice if any(_puntaje(a, v) >= 1.4 for v in variantes)]
    else:
        coinc = list(indice)
    nombres = sorted({a["nombre"] for a in coinc}, key=str.lower)
    if not nombres:
        hablar(f"No encontré aplicaciones instaladas que coincidan con {filtro}, señor." if filtro
               else "No encontré aplicaciones instaladas, señor.")
        return
    if ctx.get("mostrar"):
        ctx["mostrar"]("Aplicaciones instaladas" + (f" ({filtro})" if filtro else "") + ":\n" + "\n".join(nombres))
    resumen = ", ".join(nombres[:10])
    hablar(f"Tiene {len(nombres)} {'aplicación' if len(nombres) == 1 else 'aplicaciones'}"
           + (f" que coinciden con {filtro}" if filtro else " instaladas")
           + f", señor. {'Algunas son: ' if len(nombres) > 10 else ''}{resumen}. La lista completa quedó en el chat.")


def _procesos_top(p, hablar, ctx):
    if not PSUTIL_DISPONIBLE:
        hablar("Señor, necesito psutil para ver los procesos.")
        return
    por_memoria = "mem" in normalizar(a_texto(p.get("orden")))
    cantidad = max(1, min(a_int(p.get("cantidad"), 5), 10))
    procs = []
    for pr in psutil.process_iter(["name"]):
        try:
            pr.cpu_percent(None)
            procs.append(pr)
        except psutil.Error:
            pass
    time.sleep(0.6)
    grupos = {}
    for pr in procs:
        try:
            nombre = pr.info.get("name") or "?"
            g = grupos.setdefault(nombre, [0.0, 0])
            g[0] += pr.cpu_percent(None)
            g[1] += pr.memory_info().rss
        except psutil.Error:
            continue
    nucleos = psutil.cpu_count() or 1
    orden = sorted(grupos.items(), key=lambda kv: kv[1][1 if por_memoria else 0], reverse=True)[:cantidad]
    if ctx.get("mostrar"):
        ctx["mostrar"]("Proceso | CPU | RAM\n" + "\n".join(
            f"{n} | {c / nucleos:.1f}% | {m / 1048576:.0f} MB" for n, (c, m) in orden))
    partes = [(f"{n} usa {m / 1048576:.0f} megas" if por_memoria else f"{n} usa {c / nucleos:.0f} por ciento del procesador")
              for n, (c, m) in orden]
    hablar(f"Lo que más {'memoria' if por_memoria else 'procesador'} consume: " + "; ".join(partes) + ", señor.")


def _salir_de_sora(p, hablar, ctx):
    hablar("Hasta pronto, señor. Me cierro por completo.")
    if ctx.get("salir"):
        ctx["salir"]()
    else:
        hablar("No tengo cómo cerrarme desde aquí, señor. Cierre mi ventana.")


HABILIDADES = {
    "abrir_app": {
        "desc": ("Abre CUALQUIER programa instalado en la computadora por su nombre (Discord, Steam, Krita, Lutris, "
                 "calculadora, btop, fish, nvim, VS Code...), una carpeta (documentos, descargas, escritorio, imágenes, "
                 "música, videos) o el explorador de archivos. No hace falta que esté en ninguna lista: se busca entre "
                 "todo lo instalado y, si no existe, ofrece instalarlo. Para páginas web usa abrir_pagina_web."),
        "params": {"app": "nombre de la aplicación o carpeta tal como lo dijo (corrige solo errores de dictado evidentes)",
                   "entorno": "(opcional) nuevo (por defecto) | compartido (junto a otras apps) | actual"},
        "fn": _abrir_app},
    "cerrar_app": {
        "desc": ("Cierra una aplicación por su nombre y TERMINA también sus procesos (aunque se quede en la bandeja, "
                 "como Steam o Discord). 'cierra esto/esta ventana' cierra solo la ventana activa. 'mata/fuerza el cierre "
                 "de X' o si no responde: forzar=true. Para cerrar a la propia Sora usa salir_de_sora."),
        "params": {"app": "nombre de la aplicación, o 'ventana actual'",
                   "forzar": "(opcional) true para matarla sin esperar (SIGKILL)"}, "fn": _cerrar_app},
    "cerrar_todo": {
        "desc": "Cierra TODAS las ventanas abiertas (menos Sora).",
        "confirmar": "Señor, esto cerrará todas sus ventanas abiertas. ¿Continúo?", "fn": _cerrar_todo},
    "minimizar_todo": {"desc": "Despeja el escritorio: esconde todas las ventanas (muestra el escritorio).",
                       "fn": _minimizar_todo},
    "restaurar_ventanas": {"desc": "Devuelve a la vista las ventanas escondidas con minimizar_todo (maximizar).",
                           "fn": _restaurar},
    "apps_instaladas": {
        "desc": "Dice qué aplicaciones hay instaladas, o cuáles coinciden con algo ('qué editores de video tengo', 'tengo krita?').",
        "params": {"filtro": "(opcional) nombre o tipo de programa"}, "fn": _apps_instaladas},
    "procesos_top": {
        "desc": "Dice qué procesos consumen más procesador o memoria (como btop): 'qué está gastando la RAM', 'qué consume más'.",
        "params": {"orden": "(opcional) cpu (por defecto) | memoria", "cantidad": "(opcional) cuántos, por defecto 5"},
        "fn": _procesos_top},
    "salir_de_sora": {
        "desc": "Cierra y apaga a la propia Sora ('cierra a Sora', 'apágate', 'sal del programa').",
        "confirmar": "Señor, ¿desea que me cierre por completo?", "fn": _salir_de_sora},
}
