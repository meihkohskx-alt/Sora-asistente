"""Control de iluminación del teclado OMEN y dispositivos OpenRGB."""
from pathlib import Path
import re
import os
import subprocess

from sora_comun import entorno_limpio

ZONAS = Path("/sys/devices/platform/omen-rgb-keyboard/rgb_zones")
MODELO = Path("/sys/class/dmi/id/product_name")


class ErrorLuces(Exception):
    pass


def es_omen():
    try:
        return "OMEN" in MODELO.read_text().upper()
    except OSError:
        return False


def openrgb(*args):
    try:
        proceso = subprocess.run(["openrgb", *args], capture_output=True, text=True,
                                 timeout=20, env=entorno_limpio())
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ErrorLuces("No pude ejecutar OpenRGB. Revisa su instalación y conexión.") from error
    if proceso.returncode or re.search(r"error|failed|permission denied|no devices", proceso.stderr, re.I):
        raise ErrorLuces("OpenRGB falló. Revisa el acceso a los dispositivos RGB.")
    return proceso.stdout


def leer(nombre):
    return (ZONAS / nombre).read_text().strip()


def escribir(nombre, valor):
    archivo = ZONAS / nombre
    if not archivo.is_file():
        raise ErrorLuces("El controlador OMEN no ofrece el ajuste " + nombre + ".")
    archivo.write_text(valor + "\n")


def activar_controlador():
    """Cambio de sesión solo para el kernel y placa comprobados en este equipo."""
    if ZONAS.is_dir():
        return "El controlador OMEN ya está activo."
    placa = MODELO.with_name("board_name")
    if not placa.exists() or placa.read_text().strip() != "88FF" or os.uname().release != "7.4.0-3-cachyos":
        raise ErrorLuces("Hace falta validar el controlador para este kernel y equipo.")
    referencia = Path("/sys/module/hp_wmi/refcnt")
    if not referencia.exists() or referencia.read_text().strip() != "0":
        raise ErrorLuces("No puedo cambiar el controlador HP en este momento.")
    clave = os.getenv("SORA_SUDO_PASSWORD")
    if not clave:
        raise ErrorLuces("La activación de OMEN requiere autorización de administrador.")

    def admin(*args):
        subprocess.run(["/usr/bin/sudo", "-S", "-p", "", *args], input=clave + "\n",
                       text=True, check=True, env=entorno_limpio(), capture_output=True)

    admin("/usr/bin/rmmod", "hp_wmi")
    try:
        admin("/usr/bin/modprobe", "omen_rgb_keyboard", "lighting_on_boot=0")
        zonas = [ZONAS / f"zone{i:02}" for i in range(4)]
        if not all(re.fullmatch("#[0-9a-fA-F]{6}", z.read_text().strip()) for z in zonas):
            raise ErrorLuces("No se pudieron verificar las zonas de color.")
        admin("/usr/bin/chown", str(os.getuid()), *zonas, ZONAS/"brightness",
              ZONAS/"lighting", ZONAS/"animation_mode")
    except Exception:
        try:
            if Path("/sys/module/omen_rgb_keyboard").exists():
                admin("/usr/bin/rmmod", "omen_rgb_keyboard")
        finally:
            admin("/usr/bin/modprobe", "hp_wmi")
        raise
    return teclado(["encender"])


def teclado(colores):
    if colores == ["activar"]:
        return activar_controlador()
    if not ZONAS.is_dir():
        raise ErrorLuces("El teclado integrado no tiene activo el controlador omen_rgb_keyboard. "
                         "Puedes pedirme activar el controlador OMEN para esta sesión.")
    try:
        interruptor = (ZONAS / "lighting").is_file()
        if colores == ["estado"]:
            estado = "apagado" if interruptor and leer("lighting") == "0" else "activo"
            return f"OMEN {estado} en modo {leer('animation_mode')}, brillo {leer('brightness')}."
        if colores == ["apagar"]:
            if interruptor:
                escribir("lighting", "0")
                if leer("lighting") != "0":
                    raise ErrorLuces("El controlador no confirmó el apagado.")
                return "Iluminación del teclado apagada."
            escribir("brightness", "0")
            if leer("brightness") != "0":
                raise ErrorLuces("El controlador no confirmó el apagado.")
            return "El controlador OMEN indica brillo cero."
        if interruptor and leer("lighting") == "0":
            escribir("lighting", "1")
        if int(leer("brightness")) == 0:
            escribir("brightness", "100")
        if interruptor and leer("lighting") != "1":
            raise ErrorLuces("El interruptor de iluminación sigue apagado.")
        if colores == ["encender"]:
            return "Iluminación del teclado encendida."
        modo = "rainbow" if colores == ["rainbow"] else "static"
        zonas = [f"zone{i:02}" for i in range(4)]
        if modo == "static" and not all((ZONAS / z).is_file() for z in zonas):
            raise ErrorLuces("No detecté cuatro zonas de color en el teclado OMEN.")
        escribir("animation_mode", modo)
        if modo == "static":
            reparto = [colores[0]] * 2 + [colores[-1]] * 2
            for zona, color in zip(zonas, reparto):
                escribir(zona, color)
            brillo = int(leer("brightness"))
            for zona, color in zip(zonas, reparto):
                esperado = "".join(f"{int(color[i:i+2], 16)*brillo//100:02X}" for i in (0, 2, 4))
                if leer(zona).upper().removeprefix("#").removeprefix("0X") != esperado:
                    raise ErrorLuces("El controlador no confirmó los colores de las cuatro zonas.")
        if int(leer("brightness")) <= 0 or modo not in leer("animation_mode").lower():
            raise ErrorLuces("No pude verificar el modo y el brillo del teclado.")
        return "El controlador OMEN confirmó el ajuste de iluminación."
    except PermissionError as error:
        raise ErrorLuces("Faltan permisos para controlar las luces del teclado OMEN.") from error
    except (OSError, ValueError) as error:
        raise ErrorLuces("No pude comprobar el estado del controlador OMEN.") from error


def aplicar(valor, destino="auto"):
    colores = valor.split()
    if not 1 <= len(colores) <= 2 or not all(re.fullmatch("#?[a-fA-F0-9]{6}", c) for c in colores):
        raise ErrorLuces("Indica uno o dos colores hexadecimales de seis cifras.")
    colores = [c.lstrip("#").upper() for c in colores]
    if destino == "integrado" or (destino == "auto" and (ZONAS.is_dir() or es_omen())):
        return teclado(colores)
    dispositivos = re.findall(r"^\s*\d+:\s*(\S[^\n]*)", openrgb("--list-devices"), re.M)
    if not dispositivos:
        raise ErrorLuces("OpenRGB no detectó dispositivos RGB. No cambié ninguna luz.")
    if len(colores) > 1:
        raise ErrorLuces("Solo tengo control de dos mitades para teclados OMEN de cuatro zonas.")
    openrgb("--color", colores[0])
    return "Envié el color a OpenRGB. No puedo verificar físicamente las luces."
