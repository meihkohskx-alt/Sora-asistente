import os
import time
import unittest
from unittest.mock import Mock, patch

import modulo_inteligencia as ia
import modulo_steam as steam
import modulo_terminal as terminal


class Steam(unittest.TestCase):
    def setUp(self):
        self.voz = Mock()
        self.app = dict(id=1325860, name="VTube Studio", type="app")
        self.ficha = dict(steam_appid=self.app["id"], name=self.app["name"], type="game",
                          release_date={"coming_soon": False}, is_free=True)
        self.enterContext(patch.dict(terminal._opciones, lista=[], t=0))
        self.enterContext(patch.dict(ia.HABILIDADES, terminal.HABILIDADES))
        self.enterContext(patch.object(steam, "_cliente", return_value=["steam"]))
        self.abrir = self.enterContext(patch.object(steam, "lanzar", return_value=True))
        self.enterContext(patch.object(terminal, "ejecutar", side_effect=AssertionError("shell")))
        self.consulta = self.enterContext(patch.object(steam, "consulta", side_effect=self.api))

    def api(self, url, **params):
        if "storesearch" in url:
            return {"items": [self.app, self.app, dict(self.app, type="sub", id=33)]}
        return {"1325860": {"data": self.ficha}}

    def pedir(self, texto):
        ia.procesar(texto, self.voz, {})

    def test_dos_turnos(self):
        self.pedir("descarga vtuber studio en Steam")
        self.assertEqual(len(terminal._opciones["lista"]), 1)
        self.assertEqual(self.consulta.call_args_list[0].kwargs["term"], "vtube studio")
        self.abrir.assert_not_called()
        self.pedir("el primero")
        self.abrir.assert_called_once_with(["steam", "steam://install/1325860"])
        self.assertIn("Descargas", self.voz.call_args.args[0])
        self.assertIsNone(terminal.respuesta_paquete("el primero"))

    def test_mixta(self):
        grupo = dict(nombre="VTube Studio", desc="Linux", fuentes={"aur": {"id": "vtube"}})
        with patch.object(terminal, "_buscar_paquetes", return_value=[grupo]):
            self.pedir("descarga VTube Studio")
        self.assertEqual(len(terminal._opciones["lista"]), 2)
        self.assertIsNone(terminal._elegir("VTube Studio"))
        self.pedir("el de Steam")
        self.abrir.assert_called_once_with(["steam", "steam://install/1325860"])

    def test_sin_resultados_y_error(self):
        for respuesta in ({"items": []}, ValueError()):
            self.consulta.side_effect = [respuesta]
            self.pedir("busca en steam Ejemplo")
            self.assertFalse(terminal._opciones["lista"])
            self.abrir.assert_not_called()

    def test_vencida(self):
        self.pedir("descarga VTube Studio en steam")
        terminal._opciones["t"] = time.time() - 181
        self.pedir("instala el primero")
        self.abrir.assert_not_called()

    def test_pago(self):
        self.ficha["is_free"] = False
        for licencia, destino in ((False, None), (None, "steam://open/games"),
                                   (True, "steam://install/1325860")):
            with patch.object(steam, "_licencia", return_value=licencia):
                self.pedir("descarga VTube Studio en Steam")
                self.pedir("instálalo")
                if destino:
                    self.abrir.assert_called_once_with(["steam", destino])
                else:
                    self.abrir.assert_not_called()
                    self.assertIn("comprarlo", self.voz.call_args.args[0])
                self.abrir.reset_mock()

    def test_biblioteca(self):
        cuenta = '"76561198000000000" { "MostRecent" "1" }'
        with patch.dict(os.environ, STEAM_WEB_API_KEY="prueba"), \
                patch.object(steam.Path, "read_text", return_value=cuenta), \
                patch.object(steam.requests, "get") as get:
            get.return_value.status_code = 200
            for datos, estado in (({}, None), ({"game_count": 2}, None),
                                  ({"game_count": 1, "games": [{"appid": 10}]}, False),
                                  ({"game_count": 1, "games": [{"appid": 1325860}]}, True)):
                get.return_value.json.return_value = {"response": datos}
                self.assertIs(steam._licencia(1325860, ["steam"]), estado)
            self.assertNotIn("key", get.call_args.kwargs["params"])

    def test_ficha_no_apta(self):
        for campo, valor in (("required_age", 18), ("steam_appid", 1),
                             ("release_date", {"coming_soon": True}), ("is_free", "false")):
            with patch.dict(self.ficha, {campo: valor}):
                self.pedir("descarga VTube Studio en Steam")
                self.pedir("instálalo")
                self.abrir.assert_not_called()

    def test_cliente_ausente(self):
        with patch.object(steam, "_cliente", return_value=None):
            self.pedir("descarga VTube Studio en Steam")
            self.pedir("instálalo")
        self.abrir.assert_not_called()
        self.assertIn("cliente", self.voz.call_args.args[0])

    def test_cancelar_vacia_la_lista(self):
        self.pedir("descarga VTube Studio en steam")
        self.pedir("no")
        self.assertFalse(terminal._opciones["lista"])
        self.abrir.assert_not_called()

    def test_complemento_sin_juego_base(self):
        self.ficha.update(type="dlc", fullgame={"appid": "10"})
        with patch.object(steam, "_licencia", return_value=False):
            self.pedir("descarga VTube Studio en Steam")
            self.pedir("instálalo")
        self.abrir.assert_not_called()

    def test_falla_al_abrir(self):
        self.abrir.return_value = False
        self.pedir("descarga VTube Studio en Steam")
        self.pedir("instálalo")
        self.assertIn("No pude abrir", self.voz.call_args.args[0])
