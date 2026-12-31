# -*- coding: utf-8 -*-
"""Entorno: dónde está corriendo Sora (Linux, CachyOS, Hyprland, Caelestia...) y qué reglas debe seguir el código.

sora_entorno.json (junto a sora.py) tiene dos mitades:
  * Lo que usted escribe y puede editar a mano: "sistema", "equipo", "reglas_para_codigo", "notas_del_usuario".
  * "detectado": lo mide Sora en cada arranque (versión de Python, kernel, sesión Wayland, qué programas
    están instalados...). Se reescribe solo; no hace falta tocarlo.
Sora lo lee para (1) saber en qué sistema está al hablar y (2) pasarle al modelo que escribe código las reglas
del equipo, de modo que el programa salga ya compatible con este Linux y no con Windows.
"""
import json
import os
import platform
import shutil
import subprocess
import sys
import threading

from sora_comun import a_texto, ruta, hyprctl

ARCHIVO = ruta("sora_entorno.json")
_lock = threading.Lock()
_cache = None

BASE = {
    "version": 1,
    "_nota": ("Edite 'sistema', 'equipo', 'reglas_para_codigo' y 'notas_del_usuario' cuando quiera. "
              "'detectado' lo reescribe Sora sola en cada arranque."),
    "sistema": {},
    "equipo": {},
    "reglas_para_codigo": [
        "El programa se ejecutará en Linux: nada de rutas de Windows, "
        "ni os.startfile, msvcrt, winsound, ni comandos de cmd/PowerShell.",
        "Usa pathlib u os.path.join; rutas relativas al propio archivo (Path(__file__).parent) o a la carpeta "
        "personal (Path.home()). Nunca rutas fijas como C:\\ o /home/otro_usuario.",
        "Python va por PEP 668 (entorno administrado por el sistema): jamás sugieras 'pip install' global. "
        "Las dependencias externas van a un .venv del proyecto (o a un paquete del sistema).",
        "No uses módulos retirados de Python moderno (distutils, imp, asyncore, asynchat, smtpd, cgi, telnetlib, pipes).",
        "Prefiere la biblioteca estándar. Si hace falta una librería externa, que sea real, conocida y estable "
        "(pygame, numpy, requests, pillow...) e impórtala al inicio del archivo.",
        "Ventanas gráficas: pygame o tkinter si están disponibles. pyautogui y las APIs de X11 puro no "
        "sirven en Wayland; comprueba si hay ydotool o wtype antes de usarlos.",
        "HTML/JS: un solo archivo autocontenido (CSS y JavaScript dentro), sin CDN ni recursos remotos salvo que se "
        "pida, y que funcione al abrirlo directamente (file://). Evita eval() con texto del usuario.",
        "Scripts de terminal: bash con '#!/usr/bin/env bash' salvo que se pida fish.",
    ],
    "notas_del_usuario": [],
}

_HERRAMIENTAS = ["apt", "dnf", "zypper", "pacman", "yay", "paru", "flatpak", "git", "python3", "pip", "uv", "node", "npm", "gcc", "make",
                 "cmake", "cargo", "go", "ydotool", "wtype", "grim", "slurp", "wl-copy", "dolphin", "brave",
                 "brave-browser", "firefox", "chromium", "kitty", "mpv", "yt-dlp", "ffmpeg", "sudo"]


def _ejecutar(argv, timeout=3):
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=timeout)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def _os_release():
    datos = {}
    try:
        with open("/etc/os-release", "r", encoding="utf-8") as f:
            for linea in f:
                if "=" in linea:
                    k, v = linea.rstrip("\n").split("=", 1)
                    datos[k] = v.strip('"')
    except OSError:
        pass
    return datos


def _detectar():
    osr = _os_release()
    hypr = ""
    r = hyprctl("version", "-j")
    if r and r.returncode == 0 and r.stdout.strip():
        try:
            d = json.loads(r.stdout)
            hypr = str(d.get("tag") or d.get("version") or "")
        except ValueError:
            pass
    py3 = shutil.which("python3")
    return {
        "distribucion": osr.get("PRETTY_NAME") or osr.get("NAME") or platform.system(),
        "kernel": platform.release(),
        "arquitectura": platform.machine(),
        "sesion": os.environ.get("XDG_SESSION_TYPE", ""),
        "escritorio": os.environ.get("XDG_CURRENT_DESKTOP", ""),
        "hyprland": hypr,
        "shell_en_uso": os.path.basename(os.environ.get("SHELL", "")),
        "python_de_sora": sys.version.split()[0],
        "python_del_sistema": (_ejecutar([py3, "--version"]).replace("Python ", "") if py3 else ""),
        "navegador_predeterminado": _ejecutar(["xdg-settings", "get", "default-web-browser"]) if shutil.which("xdg-settings") else "",
        "gestor_archivos_predeterminado": (_ejecutar(["xdg-mime", "query", "default", "inode/directory"])
                                           if shutil.which("xdg-mime") else ""),
        "herramientas": {h: bool(shutil.which(h)) for h in _HERRAMIENTAS},
    }


def _completar(destino, base):
    """Añade a `destino` lo que le falte de `base` sin tocar lo que ya escribió el usuario."""
    for k, v in base.items():
        if k not in destino:
            destino[k] = json.loads(json.dumps(v))
        elif isinstance(v, dict) and isinstance(destino[k], dict):
            _completar(destino[k], v)


def refrescar():
    """Relee el JSON, vuelve a medir el sistema y lo guarda. Devuelve el diccionario completo."""
    global _cache
    with _lock:
        datos = {}
        try:
            with open(ARCHIVO, "r", encoding="utf-8") as f:
                leido = json.load(f)
            if isinstance(leido, dict):
                datos = leido
        except (OSError, ValueError):
            pass
        _completar(datos, BASE)
        datos["detectado"] = _detectar()
        try:
            tmp = ARCHIVO + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(datos, f, ensure_ascii=False, indent=2)
            os.replace(tmp, ARCHIVO)
        except OSError as e:
            print(f"[Entorno] No pude guardar sora_entorno.json: {e}")
        # Completar en memoria después de guardar para no fijar la sesión actual.
        det = datos["detectado"]
        gestores = [h for h in ("pacman", "yay", "paru", "flatpak", "apt", "dnf", "zypper")
                    if det["herramientas"].get(h)]
        _completar(datos, {"sistema": {
            "so": platform.system(),
            "distribucion": det["distribucion"],
            "escritorio": det["escritorio"] or ("Hyprland" if det["hyprland"] else "desconocido"),
            "servidor_grafico": det["sesion"] or "desconocido",
            "shell_usuario": det["shell_en_uso"] or "desconocido",
            "gestores_de_paquetes": ", ".join(gestores) or "sin detectar",
            "navegador": det["navegador_predeterminado"],
            "gestor_archivos": det["gestor_archivos_predeterminado"],
        }})
        _cache = datos
        return datos


def cargar():
    return _cache if _cache is not None else refrescar()


def _herramientas_presentes(d):
    return ", ".join(sorted(k for k, v in (d.get("detectado", {}).get("herramientas") or {}).items() if v))


def texto_codigo():
    """Bloque para el modelo que escribe código: dónde se va a ejecutar y qué reglas seguir."""
    d = cargar()
    s, e, det = d.get("sistema", {}), d.get("equipo", {}), d.get("detectado", {})
    lineas = ["ENTORNO DEL SEÑOR (el programa tiene que funcionar AQUÍ):",
              f"- Sistema: {s.get('so', 'Linux')}, {s.get('distribucion', '')}; escritorio {s.get('escritorio', '')}; "
              f"{s.get('servidor_grafico', '')}.",
              f"- Python del sistema: {det.get('python_del_sistema') or '3.x'} (sesión detectada: "
              f"{det.get('sesion') or 'desconocida'}).",
              f"- Paquetes: {s.get('gestores_de_paquetes', '')}.",
              f"- Programas disponibles: {_herramientas_presentes(d)}."]
    if e:
        lineas.append("- Equipo: " + ", ".join(f"{k}: {v}" for k, v in e.items()))
    reglas = d.get("reglas_para_codigo") or []
    if reglas:
        lineas.append("Reglas obligatorias para el código:")
        lineas += [f"* {r}" for r in reglas]
    notas = [a_texto(n) for n in (d.get("notas_del_usuario") or []) if a_texto(n)]
    if notas:
        lineas.append("Notas del señor:")
        lineas += [f"* {n}" for n in notas]
    return "\n".join(lineas)


def texto_router():
    """Una línea de contexto para el cerebro de Sora."""
    d = cargar()
    s, det = d.get("sistema", {}), d.get("detectado", {})
    return (f"\n\nENTORNO: {s.get('so', 'Linux')} {s.get('distribucion', '')}, {s.get('escritorio', '')}, "
            f"{s.get('servidor_grafico', '')}, shell {s.get('shell_usuario', '')}. "
            f"Paquetes con {s.get('gestores_de_paquetes', 'sin detectar')}. "
            f"Python {det.get('python_del_sistema') or '3'}. "
            "Confirma las herramientas disponibles antes de recomendar comandos.")


def _entorno_info(p, hablar, ctx):
    d = refrescar()
    s, det = d.get("sistema", {}), d.get("detectado", {})
    if ctx.get("mostrar"):
        ctx["mostrar"]("Entorno que tengo anotado:\n" + json.dumps(
            {"sistema": s, "equipo": d.get("equipo"), "detectado": {k: v for k, v in det.items() if k != "herramientas"},
             "herramientas_instaladas": _herramientas_presentes(d)}, ensure_ascii=False, indent=2))
    hablar(f"Estoy en {s.get('so', 'Linux')}, {s.get('distribucion', '')}, con {s.get('escritorio', '')} sobre "
           f"{(s.get('servidor_grafico') or '').split('(')[0].strip()}, y el shell es {s.get('shell_usuario', '')}. "
           f"El Python del sistema es el {det.get('python_del_sistema') or 'desconocido'}. "
           "El detalle quedó en el chat y está guardado en sora_entorno.json.")


refrescar()

HABILIDADES = {
    "entorno_info": {
        "desc": ("Dice en qué sistema está Sora (Linux, CachyOS, Hyprland, Caelestia...), versión de Python y qué "
                 "herramientas hay instaladas; vuelve a medirlo. Para '¿dónde estás corriendo?', '¿qué sistema tengo?'."),
        "fn": _entorno_info},
}
