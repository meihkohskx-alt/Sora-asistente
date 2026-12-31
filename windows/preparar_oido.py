"""Instalar los modelos locales en el entorno virtual, sin cargar PyTorch."""
import argparse
import hashlib
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import urllib.request
import zipfile

from modulo_oido import MODELOS

MODELOS_VOSK = {
    "vosk-model-small-es-0.42": "09b239888f633ef2f0b4e09736e3d9936acfd810bc65d53fad45261762c6511f",
    "vosk-model-spk-0.4": "a74d8f51144484813e16af689bb0f916b7a111e2347f467c4933c1166097b5a7",
}


def verificar(ruta, huella):
    with ruta.open("rb") as archivo:
        if hashlib.file_digest(archivo, "sha256").hexdigest() != huella:
            raise ValueError("Descarga incompleta o distinta de la comprobada: " + ruta.name)


def preparar(carpeta, vosk):
    MODELOS.mkdir(parents=True, exist_ok=True)
    modelo = "silero_vad.onnx"
    if not (MODELOS / modelo).exists():
        subprocess.run([sys.executable, "-m", "pip", "download", "--no-deps", "--only-binary=:all:",
                        "silero-vad==6.3", "-d", str(carpeta)], check=True)
        with zipfile.ZipFile(next(carpeta.glob("silero_vad-*.whl"))) as paquete:
            (carpeta / modelo).write_bytes(paquete.read("silero_vad/data/" + modelo))
            verificar(carpeta / modelo, "f6f4407b41e05e277e7f5cfd9b9ae957b1dfe763c6076a934734c0b448e09b31")
            (MODELOS / "LICENSE").write_bytes(paquete.read("silero_vad-6.3.dist-info/licenses/LICENSE"))
            shutil.move(carpeta / modelo, MODELOS / modelo)
    if vosk:
        for nombre, huella in MODELOS_VOSK.items():
            if (MODELOS / nombre).exists():
                continue
            ruta = carpeta / (nombre + ".zip")
            urllib.request.urlretrieve("https://alphacephei.com/vosk/models/" + ruta.name, ruta)
            verificar(ruta, huella)
            with zipfile.ZipFile(ruta) as paquete:
                paquete.extractall(carpeta)
            shutil.move(carpeta / nombre, MODELOS / nombre)


if __name__ == "__main__":
    if sys.prefix == sys.base_prefix:
        sys.exit("Ejecuta con .venv/Scripts/python.exe")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vosk", action="store_true", help="Incluye activación y perfil de voz")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        preparar(Path(tmp), args.vosk)
    print("Modelos en", MODELOS)
