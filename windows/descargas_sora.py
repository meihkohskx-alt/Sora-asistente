"""Componentes locales opcionales. Sin claves, sin servicios y sin activar permisos."""
from pathlib import Path
from tempfile import TemporaryDirectory
import hashlib
import os
import platform
import shutil
import subprocess
import urllib.request
import zipfile
from win_dependencias import ARCHIVOS, PROGRAMAS, disponible, ejecutable, instalar_programa, portatil

from sora_comun import entorno_limpio

BASE = Path(__file__).resolve().parent
RAIZ = BASE / ".integraciones"
PY = BASE / ".venv/Scripts/python.exe"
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

OPCIONES = {
    **{k: datos[:2] for k, datos in PROGRAMAS.items()},
    "visor": ("Visor VRM y gestos · modo 3", 150),
    "rembg": ("rembg · eliminar fondos de imágenes", 850),
    **OPCIONES,
}
REQUISITOS = {"visor": ("node",), "mcp": ("node",), "llamadas": ("git", "ffmpeg"),
              "blender": ("blender_app",), "screenpipe": ("ffmpeg",)}
MODELOS = {
    "base": ("Systran/faster-whisper-base", "ebe41f70d5b6dfa9166e2c581c45c9c0cfc57b66"),
    "small": ("Systran/faster-whisper-small", "536b0662742c02347bc0e980a01041f333bce120"),
    "manga": ("kha-white/manga-ocr-base", "aa6573bd10b0d446cbf622e29c3e084914df9741"),
}
IA = {
    "base": ["faster-whisper==1.2.1","av==16.1.0"], "small": ["faster-whisper==1.2.1","av==16.1.0"],
    "manga": ["manga-ocr==0.1.16", "transformers==4.57.6", "torch>=2.6,<3"],
    "argos": ["argostranslate==1.11.0", "spacy>=3.8,<4", "torch>=2.6,<3"],
}
PAQUETES = {
    "dispositivos": ["apprise==2.4.0","pypresence==4.6.2","tinytuya==1.22.0","python-kasa==0.13.0"],
    "llamadas": ["-r", "requirements-llamada.txt"],
}


def plan(seleccion):
    if not set(seleccion) <= OPCIONES.keys():
        raise ValueError("Componente desconocido.")
    pedidos = set(seleccion)
    for clave in seleccion:
        pedidos.update(k for k in REQUISITOS.get(clave, ()) if not detectado(k))
    return [k for k in OPCIONES if k in pedidos]


def idioma_ocr():
    return RAIZ/"local/usr/share/tessdata/spa.traineddata"


def detectado(clave):
    if clave in PROGRAMAS:
        return disponible(clave) and (clave != "ocr" or idioma_ocr().is_file())
    if clave == "visor":
        visor = BASE/"visor"
        return (all((visor/f"node_modules/@pixiv/{p}/lib/{p}.module.js").is_file()
                    for p in ("three-vrm", "three-vrm-animation"))
                and (visor/"node_modules/three/build/three.module.js").is_file()
                and len(list((visor/"gestos").glob("*.vrma"))) >= 40)
    if clave == "rembg":
        return (RAIZ/"rembg/Scripts/rembg.exe").is_file() or bool(shutil.which("rembg"))
    if clave in ARCHIVOS:
        return all(ejecutable(clave, f, RAIZ) for f in ARCHIVOS[clave][2])
    if clave in MODELOS:
        modelo, revision = MODELOS[clave]
        archivo = "pytorch_model.bin" if clave=="manga" else "model.bin"
        return (RAIZ/"ia/Scripts/python.exe").is_file() and (RAIZ/"hf/hub"/("models--"+modelo.replace("/","--"))/"snapshots"/revision/archivo).is_file()
    if clave=="argos":
        carpeta = RAIZ/"data/argos-translate/packages"
        return (RAIZ/"ia/Scripts/python.exe").is_file() and all(any(carpeta.glob("*"+par+"*/metadata.json")) for par in ("es_en","en_es","ja_en"))
    if clave=="voz":
        modelos = BASE/".venv/share/sora"
        return all((modelos/n).exists() for n in ("vosk-model-small-es-0.42","vosk-model-spk-0.4","silero_vad.onnx"))
    if clave=="openani":
        from modulo_openani import directorio, PESOS
        return all((directorio()/n).is_file() for n in ("venv/Scripts/python.exe","openani_producer.py",*PESOS))
    if clave=="blender":
        return (RAIZ/"blender/Scripts/blender-mcp.exe").is_file() or bool(shutil.which("blender-mcp"))
    if clave=="mcp":
        return (RAIZ/"mcp/Scripts/mcp-server-time.exe").is_file() and (RAIZ/"node_modules/.bin/playwright-mcp.cmd").is_file()
    if clave=="navegador":
        cache = Path(os.getenv("LOCALAPPDATA", Path.home()/"AppData/Local"))/"ms-playwright"
        return any(cache.glob("chromium-*/chrome-win*/chrome.exe"))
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
    if platform.machine().lower() not in ("amd64", "x86_64"):
        raise ValueError("Este paquete requiere Windows x64.")
    url, suma, ejecutables = ARCHIVOS[clave]
    destino = RAIZ/clave
    if detectado(clave):
        return
    if destino.exists():
        raise ValueError("Hay una instalación parcial previa. Consérvala aparte antes de reintentar.")
    with TemporaryDirectory(dir=RAIZ) as tmp:
        carpeta = Path(tmp)
        paquete = carpeta/"paquete.zip"
        descargar("https://github.com/"+url, paquete, suma, avisar)
        contenido = carpeta/"contenido"
        with zipfile.ZipFile(paquete) as z:
            if sum(f.file_size for f in z.infolist()) > 3*1024**3:
                raise ValueError("El paquete excede el tamaño esperado.")
            for f in z.infolist():
                ruta = f.filename.replace(chr(92), "/")
                if ":" in ruta or ruta.startswith("/") or ".." in ruta.split("/"):
                    raise ValueError("Ruta de archivo no permitida.")
            z.extractall(contenido)
        for nombre in ejecutables:
            if not portatil(contenido, nombre):
                raise ValueError("Paquete incompleto. Falta " + nombre)
        contenido.rename(destino)


def gestos():
    carpeta = BASE/"visor/gestos"
    carpeta.mkdir(exist_ok=True)
    with zipfile.ZipFile(BASE/"visor/gestos.zip") as z:
        for nombre in z.namelist():
            if Path(nombre).name != nombre or not nombre.endswith(".vrma"):
                raise ValueError("Archivo de gestos inesperado.")
            if not (carpeta/nombre).exists():
                z.extract(nombre, carpeta)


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
    uv = shutil.which("uv") or BASE/".venv/Scripts/uv.exe"
    if not Path(uv).is_file():
        ejecutar(PY,"-m","pip","install","uv")
    py = carpeta/"Scripts/python.exe"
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
    preparar_entorno(carpeta/"venv","3.12",["torch>=2.6,<3","numpy>=2,<3","scipy>=1.13,<2","safetensors>=0.5,<1"])


def instalar(clave, avisar):
    if clave not in OPCIONES:
        raise ValueError("Componente desconocido.")
    if clave in PROGRAMAS:
        instalar_programa(clave, ejecutar, avisar)
        if clave == "ocr" and not idioma_ocr().is_file():
            destino = idioma_ocr()
            destino.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(dir=RAIZ) as tmp:
                fichero = Path(tmp)/destino.name
                descargar("https://raw.githubusercontent.com/tesseract-ocr/tessdata/4.1.0/spa.traineddata",
                          fichero, "0b0fcbb4665189e01ab8019e591f014dd7260460de072543edd4b2cb4ede7c96", avisar)
                fichero.rename(destino)
    elif clave == "visor":
        gestos()
        ejecutar(shutil.which("npm.cmd") or "npm.cmd", "ci", "--ignore-scripts", "--no-audit",
                 "--no-fund", "--prefix", "visor")
    elif clave == "rembg":
        preparar_entorno(RAIZ/"rembg","3.12",["rembg[cpu,cli]"])
    elif clave in ARCHIVOS:
        binario(clave, avisar)
    elif clave in PAQUETES:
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
        preparar_entorno(RAIZ/"blender","3.12",["blender-mcp"])
    elif clave == "mcp":
        preparar_entorno(RAIZ/"mcp","3.14",["mcp-server-time"])
        ejecutar(shutil.which("npm.cmd") or "npm.cmd","install","--ignore-scripts","--no-audit","--no-fund","--prefix",RAIZ,"@playwright/mcp@0.0.88")
    elif clave == "navegador":
        ejecutar(PY,"-m","playwright","install","chromium",env=entorno_limpio())


def lote(seleccion, avisar, detener):
    import msvcrt
    if not PY.is_file() or not set(seleccion) <= OPCIONES.keys():
        raise ValueError("Completa la instalación básica de Sora primero.")
    RAIZ.mkdir(exist_ok=True, mode=0o700)
    fallos = {}
    with (RAIZ/"descargas.lock").open("a") as bloqueo:
        try:
            bloqueo.seek(0)
            msvcrt.locking(bloqueo.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError:
            raise ValueError("Ya hay otra descarga de Sora en curso.") from None
        for i, clave in enumerate(seleccion,1):
            if detener.is_set():
                fallos.update({k:"Pendiente" for k in seleccion[i-1:]})
                break
            def avance(texto):
                avisar(f"{i}/{len(seleccion)} · {clave} · {texto}")
            avance("Preparando…")
            try:
                if any(k in fallos for k in REQUISITOS.get(clave, ())):
                    raise ValueError("Falta un requisito anterior.")
                instalar(clave,avance)
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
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
