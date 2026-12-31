# -*- coding: utf-8 -*-
"""Terminal real de Linux para Sora: ejecutar comandos, leer el historial, escribir en una terminal abierta,
usar sudo e instalar programas (pacman / AUR con yay o paru / Flatpak).

CONFIGURACIÓN (en el .env junto a sora.py):
    SORA_SUDO_PASSWORD=123456        <- contraseña de sudo (no está escrita en el código)

CÓMO FUNCIONA
  * Los comandos los redacta el cerebro (modulo_inteligencia) a partir de lo que pide el señor y llegan aquí
    en el parámetro `comando`. Se ejecutan con `bash -c` (o fish) en una sesión que RECUERDA el directorio
    (un `cd` se conserva en la orden siguiente), sin terminal interactiva (stdin cerrado), y con el entorno
    limpio (sin lo heredado del venv de Sora).
  * sudo: se antepone al PATH un "sudo" mínimo que llama al sudo real con -A, y SUDO_ASKPASS apunta a un
    script que entrega la contraseña. Así funcionan igual `sudo pacman ...`, scripts y yay/paru/makepkg
    (que llaman a sudo por dentro). Los dos archivos viven en $XDG_RUNTIME_DIR (RAM, solo legibles por el
    usuario) y se borran al cerrar Sora.
  * Si un comando tarda más de unos segundos, sigue en segundo plano y Sora avisa por voz al terminar
    (así una instalación larga no deja a Sora sorda).
  * Los comandos destructivos (rm, dd, mkfs, apagar, desinstalar, git reset --hard...) piden un "sí" antes:
    una palabra mal transcrita por el reconocimiento de voz no debe borrarle la carpeta personal.
"""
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

SUDO_PASSWORD = os.getenv("SORA_SUDO_PASSWORD", "")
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
def _preparar_sudo():
    """Crea (una vez) el askpass y el shim de sudo. Devuelve la carpeta o None si no hay contraseña/sudo."""
    global _dir_bin
    if _dir_bin:
        return _dir_bin
    sudo_real = shutil.which("sudo")
    if not SUDO_PASSWORD or not sudo_real:
        return None
    base = os.environ.get("XDG_RUNTIME_DIR")
    try:
        carpeta = os.path.join(base, "sora_bin") if base else tempfile.mkdtemp(prefix="sora_bin_")
        os.makedirs(carpeta, mode=0o700, exist_ok=True)
        os.chmod(carpeta, 0o700)
        askpass = os.path.join(carpeta, "sora_askpass")
        with open(askpass, "w") as f:
            f.write("#!/bin/sh\nprintf '%s\\n' " + shlex.quote(SUDO_PASSWORD) + "\n")
        os.chmod(askpass, 0o700)
        shim = os.path.join(carpeta, "sudo")
        with open(shim, "w") as f:
            f.write(f"#!/bin/sh\nSUDO_ASKPASS={shlex.quote(askpass)} exec {shlex.quote(sudo_real)} -A \"$@\"\n")
        os.chmod(shim, 0o700)
    except OSError as e:
        print(f"[Terminal] No pude preparar sudo: {e}")
        return None
    _dir_bin = carpeta
    return carpeta


def limpiar():
    """Borra el askpass (contiene la contraseña). sora.py lo llama al cerrar Sora."""
    global _dir_bin
    if _dir_bin:
        shutil.rmtree(_dir_bin, ignore_errors=True)
        _dir_bin = None


atexit.register(limpiar)


def _entorno():
    env = entorno_limpio()
    env.update({"TERM": "dumb", "NO_COLOR": "1", "PAGER": "cat", "GIT_PAGER": "cat", "SYSTEMD_PAGER": "",
                "SYSTEMD_COLORS": "0", "DEBIAN_FRONTEND": "noninteractive", "GIT_TERMINAL_PROMPT": "0"})
    carpeta = _preparar_sudo()
    if carpeta:
        env["PATH"] = carpeta + ":" + env.get("PATH", "")
    return env


def _usa_sudo(texto):
    return bool(re.search(r"(?<![\w.-])sudo\b", texto))


def _falta_sudo(hablar):
    if SUDO_PASSWORD and shutil.which("sudo"):
        return False
    hablar("Señor, no tengo su contraseña de sudo. Agregue la línea SORA_SUDO_PASSWORD=su_contraseña al archivo .env "
           "junto a sora.py y reinicie mi programa.")
    return True


# ==========================================
# SEGURIDAD MÍNIMA: CONFIRMAR LO DESTRUCTIVO
# ==========================================
# Solo se ejecuta sin preguntar lo que está en esta lista; TODO lo demás pide confirmación.
_LECTURA = {"ls", "cat", "head", "tail", "wc", "grep", "rg", "find", "fd", "tree", "stat", "file", "du", "df", "free",
            "uptime", "uname", "whoami", "id", "pwd", "echo", "which", "type", "ps", "sensors", "lsusb", "lspci",
            "lsblk", "lscpu", "sort", "uniq", "date", "ping", "cd", "mkdir", "touch", "htop", "btop"}
_SUBORDENES = {
    "git": {"status", "log", "diff", "show"},
    "systemctl": {"status", "is-active", "is-enabled", "list-units", "list-unit-files"},
    "flatpak": {"list", "info", "search"},
    "bluetoothctl": {"devices", "show", "info"},
    "hyprctl": {"clients", "monitors", "version", "workspaces", "activewindow", "devices"},
}
_REDIRECCION_INOCUA = re.compile(r"(?:[12]?>|&>)\s*/dev/null(?=\s|$|[;&|])|2>&1")


# Archivos con claves, sesiones o contraseñas: leerlos siempre pide confirmación
_SENSIBLE = re.compile(r"\.env|\.ssh|\.gnupg|\.netrc|\.aws|cookies|token\.json|credentials|\.config/sora|"
                       r"chatgpt_perfil|sora_askpass|sora_bin|_history|environ|id_rsa|id_ed25519|"
                       r"(?:^|/)\.[^/]*[*?\[]", re.I)
# Órdenes en las que una opción generada por la shell podría escribir o ejecutar
_CON_OPCIONES_PELIGROSAS = {"find", "fd", "sort", "uniq", "tree", "date", "git", "journalctl", "rg"}
_SECRETO_EN_SALIDA = re.compile(
    r"(?:KEY|TOKEN|PASSWORD|SECRET)\w*[\"']?\s*[=:]\s*\S|BEGIN [A-Z ]*PRIVATE KEY|session-token|"
    r"\b(?:sk-|gsk_|hf_|AIza|ghp_)[\w-]{16,}", re.I)


def _segmento_seguro(seg):
    orden, args = seg[0], seg[1:]
    cortas = "".join(a[1:] for a in args if a.startswith("-") and not a.startswith("--"))
    if any(_SENSIBLE.search(a) for a in args):                      # no leer secretos sin preguntar
        return False
    if any(a.startswith("-") and any(x in a for x in "*?[") for a in args):
        return False                                                 # opción armada con comodines
    if orden in _CON_OPCIONES_PELIGROSAS and any("$" in a for a in args):
        return False
    if orden == "rg":                                                # recorre carpetas enteras
        return False
    if orden == "grep" and ("r" in cortas or "R" in cortas or any("recurs" in a for a in args)):
        return False
    if orden == "ps" and any("e" in a for a in args if re.fullmatch(r"[a-zA-Z]+", a)):
        return False                                                 # "ps auxe" muestra el entorno
    if orden == "pacman":
        return bool(args) and re.fullmatch(r"-(Q[a-z]*|S[si]|F[a-z]*)", args[0]) is not None
    if orden == "journalctl":
        return not any(a.startswith(("--vac", "--rot", "--flu", "--sync", "--rel", "--smart", "--setup",
                                     "--update", "--cursor-file")) for a in args)
    if orden == "ip":
        return all(a.startswith("-") or a in ("a", "addr", "address", "link", "route", "r", "show") for a in args)
    if orden in _SUBORDENES:
        return bool(args) and args[0] in _SUBORDENES[orden] and not any(a.startswith("--out") for a in args)
    if orden not in _LECTURA:
        return False
    if orden == "find":
        return not any(a in ("-delete", "-exec", "-execdir", "-ok", "-okdir", "-fls") or a.startswith("-fprint")
                       for a in args)
    if orden == "fd":
        return not ("x" in cortas or "X" in cortas or any(a.startswith("--exec") for a in args))
    if orden in ("sort", "tree"):
        return "o" not in cortas and not any(a.startswith(("--o", "--co")) for a in args)
    if orden == "uniq":
        return all(a.startswith("-") for a in args)                  # un 2.º archivo sería de SALIDA
    if orden == "date":
        return "s" not in cortas and not any(a.startswith("--s") for a in args)
    return True


def es_solo_lectura(comando):
    texto = _REDIRECCION_INOCUA.sub(" ", comando or "")
    # las llaves generan argumentos nuevos: -{delete,print}
    if any(x in texto for x in ("$(", "`", "\n", "\r", "$'", "{", "}")):
        return False
    try:
        lex = shlex.shlex(texto, posix=True, punctuation_chars=True)
        lex.whitespace_split = True
        lex.commenters = ""
        tokens = list(lex)
    except ValueError:
        return False
    segmentos, actual = [], []
    for t in tokens:
        if t and set(t) <= set("();<>|&"):
            if t not in ("|", "||", "&&", ";", "&"):
                return False                                          # redirecciones y subshells
            segmentos.append(actual)
            actual = []
        else:
            actual.append(t)
    segmentos = [s for s in segmentos + [actual] if s]
    return bool(segmentos) and all(_segmento_seguro(s) for s in segmentos)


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
    """Entre comillas bash no expande ~ : "~/x" no apunta a la carpeta personal (y rm -f "tiene éxito" sin borrar)."""
    comando = re.sub(r'(^|[\s=])"~/', r'\1"$HOME/', comando)
    return re.sub(r"(^|[\s=])'~/([^']*)'", lambda m: f'{m[1]}"$HOME"/{shlex.quote(m[2])}', comando)


# ==========================================
# EJECUCIÓN
# ==========================================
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
    marca = "__SORA_CWD__"
    if shell == "fish":
        return ["fish", "-c", f'{comando}\nset __rc $status\nprintf "\\n{marca}%s\\n" $PWD\nexit $__rc']
    return ["bash", "-c", f'{comando}\n__rc=$?\nprintf "\\n{marca}%s\\n" "$PWD"\nexit $__rc']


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
                                     errors="replace", start_new_session=True)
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
            os.killpg(self.proc.pid, signal.SIGTERM)
            time.sleep(1.5)
            if self.proc.poll() is None:
                os.killpg(self.proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError, OSError):
            pass


def _aplicar_cwd(trabajo):
    global _cwd
    if trabajo.nuevo_cwd and os.path.isdir(trabajo.nuevo_cwd):
        if modulo_proyectos and modulo_proyectos.activo():
            modulo_proyectos.fijar_directorio(trabajo.nuevo_cwd)    # si salió del proyecto, se ignora
        else:
            _cwd = trabajo.nuevo_cwd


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
    if _usa_sudo(comando) and _falta_sudo(hablar):
        return None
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
    argv = ["sh", "-c", comando] if comando else [os.environ.get("SHELL", "bash")]
    en_terminal = comando_en_terminal(argv, mantener=bool(comando))
    if not en_terminal:
        hablar("No encontré ningún emulador de terminal instalado, señor.")
        return
    if comando and _usa_sudo(comando) and _falta_sudo(hablar):
        return
    hablar(f"Abriendo una terminal{' con ese comando' if comando else ''}, señor.")
    if normalizar(a_texto(p.get("entorno"))) not in ("actual", "este"):
        _entorno_nuevo()
    lanzar(en_terminal, env=_entorno(), cwd=_directorio())
    if comando:
        _registrar("(visible) " + comando, "-")


def _terminal_teclear(p, hablar, ctx):
    hablar("No puedo distinguir una petición de contraseña en una terminal abierta. Cancelé la escritura.")
    return False


# ---- historial ----
def _leer_fish():
    ruta_h = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "fish", "fish_history")
    out, actual = [], None
    try:
        with open(ruta_h, "r", encoding="utf-8", errors="replace") as f:
            for linea in f:
                if linea.startswith("- cmd: "):
                    cmd = linea[7:].rstrip("\n").replace("\\n", "\n").replace("\\\\", "\\")
                    actual = [0, cmd]
                    out.append(actual)
                elif linea.startswith("  when: ") and actual:
                    try:
                        actual[0] = int(linea[8:].strip())
                    except ValueError:
                        pass
    except OSError:
        return []
    return out


def _leer_bash():
    out, ts = [], 0
    try:
        with open(os.path.expanduser("~/.bash_history"), "r", encoding="utf-8", errors="replace") as f:
            for linea in f:
                linea = linea.rstrip("\n")
                if re.match(r"^#\d{9,}$", linea):
                    ts = int(linea[1:])
                elif linea:
                    out.append([ts, linea])
                    ts = 0
    except OSError:
        pass
    return out


def _leer_zsh():
    out = []
    try:
        with open(os.path.expanduser("~/.zsh_history"), "r", encoding="utf-8", errors="replace") as f:
            for linea in f:
                m = re.match(r"^: (\d+):\d+;(.*)$", linea.rstrip("\n"))
                out.append([int(m.group(1)), m.group(2)] if m else [0, linea.rstrip("\n")])
    except OSError:
        pass
    return out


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
        shell = os.path.basename(os.environ.get("SHELL", ""))
        orden = {"fish": (_leer_fish, _leer_bash, _leer_zsh),
                 "zsh": (_leer_zsh, _leer_fish, _leer_bash)}.get(shell, (_leer_bash, _leer_fish, _leer_zsh))
        items = []
        for leer in orden:
            items = leer()
            if items:
                break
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
_ORDEN_FUENTES = ["pacman", "flatpak", "aur", "steam"]          # preferencia de Sora cuando hay varias fuentes
_NOMBRE_FUENTE = {"pacman": "pacman", "aur": "AUR", "flatpak": "Flatpak", "steam": "Steam"}


def _correr(argv, timeout=45):
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, env=entorno_limpio(), stdin=subprocess.DEVNULL)
        if r.returncode and r.stderr.strip():
            print(f"[Paquetes] {argv[0]} terminó con código {r.returncode}: {r.stderr.strip()[:200]}")
        return r.stdout or ""
    except (OSError, subprocess.TimeoutExpired) as e:
        print(f"[Paquetes] {argv[0]} falló: {e}")
        return ""


def _helper_aur():
    return shutil.which("yay") or shutil.which("paru")


def _parsear_ss(salida, solo_aur=False):
    """Salida de `pacman -Ss` / `yay -Ssa`: línea 'repo/nombre version [..]' seguida de la descripción indentada."""
    res, actual = [], None
    for linea in salida.splitlines():
        if linea.startswith((" ", "\t")):
            if actual and not actual["desc"]:
                actual["desc"] = linea.strip()
            continue
        m = re.match(r"^(\S+?)/(\S+)\s+(\S+)(.*)$", linea)
        if not m:
            continue
        repo, nombre, version, resto = m.groups()
        votos = re.search(r"\(\+(\d+)", resto)
        actual = {"origen": "aur" if repo == "aur" else "pacman", "repo": repo, "id": nombre, "nombre": nombre,
                  "version": version, "desc": "", "instalado": "[installed" in resto or "[instalado" in resto,
                  "votos": int(votos.group(1)) if votos else 0}
        if solo_aur and repo != "aur":
            actual = None
            continue
        res.append(actual)
    return res


def _buscar_pacman(q):
    return _parsear_ss(_correr(["pacman", "-Ss", "--color", "never", q]))


def _buscar_aur(q):
    h = _helper_aur()
    if not h:
        return []
    return _parsear_ss(_correr([h, "-Ssa", "--color", "never", q], timeout=60), solo_aur=True)


def _buscar_flatpak(q):
    if not shutil.which("flatpak"):
        return []
    salida = _correr(["flatpak", "search", "--columns=application,name,description,remotes", q])
    res = []
    for linea in salida.splitlines():
        c = linea.split("\t")
        if len(c) < 2 or c[0].strip() in ("", "Application ID", "ID de la aplicación", "ID de aplicación"):
            continue
        res.append({"origen": "flatpak", "id": c[0].strip(), "nombre": c[1].strip(), "desc": c[2].strip() if len(c) > 2 else "",
                    "remoto": (c[3].split(",")[0].strip() if len(c) > 3 and c[3].strip() else "flathub"),
                    "instalado": False, "votos": 0})
    return res


def _clave(txt):
    return re.sub(r"[^a-z0-9]", "", normalizar(txt))


def _agrupar(consulta, resultados):
    """Une pacman/AUR/Flatpak del mismo programa y los ordena por relevancia."""
    grupos = {}
    for r in resultados:
        k = _clave(r["id"] if r["origen"] != "flatpak" else r["nombre"])
        if r["origen"] == "flatpak":                         # org.kde.krita -> krita
            ult = _clave(r["id"].split(".")[-1])
            if ult in grupos:
                k = ult
        g = grupos.setdefault(k, {"nombre": r["nombre"], "desc": "", "fuentes": {}, "votos": 0})
        g["fuentes"].setdefault(r["origen"], r)
        if r["origen"] == "flatpak":
            g["nombre"] = r["nombre"]                       # el nombre de Flatpak ("Krita") suena mejor que el id
        if r["desc"] and (not g["desc"] or r["origen"] == "pacman"):
            g["desc"] = r["desc"]
        g["votos"] = max(g["votos"], r["votos"])
    qs = [_clave(v) for v in variantes_busqueda(consulta)] or [_clave(consulta)]

    def relevancia(item):
        k, g = item
        mejor = 3
        for q in qs:
            if k == q:
                mejor = min(mejor, 0)
            elif k.startswith(q):
                mejor = min(mejor, 1)
            elif q in k:
                mejor = min(mejor, 2)
        return (mejor, _ORDEN_FUENTES.index(_fuente_preferida(g, None)), -len(g["fuentes"]), -g["votos"], len(k))

    return [g for _, g in sorted(grupos.items(), key=relevancia)]


def _fuente_preferida(grupo, forzada=None):
    if forzada and forzada in grupo["fuentes"]:
        return forzada
    for f in _ORDEN_FUENTES:
        if f in grupo["fuentes"]:
            return f
    return None


def _buscar_paquetes(consulta):
    """Busca en pacman, AUR y Flatpak en paralelo y devuelve la lista de programas (agrupados)."""
    variantes = variantes_busqueda(consulta)[:2] or [consulta]
    # Vocabulario de las descripciones de repositorios, también sin conexión a la IA.
    tema = normalizar(consulta)
    if "lineas de codigo" in tema:
        variantes.insert(0, "lines of code")
    elif "codigo" in tema and "qr" in tema.split():
        variantes.insert(0, "qr code")
    for v in variantes:
        q = re.sub(r"[^\w .+-]", "", v).strip()
        if not q or q.startswith("-"):
            continue
        res = {}

        def tarea(nombre, fn):
            res[nombre] = fn(q)

        hilos = [threading.Thread(target=tarea, args=(n, f)) for n, f in
                 (("pacman", _buscar_pacman), ("aur", _buscar_aur), ("flatpak", _buscar_flatpak))]
        for h in hilos:
            h.start()
        for h in hilos:
            h.join()
        todos = res.get("pacman", []) + res.get("aur", []) + res.get("flatpak", [])
        if todos:
            return _agrupar(consulta, todos)
    return []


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
    fuentes = "Steam" if solo_steam else "pacman, AUR y Flatpak"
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
            "de paquete Linux para esta función. Sin nombres de programas ni comandos.",
            consulta, usar_historial=False, max_tokens=32)
        if palabras and re.fullmatch(r"[a-zA-Z]+(?: [a-zA-Z]+){0,3}", palabras.strip()):
            clave = palabras.strip().lower()
            if clave != consulta.lower():
                grupos = _buscar_paquetes(clave)[:6]
    if not grupos:
        hablar(f"No encontré nada llamado {consulta} en pacman, AUR ni Flatpak, señor. "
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
    if not any("steam" in g["fuentes"] for g in _opciones["lista"]) or time.time() - _opciones["t"] > 180:
        return None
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


def _comando_instalar(origen, info):
    if origen == "steam":
        raise ValueError("Steam solo admite solicitudes por el cliente")
    if origen == "pacman":
        return f"sudo pacman -S --noconfirm --needed {shlex.quote(info['id'])}"
    if origen == "aur":
        h = _helper_aur()
        if h.endswith("paru"):
            return f"paru -S --noconfirm --needed --skipreview {shlex.quote(info['id'])}"
        return (f"yay -S --noconfirm --needed --answerclean None --answerdiff None --answeredit None "
                f"--removemake {shlex.quote(info['id'])}")
    remoto, app = shlex.quote(info.get("remoto") or "flathub"), shlex.quote(info["id"])
    return (f"flatpak install -y --noninteractive {remoto} {app} "
            f"|| sudo flatpak install -y --noninteractive {remoto} {app}")


def _instalar_grupo(grupo, forzada, hablar, ctx):
    origen = _fuente_preferida(grupo, forzada)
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
    motivo = {"pacman": "está en los repositorios oficiales, lo más rápido y seguro",
              "flatpak": "no está en los repositorios oficiales, y Flatpak evita compilar",
              "aur": "solo está en el AUR, así que lo compilo con " + os.path.basename(_helper_aur() or "yay")}[origen]
    if not forzada:
        hablar(f"Voy a instalar {grupo['nombre']} con {_NOMBRE_FUENTE[origen]}: {motivo}.")
    else:
        hablar(f"Instalando {grupo['nombre']} con {_NOMBRE_FUENTE[origen]}.")

    def al_terminar(t):
        try:
            import modulo_apps
            modulo_apps.invalidar_indice()
        except ImportError:
            pass
        if t.rc == 0:
            return f"Listo, señor. {grupo['nombre']} quedó instalado con {_NOMBRE_FUENTE[origen]}. ¿Lo abro?"
        salida = _limpiar_salida(t.salida)
        cola = " ".join(salida.splitlines()[-3:])[:300]
        sugerencia = ""
        if origen == "pacman" and re.search(r"404|failed retrieving|could not satisfy|target not found", salida, re.I):
            sugerencia = " Puede que sus bases de datos estén viejas; pídame actualizar el sistema."
        alternativas = [f for f in _ORDEN_FUENTES if f != origen and f in grupo["fuentes"]]
        if alternativas and not t.cancelado and not _opciones["lista"]:
            _opciones.update(t=time.time(), lista=[grupo], consulta=grupo["nombre"])
            fuente = "yay" if alternativas[0] == "aur" else alternativas[0]
            sugerencia += f" Puede decir «instala el primero con {fuente}» para probar otra fuente."
        if ctx.get("mostrar"):
            ctx["mostrar"](f"Falló la instalación de {grupo['nombre']}:\n{salida[-1500:]}")
        return f"La instalación de {grupo['nombre']} falló con código {t.rc}, señor. {cola}{sugerencia}"

    if (origen in ("pacman", "aur") or _usa_sudo(_comando_instalar(origen, info))) and _falta_sudo(hablar):
        return
    ejecutar(_comando_instalar(origen, info), hablar, ctx, al_terminar=al_terminar,
             anunciar=f"La instalación de {grupo['nombre']} va a tardar un poco, señor. Sigo en segundo plano y le aviso.")


def _paquete_instalar(p, hablar, ctx):
    if ctx.get("chat_telegram"):
        return False
    eleccion = a_texto(p.get("eleccion") or p.get("nombre"))
    forzada = normalizar(a_texto(p.get("origen")))
    forzada = {"aur": "aur", "yay": "aur", "paru": "aur", "flatpak": "flatpak", "flathub": "flatpak",
               "pacman": "pacman", "oficial": "pacman", "steam": "steam"}.get(forzada)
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
    if not nombre:
        hablar("¿Qué programa desea desinstalar, señor?")
        return
    n = re.sub(r"[^\w.+-]", "", nombre.lower().replace(" ", "-"))
    if not n or n.startswith("-") or n != nombre.lower().replace(" ", "-"):
        hablar("Necesito el nombre exacto del paquete.")
        return False
    if _falta_sudo(hablar):
        return
    cmd = (f"if pacman -Qq {shlex.quote(n)} >/dev/null 2>&1; then sudo pacman -R --noconfirm {shlex.quote(n)}; "
           f"elif id=$(flatpak list --app --columns=application,name 2>/dev/null | "
           f"awk -F '\t' -v n={shlex.quote(nombre.lower())} 'tolower($1)==n || tolower($2)==n "
           "{ id=$1; count++ } END { if (count!=1) exit 1; print id }'); then "
           f"flatpak uninstall -y --noninteractive \"$id\" || sudo flatpak uninstall -y --noninteractive \"$id\"; "
           f"else echo 'No encontre ese programa instalado'; exit 3; fi")

    def al_terminar(t):
        try:
            import modulo_apps
            modulo_apps.invalidar_indice()
        except ImportError:
            pass
        if t.rc == 0:
            return f"Listo, señor. {nombre} fue desinstalado."
        if t.rc == 3:
            return f"No encontré {nombre} instalado con pacman ni Flatpak, señor."
        return None

    ejecutar(cmd, hablar, ctx, al_terminar=al_terminar)


def _confirmar_actualizar(p):
    return "Señor, voy a actualizar todo el sistema: pacman, el AUR y Flatpak. Puede tardar varios minutos. ¿Procedo?"


def _sistema_actualizar(p, hablar, ctx):
    if _falta_sudo(hablar):
        return
    partes = ["sudo pacman -Syu --noconfirm"]
    h = _helper_aur()
    if h:
        partes.append(f"{h} -Sua --noconfirm" + (" --answerclean None --answerdiff None --answeredit None" if h.endswith("yay") else " --skipreview"))
    if shutil.which("flatpak"):
        partes.append("flatpak update -y --noninteractive")

    def al_terminar(t):
        if t.rc == 0:
            return "Sistema actualizado por completo, señor. Si se actualizó el kernel, conviene reiniciar."
        if ctx.get("mostrar"):
            ctx["mostrar"]("Falló la actualización:\n" + _limpiar_salida(t.salida)[-1500:])
        return "La actualización terminó con errores, señor. Dejé el detalle en el chat."

    ejecutar(" && ".join(partes), hablar, ctx, al_terminar=al_terminar,
             anunciar="Actualizando el sistema, señor. Va a tardar; le aviso cuando termine.")


HABILIDADES = {
    "terminal_ejecutar": {
        "desc": ("Ejecuta un comando en la terminal REAL de Linux (bash) y dice el resultado. Úsala para CUALQUIER cosa que "
                 "no cubra otra habilidad: ver dispositivos conectados (lsusb, bluetoothctl devices), red/IP, espacio, "
                 "listar/mover/copiar/borrar archivos y carpetas (para CREAR archivos o carpetas usa crear_archivo/crear_carpeta), git, systemctl, journalctl, pacman -Q, "
                 "información del sistema, etc. TÚ redactas el comando a partir de lo que pidió. Reglas: un solo comando "
                 "(se pueden encadenar con && o |); NUNCA interactivo (usa --noconfirm / -y); para root escribe sudo "
                 "normal (la contraseña se pone sola); el directorio persiste entre órdenes. Para instalar programas usa "
                 "paquete_buscar/paquete_instalar, no este comando."),
        "params": {"comando": "comando completo y listo para ejecutar", "shell": "(opcional) bash (por defecto) | fish"},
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
        "desc": ("Lee el historial de la terminal del señor (fish/bash/zsh): qué comandos ejecutó, cuándo, o si usó "
                 "alguno concreto ('qué hice hoy en la terminal', 'cuál fue el último comando', 'usé pacman ayer?'). "
                 "quien=sora lista lo que ejecutó la propia Sora."),
        "params": {"cantidad": "(opcional) cuántos, por defecto 10", "filtro": "(opcional) palabra a buscar",
                   "quien": "(opcional) yo (por defecto) | sora"}, "fn": _terminal_historial},
    "terminal_trabajos": {
        "desc": "Dice qué comandos siguen ejecutándose en segundo plano (instalaciones, actualizaciones) o los cancela.",
        "params": {"accion": "(opcional) estado (por defecto) | cancelar"}, "fn": _terminal_trabajos},
    "paquete_buscar": {
        "desc": ("PASO 1 para instalar un programa: lo busca en pacman, AUR, Flatpak o Steam y le lee al señor las opciones "
                 "numeradas para que elija. Úsala cuando diga 'instala/descarga/consigue X' o 'busca el programa X'."),
        "params": {"origen": "steam si se pidió Steam, auto en otro caso", "nombre": "programa a buscar (nombre o tipo, ej. 'obs', 'editor de video')"}, "fn": _paquete_buscar},
    "paquete_instalar": {
        "desc": ("PASO 2: instala una opción de la última paquete_buscar. Úsala cuando el señor ELIGE ('el segundo', 'el 2', "
                 "'krita', 'ese', 'instálalo'). Sora decide sola si usa pacman, AUR (yay/paru) o Flatpak, salvo que el "
                 "señor pida una ('con flatpak')."),
        "params": {"eleccion": "número u nombre de la opción elegida", "origen": "(opcional) pacman | aur | flatpak | steam, solo si lo pidió"},
        "fn": _paquete_instalar},
    "paquete_desinstalar": {
        "desc": "Desinstala un programa (pacman o Flatpak).",
        "params": {"nombre": "programa a desinstalar"}, "confirmar": _confirmar_desinstalar, "fn": _paquete_desinstalar},
    "sistema_actualizar": {
        "desc": "Actualiza todo el sistema (pacman -Syu, AUR y Flatpak).",
        "confirmar": _confirmar_actualizar, "fn": _sistema_actualizar},
}
