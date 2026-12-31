# -*- coding: utf-8 -*-
"""Productividad: Gmail (abrir y leer no leídos) y portapapeles.

Corrección: la detección anterior usaba `"ir" in comando` como verbo, y "ir" está dentro
de palabras como "mira" o "revisar", así que "mira mis correos" abría Gmail en el navegador
en vez de leerlos. Ahora el cerebro decide entre correo_abrir y correo_resumen.
"""
import webbrowser

import modulo_google
from sora_comun import a_int

try:
    import pyperclip
    PYPERCLIP_DISPONIBLE = True
except ImportError:
    PYPERCLIP_DISPONIBLE = False


def _correo_abrir(p, hablar, ctx):
    hablar("Abriendo su bandeja de Gmail en el navegador, señor.")
    webbrowser.open("https://mail.google.com")


def _correo_resumen(p, hablar, ctx):
    cantidad = max(1, min(a_int(p.get("cantidad"), 5), 10))
    hablar("Revisando su bandeja a través de la red de Google. Un momento, señor...")
    gmail = modulo_google.servicio("gmail", "v1", hablar, interactivo=not ctx.get("sin_autorizar"))
    if not gmail:
        return
    try:
        resultado = gmail.users().messages().list(userId="me", q="is:unread in:inbox", maxResults=cantidad).execute()
        mensajes = resultado.get("messages", [])
        if not mensajes:
            hablar("Bandeja limpia, señor. No tiene correos nuevos sin leer.")
            return
        total = resultado.get("resultSizeEstimate", len(mensajes))
        hablar(f"Tiene aproximadamente {total} correos sin leer, señor. Le comento los últimos {len(mensajes)}:")
        for msg in mensajes:
            datos = gmail.users().messages().get(userId="me", id=msg["id"], format="metadata",
                                                 metadataHeaders=["Subject", "From"]).execute()
            asunto, remitente = "Sin asunto", "Desconocido"
            for h in datos.get("payload", {}).get("headers", []):
                if h["name"] == "Subject":
                    asunto = h["value"]
                elif h["name"] == "From":
                    remitente = h["value"]
            hablar(f"De {remitente.split('<')[0].strip().replace(chr(34), '') or remitente}: {asunto}")
    except Exception as e:
        print(f"[Error API Gmail]: {e}")
        hablar("Tuve un problema de conexión al leer los correos mediante la API, señor.")


def _leer_portapapeles(p, hablar, ctx):
    if not PYPERCLIP_DISPONIBLE:
        hablar("Señor, me falta la librería pyperclip para leer su portapapeles.")
        return
    try:
        texto = pyperclip.paste()   # en Wayland usa wl-clipboard
    except Exception as e:
        print(f"[Portapapeles]: {e}")
        hablar("No pude acceder al portapapeles, señor. Verifique que wl-clipboard esté instalado.")
        return
    if texto and texto.strip():
        if len(texto) > 700:
            if ctx.get("mostrar"):
                ctx["mostrar"](texto)
            hablar("El texto es largo, señor; le leo el principio y dejé todo en el chat: " + texto[:600])
        else:
            hablar(f"Esto es lo que tiene en el portapapeles, señor: {texto}")
    else:
        hablar("El portapapeles está vacío, señor.")


HABILIDADES = {
    "correo_abrir": {"desc": "Abre Gmail en el navegador.", "fn": _correo_abrir},
    "correo_resumen": {
        "desc": "Lee en voz alta los correos sin leer de Gmail (remitente y asunto). Para '¿tengo correos?', 'revisa mi correo'.",
        "params": {"cantidad": "(opcional) cuántos leer, por defecto 5"}, "fn": _correo_resumen},
    "leer_portapapeles": {"desc": "Lee en voz alta lo que el señor tiene copiado en el portapapeles.",
                          "fn": _leer_portapapeles},
}


def _correo_leer(p, hablar, ctx):
    import base64
    import email
    from email.policy import default
    from modulo_agente import activo
    if not activo("CORREO"):
        hablar("La lectura de mensajes está desactivada.")
        return False
    numero = max(1, min(10, a_int(p.get("numero"), 1)))
    gmail = modulo_google.servicio("gmail", "v1", hablar)
    if not gmail:
        return False
    try:
        api = gmail.users().messages()
        mensajes = api.list(userId="me", q="is:unread in:inbox", maxResults=numero).execute().get("messages", [])
        if len(mensajes) < numero:
            hablar("No hay un correo sin leer en esa posición.")
            return False
        datos = api.get(userId="me", id=mensajes[numero-1]["id"], format="raw").execute()
        mensaje = email.message_from_bytes(base64.urlsafe_b64decode(datos["raw"]), policy=default)
        cuerpo = mensaje.get_body(preferencelist=("plain",))
        texto = cuerpo.get_content().strip() if cuerpo else "Sin versión de texto plano."
        resumen = f"De {mensaje.get('From', 'desconocido')}. Asunto {mensaje.get('Subject', 'sin asunto')}. "
        if ctx.get("mostrar"):
            ctx["mostrar"](resumen + texto[:6000])
        hablar(resumen + texto[:650])
        return True
    except Exception:
        hablar("No pude leer ese mensaje.")
        return False


def _mensaje(p):
    from email.message import EmailMessage
    from email.headerregistry import Address
    import re
    destinatario = str(p.get("para") or "").strip()
    asunto = str(p.get("asunto") or "").strip()
    cuerpo = str(p.get("cuerpo") or "").strip()
    if not asunto or not cuerpo or not re.fullmatch(r"[^\s,;<>@]+@[^\s,;<>@]+\.[^\s,;<>@]+", destinatario):
        raise ValueError
    correo = EmailMessage()
    correo["To"] = Address(addr_spec=destinatario)
    correo["Subject"] = asunto
    correo.set_content(cuerpo)
    return correo


def _borrador(p, hablar, ctx):
    from modulo_agente import activo
    from modulo_creativo import _destino, guardar_copia
    if not activo("CORREO"):
        hablar("Los borradores están desactivados.")
        return False
    try:
        correo = _mensaje(p)
        destino, error = _destino("documento", "borrador", "eml", {}, "borrador")
        if error:
            raise OSError
        copia = guardar_copia(destino, correo.as_bytes())
        if ctx.get("mostrar"):
            ctx["mostrar"](f"Para {correo['To']}\nAsunto {correo['Subject']}\n\n{correo.get_content()}")
        hablar(f"Guardé un borrador local en {copia}. No se ha enviado.")
        return True
    except (ValueError, OSError, TypeError):
        hablar("Necesito un destinatario válido, un asunto, el cuerpo y una carpeta disponible.")
        return False


HABILIDADES.update({
    "correo_leer": {"desc":"Leer el texto del correo sin leer número N, sin abrir adjuntos.",
                    "params":{"numero":"posición 1 a 10"}, "fn":_correo_leer},
    "correo_borrador": {"desc":"Redactar correo como borrador local .eml sin enviar. Pregunta si falta el destinatario.",
                        "params":{"para":"dirección exacta", "asunto":"asunto", "cuerpo":"mensaje redactado"},
                        "fn":_borrador},
})
