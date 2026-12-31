# -*- coding: utf-8 -*-
"""Sistema: volumen, brillo, diagnóstico, idioma del teclado, entornos (workspaces) y energía.

Correcciones frente a la versión anterior:
  * El cambio de teclado editaba la config con `sed s/kb_layout\\s*=\\s*.*/.../`. En una
    config Lua eso se comía la coma final (`kb_layout = "us",`) y rompía el archivo. Ahora
    se reemplaza solo el valor entre comillas, se hace copia de seguridad y se buscan los
    archivos reales en ~/.config/hypr y ~/.config/caelestia.
  * GPUtil no funciona en Python 3.12+ (usa distutils). Ahora se lee la GPU con nvidia-smi.
  * "Eliminar entorno" podía cerrar la propia ventana de Sora; ahora la protege.
  * Apagar / reiniciar / vaciar papelera / eliminar entorno piden confirmación.
  * No se usa `rm -rf` por subprocess: se borra con shutil.
"""
import glob
import os
import re
import shutil
import subprocess
import time

from sora_comun import (a_int, a_texto, normalizar, hyprctl, hyprctl_json, dispatch, ventanas,
                        es_ventana_sora, espacio_activo, buscar_ventanas, lanzar)

try:
    import psutil
    PSUTIL_DISPONIBLE = True
except ImportError:
    PSUTIL_DISPONIBLE = False


def _ejecutar(argv, **kw):
    try:
        return subprocess.run(argv, capture_output=True, text=True, timeout=8, **kw)
    except Exception as e:
        print(f"[Sistema] {argv[0]} falló: {e}")
        return None


# ==========================================
# AUDIO
# ==========================================
def _volumen_actual():
    """(porcentaje:int, silenciado:bool) del altavoz predeterminado, o (None, False)."""
    r = _ejecutar(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
    if not r or r.returncode != 0:
        return None, False
    m = re.search(r"([\d.]+)", r.stdout)
    return (int(round(float(m.group(1)) * 100)) if m else None), "MUTED" in r.stdout


def _volumen(p, hablar, ctx):
    if not shutil.which("wpctl"):
        hablar("Señor, no encuentro wpctl; necesito PipeWire con WirePlumber para controlar el volumen.")
        return False
    nivel = a_int(p.get("nivel"))
    accion = normalizar(a_texto(p.get("accion")))
    paso = a_int(p.get("cantidad"), 10)
    actual, _ = _volumen_actual()

    if nivel is None:
        if accion in ("maximo", "maximizar"):
            nivel = 100
        elif accion in ("minimo", "minimizar"):
            nivel = 0
        elif accion in ("subir", "sube", "aumentar", "aumenta", "mas", "incrementar") and actual is not None:
            nivel = actual + paso if actual >= 100 else min(100, actual + paso)
        elif accion in ("bajar", "baja", "disminuir", "disminuye", "menos", "reducir") and actual is not None:
            nivel = max(0, actual - paso)
        else:
            hablar("¿A qué nivel desea el volumen, señor?")
            return False
    nivel = max(0, min(nivel, 153))
    _ejecutar(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"])
    _ejecutar(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{nivel}%"])
    aplicado, mudo = _volumen_actual()
    if aplicado is None or abs(aplicado - nivel) > 1 or mudo:
        hablar("No pude comprobar el cambio de volumen.")
        return False
    hablar(f"Volumen al {nivel} por ciento, señor.")
    return True


def _silenciar(p, hablar, ctx):
    estado = normalizar(a_texto(p.get("estado")))
    valor = {"activar": "1", "silenciar": "1", "desactivar": "0", "quitar": "0"}.get(estado, "toggle")
    nivel, previo = _volumen_actual()
    if nivel is None:
        hablar("No pude consultar el estado del sonido.")
        return False
    esperado = not previo if valor == "toggle" else valor == "1"
    cambio = _ejecutar(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", valor])
    nivel, mudo = _volumen_actual()
    if not cambio or cambio.returncode or nivel is None or mudo != esperado:
        hablar("No pude comprobar el estado del sonido.")
        return False
    hablar("Sonido silenciado, señor." if mudo else "Sonido restablecido, señor.")
    return True


# ==========================================
# BRILLO
# ==========================================
def _brillo(p, hablar, ctx):
    def leer(orden):
        r = _ejecutar(["brightnessctl", orden])
        if r and not r.returncode and r.stdout.strip().isdigit():
            return int(r.stdout.strip())

    maximo = leer("max") if shutil.which("brightnessctl") else None
    actual = leer("get") if maximo else None
    if actual is None:
        hablar("No pude leer el brillo con brightnessctl.")
        return False
    nivel = a_int(p.get("nivel"))
    accion = normalizar(a_texto(p.get("accion")))
    paso = a_int(p.get("cantidad"), 10)
    if nivel is None:
        if accion in ("subir", "sube", "aumentar", "aumenta", "mas"):
            nivel = round(actual * 100 / maximo) + paso
        elif accion in ("bajar", "baja", "disminuir", "reducir", "menos"):
            nivel = round(actual * 100 / maximo) - paso
        elif accion in ("maximo","minimo"):
            nivel = 100 if accion == "maximo" else 5
        else:
            hablar("¿A qué nivel desea el brillo, señor?")
            return False
    nivel = max(1, min(nivel, 100))
    objetivo = max(1, round(maximo * nivel / 100))
    cambio = _ejecutar(["brightnessctl", "set", str(objetivo)])
    aplicado = leer("get")
    if not cambio or cambio.returncode or aplicado != objetivo:
        hablar("No pude comprobar el cambio de brillo.")
        return False
    hablar(f"Brillo ajustado al {round(aplicado * 100 / maximo)} por ciento.")
    return True


# ==========================================
# DIAGNÓSTICO DEL EQUIPO
# ==========================================
def _gpu_nvidia():
    if not shutil.which("nvidia-smi"):
        return []
    r = _ejecutar(["nvidia-smi", "--query-gpu=name,utilization.gpu,temperature.gpu,memory.used,memory.total",
                   "--format=csv,noheader,nounits"])
    salida = []
    if r and r.returncode == 0:
        for linea in r.stdout.strip().splitlines():
            partes = [x.strip() for x in linea.split(",")]
            if len(partes) == 5:
                nombre = partes[0].replace("NVIDIA GeForce", "Nvidia")
                salida.append(f"La gráfica {nombre} está al {partes[1]} por ciento, a {partes[2]} grados, "
                              f"usando {partes[3]} de {partes[4]} megabytes de video. ")
    return salida


def _estado_equipo(p, hablar, ctx):
    if not PSUTIL_DISPONIBLE:
        hablar("Señor, no tengo instalada la librería psutil para leer los signos vitales del hardware.")
        return
    crudo = p.get("componentes")
    texto = normalizar(" ".join(crudo) if isinstance(crudo, list) else a_texto(crudo))
    completo = (not texto) or any(w in texto for w in ("todo", "equipo", "pc", "computadora", "sistema", "general"))

    def pide(*claves):
        return completo or any(c in texto for c in claves)

    out = ""
    if pide("cpu", "procesador"):
        out += f"El procesador está al {psutil.cpu_percent(interval=0.5)} por ciento. "
    if pide("ram", "memoria"):
        out += f"La memoria RAM tiene un uso del {psutil.virtual_memory().percent} por ciento. "
    if pide("disco", "ssd", "almacenamiento", "espacio"):
        vistos = set()
        for part in psutil.disk_partitions():
            if part.mountpoint.startswith(("/boot", "/snap", "/run/user")) or part.fstype in ("", "squashfs", "tmpfs"):
                continue
            try:
                uso = psutil.disk_usage(part.mountpoint)
            except (PermissionError, OSError):
                continue
            if (uso.total, uso.free) in vistos:     # btrfs: "/" y "/home" son el mismo espacio
                continue
            vistos.add((uso.total, uso.free))
            nombre = "raíz" if part.mountpoint == "/" else part.mountpoint
            out += (f"La partición {nombre} tiene {round(uso.free / 1024 ** 3, 1)} gigabytes libres "
                    f"de {round(uso.total / 1024 ** 3, 1)}. ")
    if pide("gpu", "grafica", "video", "temperatura"):
        out += "".join(_gpu_nvidia())
        try:
            for nombre, entradas in psutil.sensors_temperatures().items():
                if nombre in ("k10temp", "coretemp", "cpu_thermal", "zenpower") and entradas:
                    out += f"La temperatura del procesador es de {round(entradas[0].current)} grados. "
                    break
        except Exception:
            pass
    if pide("bateria"):
        bat = psutil.sensors_battery() if hasattr(psutil, "sensors_battery") else None
        if bat:
            out += (f"La batería está al {round(bat.percent)} por ciento y el equipo está "
                    f"{'conectado a la corriente' if bat.power_plugged else 'descargando'}. ")
    hablar(out.strip() if out else "Señor, no logré identificar qué componente desea que revise.")


# ==========================================
# IDIOMA DEL TECLADO
# ==========================================
IDIOMAS_TECLADO = {
    "latinoamerica": "latam", "latino": "latam", "latam": "latam",
    "espanol": "es", "spanish": "es", "es": "es",
    "ingles": "us", "english": "us", "us": "us", "americano": "us",
    "japones": "jp", "japanese": "jp", "jp": "jp",
    "aleman": "de", "frances": "fr", "italiano": "it", "portugues": "br",
}


def _archivos_config_teclado():
    """Archivos de config de Hyprland/Caelestia que realmente contienen kb_layout."""
    home = os.path.expanduser("~")
    candidatos = []
    for base in (os.path.join(home, ".config", "hypr"), os.path.join(home, ".config", "caelestia")):
        for patron in ("*.lua", "*.conf", "**/*.lua", "**/*.conf"):
            candidatos += glob.glob(os.path.join(base, patron), recursive=True)
    resultado = []
    for ruta in sorted(set(candidatos)):
        try:
            if os.path.getsize(ruta) > 300_000 or not os.access(ruta, os.W_OK):
                continue
            with open(ruta, "r", encoding="utf-8") as f:
                if "kb_layout" in f.read():
                    resultado.append(ruta)
        except (OSError, UnicodeDecodeError):
            continue
    return resultado


_PATRON_KB = re.compile(r"""(kb_layout\s*[=:]\s*)(["'])([^"']*)(["'])""")


def _teclado_idioma(p, hablar, ctx):
    pedido = normalizar(a_texto(p.get("idioma")))
    codigo, nombre = None, None
    for clave, cod in IDIOMAS_TECLADO.items():
        if re.search(rf"\b{re.escape(clave)}\b", pedido):
            codigo, nombre = cod, clave
            break
    if not codigo:
        hablar("No reconocí ese idioma de teclado, señor.")
        return

    hablar(f"Configurando el teclado en {nombre}, señor.")
    r = hyprctl("keyword", "input:kb_layout", codigo)
    en_vivo = bool(r and r.returncode == 0 and "ok" in (r.stdout or "").lower())

    cambiados = []
    for ruta in _archivos_config_teclado():
        try:
            with open(ruta, "r", encoding="utf-8") as f:
                original = f.read()
            nuevo = _PATRON_KB.sub(lambda m: f"{m.group(1)}{m.group(2)}{codigo}{m.group(4)}", original)
            if nuevo != original:
                respaldo = ruta + ".sora.bak"
                if not os.path.exists(respaldo):
                    shutil.copy2(ruta, respaldo)
                with open(ruta, "w", encoding="utf-8") as f:
                    f.write(nuevo)
                cambiados.append(ruta)
        except OSError as e:
            print(f"[Sistema] No pude editar {ruta}: {e}")

    if cambiados:
        hyprctl("reload")
        print(f"[Sistema] kb_layout actualizado en: {cambiados}")
    if not cambiados and not en_vivo:
        hablar("No logré cambiarlo, señor. No encontré dónde está configurado el teclado.")
    elif not cambiados:
        hablar("Listo, pero solo para esta sesión; no encontré el archivo para dejarlo permanente.")


# ==========================================
# ENTORNOS (WORKSPACES)
# ==========================================
def _entorno_crear(p, hablar, ctx):
    lista = hyprctl_json("workspaces") or []
    ids = [w["id"] for w in lista if isinstance(w.get("id"), int) and w["id"] > 0]
    nuevo = (max(ids) + 1) if ids else 1
    if dispatch("workspace", str(nuevo)):
        hablar(f"Hecho, señor. Bienvenido a su entorno número {nuevo}.")
    else:
        dispatch("workspace", "empty")
        hablar("Hecho, señor.")


def _entorno_ir(p, hablar, ctx):
    n = a_int(p.get("numero"))
    if n is None:
        hablar("¿A qué entorno desea ir, señor?")
        return
    dispatch("workspace", str(n))
    hablar(f"Entorno {n}, señor.")


def _entorno_eliminar(p, hablar, ctx):
    activo = espacio_activo()
    if not activo:
        hablar("No logré leer el entorno actual, señor.")
        return
    if activo.get("name") == "Sora":
        hablar("Ese es mi entorno, señor. Cámbiese a otro y con gusto lo limpio.")
        return
    hablar("Destruyendo y limpiando este entorno de trabajo, señor.")
    for c in ventanas():
        if c.get("workspace", {}).get("id") == activo.get("id") and not es_ventana_sora(c):
            dispatch("closewindow", f"address:{c.get('address')}")
    time.sleep(0.4)
    dispatch("workspace", "previous")


def _mover_app(p, hablar, ctx):
    app = a_texto(p.get("app"))
    destino = a_int(p.get("numero"))
    if not app or destino is None:
        hablar("No entendí qué aplicación mover o a dónde, señor.")
        return
    encontradas = buscar_ventanas(app)
    if not encontradas:
        hablar(f"No encontré la aplicación {app} abierta, señor.")
        return
    for c in encontradas:
        dispatch("movetoworkspacesilent", f"{destino},address:{c['address']}")
    hablar(f"He enviado {app} al escritorio {destino}, señor.")


# ==========================================
# EXTRAS Y ENERGÍA
# ==========================================
def _bloquear(p, hablar, ctx):
    hablar("Bloqueando el equipo por seguridad, señor.")
    if shutil.which("hyprlock"):
        lanzar(["hyprlock"])
    elif shutil.which("loginctl"):
        _ejecutar(["loginctl", "lock-session"])
    else:
        hablar("No encontré hyprlock instalado, señor.")


def _luz_azul(p, hablar, ctx):
    if shutil.which("hyprshade"):
        hablar("Alternando el filtro de luz azul para proteger sus ojos.")
        lanzar(["hyprshade", "toggle", "blue-light-filter"])
    elif shutil.which("hyprsunset"):
        activo = subprocess.run(["pgrep", "-x", "hyprsunset"], capture_output=True).returncode == 0
        if activo:
            subprocess.run(["pkill", "-x", "hyprsunset"])
            hablar("Filtro de luz azul desactivado, señor.")
        else:
            lanzar(["hyprsunset", "-t", "4000"])
            hablar("Filtro de luz azul activado para proteger sus ojos.")
    else:
        hablar("No encontré hyprshade ni hyprsunset instalados, señor.")


def _vaciar_papelera(p, hablar, ctx):
    base = os.path.expanduser("~/.local/share/Trash")
    for sub in ("files", "info"):
        carpeta = os.path.join(base, sub)
        if not os.path.isdir(carpeta):
            continue
        for nombre in os.listdir(carpeta):
            objetivo = os.path.join(carpeta, nombre)
            try:
                if os.path.isdir(objetivo) and not os.path.islink(objetivo):
                    shutil.rmtree(objetivo, ignore_errors=True)
                else:
                    os.remove(objetivo)
            except OSError as e:
                print(f"[Sistema] No pude borrar {objetivo}: {e}")
    hablar("Papelera vaciada, señor. Limpieza espacial completada.")


def _apagar(p, hablar, ctx):
    hablar("Entendido, señor. Apagando el equipo. Que pase una excelente noche.")
    subprocess.run(["systemctl", "poweroff"])


def _reiniciar(p, hablar, ctx):
    hablar("A la orden, señor. Reiniciando el sistema de inmediato.")
    subprocess.run(["systemctl", "reboot"])


def _suspender(p, hablar, ctx):
    hablar("Suspendiendo el equipo, señor.")
    # `systemctl suspend` no regresa hasta que el equipo despierta. Si Sora tiene el micrófono (PortAudio)
    # y el audio (SDL/pygame) abiertos durante la suspensión, al volver esos dispositivos ya no existen y
    # el proceso puede morir con SIGSEGV. sora.py ofrece un gestor que los libera y los reabre.
    audio_en_pausa = ctx.get("audio_en_pausa")
    if audio_en_pausa:
        with audio_en_pausa():
            subprocess.run(["systemctl", "suspend"])
    else:
        subprocess.run(["systemctl", "suspend"])


HABILIDADES = {
    "volumen": {
        "desc": "Controla el volumen del sistema (subir, bajar, poner un nivel).",
        "params": {"nivel": "(opcional) 0-100 si pide un nivel exacto",
                   "accion": "(opcional) subir | bajar | maximo | minimo",
                   "cantidad": "(opcional) puntos a subir/bajar, por defecto 10"},
        "fn": _volumen},
    "silenciar": {
        "desc": "Silencia o reactiva el sonido del sistema (mute).",
        "params": {"estado": "(opcional) activar | desactivar; vacío = alternar"}, "fn": _silenciar},
    "brillo": {
        "desc": "Controla el brillo de la pantalla.",
        "params": {"nivel": "(opcional) 1-100", "accion": "(opcional) subir | bajar | maximo | minimo",
                   "cantidad": "(opcional) puntos, por defecto 10"},
        "fn": _brillo},
    "estado_equipo": {
        "desc": "Diagnóstico del equipo por voz: CPU, RAM, disco, GPU, temperatura, batería. Para '¿cómo está mi PC?'.",
        "params": {"componentes": "(opcional) lista o texto: cpu, ram, disco, gpu, temperatura, bateria o todo"},
        "fn": _estado_equipo},
    "teclado_idioma": {
        "desc": "Cambia la distribución del teclado (español, inglés, latino, japonés...).",
        "params": {"idioma": "idioma o distribución deseada"}, "fn": _teclado_idioma},
    "entorno_crear": {"desc": "Crea y salta a un entorno (escritorio/workspace) nuevo.", "fn": _entorno_crear},
    "entorno_ir": {
        "desc": "Cambia al entorno (escritorio/workspace) número N.",
        "params": {"numero": "número de entorno"}, "fn": _entorno_ir},
    "entorno_eliminar": {
        "desc": "Cierra TODAS las ventanas del entorno actual y sale de él.",
        "confirmar": "Señor, esto cerrará todas las ventanas de este entorno. ¿Lo hago?",
        "fn": _entorno_eliminar},
    "mover_app_a_entorno": {
        "desc": "Mueve una aplicación abierta a otro entorno/escritorio.",
        "params": {"app": "nombre de la aplicación", "numero": "entorno destino"}, "fn": _mover_app},
    "bloquear_pantalla": {"desc": "Bloquea la pantalla/sesión.", "fn": _bloquear},
    "filtro_luz_azul": {"desc": "Activa o desactiva el filtro de luz azul / modo nocturno.", "fn": _luz_azul},
    "vaciar_papelera": {
        "desc": "Vacía la papelera de reciclaje (irreversible).",
        "confirmar": "Señor, vaciar la papelera es irreversible. ¿Desea que continúe?", "fn": _vaciar_papelera},
    "apagar_equipo": {
        "desc": "Apaga la computadora.",
        "confirmar": "Señor, ¿está seguro de que desea apagar el equipo?", "fn": _apagar},
    "reiniciar_equipo": {
        "desc": "Reinicia la computadora.",
        "confirmar": "Señor, ¿está seguro de que desea reiniciar el equipo?", "fn": _reiniciar},
    "suspender_equipo": {"desc": "Suspende la computadora (dormir).", "fn": _suspender},
}
