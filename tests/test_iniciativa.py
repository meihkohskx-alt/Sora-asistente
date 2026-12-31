"""Pruebas sin red ni ventanas de la conversación por iniciativa de Sora."""
import ast
import queue
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import modulo_apps as apps
import modulo_cerebro as cerebro
import modulo_iniciativa as ini
import modulo_inteligencia as ia
import modulo_personalidad
import modulo_vrm
import modulo_metricas


def entorno(reloj):
    # Ejecutar las funciones de producción sin inicializar el escritorio ni el micrófono.
    ruta = Path(__file__).resolve().parents[1] / "sora.py"
    funciones = {"_revisar_iniciativa", "_bloqueo_iniciativa", "checkin_periodico",
                 "procesar_comando", "_atender_comando", "_procesar_comando", "hablar"}
    nodos = [n for n in ast.parse(ruta.read_text()).body if isinstance(n, ast.FunctionDef) and n.name in funciones]
    i = ini.Iniciativa(reloj, civil=lambda: Mock(tm_hour=12, tm_min=0))
    i.activa = True
    panel = modulo_vrm.PanelSora()
    panel.microfono_activo = False
    panel.enviar = Mock()
    import sora_comun
    datos = dict(modulo_metricas=modulo_metricas, _ultima_voz=0, iniciativa=i, ui=panel, time=time, _lock_voz=threading.Lock(), _metricas=threading.local(),
                 _cerrando=threading.Event(), _esperando_respuesta=threading.Event(), cola_preguntas_texto=queue.Queue(),
                 modulo_inteligencia=ia, modulo_iniciativa=ini, modulo_cerebro=cerebro, modulo_personalidad=modulo_personalidad,
                 SEGUNDOS_MODO_CONVERSACION=45, NOMBRE="Sora", _limpiar_para_voz=str, _reproducir=Mock(),
                 _actividad=panel.actividad, sora_comun=sora_comun, _DESPEDIDAS=("adios",), CTX={"proponer": i.proponer})
    datos.update(_vida_en_reposo=Mock(), _no_molestar=Mock(return_value=""),
                 _proximo_aviso=[float("inf")], modulo_charla=Mock(comentario=Mock(return_value="Hola")),
                 modulo_animo=Mock(guantes=Mock(return_value=False), al_escuchar=Mock(return_value=None), expresion=Mock(return_value="neutral"),
                                   comentario_de_tarea=Mock(return_value="")))
    exec(compile(ast.Module(body=nodos, type_ignores=[]), str(ruta), "exec"), datos)
    return datos


class IniciativaIntegrada(unittest.TestCase):
    def setUp(self):
        self.t = 0
        self.e = entorno(lambda: self.t)
        self.ui = self.e["ui"]
        self.i = self.e["iniciativa"]
        self.i.pausa = 40
        self.revisar = self.e["_revisar_iniciativa"]
        self.orden = self.e["procesar_comando"]
        self.enterContext(patch.object(cerebro, "_comentario", ""))
        self.enterContext(patch.object(cerebro, "recordar_turno"))

    def test_vaciar_historial_durante_orden(self):
        historial = [{"accion": True}]
        with patch.object(cerebro, "_historial", historial):
            self.e["_procesar_comando"] = lambda cmd: historial.clear() or True
            self.assertTrue(self.orden("borra el hilo guardado"))
        self.e["modulo_animo"].comentario_de_tarea.assert_not_called()
        self.assertEqual(self.i.ocupada, 0)

    def test_fallo_de_reaccion_libera_turno(self):
        self.e["traceback"] = Mock()
        self.e["modulo_animo"].al_escuchar.side_effect = ValueError("fallo de prueba")
        self.e["modulo_animo"].delicado.return_value = True
        self.e["hablar"] = Mock()
        self.orden("hola")
        self.assertEqual(self.i.ocupada, 0)
        self.assertIsNone(self.e["_metricas"].inicio)
        self.assertNotIn("prueba", self.e["hablar"].call_args.args[0])

    def test_espera_real_del_registro(self):
        with patch.dict(ia.HABILIDADES, {"abrir_app": {"fn": Mock()}, "cerrar_app": {"fn": Mock()}}):
            for cmd in ("abre minecraft", "cierra minecraft", "cierra polymc"):
                self.orden(cmd)
            with patch.object(ia, "entender", return_value=dict(acciones=[dict(habilidad="cerrar_app",
                              parametros=dict(app="polymc", forzar=True))], respuesta="")):
                self.orden("feurza el cierre")
        self.assertEqual(self.i.categoria, "juego")
        self.t = 39
        self.revisar()
        self.assertFalse(self.ui.historial)
        self.t = 40
        self.revisar()
        self.assertIn(cerebro._comentario, ini._TEMAS["juego"])
        self.assertEqual(self.ui.historial[-1], ("sora", cerebro._comentario))
        self.e["_reproducir"].assert_called_once()
        self.assertGreater(self.e["atento_hasta"], time.time())
        self.t = 180
        self.revisar()
        self.assertTrue(self.ui.inactiva)
        self.assertEqual(len(self.ui.historial), 1)

    def test_saludo_con_pregunta_y_voz_apagada(self):
        self.ui.voz = False
        with patch.object(ia, "entender", return_value=dict(acciones=[], respuesta="Hola, ¿cómo va todo?")):
            self.orden("hola")
        self.t = 41
        self.revisar()
        self.assertEqual(len(self.ui.historial), 2)
        self.assertFalse(self.ui.historial[-1][1].endswith("?"))
        self.e["_reproducir"].assert_not_called()

    def test_borrador_y_confirmacion_aplazan(self):
        self.i.proponer("qué tal", "Bien.", "Un detalle interesante.")
        self.t = 180
        with patch.object(modulo_vrm.time, "monotonic", return_value=self.t):
            self.ui.recibir({"accion": "escribiendo", "texto": True})
            self.revisar()
            self.assertFalse(self.ui.historial)
        self.t += 31
        with patch.object(modulo_vrm.time, "monotonic", return_value=self.t):
            self.e["_esperando_respuesta"].set()
            self.revisar()
            self.assertFalse(self.ui.historial)
            self.e["_esperando_respuesta"].clear()
            self.revisar()
            self.assertEqual(self.ui.historial[-1][1], "Un detalle interesante.")

    def test_no_reactivar_tras_despedida_o_asunto_delicado(self):
        for cmd in ("adiós", "solo responde", "tema personal"):
            self.i.activa = True
            self.i.proponer("", "", "")
            with patch.object(ia, "entender", return_value=dict(acciones=[], respuesta="Entiendo.", aporte=False)):
                self.orden(cmd)
            self.t += 180
            self.revisar()
            self.assertFalse(cerebro._comentario)

    def test_cierre_solo_del_lanzador(self):
        ventana = {"class": "org.polymc.PolyMC", "address": "0x123", "pid": 345}
        with patch.object(apps, "resolver_app", return_value=None), patch.object(apps, "_ventanas_de", return_value=[]), \
             patch.object(apps, "_procesos_de", return_value=[]), patch.object(apps, "ventanas", return_value=[ventana]), \
             patch.object(apps, "_ancestros_de_sora", return_value=set()), patch.object(apps, "dispatch") as enviar:
            apps._cerrar_app({"app": "minecraft"}, Mock(), {})
            enviar.assert_called_once_with("closewindow", "address:0x123")
            enviar.reset_mock()
            apps._cerrar_app({"app": "minecraft", "forzar": True}, Mock(), {})
            enviar.assert_not_called()

    def test_enfriamiento_y_sustitucion(self):
        self.i.proponer("hola", "Hola.", "Una idea que no se enviará.")
        self.i.entrada()
        self.i.proponer("ayuda", "Listo.", "Una nueva propuesta.")
        self.t = 40
        self.assertEqual(self.i.revisar(False)[1], "Una nueva propuesta.")
        self.i.entrada()
        self.i.proponer("sí", "Claro.", "Una nueva propuesta.")
        self.t = 81
        self.assertFalse(self.i.revisar(False)[1])
        self.t = 100
        frase = self.i.revisar(False)[1]
        self.assertTrue(frase)
        self.assertNotEqual(frase, "Una nueva propuesta.")

    def test_funciones_y_comparaciones(self):
        self.assertTrue(ia._charla_breve("¿Eres igual a Ani?"))
        self.assertFalse(ia._charla_breve("cierra minecraft y abre la terminal"))
        with patch.dict(ia.HABILIDADES, {"demo": {}}, clear=True), patch.object(ia, "entender") as remoto:
            self.orden("¿Cuáles son tus funciones?")
            remoto.assert_not_called()
            self.assertIn("1 habilidad", self.ui.historial[-1][1])


class Contexto(unittest.TestCase):
    def test_comentario_se_conserva_tras_la_replica(self):
        import collections
        with patch.object(cerebro, "_historial", collections.deque(maxlen=24)), \
             patch.object(cerebro, "_comentario", ""), patch.dict(cerebro.KEYS, {"groq": "prueba"}, clear=True), \
             patch.dict(cerebro._bloqueados, {}, clear=True), \
             patch.object(cerebro, "_llamar_openai_compat", return_value="Una brújula.") as proveedor:
            cerebro.recordar_comentario("¿Qué esconder en el pasadizo?")
            cerebro.consultar("Prueba", "Algo de navegación", modo_historial="conversacion")
            self.assertIn("pasadizo", proveedor.call_args.args[2][-1]["content"])
            cerebro.recordar_turno("Algo de navegación", "Una brújula.")
            self.assertFalse(cerebro._comentario)
            hilo = cerebro._copia_historial("conversacion")
            self.assertIn("pasadizo", hilo[0]["content"])
            self.assertIn("Algo de navegación", hilo[0]["content"])
