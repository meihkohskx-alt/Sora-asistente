from pathlib import Path
import os
import time
from unittest import TestCase
from unittest.mock import Mock, patch

import modulo_inteligencia as ia
import modulo_manana as manana
import modulo_permisos as permisos
import modulo_telegram as tg


class Inventario(TestCase):
    def test_cubre_el_registro_real_sin_ejecutar(self):
        with patch.dict(ia.HABILIDADES, clear=True), patch.dict(ia._grupos, clear=True):
            ia.registrar_base()
            fichas = permisos.inventario(ia)
            self.assertTrue(set(ia.HABILIDADES) | set(ia._EXPRESAS) | set(ia.modulo_aprendizaje.LOCALES) <= fichas.keys())
            self.assertTrue({"conector."+s for s in ia.modulo_conectores.SERVICIOS} <= fichas.keys())
            self.assertTrue({"entrega."+s for s in ia.modulo_composicion.DESTINOS} <= fichas.keys())
            self.assertNotIn("Telegram", fichas["terminal_ejecutar"].canales)
            self.assertIn("Telegram", fichas["hora_actual"].canales)
            self.assertEqual(fichas["blender"].controles, "ACCION_BLENDER, MCP, BLENDER")
            self.assertEqual(fichas["gmail.enviar"].controles, "CORREO")
            self.assertEqual(fichas["drive.compartir"].confirmacion, "sí")
            self.assertIn("DRIVE", fichas["entrega.drive"].controles)
            self.assertEqual(fichas["discord.crear_canal"].confirmacion, "sí")
            ruta = Path(__file__).resolve().parents[1]/"docs/permisos.md"
            self.assertEqual(ruta.read_text(), permisos.documento(ia))


class Revocacion(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, SORA_TAREAS="1", SORA_AGENTE_ATLAS="1", SORA_RESUMEN="1"))
        self.enterContext(patch.object(ia, "_pendiente", None))
        self.enterContext(patch.object(ia, "_tarea", None))
        self.enterContext(patch.object(ia.modulo_cerebro, "recordar_turno"))
        self.enterContext(patch.object(ia.agente, "faltantes", return_value=[]))
        self.voz = Mock()
        self.uno, self.dos = Mock(return_value=True), Mock(return_value=True)
        self.enterContext(patch.dict(ia.HABILIDADES, {
            "hora_actual": {"fn": self.uno, "desc": "hora"},
            "fecha_actual": {"fn": self.dos, "desc": "fecha"},
        }, clear=True))
        self.plan = [dict(habilidad=h, parametros={}) for h in ia.HABILIDADES]

    def test_desactivar_tareas_conserva_la_orden_individual(self):
        os.environ["SORA_TAREAS"] = "0"
        ia._ejecutar(self.plan, 0, "dos", self.voz, {})
        self.uno.assert_not_called()
        self.dos.assert_not_called()
        ia._ejecutar(self.plan[:1], 0, "hora", self.voz, {})
        self.uno.assert_called_once()

    def test_retirar_permiso_entre_pasos(self):
        def revocar(*args):
            os.environ["SORA_TAREAS"] = "0"
            return True
        self.uno.side_effect = revocar
        tarea = ia.agente.Tarea(self.plan)
        ia._pasos(self.plan, 0, "dos", self.voz, {}, None, tarea)
        self.assertTrue(tarea.terminada)
        self.assertIn("ejecutados: 1", self.voz.call_args.args[0])
        self.dos.assert_not_called()

    def test_retirar_permiso_antes_del_reintento(self):
        self.uno.return_value = False
        tarea = ia.agente.Tarea(self.plan)
        def revocar(_):
            os.environ["SORA_TAREAS"] = "0"
            return False
        with patch.object(tarea.cancelada, "wait", side_effect=revocar) as espera:
            ia._pasos(self.plan, 0, "dos", self.voz, {}, None, tarea)
        espera.assert_called_once()
        self.uno.assert_called_once()
        self.dos.assert_not_called()

    def test_atlas_revocado_entre_las_dos_confirmaciones(self):
        ia.HABILIDADES["hora_actual"]["confirmar"] = "¿Confirmas?"
        ia._pendiente = dict(atlas=True, acciones=self.plan[:1], cmd="prueba", t=time.time())
        ia._resolver_pendiente("sí", self.voz, {})
        self.assertTrue(ia.hay_confirmacion_pendiente())
        os.environ["SORA_AGENTE_ATLAS"] = "0"
        ia._resolver_pendiente("sí", self.voz, {})
        self.assertIsNone(ia._pendiente)
        self.uno.assert_not_called()

    def test_telegram_revalida_al_confirmar(self):
        bot = tg.Bot("falso","123")
        bot.pendiente = (time.monotonic(), self.plan, "prueba", ia.vigencia_plan(self.plan))
        os.environ["SORA_TAREAS"] = "0"
        self.assertIn("desactivadas", bot.comando("sí"))
        self.uno.assert_not_called()
        self.assertIsNone(bot.pendiente)

    def test_filtra_herramientas_y_denega_orden_directa(self):
        os.environ["SORA_MCP"] = "0"
        ia.HABILIDADES["blender"] = dict(fn=self.dos, desc="Blender")
        self.assertNotIn("blender", ia.habilitadas())
        self.assertNotIn("blender", ia.construir_catalogo())
        ia._ejecutar([dict(habilidad="blender", parametros={})], 0, "escena", self.voz, {})
        self.dos.assert_not_called()

    def test_revocar_capturas_impide_confirmar_transmision(self):
        import modulo_vista_telegram as vista
        bot = tg.Bot("falso", "123")
        with patch.dict(os.environ, SORA_ESCRITORIO="1", SORA_MODULO_VISION="1"), \
                patch.object(vista, "destino_local", return_value="prueba"), \
                patch.object(vista.shutil, "which", return_value="grabador"), \
                patch("sora_comun.monitor_enfocado", return_value={"name":"pantalla"}), \
                patch.object(vista.subprocess, "run") as sesion, patch.object(vista, "mostrar_indicador") as indicador:
            sesion.return_value.stdout = "Active=yes\nLockedHint=no"
            self.assertIn("720p",bot.comando("/verpc"))
            os.environ["SORA_MODULO_VISION"] = "0"
            bot.comando("sí")
            indicador.assert_not_called()
            self.assertFalse(vista.disponible())

    def test_el_resumen_respeta_modulos_privados(self):
        with patch.dict(os.environ, SORA_MODULO_CALENDARIO="0", SORA_MODULO_PRODUCTIVIDAD="0"), \
                patch.object(manana,"clima",return_value="sol"), patch.object(manana,"noticias",return_value="titulares"), \
                patch.object(manana.modulo_calendario,"_consultar") as agenda, \
                patch.object(manana.modulo_productividad,"_correo_resumen") as correo, patch("os.path.isfile",return_value=True):
            self.assertTrue(manana.resumen({}, self.voz, {}))
            agenda.assert_not_called()
            correo.assert_not_called()
            self.voz.assert_any_call("titulares")


class Confirmaciones(TestCase):
    def setUp(self):
        from tempfile import TemporaryDirectory
        from modulo_ajustes import Ajustes
        self.enterContext(patch.dict(os.environ, SORA_MODULO_APPS="1", SORA_DRIVE="1", SORA_CORREO="1",
                                     SORA_TAREAS="1", SORA_INVESTIGACION="1", SORA_HABILIDADES_APRENDIDAS="1"))
        ruta = Path(self.enterContext(TemporaryDirectory()))/"ajustes.json"
        self.ajustes = Ajustes(ruta)
        self.ejecutar = Mock(return_value=True)
        self.enterContext(patch.object(ia, "_pendiente", None))
        self.enterContext(patch.object(ia, "_tarea", None))
        self.enterContext(patch.object(ia.modulo_cerebro, "recordar_turno"))
        self.enterContext(patch.dict(ia.HABILIDADES, {"abrir_app":dict(desc="Abrir", fn=self.ejecutar, confirmar="¿Abrir?")}))
        self.enterContext(patch.dict(ia._grupos, {"abrir_app":"apps"}))
        self.plan = [dict(habilidad="abrir_app", parametros={"app":"Editor"})]
        self.voz = Mock()

    def cambiar(self, clave):
        for valor in ("0","1"):
            self.ajustes.guardar({clave:valor})
            self.assertEqual(self.ajustes.valores[clave],valor)

    def test_pc_exige_una_peticion_nueva(self):
        ia._ejecutar(self.plan, 0, "abre editor", self.voz, {})
        self.cambiar("MODULO_APPS")
        ia._resolver_pendiente("sí", self.voz, {})
        self.ejecutar.assert_not_called()
        self.voz.assert_called_with(permisos.REVOCADA)
        ia._ejecutar(self.plan, 0, "abre editor", self.voz, {})
        ia._resolver_pendiente("sí", self.voz, {})
        self.ejecutar.assert_called_once()

    def test_telegram_descarta_la_pregunta_anterior(self):
        bot = tg.Bot("falso","123")
        with patch.object(bot, "_plan", return_value=(self.plan,"")):
            bot.comando("abre editor")
        self.assertIsNotNone(bot.pendiente)
        self.cambiar("MODULO_APPS")
        self.assertEqual(bot.comando("sí"), permisos.REVOCADA)
        self.ejecutar.assert_not_called()
        self.assertIsNone(bot.pendiente)

    def test_cuenta_y_transferencia(self):
        import modulo_drive as drive
        plan = drive.PlanCuenta("¿Enviar?", self.ejecutar, control="CORREO")
        nube = drive.Plan("¿Subir?", self.ejecutar, controles=("DRIVE",))
        self.cambiar("CORREO")
        self.assertEqual(plan.ejecutar(), permisos.REVOCADA)
        self.cambiar("DRIVE")
        self.assertEqual(nube.ejecutar(), permisos.REVOCADA)
        self.ejecutar.assert_not_called()

    def test_otros_ajustes_y_guardados_fallidos_no_revocan(self):
        ia._ejecutar(self.plan, 0, "abre editor", self.voz, {})
        self.cambiar("CORREO")
        self.ajustes.guardar({"MODULO_APPS":"1"})
        with patch("modulo_ajustes.os.replace",side_effect=OSError):
            self.assertTrue(self.ajustes.guardar({"MODULO_APPS":"0"})["aviso"])
        ia._resolver_pendiente("sí", self.voz, {})
        self.ejecutar.assert_called_once()

    def test_seguimiento_pierde_autorizacion_durante_consulta(self):
        pedido = ("tema","standard",False)
        ctx = {"al_informar":Mock()}
        tarea = ia.agente.Tarea([{"habilidad":"investigar"}])
        m = ia.modulo_misiones
        with patch.object(m, "_plan", return_value=([("noticias","tema")],[dict(estado="ACTUAL",descripcion="tema",id=1)])), \
                patch.object(m, "_recoger", side_effect=lambda *_: self.cambiar("INVESTIGACION")) as recoger, \
                patch.object(m, "_informe") as informe:
            m._trabajar(tarea,pedido,Mock(),ctx,m.permisos_investigacion(pedido,ctx))
        recoger.assert_called_once()
        informe.assert_not_called()
        ctx["al_informar"].assert_not_called()
        self.assertEqual(tarea.fase, "Cancelada")

    def test_desactivar_telegram_cierra_solo_el_bot_anterior(self):
        import configurar_sora as config
        carpeta = self.ajustes.ruta.parent
        bot = tg.Bot("prueba","123")
        with patch.object(config,"CARPETA",carpeta), patch.object(config,"INICIO",carpeta/"inicio.json"):
            config.guardar({}, telegram_activo=False)
        with patch.object(tg.requests, "post") as post:
            with self.assertRaises(PermissionError):
                bot.api("getUpdates",{})
            post.assert_not_called()
        self.assertIn("cerrada",bot.comando("/ayuda"))
        self.assertTrue(tg.Bot("prueba","123").sesion.vigente())

    def test_aprendizaje_revocado_antes_de_probar(self):
        import modulo_aprendizaje as aprender
        def confirmar(_):
            self.cambiar("HABILIDADES_APRENDIDAS")
            return "sí"
        with patch.object(aprender, "BASE", self.ajustes.ruta.parent/"prueba.sqlite3"), \
                patch("modulo_codigo.generar",return_value="print(2)"), patch.object(aprender,"probar") as probar:
            aprender._proponer(dict(nombre="ejemplo",objetivo="dos"),self.voz,dict(preguntar=confirmar,mostrar=Mock()))
            probar.assert_not_called()
            self.assertIn("cancelada", self.voz.call_args.args[0])
