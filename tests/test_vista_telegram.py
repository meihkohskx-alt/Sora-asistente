import time
from unittest import TestCase
from unittest.mock import patch, Mock
import modulo_telegram as tg
import modulo_vista_telegram as v
import modulo_inteligencia as ia
import modulo_escritorio as escritorio


class Directo(TestCase):
    def setUp(self):
        self.enterContext(patch.object(v.shutil, "which", return_value="grabador"))
        self.bot = tg.Bot("prueba", "123")
        self.bot.api = Mock()
        self.v = self.bot.vista
        self.enterContext(patch.object(v, "disponible", return_value=True))
        self.enterContext(patch.object(v, "destino_local", return_value="canal"))
        self.enterContext(patch("sora_comun.monitor_enfocado", return_value={"name":"eDP-1"}))

    def test_solo_telegram(self):
        url = "rtmps://dc4-1.rtmp.t.me:443/s/prueba123"
        self.assertEqual(v.validar_destino(url), url)
        for cadena in (url.replace("rtmps", "rtmp"), url.replace(".me", ".me.example"), url + "?a"):
            with self.assertRaises(ValueError):
                v.validar_destino(cadena)

    def test_privado(self):
        with patch.object(self.v, "preparar") as preparar:
            for tipo, uid in (("group",123),("private",124)):
                self.bot.atender({"chat":{"type":tipo,"id":123},"from":{"id":uid},
                                  "text":"/verpc","date":int(time.time())})
            preparar.assert_not_called()

    def test_confirmacion(self):
        with patch.object(self.v,"iniciar",return_value="ok") as iniciar:
            self.assertIn("720p", self.bot.comando("/verpc"))
            self.bot.comando("/pararpc")
            self.bot.comando("sí")
            iniciar.assert_not_called()
            self.bot.comando("Sora quiero ver mi PC en vivo")
            self.assertEqual(self.bot.comando("sí"),"ok")
            iniciar.assert_called_once_with("eDP-1","canal")

    def test_control_caduca(self):
        self.v.barra = Mock()
        self.v.barra.poll.return_value = None
        self.v.fin = time.monotonic()+60
        self.v.en_vivo = True
        with patch.object(escritorio,"preparar",return_value="¿Enfocar?"), patch.object(escritorio,"ejecutar") as ejecutar:
            self.assertIn("Enfocar", self.bot.comando("/pc enfoca Firefox"))
            self.v.detener()
            self.assertIn("terminó", self.bot.comando("sí"))
            ejecutar.assert_not_called()

    def test_apagado(self):
        with patch.dict(ia.HABILIDADES, {"apagar_equipo":{"confirmar":"apagar"}}), patch.object(self.bot,"_ejecutar") as ejecutar:
            self.assertIn("sin guardar", self.bot.comando("/apagar"))
            self.bot.comando("no")
            ejecutar.assert_not_called()
