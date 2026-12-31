from datetime import datetime,timedelta
import unittest
from unittest.mock import patch,Mock
import modulo_inteligencia as ia
import modulo_conectores as c
import modulo_telegram as tg


class Historial(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(ia.HABILIDADES,c.HABILIDADES))
        self.enterContext(patch.object(ia,"_pendiente",None))
        self.enterContext(patch.object(ia.modulo_cerebro,"recordar_turno"))
        self.bot=tg.Bot("prueba","1")

    def test_estado_no_inicia(self):
        with patch.object(c.local,"registro",return_value="Registro inactivo.") as estado:
            respuesta=self.bot.comando("/historial")
            self.assertIn("Screenpipe",respuesta)
            self.assertIn("ActivityWatch",respuesta)
            self.assertEqual([x.args[1] for x in estado.call_args_list],["estado","estado"])

    def test_control(self):
        with patch.object(c.local,"registro",return_value="Respuesta simulada") as registro:
            for nombre,servicio in (("Screenpipe","screenpipe"),("ActivityWatch","activitywatch")):
                self.assertIn("registro local",self.bot.comando("inicia "+nombre))
                registro.assert_not_called()
                self.bot.comando("sí")
                registro.assert_called_once_with(servicio,"iniciar")
                registro.reset_mock()
                self.bot.comando("detén "+nombre)
                registro.assert_called_once_with(servicio,"detener")
                registro.reset_mock()

    def test_consulta(self):
        with patch.object(c,"buscar_pantalla",return_value="ejemplo\ntoken privado") as buscar:
            self.assertIn("fragmentos",self.bot.comando("busca en mi historial de pantalla ejemplo"))
            buscar.assert_not_called()
            self.assertEqual(self.bot.comando("sí"),"ejemplo\n[contenido sensible omitido]")

    def test_ventanas(self):
        with patch.object(c,"actividad",return_value="Krita") as actividad:
            self.assertIn("títulos",self.bot.comando("qué aplicaciones estaba usando"))
            actividad.assert_not_called()
            self.assertEqual(self.bot.comando("sí"),"Krita")

    def test_suma_sin_solapar(self):
        ayer=(datetime.now()-timedelta(days=1)).replace(hour=10,minute=0)
        def evento(nombre,inicio):
            return {"timestamp":(ayer+timedelta(seconds=inicio)).astimezone().isoformat(),"duration":90,
                    "data":{"app":nombre,"title":"contenido privado"}}
        with patch.object(c,"consultar",side_effect=[{"a":{"type":"currentwindow"}},[evento("Krita",0),evento("Krita",30),evento("OBS",0)]]):
            resultado=self.bot.comando("cuánto tiempo usé Krita ayer")
            self.assertIsNone(self.bot.pendiente)
            self.assertIn("Krita · 2 min",resultado)
            self.assertNotIn("OBS",resultado)
            self.assertNotIn("privado",resultado)

    def test_cierre(self):
        procesos=[Mock(),Mock()]
        for p in procesos:
            p.poll.return_value=None
        with patch.dict(c.local._servicios,{"activitywatch":procesos},clear=True):
            c.local.cerrar_servicios()
            for p in procesos:
                p.terminate.assert_called_once()

    def test_inicio_automatico(self):
        import threading
        with patch.dict(c.os.environ,{"SORA_ACTIVITYWATCH_INICIO":"1"}),patch.object(c.local,"registro") as iniciar:
            cierre=threading.Event()
            c.local.iniciar_actividad(cierre,Mock()).join(2)
            iniciar.assert_called_once_with("activitywatch","iniciar")
            iniciar.reset_mock()
            cierre.set()
            c.local.iniciar_actividad(cierre,Mock()).join(2)
            iniciar.assert_not_called()
        with patch.dict(c.os.environ,{"SORA_ACTIVITYWATCH_INICIO":"0"}):
            self.assertIsNone(c.local.iniciar_actividad(threading.Event(),Mock()))

    def test_python_krita_sin_confirmar(self):
        anterior=(datetime.now()-timedelta(days=1)).replace(hour=12,minute=0)
        eventos=[{"timestamp":(anterior+timedelta(minutes=i)).astimezone().isoformat(),
                  "duration":60,"data":{"app":app,"title":titulo}} for i,(app,titulo) in enumerate([
                      ("code","documento.py - VS Code"),("firefox","tutorial python"),
                      ("kitty","bash"),("org.kde.krita","pintura"),("pycharm","Proyecto")])]
        with patch.object(c,"consultar",side_effect=[{"x":{"type":"currentwindow"}},eventos]):
            r=self.bot.comando("Sora cuánto tiempo estuve usando Python o Kritan ayer")
        self.assertIn("Python · 2 min",r)
        self.assertIn("Krita · 1 min",r)
        self.assertNotIn("documento.py",r)
        self.assertIsNone(self.bot.pendiente)

    def test_escritorio_respuesta_directa(self):
        hablar=Mock()
        with patch.object(c,"tiempo_aplicaciones",return_value="Krita · 2 min"):
            ia.procesar("cuánto tiempo estuve usando krita",hablar,{})
            hablar.assert_called_with("Krita · 2 min")
            self.assertFalse(ia.hay_confirmacion_pendiente())
