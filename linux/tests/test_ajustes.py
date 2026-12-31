"""Recorridos del chat de Sora y de las preferencias, sin red ni credenciales."""
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch

import modulo_ajustes as ajustes
import modulo_aportes as aportes
import modulo_cerebro as cerebro
import modulo_ia_web as web
import modulo_iniciativa
import modulo_inteligencia as ia
import modulo_vrm


class Ordenes(unittest.TestCase):
    def setUp(self):
        self.voz = Mock()
        self.ctx = {"mostrar": Mock()}
        self.enterContext(patch.dict(os.environ, SORA_AYUDA_APORTES="1", SORA_PENDIENTES="1",
                                     SORA_CONSULTAS_PUBLICAS="1", SORA_LECTURA_WEB="preguntar"))
        self.enterContext(patch.object(ia, "_pendiente", None))
        self.enterContext(patch.object(ia, "_tarea", None))
        self.enterContext(patch.object(cerebro, "consultar", side_effect=AssertionError("Se llamó a la IA")))

    def test_ayuda_y_lectura(self):
        for frase in ("sora lista las funciones nuevaas", "Sora, lista las funciones nuevas."):
            ia.procesar(frase, self.voz, self.ctx)
            self.assertIn("Agrega tarea", self.ctx["mostrar"].call_args.args[0])
            ia.procesar("lee el resultaado", self.voz, self.ctx)
            self.assertIn("Agrega tarea", self.voz.call_args.args[0])
        ia.procesar("léeme el resultado", self.voz, {})
        self.assertIn("Todavía", self.voz.call_args.args[0])

    def test_solo_voz(self):
        self.ctx["solo_voz"] = lambda: True
        ia.procesar("lista las funciones nuevas", self.voz, self.ctx)
        self.ctx["mostrar"].assert_not_called()
        self.assertIn("Agrega tarea", self.voz.call_args.args[0])

    def test_clima(self):
        with patch("modulo_manana.requests.get") as get:
            get.return_value.json.return_value = {"daily":dict(temperature_2m_min=[23],
                temperature_2m_max=[34], precipitation_probability_max=[52])}
            for cmd in ("cual es el clima hoy", "que clima hay hoy", "¿Cómo está el clima?"):
                ia.procesar(cmd, self.voz, self.ctx)
                self.assertIn("52 por ciento", self.voz.call_args.args[0])
            self.assertEqual(get.call_count, 3)
            get.side_effect = TimeoutError
            ia.procesar("clima de hoy", self.voz, self.ctx)
            self.assertIn("conexión", self.voz.call_args.args[0])
            with patch.dict(os.environ, SORA_CONSULTAS_PUBLICAS="0"):
                ia.procesar("clima hoy", self.voz, self.ctx)
                self.assertIn("desactivada", self.voz.call_args.args[0])
                self.assertEqual(get.call_count, 4)

    def test_cambio_de_orden(self):
        orden = "Sora, lista las funciones nuevas."
        pregunta, cola = Mock(return_value=orden), Mock()
        self.ctx.update(preguntar=pregunta, encolar_orden=cola)
        respuesta = "Una consulta anterior. " * 100
        self.assertEqual(web._entregar("pregunta", respuesta, self.ctx, self.voz), "")
        cola.assert_called_once_with(orden)
        pregunta.assert_called_once()
        self.voz.assert_not_called()
        pregunta.return_value = "lee el resultado"
        self.assertEqual(web._entregar("pregunta", respuesta, self.ctx, self.voz), respuesta)
        self.voz.assert_called_once_with(respuesta)

    def test_no_deforma_argumentos(self):
        self.assertEqual(aportes.orden("agrega tarea leer sobre Google")[1]["args"], ("leer sobre Google",))
        self.assertEqual(aportes.orden("clima en Mérida")[1]["op"], "clima")
        self.assertIsNone(aportes.orden("lista las funciones nuevas y elimina todo"))


class Preferencias(unittest.TestCase):
    def setUp(self):
        carpeta = self.enterContext(tempfile.TemporaryDirectory())
        self.ruta = Path(carpeta)/"sub"/"ajustes.json"
        self.enterContext(patch.dict(os.environ, SORA_PAUSA="40", SORA_OPENANI="opcional",
                                     SORA_INICIATIVA="1", SORA_PROVEEDOR="auto"))
        self.a = ajustes.Ajustes(self.ruta, {"gemini"})
        self.a.iniciativa = modulo_iniciativa.Iniciativa()
        self.panel = modulo_vrm.PanelSora()
        self.panel.enviar = Mock()
        self.panel.configurar(self.a)

    def guardar(self, **valores):
        self.panel.recibir(dict(accion="ajustes", texto=valores))
        self.panel.enviar.assert_not_called()
        return self.panel.datos()["config"]

    def test_modulos_preservan_nucleo_y_preferencias(self):
        import modulo_apps, modulo_tiempo, modulo_musica
        with patch.dict(ia.HABILIDADES, clear=True), patch.dict(ia._grupos, clear=True):
            ia.registrar(modulo_apps, modulo_tiempo, modulo_musica)
            campos = {k:"0" for k,s in self.a.campos.items() if s["grupo"]=="Módulos"}
            self.assertTrue(campos)
            self.assertTrue(all(self.a.campos[k]["nota"] for k in campos))
            self.assertTrue(self.guardar(MODULO_CHAT="0")["aviso"])
            self.assertFalse(self.guardar(**campos)["aviso"])
            self.assertEqual(ajustes.Ajustes(self.ruta).valores["MODULO_APPS"],"0")
            self.assertTrue({"salir_de_sora","hora_actual","alarma_cancelar"} <= ia.habilitadas())
            self.assertNotIn("abrir_app",ia.construir_catalogo())
            self.assertNotIn("musica_youtube",ia.catalogo_para_documento())
            self.assertFalse(ia.bloqueo_modulo(ia.intencion_por_reglas("detén la música")))
            self.assertTrue(ia.bloqueo_modulo(ia.intencion_por_reglas("reanuda la música")))
            self.assertEqual(ia._orden_directa("qué puedes hacer")[0],"aviso")
            with patch.object(ia,"_pendiente",None), patch.object(ia,"_tarea",None), \
                    patch.object(ia,"entender",side_effect=AssertionError("No consultar el modelo")), \
                    patch.object(ia,"_ejecutar") as ejecutar:
                ia.procesar("detén la música",Mock(),{})
                self.assertEqual(ejecutar.call_args.args[0][0]["parametros"]["accion"],"detener")
            self.guardar(MODULO_APPS="1")
            self.assertIn("abrir_app",ia.habilitadas())

    def test_desactivar_antes_de_confirmar_o_ejecutar_plan(self):
        from modulo_telegram import Bot
        import modulo_composicion
        fn = Mock()
        hablar = Mock()
        spec = {"fn":fn, "desc":"prueba"}
        with patch.dict(ia.HABILIDADES,{"abrir_app":spec,"hora_actual":spec}), \
                patch.dict(ia._grupos,{"abrir_app":"apps","hora_actual":"tiempo"}):
            acciones = [dict(habilidad=n,parametros={}) for n in ("hora_actual","abrir_app")]
            self.guardar(MODULO_APPS="0", TAREAS="1", AUTODIAGNOSTICO="0")
            ia._ejecutar(acciones,0,"prueba",hablar,{})
            ia._ejecutar(acciones,1,"prueba",hablar,{},confirmada_idx=1)
            self.assertIn("desactivado",hablar.call_args.args[0])
            self.assertIn("desactivado",Bot("prueba","123")._ejecutar(acciones,"prueba"))
            self.assertIn("desactivado",modulo_composicion.ejecutar_pasos([("abrir_app",{},None)],ia,{},None))
            fn.assert_not_called()

    def test_accesos_conexiones_desde_avatar(self):
        for seccion in ("ChatGPT","Conexiones","Descargas"):
            self.panel.recibir(dict(accion="cuentas",texto=seccion))
            self.assertTrue(self.panel.cuentas.is_set())
            self.assertEqual(self.panel.seccion_cuentas,seccion)
            self.panel.cuentas.clear()

    def test_cuentas_abre_solo_secciones_locales(self):
        for invalida in ("otra", {}, None):
            self.panel.recibir(dict(accion="cuentas", texto=invalida))
            self.assertFalse(self.panel.cuentas.is_set())
        self.panel.recibir(dict(accion="cuentas", texto="Google"))
        self.assertTrue(self.panel.cuentas.is_set())
        self.assertTrue(self.panel.escribiendo)
        self.assertEqual(self.panel.seccion_cuentas,"Google")
        self.panel.recibir(dict(accion="cuentas", texto="Telegram"))
        self.assertEqual(self.panel.seccion_cuentas,"Google")
        self.assertEqual(self.guardar(PAUSA="55")["valores"]["PAUSA"], "40")
        self.a.guardar({"PAUSA":"76"})
        self.panel.configurar(self.a)
        self.panel.cuentas.clear()
        self.assertEqual(self.panel.datos()["config"]["valores"]["PAUSA"],"76")
        self.panel.enviar.assert_not_called()

    def test_guardar_y_restaurar(self):
        previo = self.panel.datos()["config"]
        actual = self.guardar(PAUSA="73", OPENANI="0", INICIATIVA="0", SILENCIO="22:30-06:00")
        self.assertEqual(previo["valores"]["PAUSA"], "40")
        self.assertEqual(self.a.iniciativa.pausa, 73)
        self.assertEqual(self.a.iniciativa.silencio, (1350,360))
        self.assertFalse(self.a.iniciativa.activa)
        self.assertEqual(os.environ["SORA_OPENANI"], "opcional")
        self.assertTrue(actual["pendiente"])
        self.assertEqual(self.ruta.stat().st_mode & 0o777, 0o600)
        with patch.dict(os.environ):
            self.assertEqual(ajustes.Ajustes(self.ruta).valores["OPENANI"], "0")
            self.assertEqual(os.environ["SORA_OPENANI"], "0")
        self.assertFalse(self.guardar(**self.a.base)["pendiente"])
        self.assertEqual(json.loads(self.ruta.read_text()), {})

    def test_validacion_atomica(self):
        for k,v in (("PAUSA","19"), ("SILENCIO","24:00-07:00"), ("OPENANI",True),
                    ("PROVEEDOR","openai"), ("GEMINI_API_KEY","secreto"), ("CONFIRMAR_CHATGPT","0")):
            estado = self.guardar(INICIATIVA="0", **{k:v})
            self.assertTrue(estado["aviso"])
            self.assertTrue(self.a.iniciativa.activa)
            self.assertNotIn("secreto", json.dumps(estado))
            self.assertFalse(self.ruta.exists())

    def test_fallo_de_escritura(self):
        with patch("modulo_ajustes.os.replace", side_effect=PermissionError):
            self.assertTrue(self.guardar(PAUSA="90")["aviso"])
        self.assertEqual(os.environ["SORA_PAUSA"], "40")
        self.assertEqual(list(self.ruta.parent.iterdir()), [])

    def test_edicion_y_modo_juego(self):
        self.panel.recibir(dict(accion="panel_ajustes", texto=True))
        self.assertTrue(self.panel.escribiendo)
        self.panel.solo_voz = True
        self.assertFalse(self.panel.escribiendo)
        self.panel.solo_voz = False
        self.panel.recibir(dict(accion="panel_ajustes", texto=False))
        self.assertFalse(self.panel.escribiendo)

    def test_proveedor(self):
        self.guardar(PROVEEDOR="gemini")
        with patch.dict(cerebro.KEYS, {"gemini":"prueba","groq":"prueba"}, clear=True), \
             patch.dict(cerebro._bloqueados, clear=True), \
             patch.object(cerebro, "_llamar_gemini", return_value="hola") as gemini, \
             patch.object(cerebro, "_llamar_openai_compat", return_value="otra") as otro:
            cerebro.consultar("", "prueba", ruta=["groq","gemini"], modo_historial="conversacion")
            gemini.assert_called_once()
            otro.assert_not_called()
            cerebro.consultar("", "prueba", ruta=["groq"], modo_historial="router", permitir_extras=False)
            otro.assert_called_once()
