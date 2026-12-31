# -*- coding: utf-8 -*-
"""Sonido, pantalla, escritorios virtuales y energía en Windows 11."""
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
def _audio():
    from win_escritorios import inicializar
    inicializar()
    from pycaw.pycaw import AudioUtilities
    return AudioUtilities.GetSpeakers().EndpointVolume


def _volumen_actual():
    try:
        dispositivo = _audio()
        return round(dispositivo.GetMasterVolumeLevelScalar()*100), bool(dispositivo.GetMute())
    except Exception:
        return None, None


def _volumen(p, hablar, ctx):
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
    nivel = max(0, min(nivel, 100))
    try:
        dispositivo = _audio()
        dispositivo.SetMasterVolumeLevelScalar(nivel/100, None)
        dispositivo.SetMute(0, None)
    except Exception:
        hablar("No pude ajustar el dispositivo de salida.")
        return False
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
    try:
        _audio().SetMute(int(esperado), None)
    except Exception:
        hablar("No pude cambiar el estado del sonido.")
        return False
    nivel, mudo = _volumen_actual()
    if nivel is None or mudo != esperado:
        hablar("No pude comprobar el estado del sonido.")
        return False
    hablar("Sonido silenciado, señor." if mudo else "Sonido restablecido, señor.")
    return True


# ==========================================
# BRILLO
# ==========================================
def _brillo(p, hablar, ctx):
    maximo = 100
    try:
        import screen_brightness_control as brillo
        actual = brillo.get_brightness(display=0)[0]
    except Exception:
        actual = None
    if actual is None:
        hablar("No pude leer el brillo del monitor principal.")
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
    try:
        brillo.set_brightness(objetivo, display=0)
        aplicado = brillo.get_brightness(display=0)[0]
    except Exception:
        aplicado = None
    if aplicado != objetivo:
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

    import ctypes
    ids = {"es":"040a","latam":"080a","us":"0409","jp":"0411","de":"0407","fr":"040c","it":"0410","br":"0416"}
    user = ctypes.windll.user32
    import win32gui
    cantidad = user.GetKeyboardLayoutList(0, None)
    layouts = (ctypes.c_void_p * cantidad)()
    for layout in layouts[:user.GetKeyboardLayoutList(cantidad, layouts)]:
        if f"{layout & 65535:04x}" == ids.get(codigo):
            win32gui.PostMessage(win32gui.GetForegroundWindow(), 0x50, 0, layout)
            hablar(f"Solicité el teclado en {nombre}.")
            return True
    hablar("Instala primero ese idioma de teclado en Windows.")
    return False


def _entorno_crear(p, hablar, ctx):
    ok = bool(dispatch("workspace", "empty"))
    hablar("Nuevo escritorio creado." if ok else "No pude crear el escritorio.")
    return ok


def _entorno_ir(p, hablar, ctx):
    n = a_int(p.get("numero"))
    if n is None:
        hablar("¿A qué entorno desea ir, señor?")
        return
    ok = bool(dispatch("workspace", str(n)))
    hablar(f"Escritorio {n}." if ok else f"No pude ir al escritorio {n}.")
    return ok


def _entorno_eliminar(p, hablar, ctx):
    ok = bool(dispatch("remove", "current"))
    hablar("Escritorio eliminado. Conservé las ventanas." if ok else "No pude eliminar este escritorio.")
    return ok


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
    resultados = [dispatch("movetoworkspacesilent", f"{destino},address:{c['address']}") for c in encontradas]
    hablar(f"He enviado {app} al escritorio {destino}." if all(resultados) else "No pude mover todas las ventanas.")
    return all(resultados)


def _bloquear(p, hablar, ctx):
    import ctypes
    return bool(ctypes.windll.user32.LockWorkStation())


def _luz_azul(p, hablar, ctx):
    os.startfile("ms-settings:nightlight")
    hablar("Abrí los ajustes de luz nocturna.")


def _vaciar_papelera(p, hablar, ctx):
    import ctypes
    ok = ctypes.windll.shell32.SHEmptyRecycleBinW(None, None, 0) == 0
    hablar("Papelera vaciada." if ok else "No se vació la papelera.")
    return ok


def _apagar(p, hablar, ctx):
    return subprocess.run(["shutdown.exe", "/s", "/t", "0"]).returncode == 0


def _reiniciar(p, hablar, ctx):
    return subprocess.run(["shutdown.exe", "/r", "/t", "0"]).returncode == 0


def _suspender(p, hablar, ctx):
    import ctypes
    from contextlib import nullcontext
    with (ctx.get("audio_en_pausa") or nullcontext)():
        return bool(ctypes.windll.powrprof.SetSuspendState(False, False, False))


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
        "desc": "Quita el escritorio actual conservando sus ventanas.",
        "confirmar": "Señor, esto quitará el escritorio y trasladará sus ventanas. ¿Lo hago?",
        "fn": _entorno_eliminar},
    "mover_app_a_entorno": {
        "desc": "Mueve una aplicación abierta a otro entorno/escritorio.",
        "params": {"app": "nombre de la aplicación", "numero": "entorno destino"}, "fn": _mover_app},
    "bloquear_pantalla": {"desc": "Bloquea la pantalla/sesión.", "fn": _bloquear},
    "filtro_luz_azul": {"desc": "Abre los ajustes del filtro de luz azul / modo nocturno.", "fn": _luz_azul},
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
