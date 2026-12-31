import os
import tempfile
import unittest
from pathlib import Path

from modulo_vrm import catalogo_vrma


class CatalogoVRMA(unittest.TestCase):
    def test_archivos_anidados(self):
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio)
            gestos = raiz / "visor" / "gestos"
            carpeta = gestos / "paquete" / "vrma"
            carpeta.mkdir(parents=True)
            (gestos / "saludar.vrma").touch()
            (carpeta / "saludar.vrma").touch()
            (carpeta / "baile.fbx").touch()
            (carpeta / "baile.VRMA").touch()
            (carpeta / "enlace.vrma").symlink_to(carpeta / "baile.VRMA")
            (raiz / "otro.vrma").touch()
            archivos, extras = catalogo_vrma(raiz)
            self.assertEqual(archivos["/gestos/saludar.vrma"], gestos / "saludar.vrma")
            self.assertCountEqual(extras.values(), ["saludar", "baile", "otro"])
            self.assertEqual(len(archivos), 4)

    @unittest.skipUnless(os.name == "posix", "Nombre Shift JIS en un sistema POSIX")
    def test_nombre_japones(self):
        with tempfile.TemporaryDirectory() as directorio:
            raiz = Path(directorio)
            titulo = "デビルじゃないもん"
            archivo = raiz / os.fsdecode(titulo.encode("cp932") + b".vrma")
            archivo.touch()
            archivos, extras = catalogo_vrma(raiz)
            self.assertEqual(extras, {"clip-0": titulo})
            self.assertEqual(archivos["/gestos/clip-0.vrma"], archivo)


class AvatarPortatil(unittest.TestCase):
    def test_modelo_incluido(self):
        from modulo_openani import validar_avatar
        validar_avatar(Path(__file__).resolve().parents[1] / "assets/Sora.vrm")

    def test_modelo_ausente_truncado_o_sin_humanoide(self):
        import struct
        from modulo_openani import validar_avatar
        with tempfile.TemporaryDirectory() as carpeta:
            modelo = Path(carpeta)/"invalido.vrm"
            with self.assertRaises(FileNotFoundError):
                validar_avatar(modelo)
            for contenido in (b"glTF", struct.pack("<4sIII4s", b"glTF", 2, 24, 4, b"JSON")+b"{}  "):
                modelo.write_bytes(contenido)
                with self.assertRaises(RuntimeError):
                    validar_avatar(modelo)

    def test_preferencia_respeta_entorno(self):
        from unittest.mock import patch
        from configurar_sora import aplicar
        with patch.dict(os.environ, {}, clear=True):
            aplicar({"vrm": "/ejemplo.vrm"}, {})
            self.assertEqual(os.environ["SORA_VRM"], "/ejemplo.vrm")
            os.environ["SORA_VRM"] = "/otro.vrm"
            aplicar({"vrm": "/ejemplo.vrm"}, {})
            self.assertEqual(os.environ["SORA_VRM"], "/otro.vrm")
