"""Control de iluminación del teclado OMEN y dispositivos OpenRGB."""
from pathlib import Path
import re
import os
import subprocess

from sora_comun import entorno_limpio

class ErrorLuces(Exception):
    pass


def openrgb(*args):
    try:
        proceso = subprocess.run(["openrgb", *args], capture_output=True, text=True,
                                 timeout=20, env=entorno_limpio())
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ErrorLuces("No pude ejecutar OpenRGB. Revisa su instalación y conexión.") from error
    if proceso.returncode or re.search(r"error|failed|permission denied|no devices", proceso.stderr, re.I):
        raise ErrorLuces("OpenRGB falló. Revisa el acceso a los dispositivos RGB.")
    return proceso.stdout


def teclado(colores):
    raise ErrorLuces("El controlador integrado OMEN requiere Linux. Usa OpenRGB en Windows.")


def aplicar(valor, destino="auto"):
    colores = valor.split()
    if not 1 <= len(colores) <= 2 or not all(re.fullmatch("#?[a-fA-F0-9]{6}", c) for c in colores):
        raise ErrorLuces("Indica uno o dos colores hexadecimales de seis cifras.")
    colores = [c.lstrip("#").upper() for c in colores]
    if destino == "integrado":
        return teclado(colores)
    dispositivos = re.findall(r"^\s*\d+:\s*(\S[^\n]*)", openrgb("--list-devices"), re.M)
    if not dispositivos:
        raise ErrorLuces("OpenRGB no detectó dispositivos RGB. No cambié ninguna luz.")
    if len(colores) > 1:
        raise ErrorLuces("Solo tengo control de dos mitades para teclados OMEN de cuatro zonas.")
    openrgb("--color", colores[0])
    return "Envié el color a OpenRGB. No puedo verificar físicamente las luces."
