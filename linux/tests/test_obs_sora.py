from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

import modulo_inteligencia as ia
import modulo_obs as obs
from modulo_telegram import Bot


class Video(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.object(obs, "TEMP", self.base))
        self.enterContext(patch.object(Path,"home",return_value=self.base))
        self.timer = self.enterContext(patch.object(obs.threading, "Timer"))
        self.g = obs.Gestor()
        self.ctx = {"gestor_obs": self.g}
        self.bot = Bot("prueba","1",self.ctx)
        self.bot.api = Mock()
        self.archivo = self.base/"Sora_prueba.mp4"
        self.archivo.write_bytes(b"video")
        self.clip = obs.Clip(self.archivo,set())

    def test_cuatro_modos(self):
        for frase,pc,mic in [("",False,False),("con sonido",True,False),("con audio sin micrófono",True,False),
                             ("con el micrófono",False,True),("con audio del micrófono",False,True),
                             ("con sonido y mi voz",True,True),("sin audio ni micro",False,False),
                             ("con micrófono pero sin sonido",False,True),("con sonido y el micro apagado",True,False)]:
            with self.subTest(frase=frase):
                pedido = obs.interpretar("Graba mi pantalla cinco segundos "+frase,"telegram")
                self.assertEqual((pedido.segundos,pedido.sonido,pedido.micro),(5,pc,mic))
                c=Mock()
                c.get_special_inputs.return_value=SimpleNamespace(desktop1="equipo",mic1="voz")
                estados={}
                c.set_input_mute.side_effect=estados.__setitem__
                c.get_input_mute.side_effect=lambda k:SimpleNamespace(input_muted=estados[k])
                obs.configurar_audio(c,pedido)
                self.assertEqual(estados,{"equipo":not pc,"voz":not mic})

    def test_flujo_telegram(self):
        with patch.object(obs,"grabar",return_value=self.clip) as grabar:
            plan = self.bot.comando("Sora graba mi pantalla por 5 segundos y mándamelo")
            self.assertIn("5 s",plan)
            self.assertIn("Telegram",plan)
            grabar.assert_not_called()
            self.bot.comando("sí")
            self.g.hilo.join(2)
            self.assertEqual(grabar.call_args.args[0],obs.Pedido(5,destino="telegram"))
            self.assertEqual(self.bot.api.call_args_list[0].args[0],"sendDocument")
            self.assertIn("¿Guardo",self.bot.api.call_args.args[1]["text"])
            self.assertIsNone(self.g.preparar("sí","pc",print))
            self.assertTrue(self.archivo.exists())
            self.assertIn("Descarté",self.bot.comando("no"))
            self.assertFalse(self.archivo.exists())

    def test_confirmacion_pc_y_guardado(self):
        salida=Mock()
        with patch.object(ia,"_pendiente",None),patch.object(obs,"grabar",return_value=self.clip):
            ia.procesar("Graba mi pantalla por 10 segundos con sonido",salida,self.ctx)
            self.assertTrue(ia.hay_confirmacion_pendiente())
            self.bot.comando("sí")
            self.assertIsNone(self.g.hilo)
            ia.procesar("sí",salida,self.ctx)
            self.g.hilo.join(2)
            ia.procesar("sí",salida,self.ctx)
            self.assertTrue((self.base/"Vídeos/Sora"/self.archivo.name).is_file())

    def test_guardar_sin_preguntar(self):
        with patch.object(obs,"grabar",return_value=self.clip):
            self.bot.comando("graba un minuto con microfono y guardalo")
            self.bot.comando("si")
            self.g.hilo.join(2)
            self.assertTrue((self.base/"Vídeos/Sora"/self.archivo.name).is_file())
            self.assertFalse(self.g.pendientes)

    def test_revocar_drive_mientras_graba(self):
        import modulo_ajustes
        import modulo_permisos
        ajustes = modulo_ajustes.Ajustes(self.base/"preferencias.json")
        def grabar(*args):
            ajustes.guardar({"DRIVE":"0"})
            ajustes.guardar({"DRIVE":"1"})
            return self.clip
        with patch.dict("os.environ"), patch.object(obs,"grabar",side_effect=grabar), \
                patch.object(obs.drive, "subir") as subir:
            self.g._trabajar(obs.Pedido(5,destino="drive"),"pc",Mock(),modulo_permisos.Vigencia(("DRIVE",)))
        subir.assert_not_called()
        self.assertTrue(self.archivo.exists())

    def test_envio_fallido(self):
        self.g.enviar_chat=Mock(side_effect=TimeoutError)
        with patch.object(obs,"grabar",return_value=self.clip):
            self.g._trabajar(obs.Pedido(5,destino="telegram",guardar="no"),"telegram",Mock())
        self.assertTrue(self.g.espera("telegram"))
        self.assertTrue(self.archivo.is_file())

    def test_seguridad_temporal(self):
        with self.assertRaises(obs.Aviso):
            obs.Clip(self.archivo,{self.archivo.name})
        self.archivo.write_bytes(b"otro contenido")
        with self.assertRaises(obs.Aviso):
            self.clip.resolver(False)
        self.assertTrue(self.archivo.is_file())

    def test_pausa_y_fin(self):
        self.g.origen="telegram"
        self.bot.comando("pausa la grabación")
        self.assertTrue(self.g.pausa.is_set())
        self.bot.comando("reanuda la grabación")
        self.assertFalse(self.g.pausa.is_set())
        self.bot.comando("detén la grabación")
        self.assertTrue(self.g.detener.is_set())

    def test_no_interrumpe_grabacion_previa(self):
        c=Mock()
        c.get_record_status.return_value.output_active=True
        with patch.object(obs,"conectar",return_value=c),self.assertRaises(obs.Aviso):
            obs.grabar(obs.Pedido(),Mock(),Mock(),print)
        c.start_record.assert_not_called()
        c.stop_record.assert_not_called()
        c.set_input_mute.assert_not_called()

    def test_caduca_solo_la_copia_correcta(self):
        self.g.pendientes["pc"]=(self.clip,True)
        self.g._vencer("pc",object())
        self.assertTrue(self.archivo.is_file())
        self.g._vencer("pc",self.clip)
        self.assertFalse(self.archivo.is_file())

    def test_destinos(self):
        for frase,destino in [("y mandamelo","telegram"),("y pasamelo por KDE","kde"),("y subelo a Drive","drive")]:
            pedido=obs.interpretar("graba 1 minuto y 5 segundos "+frase,"telegram")
            self.assertEqual((pedido.segundos,pedido.destino),(65,destino))


class CierreInactivo(unittest.TestCase):
    def setUp(self):
        self.proc = Mock(pid=42)
        self.proc.poll.return_value = None
        self.c = self.enterContext(patch.object(obs, "conectar")).return_value
        self.c.get_profile_list.return_value.current_profile_name = obs.NOMBRE
        self.c.get_scene_collection_list.return_value.current_scene_collection_name = obs.NOMBRE
        self.c.get_record_status.return_value.output_active = False
        self.c.get_stream_status.return_value.output_active = False
        self.c.get_virtual_cam_status.return_value.output_active = False
        self.c.get_output_list.return_value.outputs = [{"outputActive": False}]
        self.reloj = 0
        self.enterContext(patch.object(obs, "_ultimo_uso", 0))
        self.visible = self.enterContext(patch.object(obs, "_visible", return_value=False))
        self.enterContext(patch.object(obs.time, "monotonic", side_effect=lambda: self.reloj))
        self.enterContext(patch.object(obs.time, "sleep", side_effect=self.avanzar))

    def avanzar(self, n):
        self.reloj += n
        if self.reloj > 120:
            self.proc.poll.return_value = 0

    def test_espera_desde_ultima_grabacion(self):
        with patch.object(obs,"_ultimo_uso",29):
            obs._vigilar(self.proc,60)
        self.assertEqual(self.reloj,90)
        self.proc.send_signal.assert_called_once_with(obs.signal.SIGINT)

    def test_ocupado(self):
        for salida in (self.c.get_record_status,self.c.get_stream_status,self.c.get_virtual_cam_status):
            salida.return_value.output_active = True
            self.assertFalse(obs._libre(self.c))
            salida.return_value.output_active = False
        self.c.get_output_list.return_value.outputs = [{"outputActive":True}]
        obs._vigilar(self.proc,60)
        self.proc.send_signal.assert_not_called()

    def test_visible(self):
        self.visible.return_value = True
        obs._vigilar(self.proc,60)
        self.proc.send_signal.assert_not_called()

    def test_sin_conexion(self):
        self.c.get_record_status.side_effect = TimeoutError
        obs._vigilar(self.proc,60)
        self.proc.send_signal.assert_not_called()

    def test_desactivado(self):
        with patch.dict(obs.os.environ, SORA_OBS_CIERRE_MINUTOS="0"), patch.object(obs.subprocess,"Popen"), patch.object(obs.threading,"Thread") as hilo:
            obs._abrir_obs()
            hilo.assert_not_called()
