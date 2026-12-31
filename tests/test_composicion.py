import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import modulo_inteligencia as ia
from modulo_cerebro import consultar as consulta_real
import modulo_creativo as creativo
import modulo_proyectos as proyectos
import modulo_composicion as comp
from modulo_telegram import Bot

TEXTO = dict(habilidad="crear_archivo",parametros=dict(nombre="nota.txt",contenido="Hola"))
CHAT = dict(habilidad="telegram",de=1)
PDF = dict(habilidad="documento_crear",parametros=dict(tipo="pdf",tema="Luna"))
RECIBO = {"message_id":10,"document":{"file_id":"documento"}}


class Combinaciones(TestCase):
    def setUp(self):
        self.d = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(ia.HABILIDADES,proyectos.HABILIDADES | creativo.HABILIDADES))
        self.enterContext(patch.object(ia,"_pendiente",None))
        self.enterContext(patch.object(ia,"_tarea",None))
        self.enterContext(patch.object(proyectos,"resolver_ubicacion",return_value=str(self.d)))
        self.enterContext(patch.object(proyectos,"_estado",{}))
        self.enterContext(patch.object(ia.agente,"activo",return_value=True))
        self.enterContext(patch.object(ia.agente,"faltantes",return_value=[]))
        self.modelo = self.enterContext(patch.object(ia.modulo_cerebro,"consultar"))
        self.bot = Bot("falso","123")
        self.bot.api = Mock(return_value=RECIBO)
        self.orden = "Crea una nota que diga Hola y mándamela"
        self.plan(TEXTO,CHAT)

    def plan(self,*pasos):
        self.modelo.return_value=json.dumps(dict(pasos=pasos))

    def test_crear_telegram(self):
        self.assertIn("Confirmas",self.bot.comando(self.orden))
        self.assertFalse(list(self.d.iterdir()))
        self.bot.api.assert_not_called()
        self.assertIn("Telegram confirmó",self.bot.comando("sí"))
        self.assertEqual((self.d/"nota.txt").read_text(),"Hola\n")
        self.assertEqual(self.bot.api.call_args.args[2]["document"][0],"nota.txt")
        self.bot.comando("sí")
        self.bot.api.assert_called_once()

    def test_permiso_retirado_antes_del_envio(self):
        self.assertIn("Confirmas",self.bot.comando(self.orden))
        archivo = self.d/"nota.txt"
        with patch.object(ia.agente, "activo", side_effect=lambda k: k != "TAREAS" or not archivo.exists()):
            respuesta = self.bot.comando("sí")
        self.assertTrue(archivo.exists())
        self.assertIn("Detuve el plan", respuesta)
        self.bot.api.assert_not_called()

    def test_drive_revocado_y_restaurado_entre_pasos(self):
        import modulo_ajustes
        ajustes = modulo_ajustes.Ajustes(self.d/"ajustes.json")
        self.plan(TEXTO,dict(habilidad="drive", de=1))
        original = comp.comprobar
        def comprobar(ruta):
            firma = original(ruta)
            ajustes.guardar({"DRIVE":"0"})
            ajustes.guardar({"DRIVE":"1"})
            return firma
        with patch.dict("os.environ"), patch.object(comp, "comprobar", side_effect=comprobar), \
                patch.object(comp.drive, "subir") as subir:
            self.assertIn("Confirmas",self.bot.comando("Crea una nota que diga Hola y súbela a Drive"))
            self.assertIn("Cancelé",self.bot.comando("sí"))
        self.assertTrue((self.d/"nota.txt").exists())
        subir.assert_not_called()

    def test_cancelar(self):
        self.bot.comando(self.orden)
        self.bot.comando("no")
        self.assertFalse(list(self.d.iterdir()))
        self.bot.api.assert_not_called()

    def test_no_reutilizar_existente(self):
        (self.d/"nota.txt").write_text("privado")
        self.bot.comando(self.orden)
        self.assertIn("paso 1",self.bot.comando("sí"))
        self.bot.api.assert_not_called()

    def test_sin_recibo_detiene(self):
        self.plan(TEXTO,CHAT,dict(habilidad="drive",de=1))
        self.bot.api.return_value={}
        with patch.object(comp.drive,"subir") as subir:
            self.bot.comando(self.orden+" a Telegram y Drive")
            informe=self.bot.comando("sí")
            self.assertIn("nota.txt",informe)
            self.assertIn("paso 2",informe)
            subir.assert_not_called()
            self.bot.api.assert_called_once()

    def test_rechaza_plan_parcial_o_inventado(self):
        for paso in (dict(habilidad="terminal_ejecutar"),dict(habilidad="telegram",de=3),
                     dict(habilidad="drive",de=1),dict(CHAT,parametros={"archivo":"otro.txt"})):
            self.plan(TEXTO,paso)
            self.assertIn("validar",self.bot.comando(self.orden))
            self.assertIsNone(self.bot.pendiente)
        self.assertFalse(list(self.d.iterdir()))

    def test_pc_pdf_real(self):
        self.plan(PDF,CHAT)
        enviar=Mock(return_value=RECIBO)
        ctx={"transferencias_drive":comp.drive.Sesion(enviar)}
        mensajes=[]
        with patch.object(creativo,"_destino",return_value=(str(self.d/"luna.pdf"),None)), \
             patch.object(creativo,"_llm_json",return_value={"titulo":"Luna","secciones":[{"parrafos":["Luna llena"]}]}):
            ia.procesar("Hazme un PDF de la luna y pásamelo por Telegram",mensajes.append,ctx)
            self.assertIn("Confirmas",mensajes[-1])
            enviar.assert_not_called()
            ia.procesar("sí",mensajes.append,ctx)
            self.assertIn("Telegram confirmó",mensajes[-1])
            self.assertTrue(enviar.call_args.args[0].read_bytes().startswith(b"%PDF"))

    def test_cambio_entre_destinos(self):
        self.plan(TEXTO,CHAT,dict(habilidad="drive",de=1))
        def cambio(*args):
            (self.d/"nota.txt").write_text("otro")
            return RECIBO
        self.bot.api.side_effect=cambio
        with patch.object(comp.drive,"subir") as subir:
            self.bot.comando(self.orden+" por Telegram y Drive")
            self.assertIn("paso 3",self.bot.comando("sí"))
            subir.assert_not_called()

    def test_flujo_elegido_sin_palabras_clave(self):
        self.modelo.side_effect = ['{"acciones":[],"flujo_archivo":true}',self.modelo.return_value]
        vista = self.bot.comando("Que me llegue aquí una ficha de estudio de la luna")
        self.assertIn("Confirmas",vista)
        self.bot.api.assert_not_called()

    def test_reintenta_con_catalogo_completo(self):
        self.modelo.side_effect = ['{"acciones":[],"respuesta":"No tengo esa habilidad."}',
            '{"acciones":[{"habilidad":"crear_archivo","parametros":{"nombre":"cosas.txt"}}]}']
        self.assertEqual(ia.entender("genera una ficha")["acciones"][0]["habilidad"],"crear_archivo")
        self.assertEqual(self.modelo.call_count,2)

    def test_sin_comprobacion_no_continua(self):
        fallo = Mock(return_value=None)
        siguiente = Mock(return_value=True)
        with patch.dict(ia.HABILIDADES,dict(volumen=dict(fn=fallo),brillo=dict(fn=siguiente))):
            informe=self.bot._ejecutar([dict(habilidad=n,parametros={}) for n in ("volumen","brillo")],"orden")
            self.assertIn("No pude verificar",informe)
            siguiente.assert_not_called()

    def test_brillo_relee_dispositivo(self):
        import modulo_sistema as sistema
        for lectura, exito in (("50",True),("10",False)):
            with patch.object(sistema.shutil,"which",return_value=True),patch.object(sistema,"_ejecutar",
                    side_effect=[Mock(returncode=0,stdout=x) for x in ("100","10","",lectura)]):
                self.assertIs(sistema._brillo({"nivel":50},Mock(),{}),exito)

    def test_conversion_realiza_enlace_exacto(self):
        self.plan(TEXTO,dict(habilidad="documento_convertir",de=1,parametros=dict(a="pdf")),dict(CHAT,de=2))
        def convertir(p,hablar,ctx):
            self.assertEqual(Path(p["archivo"]),self.d/"nota.txt")
            ruta=self.d/"nuevo.pdf"
            ruta.write_bytes(b"contenido incorrecto")
            ctx["resultado_archivo"](ruta)
            return True
        with patch.dict(ia.HABILIDADES["documento_convertir"],fn=convertir):
            self.bot.comando("Crea una nota, conviértela a PDF y envíamela")
            self.assertIn("paso 2",self.bot.comando("sí"))
            self.bot.api.assert_not_called()

    def test_respuesta_del_proveedor(self):
        from modulo_cerebro import consultar
        self.assertIs(self.modelo,consultar)
        with patch.dict(ia.modulo_cerebro.KEYS,{"groq":"simulada"},clear=True), \
             patch.object(ia.modulo_cerebro,"_bloqueados",{}), \
             patch.object(ia.modulo_cerebro,"_llamar_openai_compat",return_value=self.modelo.return_value):
            salida=consulta_real("plan","prueba",modo_historial="composicion",usar_historial=False,json_mode=True)
            self.assertEqual(salida,self.modelo.return_value)

    def test_kde_no_afirma_recepcion(self):
        with patch("modulo_telefono.enviar",return_value=True):
            self.plan(TEXTO,dict(habilidad="kde",de=1))
            self.bot.comando("Crea una nota y mándamela por KDE")
            self.assertIn("Recepción sin confirmar",self.bot.comando("sí"))

    def test_correo_literal(self):
        self.plan(TEXTO,dict(habilidad="gmail",de=1,parametros=dict(asunto="Ejemplo")))
        with patch("modulo_cuenta.gmail") as gmail:
            vista=self.bot.comando("Crea una nota y mándala a ejemplo@example.org")
            self.assertIn("ejemplo@example.org",vista)
            gmail.assert_not_called()
            gmail.return_value.messages.return_value.send.return_value.execute.return_value={"id":"test"}
            self.assertIn("Gmail aceptó",self.bot.comando("sí"))
