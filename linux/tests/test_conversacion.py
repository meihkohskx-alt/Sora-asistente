"""Pruebas locales sin micrófono, red ni ejecución de órdenes del sistema."""
import json
import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

import modulo_cerebro as cerebro
import modulo_inteligencia as inteligencia
import modulo_personalidad as estilo
import modulo_vrm as vrm


class Conversacion(unittest.TestCase):
    def setUp(self):
        carpeta = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(estilo, "ARCHIVO", carpeta / "estilo.json"))
        self.enterContext(patch.dict(estilo._preferencias, {}, clear=True))
        self.enterContext(patch.dict(cerebro._bloqueados, {}, clear=True))
        self.enterContext(patch.object(cerebro, "_HILO", str(carpeta / "hilo.json")))
        self.addCleanup(cerebro._historial.clear)
        self.voz = Mock()

    def test_trato_y_humor(self):
        with patch.object(cerebro, "consultar") as proveedor:
            for orden in ("Tutéame", "Ve al grano, por favor", "Sin bromas"):
                inteligencia.procesar(orden, self.voz, {})
            proveedor.assert_not_called()
        self.assertIn("Habla de tú", estilo.perfil())
        self.assertIn("Prioriza una frase", estilo.perfil())
        self.assertIn("Mantén un tono serio", estilo.perfil())
        self.assertIsNone(estilo.ajustar("¿Qué significa tutéame?"))
        self.assertIsNone(estilo.ajustar("Sé breve y abre Firefox"))
        estilo.ajustar("Vuelve a tu estilo normal")
        self.assertIn(estilo.BASE, estilo.perfil())
        self.assertNotIn("Mantén un tono serio", estilo.perfil())

    def test_continuidad_con_cambio_de_proveedor(self):
        respuestas = [json.dumps(dict(acciones=[], respuesta=t, emocion="happy", gesto="explicar"))
                      for t in ("¿En qué aspecto?", "En ese caso, comparemos el diálogo.")]
        visual = Mock()
        with patch.dict(cerebro.KEYS, {"gemini":"demo","openrouter":"demo"},clear=True), \
             patch.object(cerebro, "_llamar_gemini",side_effect=[respuestas[0],RuntimeError("503")]), \
             patch.object(cerebro, "_llamar_openai_compat",return_value=respuestas[1]) as respaldo:
            for frase in ("¿Eres mejor que Ani?", "En conversación"):
                inteligencia.procesar(frase, self.voz, {"respuesta_visual":visual})
        _, sistema, mensajes, *_ = respaldo.call_args.args
        self.assertIn(estilo.BASE, sistema)
        self.assertEqual(mensajes[0]["content"],"¿Eres mejor que Ani?")
        self.assertEqual(json.loads(mensajes[1]["content"])["respuesta"],"¿En qué aspecto?")
        self.assertEqual(mensajes[2]["content"],"En conversación")
        self.assertEqual(visual.call_args.args[2]["gesto"],"explicar")

    def test_historial_acotado(self):
        for i in range(16):
            cerebro.recordar_turno(str(i),"sí")
        self.assertEqual(len(cerebro._copia_historial("router")),24)
        for i in range(14):
            cerebro.recordar_turno("a"*500,"",acciones=[dict(habilidad="demo",parametros={"x":"b"*1000})])
        historial=cerebro._copia_historial("router")
        self.assertLessEqual(sum(len(m["content"]) for m in historial),6400)
        self.assertTrue(json.loads(historial[-1]["content"])["acciones"])
        self.assertEqual(cerebro._copia_historial("conversacion"),[])

    def test_orden_sigue_su_ruta(self):
        ejecutar = Mock()
        with patch.dict(inteligencia.HABILIDADES, {"demo":{"fn":ejecutar,"desc":"prueba"}}), \
             patch.object(cerebro,"consultar",return_value='{"acciones":[{"habilidad":"demo"}]}'):
            inteligencia.procesar("haz la prueba",self.voz,{})
        ejecutar.assert_called_once()

    def test_reacciones(self):
        self.assertEqual(vrm.reaccion_visual("Saluda como la realeza","Su Alteza",{})["gesto"],"reverencia")
        self.assertEqual(vrm.reaccion_visual("¿Eres racista?","No soy racista",{})["emocion"],"serious")
        self.assertEqual(vrm.reaccion_visual("","Sora en línea. ¿Qué tenemos entre manos?",{})["gesto"],"saludar")

    def test_memoria_privada(self):
        estilo.ajustar("Tutéame")
        estilo._preferencias.clear()
        estilo.cargar()
        self.assertIn("Habla de tú", estilo.perfil())
        cerebro.recordar_turno("Un tema", "Una respuesta")
        cerebro.gestionar_hilo("Guarda esta conversación")
        cerebro._historial.clear()
        cerebro.gestionar_hilo("Retoma el hilo")
        self.assertEqual(cerebro._historial[-1]["content"],"Una respuesta")
        cerebro.gestionar_hilo("Borra el hilo guardado")
        self.assertFalse(Path(cerebro._HILO).exists())

    def test_proveedores_opcionales(self):
        for proveedor in ("openai", "deepseek", "ollama"):
            with patch.dict(cerebro.KEYS, {proveedor:"prueba"}, clear=True), patch.object(cerebro.requests,"post") as post:
                post.return_value.status_code=200
                post.return_value.json.return_value={"choices":[{"message":{"content":"bien"}}]}
                self.assertEqual(cerebro.consultar("sistema","prueba",modo_historial="conversacion"),"bien")
                self.assertEqual(post.call_args.args[0], cerebro.URLS[proveedor])

    def test_voz(self):
        estilo.ajustar("No me llames señor")
        self.assertEqual(estilo.pulir("Listo, señor. Pasé eldía enMalibú."),"Listo. Pasé el día en Malibú.")
        self.assertEqual(estilo.pulir("CachyOS y OpenRouter"),"CachyOS y OpenRouter")
        self.assertEqual(estilo.pulir("A fe mía, ya está. No presumo. Te estoy informando."), "Ya está.")
        self.assertEqual(estilo.pulir("A fe mía que llueve."), "Llueve.")
        self.assertEqual(estilo.pulir("Listo. No te presumo, te estoy informando."), "Listo.")
        self.assertEqual(estilo.pulir("Dije «a fe mía»."), "Dije «a fe mía».")

    def test_autoria_en_voz_y_perfil(self):
        import os
        with (patch.object(cerebro, "consultar", side_effect=AssertionError),
              patch.object(inteligencia, "_ejecutar", side_effect=AssertionError),
              patch.object(inteligencia, "_pendiente", None)):
            for nivel in ("0", "50", "100"):
                with patch.dict(os.environ, SORA_INTENSIDAD=nivel):
                    estilo.ajustar("Sin bromas")
                    self.assertIn(estilo.origen(), estilo.perfil(True))
                    self.assertTrue(estilo.sin_bromas())
                    for frase in ("¿Quién te programó?", "¿Y yo?", "Sora, ¿quién te hizo?"):
                        self.voz.reset_mock()
                        inteligencia.procesar(frase, self.voz, {})
                        self.voz.assert_called_once_with(estilo.origen())

    def test_origen_y_ruta(self):
        with patch.object(cerebro,'consultar') as llamada:
            d=inteligencia.entender("¿Quién te creó?")
            llamada.assert_not_called()
            self.assertEqual(d["respuesta"], "Me creó mei-hko con ayuda de Claude y Codex.")
            self.assertEqual(d["acciones"], [])
        self.assertFalse(inteligencia._charla_breve("hola abre Firefox"))
        self.assertTrue(inteligencia._charla_breve("¿Cómo estás?"))

    def test_trato_predeterminado_y_restablecido(self):
        for pedido, esperado in [(None, "Tú"), ("Háblame de usted", "Usted"),
                                  ("Tutéame", "Tú"), ("Háblame de usted", "Usted"),
                                  ("Vuelve a tu estilo normal", "Tú")]:
            if pedido:
                estilo.ajustar(pedido)
            self.assertEqual(inteligencia.entender("¿Quién te creó?")["respuesta"], estilo.origen())
            self.assertEqual("Habla de usted." in estilo.perfil(), esperado == "Usted")

    def test_autoria_local_y_remota(self):
        from modulo_telegram import Bot
        bot = Bot("falso","123")
        with patch.object(cerebro, "consultar", side_effect=AssertionError):
            for frase in ("¿Quién es tu creador?", "¿CÓMO NACISTE?", "Sora, ¿quién te desarrolló?",
                          "¿quien creo a sora?", "¿te hice yo?", "quién te programó"):
                self.assertEqual(inteligencia.entender(frase)["respuesta"], estilo.origen())
                self.assertEqual(inteligencia.conversar_discord(frase), estilo.origen())
                self.assertEqual(inteligencia.conversar_correo(frase), estilo.origen())
                self.assertEqual(bot._plan(frase, frase)[1], estilo.origen())
        for frase in ("¿Quién creó a Ana?", "¿Quién te hizo? Abre Firefox", "Repite «quién te creó»",
                      "En este cuento, ¿cómo naciste?"):
            self.assertFalse(estilo.pregunta_origen(frase))
        self.assertTrue(estilo.pregunta_origen("¿Y yo?", estilo.origen()))
        self.assertFalse(estilo.pregunta_origen("¿Y yo?", "otro tema"))

    def test_citas_y_vocativos(self):
        for cita in ('«Señor, pase»', '“Sí, señor.”', '"Listo, señor."', "'eldía'", '`elsistema`'):
            self.assertEqual(estilo.pulir(f"Señor, dijo {cita}, señor."), f"Dijo {cita}.")
        self.assertEqual(estilo.pulir("Ese señor, por favor."), "Ese señor, por favor.")

    def test_sin_bromas_persiste_y_se_puede_revertir(self):
        import modulo_animo as animo
        with patch.object(animo, "estado", return_value="altiva"), patch.object(animo, "_broma_desde", 0), \
                patch.object(animo.random, "random", return_value=0):
            estilo.ajustar("Sin bromas")
            estilo._preferencias.clear()
            estilo.cargar()
            self.assertIsNone(animo.comentario_de_tarea())
            self.assertNotIn("altiva y divertida", estilo.perfil(con_animo=True))
            estilo.ajustar("Usa más humor")
            self.assertIn(animo.comentario_de_tarea(), animo._COLETILLAS)

    def test_charla_local_seria_y_sin_recuerdos_inventados(self):
        import modulo_charla as charla
        with patch.object(charla, "ARCHIVO", estilo.ARCHIVO.with_name("charla.json")), \
                patch.object(cerebro, "consultar", return_value=None):
            charla._guardar({"cerrada": [], "categorias": 3, "dichas": [None, 123]})
            estilo.ajustar("Sin bromas")
            self.assertIn("¿", charla.apertura())
            self.assertNotEqual(charla.comentario(), charla.comentario())
            estilo.ajustar("Vuelve a tu estilo normal")
            self.assertNotIn(charla._reserva("recuerdo", []), charla.CATEGORIAS["recuerdo"][1])

    def test_iniciativa_respeta_malestar_y_tono(self):
        import modulo_animo as animo
        import modulo_iniciativa
        i = modulo_iniciativa.Iniciativa()
        i.activa = True
        estilo.ajustar("Sin bromas")
        i.proponer("chiste", "De acuerdo.", "Otra broma que no se debe decir.")
        self.assertNotIn("broma", i.pendiente)
        estilo.ajustar("Usa más humor")
        with patch.object(animo, "delicado", return_value=True):
            i.proponer("estoy triste", "", "Otra broma que no se debe decir.")
            self.assertFalse(i.pendiente)
            self.assertIn("sin burlas ni bromas", estilo.perfil(con_animo=True))

    def test_estado_parcial_excluye_filas_invalidas(self):
        import modulo_animo as animo
        archivo = estilo.ARCHIVO.with_name("animo.json")
        archivo.write_text(json.dumps(dict(charlas=-1, marcador={"tu": 2}, temas=[["hoy", "tema"], [1]],
                                           rencores=["roto"], dias=None, valor=float("nan"))))
        for campo in ("_charlas", "_valor", "_irritacion", "_visto", "_t", "_dias", "_temas", "_rencores", "_marcador"):
            self.enterContext(patch.object(animo, campo))
        with patch.object(animo, "ARCHIVO", archivo):
            animo._cargar()
            self.assertEqual(animo.nivel(), 0)
            self.assertEqual(animo._valor, 0.25)
            self.assertEqual(animo._temas, [["hoy", "tema"]])
            self.assertEqual(animo._marcador, {"ella": 0, "tu": 2})
            self.assertFalse(animo._rencores)

    def test_fallo_de_guardado_conserva_archivo(self):
        estilo.ajustar("Tutéame")
        anterior = estilo.ARCHIVO.read_bytes()
        with patch("sora_comun.os.replace", side_effect=OSError):
            self.assertIn("sesión", estilo.ajustar("Sin bromas"))
        self.assertEqual(estilo.ARCHIVO.read_bytes(), anterior)
        self.assertEqual(list(estilo.ARCHIVO.parent.iterdir()), [estilo.ARCHIVO])
