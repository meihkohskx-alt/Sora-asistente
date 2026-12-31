import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import modulo_conectores as c


class PruebasLocales(TestCase):
    def test_token_solo_en_servicio_local(self):
        with patch.dict(os.environ, {"SORA_SCREENPIPE_URL":"http://127.0.0.1:3030"}), \
             patch("requests.get", side_effect=[Mock(status_code=403), Mock(status_code=200)]) as get, \
             patch.object(c.subprocess, "run", return_value=Mock(stdout="ejemplo\n")):
            c.consultar("SCREENPIPE", "", "/search")
            self.assertEqual(get.call_args.kwargs["headers"]["Authorization"], "Bearer ejemplo")
            self.assertFalse(get.call_args.kwargs["allow_redirects"])

    def test_sin_token_en_otra_url(self):
        with patch.dict(os.environ, {"SORA_SCREENPIPE_URL":"https://example.invalid"}), \
             patch("requests.get", return_value=Mock(status_code=403)), patch.object(c.subprocess,"run") as run:
            c.consultar("SCREENPIPE", "", "/search")
            run.assert_not_called()

    def test_ocr_solo_historial(self):
        with TemporaryDirectory() as d, patch.dict(os.environ,{"HOME":d,"SORA_SCREENPIPE_URL":"http://127.0.0.1:3030"}):
            archivo = Path(d, ".screenpipe/data/prueba.jpg")
            archivo.parent.mkdir(parents=True)
            archivo.touch()
            fuera = Path(d,"externa.jpg")
            fuera.touch()
            respuesta = {"data":[{"content":{"file_path":str(x)}} for x in (fuera,archivo)]}
            with patch.object(c,"consultar",side_effect=[{"data":[]},respuesta]), \
                 patch.object(c,"procesar",return_value="Reunión de prueba") as ocr:
                self.assertEqual(c.buscar_pantalla("reunion"), "Reunión de prueba")
                ocr.assert_called_once_with("tesseract", str(archivo))

    def test_obs_espera_inicio(self):
        with patch("obsws_python.ReqClient") as cliente, patch.object(c.time,"sleep"):
            obs = cliente.return_value
            obs.get_record_status.side_effect=[Mock(output_active=False),Mock(output_active=True)]
            self.assertEqual(c.obs("iniciar"),"Grabando")
            obs.start_record.assert_called_once()
            obs.disconnect.assert_called_once()
