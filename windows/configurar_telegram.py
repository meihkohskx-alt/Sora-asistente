"""Vincula un bot dedicado de Telegram con la cuenta que abre el enlace local."""
import getpass
import os
from pathlib import Path
import re
import secrets
import sys
import time

import requests
from dotenv import dotenv_values, set_key

from modulo_telegram import Bot

ENV = Path(__file__).resolve().with_name(".env")


def propietario(mensaje, codigo):
    autor = mensaje.get("from", {})
    chat = mensaje.get("chat", {})
    if (chat.get("type") == "private" and not autor.get("is_bot")
            and autor.get("id") == chat.get("id") and not mensaje.get("forward_origin") and not mensaje.get("via_bot")
            and mensaje.get("text") == "/start " + codigo):
        return autor.get("id")


def vincular(token, avisar=None, confirmar=None, guardar=None):
    avisar = avisar or print
    confirmar = confirmar or input
    # Este cliente solo consulta la API. El ID definitivo lo proporciona Telegram.
    bot = Bot(token, "1")
    nombre = bot.api("getMe", {})["username"]
    if bot.api("getWebhookInfo", {}).get("url"):
        avisar("Este bot ya usa un webhook. Crea uno dedicado a Sora en @BotFather.")
        return
    codigo = secrets.token_urlsafe(24)
    avisar(f"En tu teléfono abre https://t.me/{nombre} y envía este mensaje en privado:")
    avisar("/start " + codigo)
    avisar(f"También puedes abrir https://t.me/{nombre}?start={codigo} y pulsar Iniciar.")
    avisar("El enlace vence en cinco minutos. No lo compartas.")
    limite = time.monotonic() + 300
    offset = 0
    while time.monotonic() < limite:
        eventos = bot.api("getUpdates", {"offset":offset, "timeout":10, "allowed_updates":'["message"]'})
        for evento in eventos:
            offset = evento["update_id"] + 1
            mensaje = evento.get("message", {})
            usuario = propietario(mensaje, codigo)
            if not usuario or time.monotonic() >= limite:
                continue
            alias = mensaje["from"].get("username") or "sin alias"
            avisar(f"Cuenta encontrada: @{alias} (ID {usuario})")
            if confirmar("¿Es tu cuenta? Escribe sí para vincularla: ").strip().lower() not in ("si", "sí"):
                avisar("Vinculación cancelada.")
                return
            if guardar:
                guardar(token, str(usuario))
                avisar("Telegram vinculado. Prueba /estado al iniciar Sora.")
                return
            ENV.touch(mode=0o600, exist_ok=True)
            ENV.chmod(0o600)
            for clave, valor in (("SORA_TELEGRAM_TOKEN", token), ("SORA_TELEGRAM_ID", str(usuario)),
                                 ("SORA_TELEGRAM", "1")):
                set_key(str(ENV), clave, valor, quote_mode="never")
            ENV.chmod(0o600)
            avisar("Telegram vinculado. Reinicia Sora y envía /estado en el chat del bot.")
            return
    avisar("El enlace caducó. Vuelve a ejecutar el asistente.")


def main():
    os.umask(0o077)
    if not sys.stdin.isatty():
        print("Ejecuta el asistente desde una terminal interactiva.")
        return
    if "--desactivar" in sys.argv:
        set_key(str(ENV), "SORA_TELEGRAM", "0", quote_mode="never")
        print("Reinicia Sora para desconectar Telegram.")
        return
    print("Usa un bot dedicado de https://t.me/BotFather. Cierra otras instancias del bot.")
    guardado = dotenv_values(ENV).get("SORA_TELEGRAM_TOKEN")
    token = getpass.getpass("Token del bot (oculto)" + (" o Enter para conservar el actual" if guardado else "") + ": ").strip() or guardado
    if not token or not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]{20,}", token):
        print("El formato del token no es válido.")
        return
    try:
        vincular(token)
    except requests.HTTPError as error:
        print("Telegram rechazó la solicitud. Código", error.response.status_code,
              "Revisa el token y que no haya otro bot consultando actualizaciones.")
    except (requests.RequestException, ValueError, KeyError, OSError) as error:
        print("No pude completar la vinculación.", type(error).__name__)


if __name__ == "__main__":
    main()
