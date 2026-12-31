# -*- coding: utf-8 -*-
"""Aplicaciones del menú Inicio y ventanas Win32."""
from pathlib import Path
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

CARPETAS_XDG = {"documentos": "DOCUMENTS", "descargas": "DOWNLOAD", "escritorio": "DESKTOP",
                "imagenes": "PICTURES", "fotos": "PICTURES", "musica": "MUSIC", "videos": "VIDEOS"}
EXPLORADOR = {"archivos", "explorador", "gestor", "gestor de archivos", "explorador de archivos",
              "mis archivos", "carpetas", "carpeta personal", "home"}

def _obtener_indice():
    script = "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-StartApps | ConvertTo-Json -Compress"
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-Command", script], env=entorno_limpio(),
                           timeout=12, capture_output=True, encoding="utf-8", check=True)
        filas = json.loads(r.stdout or "[]")
    except (OSError, ValueError, subprocess.SubprocessError):
        return []
    return [dict(nombre=a["Name"], nombres={normalizar(a["Name"])}, procesos=set(), genericos=set(),
                 comentario="", argv=["explorer.exe", "shell:AppsFolder\\"+a["AppID"]])
            for a in (filas if isinstance(filas, list) else [filas])]


def invalidar_indice():
    pass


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


def resolver_app(nombre):
    n = normalizar(nombre)
    directas = {"bloc de notas":"notepad.exe", "calculadora":"calc.exe", "paint":"mspaint.exe",
                "terminal":"powershell.exe", "configuracion":"ms-settings:"}
    if n == "navegador":
        from modulo_ia_web import _navegador
        return dict(nombre=nombre, argv=[_navegador() or "msedge.exe"], procesos=set(), puntaje=4)
    if n in directas:
        exe = directas[n]
        return dict(nombre=nombre, argv=["explorer.exe", exe] if exe.endswith(":") else [exe],
                    procesos={exe.removesuffix(".exe")}, puntaje=4)
    candidatas = _obtener_indice()
    for a in candidatas:
        a["puntaje"] = _puntaje(a, n)
    mejor = max(candidatas, key=lambda a: a["puntaje"], default=None)
    return mejor if mejor and mejor["puntaje"] >= 2 else None


_PROTEGIDOS = {"explorer.exe", "dwm.exe", "winlogon.exe", "lsass.exe", "csrss.exe", "services.exe",
               "svchost.exe", "sihost.exe", "conhost.exe", "windowsterminal.exe", "system"}
_PROTEGIDOS_PREFIJO = ("shellexperiencehost", "startmenuexperiencehost")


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
    propios = _ancestros_de_sora()
    usuario = psutil.Process().username()
    return [p for p in psutil.process_iter(["username", "name"])
            if p.info["username"] == usuario and not _es_protegido(p, propios)
            and (p.pid in pids_ventana or (p.info["name"] or "").lower().removesuffix(".exe") in claves)]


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
    from win32com.shell import shell
    ids = {"DOCUMENTS": 5, "DESKTOP": 16, "MUSIC": 13, "VIDEOS": 14, "PICTURES": 39}
    if clave_xdg == "DOWNLOAD":
        return "shell:Downloads"
    return shell.SHGetFolderPath(0, ids[clave_xdg], None, 0)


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

    es_carpeta = n in EXPLORADOR or n in CARPETAS_XDG
    if es_carpeta:
        ruta = os.path.expanduser("~") if n in EXPLORADOR else _abrir_carpeta(CARPETAS_XDG[n])
        argv, nombre = ["xdg-open", ruta], ("el gestor de archivos" if n in EXPLORADOR else f"su carpeta de {n}")
    else:
        app = resolver_app(objetivo)
        if not app:
            hablar(f"No encontré {objetivo}. Si quieres buscar paquetes, dime busca paquetes de {objetivo}.")
            return False
        argv, nombre = app["argv"], app["nombre"]
    if destino and not dispatch("workspace", destino):
        hablar("No pude cambiar de escritorio. Usaré el actual.")
    ok = lanzar(argv)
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
                       else "Windows no confirmó la solicitud de cierre de PolyMC.")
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
    import win32com.client
    from win_escritorios import inicializar
    inicializar()
    win32com.client.Dispatch("Shell.Application").MinimizeAll()


def _restaurar(p, hablar, ctx):
    import win32com.client
    from win_escritorios import inicializar
    inicializar()
    win32com.client.Dispatch("Shell.Application").UndoMinimizeALL()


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
