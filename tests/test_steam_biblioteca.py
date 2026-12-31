import unittest
from unittest.mock import Mock, patch

import modulo_inteligencia as ia
import modulo_steam as steam


class Biblioteca(unittest.TestCase):
    def setUp(self):
        self.ctx = {}
        self.voz = Mock()
        self.enterContext(patch.dict(ia.HABILIDADES, steam.HABILIDADES))
        self.enterContext(patch.object(steam, "_cliente", return_value=["steam"]))
        self.enterContext(patch.object(steam, "_cuenta", return_value="cuenta"))
        self.juegos = [
            dict(appid=10, name="Carreras", playtime_forever=123, playtime_2weeks=45),
            dict(appid=11, name="Carreras 2", playtime_forever=1),
            dict(appid=12, name="Bosque", playtime_forever=0),
        ]
        self.enterContext(patch.object(steam, "_biblioteca", return_value=self.juegos))

    def pedir(self, texto):
        self.voz.reset_mock()
        ia.procesar(texto, self.voz, self.ctx)
        return self.voz.call_args.args[0]

    def test_consultas(self):
        self.assertIn("3 títulos", self.pedir("¿Cuántos juegos tengo en Steam?"))
        self.assertIn("45 min", self.pedir("¿Qué juegos he jugado recientemente?"))
        self.assertIn("Carreras,", self.pedir("¿Cuál es mi juego más jugado?"))
        self.assertIn("2 h 3 min", self.pedir("¿Cuántas horas llevo jugando a este juego?"))
        self.assertIn("1 min", self.pedir("¿Cuántas horas he jugado a Carreras 2?"))
        self.assertIn("Bosque", self.pedir("Recomiéndame algo de mi biblioteca"))

    def test_logros_y_contexto(self):
        self.assertIn("qué juego", self.pedir("¿Qué logros me faltan?"))
        self.pedir("¿Cuál es mi juego más jugado?")
        logros = [dict(achieved=1, name="Salida"), dict(achieved=0, name="Meta")]
        with patch.object(steam, "_api", return_value=dict(playerstats=dict(success=True, achievements=logros))):
            self.assertIn("1 de 2 logros. Meta", self.pedir("¿Qué logros me faltan?"))
            logros[1]["achieved"] = 1
            self.assertIn("Ya obtuvo", self.pedir("¿Qué logros me faltan en Carreras?"))
        with patch.object(steam, "_cuenta", return_value="otra"):
            self.assertIn("qué juego", self.pedir("¿Qué logros me faltan?"))

    def test_ambiguedad(self):
        self.assertIn("varias coincidencias", self.pedir("cuántas horas tengo en carrera"))
        self.assertIn("No encontré", self.pedir("cuántas horas llevo en otro"))

    def test_recientes_vacios(self):
        self.juegos[0].pop("playtime_2weeks")
        self.assertIn("no registra", self.pedir("mis juegos recientes"))

    def test_sin_estadisticas(self):
        with patch.dict(steam.os.environ, STEAM_WEB_API_KEY="privada"), \
                patch.object(steam.requests, "get", return_value=Mock(status_code=400)):
            texto = self.pedir("qué logros me faltan en carreras")
            self.assertIn("no ofrece estadísticas", texto)
            self.assertNotIn("privada", texto)


class Cuenta(unittest.TestCase):
    def test_cuenta_unica_y_ambigua(self):
        una = '"76561198000000000" { "timestamp" "123" }'
        otra = '"76561198000000001" { "timestamp" "456" }'
        with patch.object(steam.Path, "read_text", return_value=una):
            self.assertEqual(steam._cuenta(["steam"]), "76561198000000000")
        with patch.object(steam.Path, "read_text", return_value=una + otra):
            with self.assertRaises(steam.ErrorSteam):
                steam._cuenta(["steam"])

    def test_no_filtra_clave(self):
        with patch.dict(steam.os.environ, STEAM_WEB_API_KEY="secreto"), \
                patch.object(steam.requests, "get", side_effect=steam.requests.ConnectionError("secreto")):
            with self.assertRaises(steam.ErrorSteam) as error:
                steam._biblioteca("usuario")
            self.assertNotIn("secreto", str(error.exception))
