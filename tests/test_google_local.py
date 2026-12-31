import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch, Mock
import configurar_google as config


class GoogleLocal(unittest.TestCase):
    def setUp(self):
        d = self.enterContext(TemporaryDirectory())
        self.origen = Path(d)/"client_secret.json"
        self.destino = Path(d)/"credentials.json"
        self.enterContext(patch.object(config.google, "CREDENCIALES", str(self.destino)))
        self.datos = {"client_id":"prueba.apps.googleusercontent.com", "client_secret":"falso",
                      "auth_uri":"https://accounts.google.com/o/oauth2/auth", "token_uri":"https://oauth2.googleapis.com/token"}
        self.origen.write_text(json.dumps({"installed":self.datos}))

    def test_archivo_privado(self):
        config.preparar(self.origen)
        self.assertEqual(self.destino.stat().st_mode & 0o777, 0o600)
        self.assertEqual(json.loads(self.destino.read_text())["installed"],self.datos)

    def test_cliente_erroneo(self):
        for datos in ({"web": self.datos}, {"installed":self.datos | {"token_uri":"https://example.org"}}):
            with self.assertRaises(ValueError):
                config.validar(datos)

    def test_no_reemplaza_otro_cliente(self):
        config.preparar(self.origen)
        self.datos["client_id"]="otro.apps.googleusercontent.com"
        self.origen.write_text(json.dumps({"installed":self.datos}))
        with self.assertRaises(ValueError):
            config.preparar(self.origen)

    def test_solo_lecturas_de_prueba(self):
        with patch.object(config,"elegir",return_value=self.origen), patch.object(config.google,"obtener_credenciales",return_value=Mock()), patch.object(config.google,"build") as api, patch.object(config,"servicio_drive") as drive, patch("builtins.input", return_value="no"), patch("builtins.print"), patch.object(config,"set_key") as ajustes, patch.object(config.os,"umask"):
            config.main()
            api.return_value.users.return_value.getProfile.return_value.execute.assert_called_once()
            api.return_value.events.return_value.list.return_value.execute.assert_called_once()
            drive.return_value.files.return_value.list.return_value.execute.assert_called_once()
            ajustes.assert_not_called()
