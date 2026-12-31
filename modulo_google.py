# -*- coding: utf-8 -*-
"""Autenticación de Google compartida por Gmail y Calendar.

Antes el mismo bloque de OAuth estaba copiado en dos módulos y buscaba token.json /
credentials.json en el directorio ACTUAL (si Sora se lanzaba desde otra carpeta, no los
encontraba). Ahora se buscan junto a sora.py.
"""
import os
import tempfile
from pathlib import Path

from sora_comun import ruta

try:
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build
    GOOGLE_DISPONIBLE = True
except ImportError:
    GOOGLE_DISPONIBLE = False

SCOPES = [
    "https://www.googleapis.com/auth/gmail.modify",
    "https://www.googleapis.com/auth/calendar.events",
]
SCOPES_DRIVE = ["https://www.googleapis.com/auth/drive"]
TOKEN_DRIVE = Path(os.getenv("XDG_CONFIG_HOME") or Path.home()/".config")/"sora"/"drive.json"
TOKEN = ruta("token.json")
CREDENCIALES = ruta("credentials.json")


def guardar_privado(destino, contenido):
    destino = Path(destino)
    destino.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=destino.parent, encoding="utf-8", delete=False) as temp:
        try:
            temp.write(contenido)
            temp.close()
            os.replace(temp.name, destino)
        finally:
            Path(temp.name).unlink(missing_ok=True)


def autorizar(scopes):
    flujo = InstalledAppFlow.from_client_secrets_file(CREDENCIALES, scopes)
    return flujo.run_local_server(host="127.0.0.1", port=0, timeout_seconds=300,
        authorization_prompt_message="", prompt="consent", access_type="offline",
        success_message="Puedes volver a la terminal de Sora para comprobar el resultado.")


def obtener_credenciales(hablar, interactivo=True):
    """Devuelve credenciales válidas o None (ya avisó por voz del problema)."""
    if not GOOGLE_DISPONIBLE:
        hablar("Señor, me faltan las librerías de Google. Ejecute el instalador de nuevo para instalarlas.")
        return None

    creds = None
    if os.path.exists(TOKEN):
        try:
            creds = Credentials.from_authorized_user_file(TOKEN)
        except Exception as e:
            print(f"[Google] No pude leer token.json: {type(e).__name__}")

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
            except Exception as e:
                print(f"[Google] No pude refrescar el token: {type(e).__name__}")
                creds = None
        else:
            creds = None

        if creds is None:
            if not interactivo:
                hablar('Hace falta renovar el acceso a Google.')
                return None
            if not os.path.exists(CREDENCIALES):
                hablar("Señor, no encontré el archivo credentials.json junto a mi programa.")
                return None
            hablar("Necesito su autorización de Google. Por favor, revise su navegador.")
            try:
                creds = autorizar(SCOPES)
            except Exception as e:
                print(f"[Google] Autorización fallida: {type(e).__name__}")
                hablar("No logré completar la autorización de Google, señor.")
                return None

        try:
            guardar_privado(TOKEN, creds.to_json())
        except OSError as e:
            print(f"[Google] No pude guardar token.json: {type(e).__name__}")
    return creds


def servicio(nombre, version, hablar, interactivo=True):
    creds = obtener_credenciales(hablar, interactivo)
    if not creds:
        return None
    try:
        return build(nombre, version, credentials=creds, cache_discovery=False)
    except Exception as e:
        print(f"[Google] Error creando el servicio {nombre}: {type(e).__name__}")
        hablar("Tuve un problema al conectar con Google, señor.")
        return None
