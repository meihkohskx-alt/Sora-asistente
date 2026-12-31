# -*- coding: utf-8 -*-
"""PowerShell y administración de aplicaciones de Windows."""
import atexit
import datetime
import os
import re
import shlex
import shutil
import signal
import subprocess
import tempfile
import threading
import time

import modulo_steam
from modulo_memoria import sensible
from sora_comun import (a_int, a_texto, normalizar, ruta, entorno_limpio, variantes_busqueda, comando_en_terminal,
                        lanzar, dispatch, hyprctl_json)

try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=ruta(".env"))
except ImportError:
    pass

try:
    import modulo_cerebro
except Exception:                      # el módulo funciona aunque el cerebro no cargue
    modulo_cerebro = None

try:
    import modulo_proyectos            # modo proyecto: la terminal se queda dentro de la carpeta del proyecto
except Exception:
    modulo_proyectos = None


SEGUNDOS_ESPERA_INICIAL = 20            # tras esto el comando pasa a segundo plano
TIMEOUT_MAXIMO = 3600                   # una instalación grande puede tardar
LIMITE_SALIDA = 30000                   # caracteres de salida que se conservan
LIMITE_VOZ = 350                        # salida más larga que esto se resume en vez de leerse entera
REGISTRO = ruta("sora_terminal.log")    # lo que Sora ha ejecutado

_cwd = os.path.expanduser("~")          # directorio de trabajo que persiste entre órdenes
_trabajos = {}                          # id -> {"cmd", "proc", "inicio"}
_siguiente_id = [1]
_lock = threading.Lock()
_dir_bin = None                         # carpeta con el sudo "shim" y el askpass


def _directorio():
    """Carpeta donde se ejecutan los comandos: la del proyecto activo, o el directorio que recuerda la sesión."""
    if modulo_proyectos:
        d = modulo_proyectos.directorio_actual()
        if d and os.path.isdir(d):
            return d
    return _cwd


# ==========================================
# ENTORNO Y SUDO
# ==========================================
def limpiar():
    pass


def _entorno():
    env = entorno_limpio()
    env.update({"TERM": "dumb", "NO_COLOR": "1", "PAGER": "cat", "GIT_PAGER": "cat", "SYSTEMD_PAGER": "",
                "SYSTEMD_COLORS": "0", "DEBIAN_FRONTEND": "noninteractive", "GIT_TERMINAL_PROMPT": "0"})
    return env


def es_solo_lectura(comando):
    # No aplicar la lista de comandos Bash a expresiones PowerShell.
    return False


def _es_peligroso(comando):
    return not es_solo_lectura(comando)


def _confirmar_comando(p):
    cmd = a_texto(p.get("comando") or p.get("texto"))
    # Texto que solo se deja escrito (sin Enter) no ejecuta nada
    sin_enter = not p.get("comando") and str(p.get("enter", "true")).lower() in ("false", "no", "0") and "\n" not in cmd
    if cmd and not sin_enter and _es_peligroso(cmd):
        corto = cmd if len(cmd) <= 140 else cmd[:140] + "..."
        return f"Señor, este comando puede cambiar cosas: {corto}. ¿Lo ejecuto?"
    if cmd and modulo_proyectos:
        return modulo_proyectos.aviso_si_sale(cmd)     # None si no hay proyecto o no sale de él
    return None


def expandir_tilde(comando):
    return comando


_ANSI = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07|\r")


def _limpiar_salida(texto):
    texto = _ANSI.sub("", texto)
    lineas = [l.rstrip() for l in texto.splitlines()]
    out, vacias = [], 0
    for l in lineas:
        vacias = vacias + 1 if not l.strip() else 0
        if vacias <= 1:
            out.append(l)
    return "\n".join(out).strip()


def _registrar(cmd, rc):
    try:
        with open(REGISTRO, "a", encoding="utf-8") as f:
            f.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M:%S}\t{rc}\t{cmd.replace(chr(10), ' ; ')}\n")
    except OSError:
        pass


def _guion(comando, shell):
    script = ("[Console]::OutputEncoding=[Text.Encoding]::UTF8\n" + comando +
              '\n$ok=$?\nWrite-Output "__SORA_CWD__$pwd"\nif (!$ok) {exit 1}')
    return ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script]


class _Trabajo:
    """Un comando en marcha: lee su salida en un hilo para poder esperarlo con límite y seguir en segundo plano."""

    def __init__(self, comando, shell="bash", cwd=None):
        self.comando = comando
        self.salida = ""
        self.rc = None
        self.nuevo_cwd = None
        self.cancelado = False
        self.inicio = time.time()
        self.fin = threading.Event()
        self.proc = subprocess.Popen(_guion(comando, shell), stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     stdin=subprocess.DEVNULL, cwd=cwd or _directorio(), env=_entorno(), text=True,
                                     errors="replace", encoding="utf-8")
        threading.Thread(target=self._leer, daemon=True).start()

    def _leer(self):
        try:
            for linea in self.proc.stdout:
                if "__SORA_CWD__" not in linea and linea.strip():
                    print(f"[Terminal] {linea.rstrip()[:300]}")
                self.salida = (self.salida + linea)[-LIMITE_SALIDA:]
        except Exception as e:
            print(f"[Terminal] Error leyendo salida: {e}")
        finally:
            self.proc.stdout.close()
        self.rc = self.proc.wait()
        m = re.search(r"__SORA_CWD__(.*)\n?$", self.salida)
        if m:
            self.nuevo_cwd = m.group(1).strip()
            self.salida = self.salida[:m.start()]
        self.fin.set()

    def matar(self):
        self.cancelado = True
        try:
            from sora_comun import terminar_arbol
            terminar_arbol(self.proc)
        except (ProcessLookupError, PermissionError, OSError):
            pass


def _aplicar_cwd(trabajo):
    global _cwd
    if trabajo.nuevo_cwd and os.path.isdir(trabajo.nuevo_cwd):
        if modulo_proyectos and modulo_proyectos.activo():
            modulo_proyectos.fijar_directorio(trabajo.nuevo_cwd)    # si salió del proyecto, se ignora
        else:
            _cwd = trabajo.nuevo_cwd


_SECRETO_EN_SALIDA = re.compile(
    r"(?:KEY|TOKEN|PASSWORD|SECRET)\w*[\"']?\s*[=:]\s*\S|BEGIN [A-Z ]*PRIVATE KEY|session-token|"
    r"\b(?:sk-|gsk_|hf_|AIza|ghp_)[\w-]{16,}", re.I)


def _resumen_voz(trabajo, ctx):
    """Qué dice Sora al terminar un comando."""
    salida = _limpiar_salida(trabajo.salida)
    if trabajo.cancelado:
        return "Comando cancelado, señor."
    if trabajo.rc != 0 and not _SECRETO_EN_SALIDA.search(salida):
        cola = "\n".join(salida.splitlines()[-4:])[:300]
        return (f"El comando terminó con error, código {trabajo.rc}, señor. " + (f"Dice: {cola}" if cola else "")).strip()
    if not salida:
        return "Hecho, señor. El comando terminó sin mostrar nada."
    if _SECRETO_EN_SALIDA.search(salida):                # ni voz ni resumen: ambos usan servicios externos
        if ctx.get("mostrar"):
            ctx["mostrar"](salida)
        return "Listo, señor. La salida parece contener claves, así que solo la dejé en el chat."
    if len(salida) <= LIMITE_VOZ:
        return salida.replace("\n", ". ")
    if ctx.get("mostrar"):
        ctx["mostrar"](salida)
    resumen = None
    if modulo_cerebro:
        resumen = modulo_cerebro.resumir_para_voz(f"Comando ejecutado: {trabajo.comando}\nSalida:\n{salida[:5000]}", 4)
    if resumen:
        return "Listo, señor. La salida es larga, así que dejé el texto completo en el chat. " + resumen
    return "Listo, señor. La salida es larga y quedó completa en el chat. Empieza así: " + " ".join(salida.splitlines()[:3])[:250]


def ejecutar(comando, hablar, ctx, shell="bash", al_terminar=None, anunciar=None):
    """Ejecuta `comando`. Devuelve el _Trabajo. Pasados SEGUNDOS_ESPERA_INICIAL sigue en segundo plano y avisa al terminar.
    `al_terminar(trabajo)` se llama cuando acaba (en el hilo que lo esperaba) y devuelve el texto a decir (o None)."""
    comando = comando.strip()
    try:
        trabajo = _Trabajo(comando, shell)
    except OSError as e:
        print(f"[Terminal] No pude ejecutar: {e}")
        hablar("No pude ejecutar ese comando, señor.")
        return None
    with _lock:
        tid = _siguiente_id[0]
        _siguiente_id[0] += 1
        _trabajos[tid] = trabajo
    print(f"[Terminal] ({tid}) $ {comando}")

    def finalizar():
        _aplicar_cwd(trabajo)
        _registrar(comando, trabajo.rc)
        with _lock:
            _trabajos.pop(tid, None)

    def terminar():
        finalizar()
        texto = al_terminar(trabajo) if al_terminar else None
        return texto or _resumen_voz(trabajo, ctx)

    if trabajo.fin.wait(SEGUNDOS_ESPERA_INICIAL):
        hablar(terminar())
        return trabajo

    hablar(anunciar or "Eso va a tardar un poco, señor. Sigo trabajando en segundo plano y le aviso al terminar.")

    def vigilar():
        if not trabajo.fin.wait(TIMEOUT_MAXIMO):
            trabajo.matar()
            if trabajo.fin.wait(5):
                finalizar()
                hablar("Señor, el comando superó el tiempo máximo y lo cancelé.")
            else:
                hablar("Se superó el tiempo máximo. Aún espero que termine el proceso.")
                trabajo.fin.wait()
                finalizar()
            return
        hablar(terminar())

    threading.Thread(target=vigilar, daemon=True).start()
    return trabajo


# ==========================================
# HABILIDADES: TERMINAL
# ==========================================
def _terminal_ejecutar(p, hablar, ctx):
    comando = a_texto(p.get("comando"))
    if not comando:
        hablar("¿Qué comando desea que ejecute, señor?")
        return
    shell = "fish" if normalizar(a_texto(p.get("shell"))) == "fish" and shutil.which("fish") else "bash"
    trabajo = ejecutar(expandir_tilde(comando), hablar, ctx, shell=shell)
    if ctx.get("en_tarea"):
        return bool(trabajo and trabajo.fin.wait(TIMEOUT_MAXIMO + 5) and trabajo.rc == 0)


def _entorno_nuevo():
    dispatch("workspace", "empty")
    time.sleep(0.35)


def _terminal_visible(p, hablar, ctx):
    comando = a_texto(p.get("comando"))
    if p.get("entorno") == "nuevo":
        _entorno_nuevo()
    argv = ["powershell.exe", "-NoProfile", "-NoExit"]
    if comando:
        argv.extend(["-Command", comando])
    subprocess.Popen(argv, cwd=_directorio(), env=_entorno(), creationflags=subprocess.CREATE_NEW_CONSOLE)
    return True


def _terminal_teclear(p, hablar, ctx):
    hablar("No puedo distinguir una petición de contraseña en una terminal abierta. Cancelé la escritura.")
    return False


# ---- historial ----
def _terminal_historial(p, hablar, ctx):
    cantidad = max(1, min(a_int(p.get("cantidad"), 10), 50))
    filtro = normalizar(a_texto(p.get("filtro")))
    de_sora = normalizar(a_texto(p.get("quien"))) in ("sora", "tu", "ella")
    if de_sora:
        try:
            with open(REGISTRO, "r", encoding="utf-8") as f:
                items = []
                for linea in f:
                    partes = linea.rstrip("\n").split("\t", 2)
                    if len(partes) == 3:
                        items.append([0, partes[2]])
        except OSError:
            items = []
    else:
        archivo = os.path.join(os.environ["APPDATA"], "Microsoft", "Windows", "PowerShell", "PSReadLine", "ConsoleHost_history.txt")
        try:
            with open(archivo, encoding="utf-8", errors="replace") as f:
                items = [[0, linea.strip()] for linea in f if linea.strip()]
        except OSError:
            items = []
    if filtro:
        items = [i for i in items if filtro in normalizar(i[1])]
    ultimos = items[-cantidad:]
    if not ultimos:
        hablar("No encontré comandos en el historial" + (f" que mencionen {filtro}" if filtro else "") + ", señor.")
        return
    lineas = []
    for ts, cmd in ultimos:
        fecha = datetime.datetime.fromtimestamp(ts).strftime("%d/%m %H:%M") if ts else "--"
        lineas.append(f"{fecha}  {cmd}")
    if ctx.get("mostrar"):
        ctx["mostrar"]("Historial " + ("de Sora" if de_sora else "de su terminal") + ":\n" + "\n".join(lineas))
    leidos = ", ".join(c[:70] for _, c in ultimos[-5:])
    hablar(f"Sus últimos {min(5, len(ultimos))} comandos fueron: {leidos}. El historial completo quedó en el chat." if not de_sora
           else f"Yo ejecuté últimamente: {leidos}. La lista quedó en el chat.")


def _terminal_trabajos(p, hablar, ctx):
    accion = normalizar(a_texto(p.get("accion"))) or "estado"
    with _lock:
        activos = list(_trabajos.values())
    if not activos:
        hablar("No hay ningún comando ejecutándose, señor.")
        return
    if accion.startswith("cancel") or accion.startswith("deten") or accion.startswith("para"):
        for t in activos:
            threading.Thread(target=t.matar, daemon=True).start()
        hablar(f"Cancelando {len(activos)} {'comando' if len(activos) == 1 else 'comandos'}, señor.")
        return
    partes = [f"{t.comando[:60]} lleva {int(time.time() - t.inicio)} segundos" for t in activos]
    hablar("En marcha: " + "; ".join(partes) + ", señor.")


# ==========================================
# PAQUETES: BUSCAR / ELEGIR / INSTALAR
# ==========================================
_opciones = {"t": 0, "consulta": "", "lista": []}
_ORDEN_FUENTES = ["winget", "steam"]
_NOMBRE_FUENTE = {"winget": "WinGet", "steam": "Steam"}


def _correr(argv, timeout=45):
    try:
        r = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=timeout, env=entorno_limpio(), stdin=subprocess.DEVNULL)
        if r.returncode and r.stderr.strip():
            print(f"[Paquetes] {argv[0]} terminó con código {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout or ""
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"[Paquetes] {argv[0]} falló: {e}")
        return ""


def _clave(txt):
    return re.sub(r"[^a-z0-9]", "", normalizar(txt))


def _buscar_paquetes(consulta):
    if consulta.startswith("-"):
        return []
    salida = _correr(["winget.exe", "search", "--source", "winget", "--query", consulta, "--disable-interactivity"])
    resultados = []
    for linea in salida.splitlines():
        m = re.match(r"^(.+?)\s+([\w-]+(?:\.[\w-]+)+)\s+\S+", linea)
        if m:
            resultados.append(dict(nombre=m[1].strip(), desc=m[2], fuentes={"winget":{"id":m[2]}}))
    return resultados


def ofrecer_instalacion(consulta, hablar, ctx, origen=""):
    """Mantiene los resultados de Steam separados de los paquetes del sistema."""
    consulta = a_texto(consulta)
    _opciones.update(t=0, lista=[], consulta="")
    solo_steam = origen == "steam" or bool(re.search(r" (?:en|de|por|desde) steam$", consulta, re.I))
    consulta = re.sub(r" (?:en|de|por|desde) steam$", "", consulta, flags=re.I).strip()
    if not consulta:
        hablar("¿Qué programa desea que busque, señor?")
        return
    if sensible(consulta) or len(consulta) > 150:
        hablar("Indique solo el nombre del programa, sin datos privados.")
        return False
    fuentes = "Steam" if solo_steam else "WinGet"
    hablar(f"Buscando {consulta} en {fuentes}. Un momento, señor.")
    grupos = [] if solo_steam else _buscar_paquetes(consulta)[:6]
    # En búsquedas mixtas solo sugerir títulos coincidentes, sin enviar frases privadas.
    titulo = normalizar(consulta)
    if solo_steam or (origen == "auto" and titulo != "steam" and len(titulo.split()) <= 6
                      and re.fullmatch(r"[\w .:+-]{2,80}", titulo)):
        try:
            tiendas = modulo_steam.buscar(consulta)
        except ConnectionError:
            hablar("No pude consultar el catálogo de Steam.")
            if solo_steam:
                return False
        else:
            if solo_steam:
                grupos = tiendas
            else:
                claves = {_clave(titulo), _clave(titulo.replace("vtuber studio", "vtube studio"))}
                coincidencias = [g for g in tiendas if _clave(g["nombre"]) in claves]
                if coincidencias:
                    grupos = grupos[:5] + coincidencias[:1]
    if solo_steam and not grupos:
        hablar(f"No encontré aplicaciones para {consulta} en Steam.")
        return False
    if not grupos and len(consulta.split()) >= 2 and modulo_cerebro:
        # Los repositorios suelen describir la función en inglés.
        palabras = modulo_cerebro.consultar(
            "Devuelve solo 1 a 4 palabras en inglés que aparezcan juntas en una descripción "
            "de programa Windows para esta función. Sin nombres de programas ni comandos.",
            consulta, usar_historial=False, max_tokens=32)
        if palabras and re.fullmatch(r"[a-zA-Z]+(?: [a-zA-Z]+){0,3}", palabras.strip()):
            clave = palabras.strip().lower()
            if clave != consulta.lower():
                grupos = _buscar_paquetes(clave)[:6]
    if not grupos:
        hablar(f"No encontré nada llamado {consulta} en WinGet, señor. "
               "Revise el nombre o dígame cómo se escribe.")
        return
    _opciones.update({"t": time.time(), "consulta": consulta, "lista": grupos})
    _presentar(grupos, consulta, hablar, ctx)


def _presentar(grupos, consulta, hablar, ctx):
    lineas, habladas = [], []
    for i, g in enumerate(grupos, 1):
        fuentes = ", ".join(_NOMBRE_FUENTE[f] for f in _ORDEN_FUENTES if f in g["fuentes"])
        ya = any(x.get("instalado") for x in g["fuentes"].values())
        lineas.append(f"{i}. {g['nombre']} - {g['desc'][:90]}  [{fuentes}]{' (ya instalado)' if ya else ''}")
        habladas.append(f"{i}, {g['nombre']}{', ya instalado' if ya else ''}, en {fuentes}")
    if ctx.get("mostrar"):
        ctx["mostrar"](f"Resultados para '{consulta}':\n" + "\n".join(lineas))
    if len(grupos) == 1 and "steam" in grupos[0]["fuentes"]:
        hablar(f"Encontré {grupos[0]['nombre']} en Steam. Diga «instálalo» para solicitar la descarga.")
    elif len(grupos) == 1:
        hablar(f"Encontré solo {grupos[0]['nombre']}, disponible en {fuentes}. Dígame: instálalo, y yo elijo la mejor fuente.")
    else:
        hablar(f"Encontré {len(grupos)} opciones, señor. " + ". ".join(habladas)
               + ". Dígame el número o el nombre del que quiere, y yo decido cómo instalarlo.")


def _paquete_buscar(p, hablar, ctx):
    return ofrecer_instalacion(p.get("nombre"), hablar, ctx, p.get("origen") or "auto")


def _numero_opcion(texto):
    m = re.fullmatch(r"(?:(?:el|la) )?(?:opcion )?(?:numero )?"
                     r"([0-9]+|primer[oa]|segund[oa]|tercer[oa]|cuart[oa]|quint[oa]|sext[oa]|uno|dos|tres|cuatro|cinco|seis)", texto)
    if m:
        return a_int(re.sub("a$", "o", m[1]))
    return None


def _elegir(eleccion):
    """Resuelve 'el segundo', '2', 'krita'... contra la última lista ofrecida. -> grupo o None"""
    lista = _opciones["lista"]
    vigencia = 180 if any("steam" in g["fuentes"] for g in lista) else 1800
    if not lista or time.time() - _opciones["t"] > vigencia:
        return None
    n = normalizar(eleccion)
    if not n:
        return None
    if n in ("ese", "eso", "ese mismo", "el unico", "instalalo", "ese programa") and len(lista) == 1:
        return lista[0]
    num = _numero_opcion(n)
    if num is not None:
        return lista[num - 1] if 1 <= num <= len(lista) else None
    clave = _clave(eleccion)
    compatibles = [g for g in lista if clave and (clave == _clave(g["nombre"]) or
                   any(clave == _clave(str(i["id"])) for i in g["fuentes"].values()))]
    return compatibles[0] if len(compatibles) == 1 else None


def respuesta_paquete(frase):
    """Admite respuestas breves solo mientras se muestra una lista vigente."""
    if not _opciones["lista"] or time.time() - _opciones["t"] > 180:
        return None
    if frase in ("instalalo", "ese", "ese mismo") and len(_opciones["lista"]) == 1:
        return "paquete_instalar", {"eleccion":"1"}
    if frase in ("no", "cancela", "cancelar", "ninguno", "ninguna"):
        _opciones.update(t=0, lista=[], consulta="")
        return "aviso", "Cancelé la selección de descarga."
    if frase in ("el de steam", "la de steam", "descarga el de steam", "instala el de steam"):
        opciones = [i for i, g in enumerate(_opciones["lista"], 1) if "steam" in g["fuentes"]]
        if len(opciones) == 1:
            return "paquete_instalar", {"eleccion": str(opciones[0]), "origen": "steam"}
        return "aviso", "Hay varias opciones de Steam. Indique el número."
    if _numero_opcion(frase) is not None or frase in ("instalalo", "descargalo", "ese"):
        return "paquete_instalar", {"eleccion": "ese" if frase == "descargalo" else frase}
    nombre = re.sub(r"^(?:instala|descarga|elige) ", "", frase)
    if any(normalizar(g["nombre"]) == nombre for g in _opciones["lista"]):
        return "paquete_instalar", {"eleccion": nombre}
    return None


def _instalar_grupo(grupo, forzada, hablar, ctx):
    origen = next(iter(grupo["fuentes"]))
    if forzada and forzada not in grupo["fuentes"]:
        hablar(f"{grupo['nombre']} no está en {_NOMBRE_FUENTE.get(forzada, forzada)}, señor; "
               f"puede elegir {_NOMBRE_FUENTE[origen]} si lo desea.")
        return False
    _opciones.update(t=0, lista=[], consulta="")
    if origen == "steam":
        return modulo_steam.solicitar(grupo, hablar)
    info = grupo["fuentes"][origen]
    if info.get("instalado"):
        hablar(f"{grupo['nombre']} ya está instalado, señor. Puedo abrirlo si quiere.")
        return
    return _winget(["install", "--id", info["id"], "--exact", "--source", "winget"], hablar, ctx)


def _winget(args, hablar, ctx):
    try:
        proceso = subprocess.run(["winget.exe", *args, "--disable-interactivity"], timeout=1800,
                                 capture_output=True, text=True, errors="replace", env=entorno_limpio())
    except (OSError, subprocess.TimeoutExpired):
        hablar("No pude ejecutar WinGet. Revisa el Instalador de aplicación de Windows.")
        return False
    if ctx.get("mostrar"):
        ctx["mostrar"]((proceso.stdout or proceso.stderr)[-3000:])
    hablar("Operación completada." if not proceso.returncode else "WinGet no completó la operación.")
    return proceso.returncode == 0


def _paquete_instalar(p, hablar, ctx):
    if ctx.get("chat_telegram"):
        return False
    eleccion = a_texto(p.get("eleccion") or p.get("nombre"))
    forzada = normalizar(a_texto(p.get("origen")))
    forzada = forzada if forzada in _ORDEN_FUENTES else None
    grupo = _elegir(eleccion)
    if grupo:
        return _instalar_grupo(grupo, forzada, hablar, ctx)
    if any("steam" in g["fuentes"] for g in _opciones["lista"]):
        hablar("No identifiqué una opción única y vigente. Elija por número o repita la búsqueda.")
        return False
    if not eleccion:
        hablar("¿Qué programa desea instalar, señor?")
        return
    if _numero_opcion(normalizar(eleccion)) is not None:
        hablar("Esa opción no está disponible. Elija un número de la lista vigente o pídame otra búsqueda.")
        return False
    # Una búsqueda nueva requiere otra elección, incluso con un único resultado.
    ofrecer_instalacion(eleccion, hablar, ctx, forzada)


def _confirmar_desinstalar(p):
    return f"Señor, voy a desinstalar {a_texto(p.get('nombre'))}. ¿Lo hago?"


def _paquete_desinstalar(p, hablar, ctx):
    nombre = a_texto(p.get("nombre"))
    if not nombre or nombre.startswith("-"):
        return False
    return _winget(["uninstall", "--name", nombre, "--exact"], hablar, ctx)


def _sistema_actualizar(p, hablar, ctx):
    os.startfile("ms-settings:windowsupdate")
    hablar("Abrí Windows Update para revisar las actualizaciones.")


HABILIDADES = {
    "terminal_ejecutar": {
        "desc": "Ejecuta un comando no interactivo de Windows PowerShell previa confirmación.",
        "params": {"comando": "comando de PowerShell"},
        "confirmar": _confirmar_comando, "fn": _terminal_ejecutar},
    "terminal_visible": {
        "desc": ("Abre una ventana de terminal VISIBLE (la del señor) y ejecuta ahí un comando que él quiere VER o que es "
                 "interactivo (htop/btop, ssh, un script largo, 'abre una terminal y corre X'). Sin comando solo abre la terminal."),
        "params": {"comando": "(opcional) comando a ejecutar y dejar a la vista", "entorno": "(opcional) nuevo (por defecto) | actual"},
        "confirmar": _confirmar_comando, "fn": _terminal_visible},
    "terminal_teclear": {
        "desc": "Rechaza el tecleo en terminales abiertas porque no se puede verificar el tipo de entrada.",
        "params": {"texto": "lo que se escribe", "enter": "(opcional) false para no pulsar Enter; por defecto true"},
        "confirmar": _confirmar_comando, "fn": _terminal_teclear},
    "terminal_historial": {
        "desc": ("Lee el historial de la terminal del señor (Windows PowerShell): qué comandos ejecutó, cuándo, o si usó "
                 "alguno concreto ('qué hice hoy en la terminal', 'cuál fue el último comando', 'usé pacman ayer?'). "
                 "quien=sora lista lo que ejecutó la propia Sora."),
        "params": {"cantidad": "(opcional) cuántos, por defecto 10", "filtro": "(opcional) palabra a buscar",
                   "quien": "(opcional) yo (por defecto) | sora"}, "fn": _terminal_historial},
    "terminal_trabajos": {
        "desc": "Dice qué comandos siguen ejecutándose en segundo plano (instalaciones, actualizaciones) o los cancela.",
        "params": {"accion": "(opcional) estado (por defecto) | cancelar"}, "fn": _terminal_trabajos},
    "paquete_buscar": {
        "desc": ("PASO 1 para instalar un programa: lo busca en WinGet o Steam y le lee al señor las opciones "
                 "numeradas para que elija. Úsala cuando diga 'instala/descarga/consigue X' o 'busca el programa X'."),
        "params": {"origen": "steam si se pidió Steam, auto en otro caso", "nombre": "programa a buscar (nombre o tipo, ej. 'obs', 'editor de video')"}, "fn": _paquete_buscar},
    "paquete_instalar": {
        "desc": "Instala la opción elegida en la búsqueda anterior.",
        "params": {"eleccion": "número o nombre", "origen": "winget o steam"},
        "fn": _paquete_instalar},
    "paquete_desinstalar": {
        "desc": "Desinstala un programa (WinGet).",
        "params": {"nombre": "programa a desinstalar"}, "confirmar": _confirmar_desinstalar, "fn": _paquete_desinstalar},
    "sistema_actualizar": {
        "desc": "Abre Windows Update.",
        "fn": _sistema_actualizar},
}
