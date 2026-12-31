# -*- coding: utf-8 -*-
"""Tiempo: hora, fecha, temporizadores, alarmas, pomodoro y el vigilante de fondo.

Cambios importantes:
  * Las habilidades reciben parámetros ya entendidos por el cerebro (segundos, hora, minuto);
    se acabó el parseo con regex que fallaba con "7 de la noche".
  * El apagado automático a las 5 horas de uso ahora es OPCIONAL (SORA_APAGADO_AUTOMATICO=1
    en .env) y se puede cancelar con "cancela el apagado". Antes apagaba el equipo sin
    preguntar, incluso si Sora arrancaba cuando la PC ya llevaba más de 5 horas encendida.
  * El vigilante ya no muere si ocurre una excepción dentro del bucle.
"""
import datetime
import json
import math
import os
import subprocess
import threading
import time

from sora_comun import a_int, a_texto, ruta

try:
    import psutil
    PSUTIL_DISPONIBLE = True
except ImportError:
    PSUTIL_DISPONIBLE = False

APAGADO_AUTOMATICO = os.getenv("SORA_APAGADO_AUTOMATICO", "0") == "1"

MESES = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

_hablar_func = None
_hilo_iniciado = False
_lock = threading.Lock()
_cambio = threading.Event()
_alarmas = []
_temporizadores = []
_apagado_programado = False
_estado_avisos = {"3h": False, "5h": False, "17:00": False, "23:00": False, "dia_actual": -1}


ARCHIVO = ruta("recordatorios.json")


def _guardar():
    """Guarda alarmas y temporizadores (llamar con _lock tomado)."""
    _cambio.set()
    try:
        with open(ARCHIVO + ".tmp", "w", encoding="utf-8") as f:
            json.dump({"alarmas": _alarmas, "temporizadores": _temporizadores}, f, ensure_ascii=False)
        os.replace(ARCHIVO + ".tmp", ARCHIVO)
    except OSError as e:
        print(f"[Tiempo] No pude guardar los recordatorios: {e}")


def _fecha_valida(valor):
    try:
        return datetime.date.fromisoformat(valor).isoformat() == valor
    except (ValueError, TypeError):
        return False


def _cargar():
    try:
        with open(ARCHIVO, encoding="utf-8") as f:
            d = json.load(f)
        with _lock:
            _alarmas[:] = [a for a in d.get("alarmas", []) if isinstance(a, dict)
                           and type(a.get("hora")) is int and 0 <= a["hora"] <= 23
                           and type(a.get("minuto")) is int and 0 <= a["minuto"] <= 59
                           and ("fecha" not in a or _fecha_valida(a["fecha"]))]
            _temporizadores[:] = [t for t in d.get("temporizadores", []) if isinstance(t, dict)
                                and isinstance(t.get("fin"), (float, int)) and math.isfinite(t["fin"])
                                and isinstance(t.get("duracion_texto"), str)]
    except (OSError, ValueError, AttributeError, TypeError):
        pass


# ==========================================
# UTILIDADES
# ==========================================
def hora_en_palabras(dt):
    """'Son las 3 y media de la tarde' en vez de '03:30 PM' (suena mejor en voz alta)."""
    h12 = dt.hour % 12 or 12
    inicio = "Es la una" if h12 == 1 else f"Son las {h12}"
    if dt.minute == 0:
        resto = " en punto"
    elif dt.minute == 15:
        resto = " y cuarto"
    elif dt.minute == 30:
        resto = " y media"
    else:
        resto = f" y {dt.minute}"
    if dt.hour == 12 and dt.minute == 0:
        periodo = " del mediodía"
    elif dt.hour < 6:
        periodo = " de la madrugada"
    elif dt.hour < 12:
        periodo = " de la mañana"
    elif dt.hour < 19:
        periodo = " de la tarde"
    else:
        periodo = " de la noche"
    return inicio + resto + periodo


def texto_duracion(segundos):
    segundos = int(segundos)
    h, resto = divmod(segundos, 3600)
    m, s = divmod(resto, 60)
    partes = []
    if h:
        partes.append(f"{h} hora" + ("s" if h != 1 else ""))
    if m:
        partes.append(f"{m} minuto" + ("s" if m != 1 else ""))
    if s or not partes:
        partes.append(f"{s} segundo" + ("s" if s != 1 else ""))
    return " ".join(partes)


def _decir(texto):
    if _hablar_func:
        try:
            _hablar_func(texto)
        except Exception as e:
            print(f"[Tiempo] No pude hablar: {e}")


# ==========================================
# VIGILANTE DE FONDO
# ==========================================
def iniciar_reloj(hablar):
    """Inicia el hilo que vigila alarmas, temporizadores y recordatorios."""
    global _hablar_func, _hilo_iniciado
    _hablar_func = hablar
    if not _hilo_iniciado:
        _cargar()
        threading.Thread(target=_vigilante_del_tiempo, daemon=True).start()
        _hilo_iniciado = True
        print("[Sora]: Módulo de Tiempo y Vigilancia activado en segundo plano.")


def _revisar_una_vez():
    global _apagado_programado
    ahora = datetime.datetime.now()

    # Recordatorios diarios: las banderas se reinician cada día nuevo
    if ahora.day != _estado_avisos["dia_actual"]:
        _estado_avisos["17:00"] = False
        _estado_avisos["23:00"] = False
        _estado_avisos["dia_actual"] = ahora.day

    personales = os.getenv("SORA_AVISOS_PERSONALES") == "1"
    if personales and ahora.hour == 17 and ahora.minute == 0 and not _estado_avisos["17:00"]:
        _estado_avisos["17:00"] = True
        _decir("Señor, disculpe la interrupción. Son las 5 de la tarde, es la hora ideal para que tome un baño.")

    if personales and ahora.hour == 23 and ahora.minute == 0 and not _estado_avisos["23:00"]:
        _estado_avisos["23:00"] = True
        _decir("Señor, son las 11 de la noche. Le aviso que el tiempo de sus misiones diarias ha concluido oficialmente.")

    # Salud: tiempo que lleva encendida la PC
    if PSUTIL_DISPONIBLE:
        avisar = os.getenv("SORA_AVISOS_DESCANSO", "1").lower() not in ("0", "off", "false", "no")
        encendido = time.time() - psutil.boot_time()
        if avisar and 10800 <= encendido < 18000 and not _estado_avisos["3h"]:
            _estado_avisos["3h"] = True
            _decir("Señor, detecto que su computadora lleva más de 3 horas encendida. "
                   "Le sugiero tomar un pequeño descanso para su vista y estirar las piernas.")
        if encendido >= 18000 and not _estado_avisos["5h"]:
            _estado_avisos["5h"] = True
            if APAGADO_AUTOMATICO:
                _decir("Señor, el equipo lleva más de 5 horas de uso continuo. Por su salud y la del sistema, "
                       "iniciaré el apagado automático en 1 minuto. Guarde su trabajo; si prefiere evitarlo, "
                       "dígame: cancela el apagado.")
                if subprocess.run(["shutdown.exe", "/s", "/t", "60"], capture_output=True).returncode == 0:
                    _apagado_programado = True
            elif avisar:
                _decir("Señor, el equipo lleva más de 5 horas encendido. Le sugiero guardar su trabajo y descansar un poco.")

    # Temporizadores y alarmas
    ahora_ts = time.time()
    with _lock:
        vencidos = [t for t in _temporizadores if ahora_ts >= t["fin"]]
        for t in vencidos:
            _temporizadores.remove(t)
        instante = (ahora.date().isoformat(), ahora.hour, ahora.minute)
        sonando = [a for a in _alarmas if
                   ((a["fecha"], a["hora"], a["minuto"]) <= instante if "fecha" in a else
                    (a["hora"], a["minuto"]) == instante[1:])]
        for a in sonando:
            _alarmas.remove(a)
        if vencidos or sonando:
            _guardar()
    for t in vencidos:
        _decir(f"Señor, su temporizador de {t['duracion_texto']} ha finalizado."
               + (f" Era para: {t['etiqueta']}." if t.get("etiqueta") else ""))
    for a in sonando:
        _decir(f"Señor, está sonando su alarma de las {a['hora']:02d}:{a['minuto']:02d}.")


def _vigilante_del_tiempo():
    while True:
        _cambio.clear()
        try:
            _revisar_una_vez()
        except Exception as e:
            print(f"[Error vigilante de tiempo]: {e}")
        with _lock:
            ahora = time.time()
            espera = min(10, 60 - ahora % 60)
            if _temporizadores:
                espera = min(espera, min(t["fin"] for t in _temporizadores) - ahora)
        _cambio.wait(max(.05, espera))


# ==========================================
# HABILIDADES
# ==========================================
def _hora_actual(p, hablar, ctx):
    hablar(hora_en_palabras(datetime.datetime.now()) + ".")
    return True


def _fecha_actual(p, hablar, ctx):
    hoy = datetime.datetime.now()
    hablar(f"Hoy es {DIAS[hoy.weekday()]}, {hoy.day} de {MESES[hoy.month]} del {hoy.year}.")
    return True


def _tiempo_encendido(p, hablar, ctx):
    if not PSUTIL_DISPONIBLE:
        hablar("Señor, no puedo leer el tiempo del sistema sin la librería psutil.")
        return False
    t = time.time() - psutil.boot_time()
    hablar(f"El equipo lleva encendido {int(t // 3600)} horas y {int((t % 3600) // 60)} minutos, señor.")
    return True


def _temporizador_crear(p, hablar, ctx):
    segundos = a_int(p.get("segundos"), 0)
    if segundos <= 0:
        hablar("No entendí bien la duración, señor. Dígame los minutos o segundos exactos.")
        return False
    etiqueta = a_texto(p.get("etiqueta"))
    with _lock:
        _temporizadores.append({"fin": time.time() + segundos, "duracion_texto": texto_duracion(segundos),
                                "etiqueta": etiqueta})
        _guardar()
    hablar(f"Entendido. Temporizador de {texto_duracion(segundos)} iniciado"
           + (f" para {etiqueta}." if etiqueta else "."))
    return True


def _temporizador_cancelar(p, hablar, ctx):
    with _lock:
        _temporizadores.clear()
        _guardar()
    hablar("He cancelado todos los temporizadores, señor.")
    return True


def _temporizador_estado(p, hablar, ctx):
    with _lock:
        activos = list(_temporizadores)
    if not activos:
        hablar("No tiene temporizadores activos, señor.")
        return True
    ahora = time.time()
    partes = [f"{texto_duracion(max(0, t['fin'] - ahora))} para el de {t['duracion_texto']}" for t in activos]
    hablar("Le falta " + "; y ".join(partes) + ", señor.")
    return True


def _alarma_crear(p, hablar, ctx):
    hora = a_int(p.get("hora"))
    minuto = a_int(p.get("minuto"), 0)
    if hora is None or not (0 <= hora <= 23) or not (0 <= minuto <= 59):
        hablar("No pude entender la hora de la alarma, señor. Dígame algo como: alarma a las 7 de la mañana.")
        return False
    with _lock:
        ahora = datetime.datetime.now()
        fecha = ahora.date()
        if (hora, minuto) < (ahora.hour, ahora.minute):
            fecha += datetime.timedelta(days=1)
        _alarmas.append({"hora": hora, "minuto": minuto, "fecha": fecha.isoformat()})
        _guardar()
    hablar(f"Hecho, señor. Puse una alarma para las {hora:02d}:{minuto:02d}.")
    return True


def _alarma_cancelar(p, hablar, ctx):
    with _lock:
        _alarmas.clear()
        _guardar()
    hablar("He limpiado todas las alarmas activas, señor.")
    return True


def _alarma_estado(p, hablar, ctx):
    with _lock:
        activas = list(_alarmas)
    if not activas:
        hablar("No tiene alarmas activas, señor.")
        return True
    hablar("Tiene alarmas a las " + ", ".join(f"{a['hora']:02d}:{a['minuto']:02d}" for a in activas) + ", señor.")
    return True


def _pomodoro(p, hablar, ctx):
    minutos = a_int(p.get("minutos"), 25)
    minutos = max(1, min(minutos, 180))
    with _lock:
        _temporizadores[:] = [t for t in _temporizadores if not t.get("pomodoro")]   # no borra los demás
        _temporizadores.append({"fin": time.time() + minutos * 60, "pomodoro": True,
                                "duracion_texto": f"{minutos} minutos de concentración", "etiqueta": ""})
        _guardar()
    hablar(f"Modo Pomodoro activado, señor. Concéntrese en su tarea, yo le avisaré en {minutos} minutos.")


def _cancelar_apagado(p, hablar, ctx):
    global _apagado_programado
    r = subprocess.run(["shutdown.exe", "/a"], capture_output=True)
    if r.returncode == 0 and _apagado_programado:
        _apagado_programado = False
        hablar("Apagado cancelado, señor. Pero le recomiendo descansar pronto.")
    elif r.returncode == 0:
        hablar("Cancelé cualquier apagado programado, señor.")
    else:
        hablar("No hay ningún apagado programado, señor.")


HABILIDADES = {
    "hora_actual": {"desc": "Dice la hora actual.", "fn": _hora_actual},
    "fecha_actual": {"desc": "Dice qué día y fecha es hoy.", "fn": _fecha_actual},
    "tiempo_encendido": {"desc": "Dice cuánto tiempo lleva encendida la computadora.", "fn": _tiempo_encendido},
    "temporizador_crear": {
        "desc": "Cuenta regresiva que avisa por voz al terminar. También para 'recuérdame en 10 minutos que...'.",
        "params": {"segundos": "duración TOTAL en segundos (convierte tú: 2 min = 120, 1h30 = 5400)",
                   "etiqueta": "(opcional) para qué es"},
        "fn": _temporizador_crear},
    "temporizador_cancelar": {"desc": "Cancela todos los temporizadores.", "fn": _temporizador_cancelar},
    "temporizador_estado": {"desc": "Dice cuánto falta para los temporizadores activos.", "fn": _temporizador_estado},
    "alarma_crear": {
        "desc": "Pone una alarma a una hora del día (hoy o la próxima vez que llegue esa hora).",
        "params": {"hora": "0-23 (7 de la noche = 19)", "minuto": "(opcional) 0-59"},
        "fn": _alarma_crear},
    "alarma_cancelar": {"desc": "Cancela todas las alarmas.", "fn": _alarma_cancelar},
    "alarma_estado": {"desc": "Dice qué alarmas hay activas.", "fn": _alarma_estado},
    "pomodoro": {
        "desc": "Activa el modo Pomodoro: avisa cuando termina el tiempo de concentración.",
        "params": {"minutos": "(opcional) por defecto 25"}, "fn": _pomodoro},
    "cancelar_apagado": {"desc": "Cancela un apagado automático programado de la computadora.", "fn": _cancelar_apagado},
}
