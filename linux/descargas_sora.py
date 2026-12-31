"""Componentes locales opcionales. Sin claves, sin servicios y sin activar permisos."""
from pathlib import Path
from tempfile import TemporaryDirectory
import fcntl
import hashlib
import os
import platform
import shutil
import subprocess
import tarfile
import urllib.request
import zipfile

from sora_comun import entorno_limpio

BASE = Path(__file__).resolve().parent
RAIZ = BASE / ".integraciones"
PY = BASE / ".venv/bin/python"
# Estimaciones en MiB, incluidos entornos compartidos y espacio de descarga.
OPCIONES = {
    "voz": ("Vosk y Silero · detección local de voz", 220),
    "base": ("Whisper base · transcripción local", 900),
    "small": ("Whisper small · transcripción más precisa", 1100),
    "manga": ("Manga OCR · lectura de japonés", 2400),
    "argos": ("Argos · español ↔ inglés y japonés → inglés", 2600),
    "openani": ("OpenANI · movimiento del avatar", 2000),
    "stockfish": ("Stockfish 19 · análisis de ajedrez", 220),
    "activitywatch": ("ActivityWatch · historial de ventanas", 750),
    "screenpipe": ("Screenpipe · historial de pantalla", 200),
    "blender": ("Blender MCP · servidor local", 450),
    "mcp": ("MCP · hora y Playwright", 480),
    "dispositivos": ("Discord, notificaciones y domótica", 200),
    "llamadas": ("Discord · voz en llamadas", 800),
    "navegador": ("Chromium para automatización de páginas", 900),
}

ARCHIVOS = {
    "stockfish": ("official-stockfish/Stockfish/releases/download/sf_19/stockfish-linux-x86-64-universal.tar.gz",
                  "9defc0d4e55d49c65a6d042f3e571a39fcea499ade6dbe741b53b8c65e03611f",
                  ("stockfish-linux-x86-64-universal",)),
    "activitywatch": ("ActivityWatch/activitywatch/releases/download/v0.14.5/activitywatch-v0.14.5-linux-x86_64.zip",
                      "8144f70f7d6baa3c22b270c2ce71cc0dfca799e4500e11de6b9cd520700b74a8",
                      ("aw-server-rust/aw-server-rust", "aw-awatcher")),
    "screenpipe": ("screenpipe/screenpipe/releases/download/cli-latest/screenpipe-0.4.63-x86_64-unknown-linux-gnu.tar.gz",
                   "be5b4e1708a2be31d473b3f9668f3834124f350e31c5d3a43301850d4a800d6a",
                   ("bin/screenpipe","bin/tesseract")),
}
MODELOS = {
    "base": ("Systran/faster-whisper-base", "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"),
    "small": ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120"),
    "manga": ("kha-white/manga-ocr-base", "aa6573bd10b0d446cbf622e29c3e084914df9741"),
}
IA = {
    "base": ["faster-whisper==1.2.1","av==16.1.0"], "small": ["faster-whisper==1.2.1","av==16.1.0"],
    "manga": ["manga-ocr==0.1.16", "transformers==4.57.6", "torch==2.16.0+cpu"],
    "argos": ["argostranslate==1.11.0", "spacy==3.8.21", "torch==2.16.0+cpu"],
}
PAQUETES = {
    "stockfish": ["chess==2.1.0"],
    "dispositivos": ["apprise==2.4.0","pypresence==4.6.2","tinytuya==1.22.0","python-kasa==0.13.0"],
    "llamadas": ["-r", "requirements-llamada.txt"],
}


# Nombres fijos. La interfaz muestra la lista completa y requiere confirmación.
SISTEMA = {
    "Multimedia y escritorio": "grim slurp wl-clipboard playerctl brightnessctl ydotool mpv yt-dlp xdg-utils xdg-user-dirs hyprsunset espeak-ng ffmpeg libsecret git opus chromium".split(),
    "Documentos y OCR": "libreoffice-fresh pandoc-cli poppler tesseract tesseract-data-spa".split(),
    "Dispositivos y archivos": "kdeconnect openrgb localsend czkawka-cli".split(),
    "Estudio y vídeo": "blender krita obs-studio gpu-screen-recorder".split(),
}


def sistema(grupo):
    paquetes = SISTEMA[grupo]
    ejecutar("/usr/bin/pkexec", "/usr/bin/pacman", "-S", "--needed", "--noconfirm",
             *paquetes, env=entorno_limpio())


def detectado(clave):
    if clave in ARCHIVOS:
        return all((RAIZ/clave/f).is_file() for f in ARCHIVOS[clave][2])
    if clave in MODELOS:
        modelo, revision = MODELOS[clave]
        archivo = "pytorch_model.bin" if clave=="manga" else "model.bin"
        return (RAIZ/"ia/bin/python").is_file() and (RAIZ/"hf/hub"/("models--"+modelo.replace("/","--"))/"snapshots"/revision/archivo).is_file()
    if clave=="argos":
        carpeta = RAIZ/"data/argos-translate/packages"
        return (RAIZ/"ia/bin/python").is_file() and all(any(carpeta.glob("*"+par+"*/metadata.json")) for par in ("es_en","en_es","ja_en"))
    if clave=="voz":
        modelos = BASE/".venv/share/sora"
        return all((modelos/n).exists() for n in ("vosk-model-small-es-0.42","vosk-model-spk-0.4","silero_vad.onnx"))
    if clave=="openani":
        from modulo_openani import directorio, PESOS
        return all((directorio()/n).is_file() for n in ("venv/bin/python","openani_producer.py",*PESOS))
    if clave=="blender":
        return (RAIZ/"blender/bin/blender-mcp").is_file() or bool(shutil.which("blender-mcp"))
    if clave=="mcp":
        return (RAIZ/"mcp/bin/mcp-server-time").is_file() and (RAIZ/"node_modules/.bin/playwright-mcp").is_file()
    if clave=="navegador":
        cache = Path(os.getenv("XDG_CACHE_HOME") or Path.home()/".cache")/"ms-playwright"
        return any(cache.glob("chromium-*/chrome-linux*/chrome"))
    from importlib.metadata import version, PackageNotFoundError
    try:
        return all(version(k.split("==")[0]) for k in (PAQUETES[clave] if clave=="dispositivos" else ["discord-ext-voice-recv-dave","faster-whisper"]))
    except PackageNotFoundError:
        return False


def verificar(archivo, esperado):
    with archivo.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != esperado:
            raise ValueError("La descarga está incompleta o cambió su versión.")


def descargar(url, destino, esperado, avisar):
    with urllib.request.urlopen(url, timeout=60) as respuesta, destino.open("xb") as salida:
        total = int(respuesta.headers.get("Content-Length",0))
        while bloque := respuesta.read(1024*1024):
            salida.write(bloque)
            if salida.tell() > 512*1024**2:
                raise ValueError("El fichero supera el límite previsto.")
            if salida.tell() % (8*1024**2) == 0:
                avisar(f"{salida.tell()//1024**2} MiB" + (f" de {total//1024**2} MiB" if total else ""))
    verificar(destino, esperado)


def binario(clave, avisar):
    if platform.machine() != "x86_64":
        raise ValueError("Este binario requiere Linux x86_64.")
    url, suma, ejecutables = ARCHIVOS[clave]
    destino = RAIZ/clave
    if all((destino/x).is_file() and os.access(destino/x, os.X_OK) for x in ejecutables):
        return
    if destino.exists():
        raise ValueError("Hay una instalación parcial previa. Consérvala aparte antes de reintentar.")
    with TemporaryDirectory(dir=RAIZ) as tmp:
        carpeta = Path(tmp)
        paquete = carpeta/"paquete"
        descargar("https://github.com/"+url, paquete, suma, avisar)
        if url.endswith(".zip"):
            with zipfile.ZipFile(paquete) as z:
                z.extractall(carpeta)
        else:
            with tarfile.open(paquete) as tar:
                tar.extractall(carpeta/clave if clave=="screenpipe" else carpeta, filter="data")
        for ruta in ejecutables:
            exe = carpeta/clave/ruta
            if not exe.is_file() or exe.is_symlink():
                raise ValueError("Paquete incompleto.")
            exe.chmod(0o755)
        (carpeta/clave).rename(destino)


def entorno():
    env = entorno_limpio()
    env.update(HF_HOME=str(RAIZ/"hf"), XDG_DATA_HOME=str(RAIZ/"data"),
               XDG_CACHE_HOME=str(RAIZ/"cache"), XDG_CONFIG_HOME=str(RAIZ/"config"),
               HF_HUB_DISABLE_TELEMETRY="1", HF_HUB_DISABLE_IMPLICIT_TOKEN="1",
               PIP_DISABLE_PIP_VERSION_CHECK="1", UV_CACHE_DIR=str(RAIZ/"cache/uv"),
               PIP_NO_INPUT="1", GIT_TERMINAL_PROMPT="0", UV_NO_PROGRESS="1")
    return env


def ejecutar(*args, env=None):
    subprocess.run(list(args), cwd=BASE, env=env if env is not None else entorno(),
                   stdin=subprocess.DEVNULL, check=True, timeout=3600)


def preparar_entorno(carpeta, version, paquetes):
    uv = shutil.which("uv") or BASE/".venv/bin/uv"
    if not Path(uv).is_file():
        ejecutar(PY,"-m","pip","install","uv==0.14.0")
    py = carpeta/"bin/python"
    if not py.is_file():
        ejecutar(uv,"venv","--python",version,carpeta)
    ejecutar(uv,"pip","install","--python",py,"--torch-backend","cpu",*paquetes)
    ejecutar(uv,"pip","check","--python",py)
    return py


def preparar_modelo(clave):
    """Se invoca en Python 3.12. Las revisiones descargadas se usan después sin red."""
    if clave == "argos":
        import argostranslate.package as argos
        pares = {("es","en"),("en","es"),("ja","en")}
        argos.update_package_index()
        for pkg in argos.get_available_packages():
            if (pkg.from_code, pkg.to_code) in pares:
                argos.install_from_path(pkg.download())
                pares.remove((pkg.from_code, pkg.to_code))
        if pares:
            raise ValueError("Faltan idiomas en el catálogo de Argos.")
    else:
        from huggingface_hub import snapshot_download
        repo, revision = MODELOS[clave]
        carpeta = Path(snapshot_download(repo, revision=revision, max_workers=3,
                        allow_patterns=["*.bin","*.json","*.txt"]))
        if not (carpeta/("pytorch_model.bin" if clave=="manga" else "model.bin")).is_file():
            raise ValueError("Faltan pesos del modelo.")
        # El motor en modo offline resuelve el nombre del modelo por la referencia main.
        ref = carpeta.parent.parent/"refs/main"
        ref.parent.mkdir(exist_ok=True)
        ref.write_text(revision)


def openani(avisar):
    from modulo_openani import PESOS
    carpeta = RAIZ/"openani"
    origen = BASE/"recursos/openani"
    if not carpeta.exists():
        shutil.copytree(origen, carpeta, ignore=shutil.ignore_patterns("__pycache__"))
    for linea in (origen/"SHA256SUMS").read_text().splitlines():
        huella, archivo = linea.split()
        verificar(carpeta/archivo, huella)
    for nombre, huella in PESOS.items():
        if not (carpeta/nombre).exists():
            with TemporaryDirectory(dir=RAIZ) as tmp:
                url = "https://huggingface.co/howdeploy/OpenANI-1/resolve/8e2d10e43d4991cb364c48a1cedb2f8d77518f3b/"
                descargar(url+nombre, Path(tmp)/nombre, huella, avisar)
                (Path(tmp)/nombre).rename(carpeta/nombre)
        verificar(carpeta/nombre, huella)
    preparar_entorno(carpeta/"venv","3.14",["torch==2.16.0+cpu","numpy==2.5.5","scipy==1.18.1","safetensors==0.8.0"])


def instalar(clave, avisar):
    if clave not in OPCIONES:
        raise ValueError("Componente desconocido.")
    if clave in ARCHIVOS:
        binario(clave, avisar)
    if clave in PAQUETES:
        ejecutar(PY,"-m","pip","install",*PAQUETES[clave])
        ejecutar(PY,"-m","pip","check")
    elif clave in IA:
        py = preparar_entorno(RAIZ/"ia","3.12",[*IA[clave],"huggingface-hub==0.36.2"])
        avisar("Descargando modelos de idioma…")
        ejecutar(py,Path(__file__).resolve(),clave)
    elif clave == "openani":
        openani(avisar)
    elif clave == "voz":
        ejecutar(PY,"preparar_oido.py","--vosk")
    elif clave == "blender":
        preparar_entorno(RAIZ/"blender","3.12",["blender-mcp==2.0.0"])
    elif clave == "mcp":
        preparar_entorno(RAIZ/"mcp","3.14",["mcp-server-time==2026.12.25"])
        ejecutar("npm","install","--ignore-scripts","--no-audit","--no-fund","--prefix",RAIZ,"@playwright/mcp@0.0.88")
    elif clave == "navegador":
        ejecutar(PY,"-m","playwright","install","chromium",env=entorno_limpio())


def lote(seleccion, avisar, detener):
    if not PY.is_file() or not set(seleccion) <= OPCIONES.keys():
        raise ValueError("Completa la instalación básica de Sora primero.")
    RAIZ.mkdir(exist_ok=True, mode=0o700)
    fallos = {}
    with (RAIZ/"descargas.lock").open("a") as bloqueo:
        try:
            fcntl.flock(bloqueo,fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise ValueError("Ya hay otra descarga de Sora en curso.") from None
        for i, clave in enumerate(seleccion,1):
            if detener.is_set():
                fallos.update({k:"Pendiente" for k in seleccion[i-1:]})
                break
            def avance(texto):
                avisar(f"{i}/{len(seleccion)} · {clave} · {texto}")
            avance("Preparando…")
            try:
                instalar(clave,avance)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, tarfile.TarError, zipfile.BadZipFile) as exc:
                fallos[clave] = str(exc) if isinstance(exc,ValueError) else type(exc).__name__
                avance("Pendiente. Revisa la conexión y el espacio disponible.")
            else:
                avance("Listo")
    return fallos


if __name__ == "__main__":
    import sys
    if len(sys.argv)!=2 or sys.argv[1] not in IA:
        raise SystemExit("Selecciona los componentes desde Configuración → Descargas.")
    preparar_modelo(sys.argv[1])
