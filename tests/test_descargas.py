from pathlib import Path
import hashlib
import os
from tempfile import TemporaryDirectory
import threading
from unittest import TestCase
from unittest.mock import Mock, patch

import descargas_sora as d


class Descargas(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(d,"RAIZ",self.raiz))
        self.enterContext(patch.object(d,"PY",Path(__file__)))

    def test_reintentar_sin_repetir_las_correctas(self):
        with patch.object(d,"instalar",side_effect=[OSError(),None]) as instalar:
            pendientes = d.lote(["stockfish","voz"],Mock(),threading.Event())
            self.assertEqual(list(pendientes),["stockfish"])
            self.assertEqual(instalar.call_count,2)

    def test_parar_entre_componentes(self):
        parar = threading.Event()
        with patch.object(d,"instalar",side_effect=lambda *a:parar.set()) as instalar:
            pendientes = d.lote(["base","manga","argos"],Mock(),parar)
            instalar.assert_called_once()
            self.assertEqual(set(pendientes),{"manga","argos"})

    def test_no_acepta_paquetes_externos(self):
        with patch.object(d,"ejecutar") as ejecutar:
            with self.assertRaises(ValueError):
                d.lote(["otro"],Mock(),threading.Event())
            with self.assertRaises(KeyError):
                d.sistema("../../otro")
            ejecutar.assert_not_called()

    def test_revision_descarga_y_preservacion(self):
        archivo = self.raiz/"paquete"
        archivo.write_bytes(b"prueba")
        d.verificar(archivo,hashlib.sha256(b"prueba").hexdigest())
        with self.assertRaises(ValueError):
            d.verificar(archivo,"0"*64)
        carpeta = self.raiz/"stockfish"
        carpeta.mkdir()
        (carpeta/"propio").write_text("local")
        with patch.object(d,"descargar") as descargar, self.assertRaises(ValueError):
            d.binario("stockfish",Mock())
        descargar.assert_not_called()
        self.assertEqual((carpeta/"propio").read_text(),"local")

    def test_entorno_sin_claves(self):
        with patch.dict(os.environ, GROQ_API_KEY="ficticia",SORA_TELEGRAM_TOKEN="ficticio"):
            env = d.entorno()
            self.assertFalse({"GROQ_API_KEY","SORA_TELEGRAM_TOKEN"} & env.keys())
            self.assertEqual(env["HF_HOME"],str(self.raiz/"hf"))

    def test_reutiliza_binario(self):
        carpeta=self.raiz/"stockfish"
        carpeta.mkdir()
        archivo=carpeta/d.ARCHIVOS["stockfish"][2][0]
        archivo.write_text("simulado")
        archivo.chmod(0o700)
        with patch.object(d,"descargar") as descargar:
            d.binario("stockfish",Mock())
            descargar.assert_not_called()
