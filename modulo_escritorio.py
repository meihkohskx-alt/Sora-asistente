"""Operaciones de escritorio con destino ligado a la confirmación del usuario."""
import json
import os
import re
import signal
import subprocess
import threading

import sora_comun as sc
from modulo_agente import activo
from modulo_memoria import sensible

_lock = threading.Lock()
_pausa = threading.Event()
_generacion = 0
_proceso = None
CLAVES = ("address", "pid", "class", "title")


class Bloqueo(Exception):
    pass


def emergencia(cmd):
    return sc.normalizar(cmd).strip(" ¡!¿?.,") in (
        "deten el escritorio", "para el escritorio", "deten el control", "deten el control del escritorio",
        "deten el control de escritorio", "alto escritorio", "para el control del escritorio")


def _cortar(proceso):
    try:
        os.killpg(proceso.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def detener():
    global _generacion
    with _lock:
        _pausa.set()
        _generacion += 1
        if _proceso is not None:
            _cortar(_proceso)


def _vigente(generacion):
    if not activo("ESCRITORIO"):
        raise Bloqueo("El control del escritorio está desactivado.")
    if _pausa.is_set() or generacion != _generacion:
        raise Bloqueo("Control del escritorio detenido. Di reanuda el control del escritorio para volver a usarlo.")


def _puente(datos, generacion):
    global _proceso
    with _lock:
        _vigente(generacion)
        if _proceso is not None:
            raise Bloqueo("Ya hay una operación de escritorio en curso.")
        proceso = _proceso = subprocess.Popen(
            ["/usr/bin/python3", "-I", sc.ruta("sora_atspi.py")], start_new_session=True,
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            env=sc.entorno_limpio(), text=True)
    try:
        salida, _ = proceso.communicate(json.dumps(datos), timeout=6)
    except subprocess.TimeoutExpired:
        _cortar(proceso)
        proceso.wait()
        raise Bloqueo("AT-SPI tardó demasiado. Comprueba la ventana antes de repetir.")
    finally:
        with _lock:
            _proceso = None
    _vigente(generacion)
    respuesta = json.loads(salida)
    if "error" in respuesta:
        raise Bloqueo(respuesta["error"])
    return respuesta


def identidad(v):
    if (not isinstance(v, dict) or not re.fullmatch(r"0x[0-9a-fA-F]+", str(v.get("address", "")))
            or not v.get("pid") or not v.get("class")):
        raise Bloqueo("Hyprland no identificó la ventana.")
    return {k:v.get(k, "") for k in CLAVES}


def actual():
    return identidad(sc.hyprctl_json("activewindow"))


def _rotulo(v):
    return f"{v['class']} ({v['pid']}, {v['address']})"


def _unica(ventana):
    candidatas = sc.buscar_ventanas(ventana)
    if len(candidatas) != 1:
        raise Bloqueo("Necesito una sola ventana coincidente. Usa un nombre más preciso.")
    return identidad(candidatas[0])


def preparar(p):
    # Nunca confiar en identificadores o permisos procedentes del modelo.
    p.pop("_destino", None)
    p.pop("_error", None)
    op = p.get("operacion")
    try:
        generacion = _generacion
        _vigente(generacion)
        activa = actual()
        destino = dict(ventana=activa, operacion=op)
        if op in ("activa", "ventanas", "controles"):
            p["_destino"] = (generacion, destino)
            return None
        if op == "enfocar":
            destino["objetivo"] = _unica(sc.a_texto(p.get("ventana")))
            descripcion = "enfocar " + _rotulo(destino["objetivo"])
        elif op in ("escribir", "clic"):
            if sc.es_ventana_sora(activa):
                raise Bloqueo("Selecciona primero la aplicación de destino y dame la orden por voz.")
            if op == "escribir":
                texto = p.get("texto")
                if not isinstance(texto, str) or not texto.strip() or len(texto)>300 or not texto.isprintable() or sensible(texto):
                    raise Bloqueo("Necesito una línea de texto de hasta 300 caracteres, sin credenciales.")
                destino["texto"] = texto
                destino["teclado"] = os.getenv("SORA_USAR_WTYPE") == "1"
            else:
                destino["control"] = sc.a_texto(p.get("control"))
                if not destino["control"]:
                    raise Bloqueo("Necesito el nombre del botón.")
                destino["raton"] = os.getenv("SORA_USAR_YDOTOOL") == "1"
            control = _puente(destino, generacion)
            destino["previo"] = control
            nombre = control["nombre"] or "campo enfocado"
            descripcion = (f"escribir «{texto}» en {nombre}" if op == "escribir" else f"pulsar {nombre}")
        else:
            raise Bloqueo("No reconozco esa operación de escritorio.")
        _vigente(generacion)
        p["_destino"] = (generacion, destino)
        return f"Ventana activa, {_rotulo(activa)}. ¿Autorizas {descripcion}?"
    except (Bloqueo, OSError, ValueError, TypeError) as error:
        p["_error"] = str(error) if isinstance(error, Bloqueo) else "No pude preparar la operación de escritorio."
        return None


def ejecutar(p, hablar, ctx):
    if "_destino" not in p:
        hablar(p.get("_error") or "No hay un destino comprobado.")
        return False
    generacion, destino = p.pop("_destino")
    op, activa = destino["operacion"], destino["ventana"]
    try:
        _vigente(generacion)
        if activa != actual():
            raise Bloqueo("La ventana cambió. Cancelé la operación.")
        if op == "activa":
            hablar("Está activa " + _rotulo(activa) + ".")
        elif op == "ventanas":
            lista = [_rotulo(identidad(v)) for v in sc.ventanas() if v.get("mapped", True) and not sc.es_ventana_sora(v)]
            hablar(", ".join(lista[:15]) or "No encontré otras ventanas.")
        elif op == "enfocar":
            objetivo = destino["objetivo"]
            if objetivo != _unica(sc.a_texto(p.get("ventana"))) or actual() != activa:
                raise Bloqueo("Cambió la selección de ventanas.")
            _vigente(generacion)
            sc.dispatch("focuswindow", "address:" + objetivo["address"])
            for _ in range(10):
                _vigente(generacion)
                if actual() == objetivo:
                    hablar("Quedó activa " + _rotulo(objetivo) + ".")
                    return True
                _pausa.wait(.06)
            raise Bloqueo("No pude confirmar el cambio de ventana.")
        else:
            resultado = _puente(destino, generacion)
            if op == "controles":
                lista = resultado["controles"]
                if ctx.get("mostrar"):
                    ctx["mostrar"]("\n".join(lista))
                hablar(", ".join(lista[:8]) or "No encontré controles compatibles.")
            elif resultado["verificado"]:
                hablar("Comprobé la escritura." if op == "escribir" else "Comprobé el cambio del control.")
            else:
                raise Bloqueo("La aplicación recibió la acción, pero no pude verificar el cambio. No la repetiré.")
        return True
    except (Bloqueo, OSError, ValueError, KeyError) as error:
        hablar(str(error) if isinstance(error,Bloqueo) else "No pude comprobar el resultado en el escritorio.")
        return False


def orden(cmd):
    texto = cmd.strip(" ¿?¡!")
    frase = sc.normalizar(texto).rstrip(".")
    if frase in ("reanuda el control del escritorio", "reanuda el escritorio", "reanuda el control de escritorio"):
        if not activo("ESCRITORIO"):
            return "aviso", "El control del escritorio está desactivado."
        with _lock:
            _pausa.clear()
        return "aviso", "Control reanudado. Repite la orden que quieras ejecutar."
    for op, frases in {
        "activa": ("que ventana esta activa", "ventana activa", "cual es la ventana activa"),
        "ventanas": ("lista las ventanas", "lista las ventanas abiertas", "que ventanas tengo abiertas"),
        "controles": ("lee los controles", "lista los controles", "que controles hay", "lee los controles de la ventana"),
    }.items():
        if frase in frases:
            return "escritorio", {"operacion":op}
    for patron, op, clave in (
        (r"(?:enfoca|activa la ventana de|cambia a la ventana de) (.+)", "enfocar", "ventana"),
        (r"(?:escribe en el campo(?: activo)?|escribe aquí|escribe aqui|teclea aquí)[: ]+(.+)", "escribir", "texto"),
        (r"(?:pulsa|haz clic en|haz click en) (?:el bot[oó]n |la casilla )?(.+)", "clic", "control"),
    ):
        encontrado = re.fullmatch(patron, cmd.strip(), re.I)
        if encontrado:
            return "escritorio", {"operacion":op, clave:encontrado[1].strip('«»"')}


HABILIDADES = {"escritorio":{"desc":"Consultar o enfocar ventanas, leer controles, escribir en el campo activo o pulsar un botón por nombre.",
    "params":{"operacion":"activa, ventanas, enfocar, controles, escribir o clic", "ventana":"nombre para enfocar",
              "texto":"texto literal sin Enter", "control":"nombre exacto del botón"},
    "confirmar":preparar, "fn":ejecutar}}
