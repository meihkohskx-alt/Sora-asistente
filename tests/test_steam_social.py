import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock, patch

import modulo_inteligencia as ia
import modulo_steam_social as social


class Social(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(social, "_DATOS", self.base))
        self.enterContext(patch.object(social.steam, "directorio", return_value=self.base))
        self.enterContext(patch.object(social.steam, "_cliente", return_value=["steam"]))
        self.enterContext(patch.object(social.steam, "_cuenta", return_value="cuenta"))
        self.enterContext(patch.object(ia, "_pendiente", None))
        self.voz = Mock()
        self.ctx = {"mostrar": Mock()}
        self.amigo = dict(steamid="1", personaname="Ejemplo", personastate=1, gameextrainfo="Bosque")

    def pedir(self, texto):
        self.voz.reset_mock()
        ia.procesar(texto, self.voz, self.ctx)
        return self.voz.call_args.args[0]

    def test_desinstalar(self):
        carpeta = self.base/"steamapps"
        carpeta.mkdir()
        archivo = carpeta/"appmanifest_123.acf"
        archivo.write_text('"appid" "123"\n"name" "Juego Test"\n"StateFlags" "4"')
        with patch.object(social, "lanzar") as lanzar:
            self.assertIn("123", self.pedir("desinstala Juego Test de Steam"))
            self.pedir("no")
            lanzar.assert_not_called()
            self.pedir("desinstala de steam juego test")
            ia._pendiente["t"] -= 61
            self.pedir("sí")
            lanzar.assert_not_called()
            self.pedir("desinstala juego test en steam")
            self.pedir("sí")
            lanzar.assert_called_once_with(["steam", "steam://uninstall/123"])
            self.assertTrue(archivo.exists())

    def test_cambio_instalacion(self):
        with patch.object(social, "_instalados", return_value={10: "Prueba"}) as instalados, \
                patch.object(social, "lanzar") as lanzar:
            self.pedir("desinstala prueba de Steam")
            instalados.return_value = {11: "Prueba"}
            self.pedir("sí")
            lanzar.assert_not_called()

    def test_siete_dias(self):
        carpeta = self.base/"logs"
        carpeta.mkdir()
        (carpeta/"gameprocess_log.txt").write_text(
            "[2026-12-01 10:00:00] AppID 1 adding PID 22\n"
            "[2026-12-01 10:30:00] AppID 1 adding PID 23\n"
            "[2026-12-01 11:30:00] Remove 1 from running list\n"
            "[2026-12-03 10:00:00] AppID 1 adding PID 8\n"
            "[2026-12-03 11:00:00] Remove 1 from running list\n"
            "[2026-12-07 11:00:00] AppID 1 adding PID 9\n")
        texto = social.semana(["steam"], datetime(2026,12,8,11), self.ctx)
        self.assertIn("1 h 30 min", texto)

    def test_apodos(self):
        with patch.object(social, "amigos", return_value={"1":self.amigo}):
            self.pedir("ponle el apodo nube a Ejemplo en Steam")
            self.amigo["personaname"] = "Otro"
            self.assertIn("Bosque", self.pedir("revisa si nube está en línea"))
            self.assertFalse(social._leer("otra")["apodos"])
            self.pedir("avísame cuando nube se conecte")
            self.assertEqual(social._leer("cuenta")["seguir"], ["1"])
            self.pedir("deja de avisarme cuando nube se conecte")
            self.assertFalse(social._leer("cuenta")["seguir"])
            self.pedir("quita el apodo de nube en Steam")
            self.assertFalse(social._leer("cuenta")["apodos"])

    def test_ambiguo(self):
        with patch.object(social, "amigos", return_value={"1":self.amigo,"2":dict(self.amigo,steamid="2")}):
            self.assertIn("varias", self.pedir("revisa si ejemplo está en línea"))

    def test_cambios(self):
        perfil = {"1":self.amigo}
        datos = dict(seguir=["1"], apodos={"1":"nube"})
        self.assertFalse(list(social.cambios({}, perfil, datos)))
        self.assertFalse(list(social.cambios(perfil, perfil, datos)))
        antes = {"1":dict(self.amigo, personastate=0)}
        self.assertIn("nube se conectó", next(social.cambios(antes, perfil, datos)))
        antes = {"1":dict(self.amigo, gameextrainfo="Otro")}
        self.assertIn("Bosque", next(social.cambios(antes, perfil, datos)))
        datos["seguir"] = []
        self.assertFalse(list(social.cambios(antes, perfil, datos)))

    def test_invitacion(self):
        def evento(app, texto):
            return json.dumps(dict(member="Notify", payload=dict(data=[app,0,"","Steam",texto])))
        self.assertTrue(social._invitacion(evento("Steam","Te ha invitado a jugar")))
        self.assertFalse(social._invitacion(evento("Otra","Te ha invitado a jugar")))
        self.assertFalse(social._invitacion(evento("Steam","Nuevo mensaje")))

    def test_lotes(self):
        ids = [str(76561198000000000+n) for n in range(101)]
        lista = {"friendslist":{"friends":[dict(steamid=i) for i in ids]}}
        lote = {"response":{"players":[]}}
        with patch.object(social.steam, "_api", side_effect=[lista,lote,lote]) as api:
            social.amigos("cuenta")
            self.assertEqual(len(api.call_args_list[1].kwargs["steamids"].split(",")),100)
            self.assertEqual(api.call_args_list[2].kwargs["steamids"],ids[-1])
