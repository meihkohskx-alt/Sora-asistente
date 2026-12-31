import time
import unittest
from unittest.mock import Mock, patch
from tempfile import TemporaryDirectory
from pathlib import Path
from dotenv import dotenv_values
import configurar_telegram as enlace
import modulo_telegram as tg
import modulo_inteligencia as ia


class Telegram(unittest.TestCase):
    def setUp(self):
        self.msg = {"from":{"id":123}, "chat":{"type":"private", "id":123},
                    "text":"/start secreto", "date":int(time.time())}
        self.bot = tg.Bot("prueba", "123")
        self.bot.api = Mock()

    def test_privado(self):
        self.assertEqual(enlace.propietario(self.msg, "secreto"), 123)
        self.assertIsNone(enlace.propietario(self.msg, "otro"))
        for cambio in ({"from":{"id":456}}, {"chat":{"type":"group","id":123}},
                       {"via_bot":{"id":456}}, {"forward_origin":{"type":"user"}}):
            msg = self.msg | cambio
            self.assertIsNone(enlace.propietario(msg, "secreto"))
            self.bot.atender(msg)
        self.bot.api.assert_not_called()

    @patch("configurar_telegram.secrets.token_urlsafe", return_value="secreto")
    @patch("configurar_telegram.Bot")
    def test_vinculacion(self, bot, codigo):
        with TemporaryDirectory() as d, patch.object(enlace, "ENV", Path(d)/".env"), patch("builtins.print"):
            for respuesta in ("no", "sí"):
                bot.return_value.api.side_effect = [{"username":"test"}, {}, [{"message":self.msg,"update_id":1}]]
                with patch("builtins.input", return_value=respuesta):
                    enlace.vincular("prueba")
                self.assertEqual(enlace.ENV.exists(), respuesta == "sí")
            self.assertEqual(dotenv_values(enlace.ENV)["SORA_TELEGRAM_ID"], "123")
            self.assertEqual(enlace.ENV.stat().st_mode & 0o777, 0o600)

    @patch("modulo_agente.shutil.which", return_value="/usr/bin/grim")
    def test_captura_natural(self, buscar):
        with patch.dict(ia.HABILIDADES, {"captura_pantalla":{}}), patch.object(self.bot,"_adjunto") as enviar, patch.object(ia,"entender",side_effect=AssertionError):
            for orden in ("Sora mándame una captura de pantalla de lo que se está haciendo ahora en la pc",
                          "Sora envía una captura de pantalla"):
                self.assertIn("monitor activo", self.bot.comando(orden))
                enviar.assert_not_called()
                self.bot.comando("sí")
                enviar.assert_called_once_with("captura_pantalla", {})
                enviar.reset_mock()
            buscar.assert_any_call("grim")

    @patch("modulo_agente.shutil.which", return_value=None)
    def test_captura_sin_grim(self, buscar):
        with patch.dict(ia.HABILIDADES, {"captura_pantalla": {}}), patch.object(self.bot, "_adjunto") as enviar:
            self.assertIn("Confirmas", self.bot.comando("/captura"))
            self.assertIn("grim", self.bot.comando("sí"))
            buscar.assert_any_call("grim")
            enviar.assert_not_called()

    def test_captura_caduca(self):
        with patch.dict(ia.HABILIDADES, {"captura_pantalla":{}}), patch.object(self.bot,"_adjunto") as subir:
            self.assertIn("Confirmas", self.bot.comando("/captura"))
            with patch.object(tg.time,"monotonic",return_value=self.bot.pendiente[0]+61):
                self.bot.comando("sí")
            subir.assert_not_called()

    def test_plan_prohibido(self):
        plan = [{"habilidad":h,"parametros":{}} for h in ("hora_actual","terminal")]
        with patch.object(self.bot,"_plan",return_value=(plan,"")), patch.object(self.bot,"_ejecutar") as ejecutar:
            self.assertEqual(self.bot.comando("orden"), tg.NO_DISPONIBLE)
            ejecutar.assert_not_called()

    def test_aviso_unico(self):
        import threading
        import os
        for aviso in ("1", "0"):
            cierre = threading.Event()
            llamadas = []
            def api(metodo, params):
                llamadas.append(metodo)
                if metodo == "sendMessage":
                    self.assertEqual(params["chat_id"], 123)
                elif params["timeout"]:
                    cierre.set()
                return []
            self.bot.api = api
            with patch.dict(os.environ, SORA_TELEGRAM_AVISO=aviso):
                self.bot.escuchar(cierre)
            self.assertEqual(llamadas.count("getUpdates"), 2)
            self.assertEqual(llamadas.count("sendMessage"), int(aviso))

    def test_telegram_a_vrm_sin_eco(self):
        from modulo_vrm import PanelSora
        ui = self.bot.ui = PanelSora()
        ui.al_publicar = self.bot.publicar
        ui.enviar = Mock()
        self.bot.atender(self.msg | {"text":"/ayuda"})
        self.assertEqual(list(ui.historial), [("tu","/ayuda"), ("sora",tg.AYUDA)])
        self.assertTrue(self.bot.salida.empty())
        self.bot.api.assert_called_once()
        ui.enviar.assert_not_called()

    def test_vrm_a_telegram_en_orden(self):
        from modulo_vrm import PanelSora
        import threading
        cierre = threading.Event()
        ui = self.bot.ui = PanelSora()
        ui.al_publicar = self.bot.publicar
        ui.agregar_chat("tu","Hola desde PC")
        ui.agregar_chat("sora","Bienvenida")
        ui.agregar_chat("tu","mi contraseña es ejemplo")
        self.bot.api.assert_not_called()
        enviados = []
        def recibir(metodo, datos):
            enviados.append(datos)
            if len(enviados) == 3:
                cierre.set()
        self.bot.api.side_effect = recibir
        self.bot.sincronizar(cierre)
        self.assertEqual([m["chat_id"] for m in enviados], [123]*3)
        self.assertEqual([m["text"] for m in enviados[:2]], ["Tú (PC) · Hola desde PC", "Sora (PC) · Bienvenida"])
        self.assertNotIn("ejemplo", enviados[2]["text"])

    def test_voz_telegram_transcrita(self):
        self.bot.ui = Mock()
        with patch.object(self.bot, "transcribir", return_value="ayuda"), patch.object(tg, "respuesta_voz", return_value=b"ogg"):
            self.bot.atender(self.msg | {"voice":{"duration":2}})
        self.bot.ui.agregar_chat.assert_any_call("tu","ayuda",remoto=True)
        self.bot.ui.agregar_chat.assert_any_call("sora",tg.AYUDA,remoto=True)
