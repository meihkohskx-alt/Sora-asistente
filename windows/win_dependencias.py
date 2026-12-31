"""Catálogo cerrado de herramientas de Windows y ubicaciones de instalación."""
import os
from pathlib import Path
import shutil
import subprocess

BASE = Path(__file__).resolve().parent
RAIZ = BASE / ".integraciones"

# Título, estimación en MiB, identificador de WinGet, programas que necesita Sora.
PROGRAMAS = {
    "node": ("Node.js LTS y npm · visor y MCP", 130, "OpenJS.NodeJS.LTS", ("node", "npm.cmd")),
    "git": ("Git · proyectos y llamadas de Discord", 350, "Git.Git", ("git",)),
    "ffmpeg": ("FFmpeg · voz, labios y vídeo", 400, "Gyan.FFmpeg", ("ffmpeg", "ffprobe")),
    "espeak": ("eSpeak NG · voz de respaldo", 40, "eSpeak-NG.eSpeak-NG", ("espeak-ng",)),
    "mpv": ("mpv · reproducción de música", 150, "shinchiro.mpv", ("mpv",)),
    "office": ("LibreOffice · conversión de documentos", 1500, "TheDocumentFoundation.LibreOffice", ("soffice",)),
    "pandoc": ("Pandoc · documentos y libros", 240, "JohnMacFarlane.Pandoc", ("pandoc",)),
    "poppler": ("Poppler · páginas PDF", 180, "oschwartz10612.Poppler", ("pdftoppm", "pdfinfo")),
    "ocr": ("Tesseract · OCR en español", 160, "UB-Mannheim.TesseractOCR", ("tesseract",)),
    "kde": ("KDE Connect · teléfono", 350, "KDE.KDEConnect", ("kdeconnect-cli",)),
    "localsend": ("LocalSend · envío en red local", 100, "LocalSend.LocalSend", ("localsend",)),
    "duplicados": ("Czkawka CLI · archivos duplicados", 75, "qarmin.czkawka.cli", ("czkawka_cli",)),
    "rgb": ("OpenRGB · luces de dispositivos", 180, "OpenRGB.OpenRGB", ("openrgb",)),
    "obs": ("OBS Studio · grabación", 600, "OBSProject.OBSStudio", ("obs64",)),
    "blender_app": ("Blender · aplicación 3D", 2000, "BlenderFoundation.Blender", ("blender",)),
    "krita": ("Krita · editor de imágenes", 750, "KDE.Krita", ("krita",)),
}
ARCHIVOS = {
    "stockfish": ("official-stockfish/Stockfish/releases/download/sf_19/stockfish-windows-x86-64-universal.zip",
                  "3c8bf1f9ea66a09350a40df4f632288285ac206d99f33ab5842c408fc30b48a7",
                  ("stockfish-windows-x86-64-universal.exe",)),
    "activitywatch": ("ActivityWatch/activitywatch/releases/download/v0.14.5/activitywatch-v0.14.5-windows-x86_64.zip",
                      "9c8d52034f44afdc896e610244becc4550295c299d7cadf46d24a9d1766a4ed1",
                      ("aw-server.exe", "aw-watcher-window.exe")),
    "screenpipe": ("screenpipe/screenpipe/releases/download/cli-latest/screenpipe-0.4.63-x86_64-pc-windows-msvc.zip",
                   "b4db1e163a8f8ef6e81532d0843489f6235565fc9e256e8b7a99d8916eb7bad8",
                   ("screenpipe.exe",)),
}


def ubicaciones():
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if not os.getenv(variable):
            continue
        raiz = Path(os.environ[variable])
        for ruta in ("nodejs", "Git/cmd", "eSpeak NG", "LibreOffice/program", "Pandoc",
                     "Tesseract-OCR", "KDE Connect/bin", "KDE Connect", "LocalSend",
                     "Programs/LocalSend", "Programs/Git/cmd", "OpenRGB", "obs-studio/bin/64bit",
                     "Krita (x64)/bin", "Microsoft/WinGet/Links", "Microsoft/WindowsApps"):
            yield raiz/ruta
        yield from (raiz/"Blender Foundation").glob("Blender *")
    yield RAIZ/"rembg/Scripts"


def preparar_rutas():
    """Complementa el PATH del proceso, también tras instalar sin reiniciar Windows."""
    rutas = list(ubicaciones())
    if os.name == "nt":
        import winreg
        for hive, clave in ((winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment"),
                            (winreg.HKEY_CURRENT_USER, "Environment")):
            try:
                with winreg.OpenKey(hive, clave) as key:
                    valor = winreg.QueryValueEx(key, "Path")[0]
                rutas.extend(Path(r) for r in os.path.expandvars(valor).split(os.pathsep) if r)
            except OSError:
                pass
    partes = os.environ.get("PATH", "").split(os.pathsep)
    partes.extend(str(r) for r in rutas if r.is_absolute() and r.is_dir())
    os.environ["PATH"] = os.pathsep.join(dict.fromkeys(partes))


def portatil(carpeta, nombre):
    nombres = (nombre, "aw-server-rust.exe") if nombre == "aw-server.exe" else (nombre,)
    for candidato in nombres:
        for archivo in carpeta.rglob(candidato):
            if archivo.is_file() and not archivo.is_symlink() and archivo.resolve().is_relative_to(carpeta.resolve()):
                return str(archivo)


def ejecutable(clave, nombre, raiz=RAIZ):
    return portatil(raiz/clave, nombre) or shutil.which(nombre)


def disponible(clave):
    return all(shutil.which(n) for n in PROGRAMAS[clave][3])


def instalar_programa(clave, ejecutar, avisar):
    titulo, _, paquete, _ = PROGRAMAS[clave]
    if disponible(clave):
        return
    winget = shutil.which("winget.exe")
    if not winget:
        raise ValueError("Falta WinGet. Abre Instalador de aplicación desde Descargas.")
    avisar("WinGet · " + titulo)
    try:
        ejecutar(winget, "install", "--id", paquete, "--exact", "--source", "winget",
                 "--accept-source-agreements", "--accept-package-agreements", "--disable-interactivity")
    except subprocess.CalledProcessError as error:
        preparar_rutas()
        if not disponible(clave):
            raise ValueError(f"WinGet no completó {paquete} (código {error.returncode}).") from error
    preparar_rutas()
    if not disponible(clave):
        raise ValueError(f"No encuentro {paquete}. Reinicia Sora y comprueba el PATH.")
