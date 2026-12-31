from unittest import TestCase
from unittest.mock import Mock,patch
import modulo_iniciativa as ini
import modulo_inteligencia as ia
import modulo_cerebro as c
import modulo_vrm
import modulo_ia_web as web

class Turnos(TestCase):
    def setUp(self):
        self.t=0
        self.i=ini.Iniciativa(lambda:self.t, civil=lambda:Mock(tm_hour=12, tm_min=0))
        self.i.pausa=65
        self.i.activa=True

    def test_no_insiste(self):
        self.i.proponer("tema","respuesta","Un dato adicional.")
        self.t=64
        self.assertEqual(self.i.revisar(False),(False,""))
        self.t=66
        self.assertEqual(self.i.revisar(True),(False,""))
        self.assertEqual(self.i.revisar(False),(False,"Un dato adicional."))
        self.t=300
        self.assertEqual(self.i.revisar(False),(True,""))

    def test_pausa_y_cancelacion(self):
        for cancelar in (self.i.entrada,lambda:self.i.configurar("Solo responde")):
            self.i.proponer("hola","Hola","")
            cancelar()
            self.t+=70
            self.assertFalse(self.i.revisar(False)[1])
        self.i.configurar("Activa la iniciativa")
        self.t+=70
        self.assertTrue(self.i.revisar(False)[1])

    def test_ordenes(self):
        self.assertTrue(ini.es_cierre("¡Ciérrate!"))
        self.assertFalse(ini.es_cierre("no te cierres"))
        self.assertTrue(ia._charla_breve("cuenta un chiste"))
        self.assertEqual(ia._orden_directa("abre la calculaadora")[1]["app"],"calculadora")
        self.assertEqual(ia._orden_directa("sube el volumen aal 200")[0],"aviso")
        self.assertEqual(ia._orden_directa("baja el volumen al 70")[1]["nivel"],70)
        self.assertIsNone(ia._orden_directa("abre minecraft y luego firefox"))

    def test_web(self):
        voz,mostrar=Mock(),Mock()
        texto="Información suficiente para responder la pregunta. "*40
        with patch.object(web,"_preguntar",return_value=dict(ok=True,texto=texto)),patch.object(web,"_guardar_url"),patch.object(web,"_elegir_formato") as preguntar,patch.dict(web.os.environ,SORA_LECTURA_WEB="resumen"):
            web._consultar({"pregunta":"ejemplo"},voz,{"mostrar":mostrar,"resumir":lambda t:"Respuesta breve."})
            preguntar.assert_not_called()
            voz.assert_called_once_with("Respuesta breve.")
            self.assertGreater(len(mostrar.call_args.args[0]),350)

    def test_404(self):
        with patch.dict(c._bloqueados,{},clear=True):
            c._marcar_fallo("groq",c.ErrorProveedor("prueba",404))
            self.assertGreater(c._bloqueados["groq"],c.time.time())

    def test_borrador(self):
        p=modulo_vrm.PanelSora()
        p.enviar=Mock()
        p.recibir({"accion":"escribiendo","texto":True})
        self.assertTrue(p.escribiendo)
        p.recibir({"accion":"texto","texto":"prueba"})
        self.assertFalse(p.escribiendo)
        p.inactiva=True
        self.assertTrue(p.datos()["inactiva"])

    def test_cierre_inmediato(self):
        import ast
        from pathlib import Path
        ruta=Path(__file__).resolve().parents[1]/"sora.py"
        arbol=ast.parse(ruta.read_text())
        fn=next(n for n in arbol.body if getattr(n,"name","")=="despachar_texto")
        salir=Mock()
        entorno={"modulo_iniciativa":ini,"apagar_sora":salir}
        exec(compile(ast.Module(body=[fn],type_ignores=[]),str(ruta),"exec"),entorno)
        entorno["despachar_texto"]("ciérrate")
        salir.assert_called_once()

    def test_respuesta_con_aporte(self):
        with patch.object(ia,"entender",return_value=dict(acciones=[],respuesta="Soy Sora.",aporte="Podemos inventar algo.")),patch.object(c,"recordar_turno"):
            ia.procesar("quien eres",Mock(),dict(proponer=self.i.proponer))
        self.t=67
        self.assertEqual(self.i.revisar(False)[1],"Podemos inventar algo.")
