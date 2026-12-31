# -*- coding: utf-8 -*-
"""Calendario (Google Calendar): crear, consultar y borrar eventos, y cuántos días faltan.

Cambios importantes:
  * Antes este módulo hacía una llamada extra a Gemini (con un modelo inexistente) solo para
    interpretar la fecha. Ahora el cerebro ya entrega fecha/hora/título ya calculados.
  * "consultar" y "borrar" existían en el JSON pero no hacían NADA (la función terminaba
    en silencio). Ahora funcionan.
  * Se pueden crear eventos con hora (antes solo de día completo).
  * La zona horaria se toma del sistema, no está fija en el código.
"""
import datetime
import os

import modulo_google
from sora_comun import a_texto

MESES = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def _zona_horaria():
    """Nombre IANA de la zona horaria del sistema (ej. America/Monterrey)."""
    try:
        destino = os.path.realpath("/etc/localtime")
        if "zoneinfo/" in destino:
            return destino.split("zoneinfo/", 1)[1]
    except OSError:
        pass
    return os.getenv("TZ", "UTC")


def _fecha(texto):
    try:
        return datetime.datetime.strptime(texto, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _hora(texto):
    try:
        return datetime.datetime.strptime(texto, "%H:%M").time()
    except (ValueError, TypeError):
        return None


def _fecha_hablada(f):
    return f"{DIAS[f.weekday()]} {f.day} de {MESES[f.month]}"


def _hora_hablada(t):
    h12 = t.hour % 12 or 12
    return f"{h12}:{t.minute:02d}" if t.minute else f"{h12}"


def _rfc3339(fecha, hora):
    """datetime local con zona -> texto RFC3339 (lo que exige la API para filtrar)."""
    return datetime.datetime.combine(fecha, hora).astimezone().isoformat()


def _inicio_de_evento(ev):
    """(fecha, hora|None) de un evento."""
    inicio = ev.get("start", {})
    if "dateTime" in inicio:
        dt = datetime.datetime.fromisoformat(inicio["dateTime"])
        return dt.date(), dt.time()
    return _fecha(inicio.get("date")), None


# ==========================================
# HABILIDADES
# ==========================================
def _crear(p, hablar, ctx):
    titulo = a_texto(p.get("titulo"))
    if not titulo and ctx.get("preguntar"):
        titulo = a_texto(ctx["preguntar"]("Por supuesto. ¿Qué nombre le pongo al recordatorio?"))
        if not titulo:
            titulo = "Nuevo recordatorio"
            hablar("No logré escuchar. Lo guardaré simplemente como 'Nuevo recordatorio'.")
    titulo = titulo or "Nuevo recordatorio"

    fecha = _fecha(a_texto(p.get("fecha"))) or datetime.date.today()
    hora_txt = a_texto(p.get("hora"))
    hora = _hora(hora_txt) if hora_txt else None
    if hora_txt and hora is None:
        hablar("No entendí la hora, señor. Lo guardaré como evento de todo el día.")

    hablar(f"Anotando {titulo} en su calendario. Un segundo...")
    cal = modulo_google.servicio("calendar", "v3", hablar)
    if not cal:
        return

    evento = {"summary": titulo[:1].upper() + titulo[1:], "colorId": "9"}
    if hora:
        inicio = datetime.datetime.combine(fecha, hora)
        fin = inicio + datetime.timedelta(hours=1)
        tz = _zona_horaria()
        evento["start"] = {"dateTime": inicio.isoformat(), "timeZone": tz}
        evento["end"] = {"dateTime": fin.isoformat(), "timeZone": tz}
        evento["reminders"] = {"useDefault": False, "overrides": [{"method": "popup", "minutes": 10}]}
    else:
        evento["start"] = {"date": fecha.isoformat()}
        evento["end"] = {"date": (fecha + datetime.timedelta(days=1)).isoformat()}
        evento["reminders"] = {"useDefault": False, "overrides": [{"method": "popup", "minutes": 10 * 60}]}

    try:
        cal.events().insert(calendarId="primary", body=evento).execute()
        cuando = _fecha_hablada(fecha) + (f" a las {_hora_hablada(hora)}" if hora else "")
        hablar(f"Hecho, señor. Quedó guardado en su agenda para el {cuando}.")
    except Exception as e:
        print(f"[ERROR DE CALENDARIO]: {e}")
        hablar("Tuve un fallo al sincronizar con Google Calendar.")


def _consultar(p, hablar, ctx):
    desde = _fecha(a_texto(p.get("fecha"))) or datetime.date.today()
    hasta = _fecha(a_texto(p.get("fecha_fin"))) or desde
    if hasta < desde:
        desde, hasta = hasta, desde
    cal = modulo_google.servicio("calendar", "v3", hablar, interactivo=not ctx.get("sin_autorizar"))
    if not cal:
        return
    try:
        res = cal.events().list(
            calendarId="primary", singleEvents=True, orderBy="startTime", maxResults=10,
            timeMin=_rfc3339(desde, datetime.time.min),
            timeMax=_rfc3339(hasta + datetime.timedelta(days=1), datetime.time.min)).execute()
    except Exception as e:
        print(f"[ERROR DE CALENDARIO]: {e}")
        hablar("No pude leer su agenda, señor.")
        return

    eventos = res.get("items", [])
    rango = _fecha_hablada(desde) if desde == hasta else f"del {_fecha_hablada(desde)} al {_fecha_hablada(hasta)}"
    if not eventos:
        hablar(f"No tiene nada agendado {rango}, señor.")
        return
    hablar(f"Tiene {len(eventos)} {'evento' if len(eventos) == 1 else 'eventos'} {rango}, señor.")
    for ev in eventos:
        f, h = _inicio_de_evento(ev)
        titulo = ev.get("summary", "Sin título")
        if desde == hasta:
            hablar(f"A las {_hora_hablada(h)}: {titulo}." if h else f"Todo el día: {titulo}.")
        else:
            hablar(f"El {_fecha_hablada(f)}" + (f" a las {_hora_hablada(h)}" if h else "") + f": {titulo}.")


def _borrar(p, hablar, ctx):
    titulo = a_texto(p.get("titulo"))
    if not titulo:
        hablar("¿Qué evento desea que elimine, señor?")
        return
    fecha = _fecha(a_texto(p.get("fecha")))
    desde = fecha or datetime.date.today()
    hasta = (fecha or desde + datetime.timedelta(days=365)) + datetime.timedelta(days=1)
    cal = modulo_google.servicio("calendar", "v3", hablar)
    if not cal:
        return
    try:
        res = cal.events().list(
            calendarId="primary", singleEvents=True, orderBy="startTime", q=titulo, maxResults=5,
            timeMin=_rfc3339(desde, datetime.time.min), timeMax=_rfc3339(hasta, datetime.time.min)).execute()
        eventos = res.get("items", [])
        if not eventos:
            hablar(f"No encontré ningún evento llamado {titulo}, señor.")
            return
        if len(eventos) > 1:
            nombres = ", ".join(f"{e.get('summary', 'sin título')} del {_fecha_hablada(_inicio_de_evento(e)[0])}"
                                for e in eventos[:3])
            hablar(f"Encontré varios eventos parecidos: {nombres}. Dígame la fecha del que quiere eliminar, señor.")
            return
        cal.events().delete(calendarId="primary", eventId=eventos[0]["id"]).execute()
        hablar(f"Eliminé {eventos[0].get('summary', titulo)} de su agenda, señor.")
    except Exception as e:
        print(f"[ERROR DE CALENDARIO]: {e}")
        hablar("Tuve un fallo al borrar el evento, señor.")


def _dias_hasta(p, hablar, ctx):
    fecha = _fecha(a_texto(p.get("fecha")))
    if not fecha:
        hablar("No logré entender la fecha, señor.")
        return
    nombre = a_texto(p.get("nombre"))
    dias = (fecha - datetime.date.today()).days
    ref = f"para {nombre}" if nombre else "para esa fecha"
    if dias > 0:
        hablar(f"Faltan {dias} {'día' if dias == 1 else 'días'} {ref}, señor.")
    elif dias == 0:
        hablar("Esa fecha es hoy, señor.")
    else:
        hablar(f"Esa fecha ya pasó hace {abs(dias)} {'día' if abs(dias) == 1 else 'días'}, señor.")


HABILIDADES = {
    "calendario_crear": {
        "desc": ("Guarda un recordatorio o evento en Google Calendar en una fecha (y hora opcional). Para 'recuérdame el viernes...', "
                 "'agenda una cita...', 'apunta la fecha'. Para avisos en minutos/horas usa temporizador_crear."),
        "params": {"titulo": "nombre del evento", "fecha": "YYYY-MM-DD", "hora": "(opcional) HH:MM en 24h; vacío = todo el día"},
        "fn": _crear},
    "calendario_consultar": {
        "desc": "Dice qué hay agendado en un día o rango ('qué tengo mañana', 'mi agenda de la semana').",
        "params": {"fecha": "YYYY-MM-DD (inicio)", "fecha_fin": "(opcional) YYYY-MM-DD"}, "fn": _consultar},
    "calendario_borrar": {
        "desc": "Elimina un evento de Google Calendar por su nombre.",
        "params": {"titulo": "nombre del evento", "fecha": "(opcional) YYYY-MM-DD"}, "fn": _borrar},
    "dias_hasta": {
        "desc": "Dice cuántos días faltan para una fecha o fiesta (Navidad, un cumpleaños...). No usa el calendario.",
        "params": {"fecha": "YYYY-MM-DD (la próxima vez que ocurra)", "nombre": "(opcional) cómo se llama la fecha"},
        "fn": _dias_hasta},
}
