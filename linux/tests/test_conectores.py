import os
import unittest
from unittest.mock import patch

import modulo_conectores as c
import modulo_mcp as m


class Conectores(unittest.TestCase):
    def test_ruta(self):
        nombre, p = c.orden("Conector manga /tmp/Una Página.png")
        self.assertEqual(nombre, "conector")
        self.assertEqual(p["valor"], "/tmp/Una Página.png")
        self.assertIn(p["valor"], c.confirmar(p))

    def test_accion_invalida(self):
        with patch.object(c, "procesar") as proc:
            self.assertFalse(c.usar(c.orden("conector kasa reiniciar")[1], print, {}))
            proc.assert_not_called()

    def test_mcp(self):
        self.assertEqual(c.orden('mcp tiempo get_current_time {"timezone":"America/Merida"}')[1]
                         ["argumentos"]["timezone"], "America/Merida")
        self.assertEqual(c.orden("mcp krita krita_status []")[0], "aviso")

    def test_perfiles(self):
        with patch.dict(os.environ, {"SORA_MCP_KRITA":"1", "SORA_BLENDER":"0"}, clear=True), \
             patch.object(m, "CONFIG") as config, patch.object(m.shutil, "which", return_value="/bin/demo"):
            config.is_file.return_value = False
            self.assertEqual(set(m.servidores()), {"krita"})
            self.assertIn("krita_layers", m.servidores()["krita"][1])

    def test_screenpipe(self):
        with patch.object(c, "consultar", return_value={"data":[{"content":{"transcription":"Hola"}}]}):
            self.assertEqual(c.procesar("screenpipe", "Hola"), "Hola")

    def test_color(self):
        with patch.object(c.luces, "openrgb", return_value="0: Teclado") as run:
            c.luces.aplicar("#FFaa11", "externo")
            run.assert_called_with("--color", "FFAA11")
            with self.assertRaises(c.luces.ErrorLuces):
                c.procesar("openrgb", "--help")

    def test_openrgb_sin_dispositivos(self):
        with patch.object(c.luces, "openrgb", return_value="") as run:
            with self.assertRaisesRegex(c.luces.ErrorLuces, "no detectó"):
                c.luces.aplicar("800080", "externo")
            run.assert_called_once_with("--list-devices")

    def test_omen_dos_mitades(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as carpeta, patch.object(c.luces, "ZONAS", Path(carpeta)):
            zonas = [Path(carpeta, f"zone{i:02}") for i in range(4)]
            brillo = Path(carpeta, "brightness")
            for archivo in zonas + [brillo, Path(carpeta, "animation_mode")]:
                archivo.write_text("0")
            params = {"color":"FF0000", "segunda_mitad":"0000FF"}
            spec = c.HABILIDADES["color_rgb"]
            self.assertTrue(spec["validar"](params))
            self.assertTrue(spec["fn"](params, print, {}))
            self.assertEqual([z.read_text().strip() for z in zonas], ["FF0000"]*2 + ["0000FF"]*2)
            self.assertEqual(brillo.read_text().strip(), "100")

    def test_omen_sin_controlador(self):
        from pathlib import Path
        with patch.object(c.luces, "ZONAS", Path("/no-existe/zonas")), \
             patch.object(c.luces, "es_omen", return_value=True), patch.object(c.luces, "openrgb") as run:
            self.assertFalse(c.HABILIDADES["color_rgb"]["fn"]({"color":"800080"}, print, {}))
            run.assert_not_called()

    def test_ntfy(self):
        with patch.dict(os.environ, {"SORA_NTFY_URL":"https://example.invalid/test"}), \
             patch("requests.post") as post:
            post.return_value.status_code = 200
            c.procesar("ntfy", "Día")
            self.assertEqual(post.call_args.kwargs["data"], "Día".encode())


class InteligenciaIntegrada(unittest.TestCase):
    def setUp(self):
        import modulo_inteligencia as i
        self.i = i
        for clave, valor in (("HABILIDADES", {}), ("_grupos", {}), ("_pendiente", None), ("_tarea", None)):
            cambio = patch.object(i, clave, valor)
            cambio.start()
            self.addCleanup(cambio.stop)
        i.registrar(c, m)

    def test_catalogo_sin_palabra_clave(self):
        with patch.object(self.i.modulo_cerebro, "consultar", return_value=
                          '{"acciones":[],"respuesta":"¿Qué dispositivo quieres usar?"}') as modelo:
            resultado = self.i.entender("¿Puedes ponerlo en marcha?")
        self.assertEqual(resultado["acciones"], [])
        mensaje = modelo.call_args.args[0]
        for nombre in c.HABILIDADES:
            self.assertIn(nombre + "(", mensaje)
        self.assertIn("krita_layers", mensaje)
        self.assertNotIn("conector(", mensaje)
        self.assertEqual({datos[0] for datos in c.FUNCIONES.values()}, c.SERVICIOS)

    def test_peticion_indirecta_y_confirmacion(self):
        from unittest.mock import Mock
        respuesta = '{"acciones":[{"habilidad":"grabacion_obs","parametros":{"accion":"iniciar"}}]}'
        hablar = Mock()
        with patch.object(self.i.modulo_cerebro, "consultar", return_value=respuesta) as modelo, \
             patch.object(c, "procesar", return_value="Grabando") as proceso, \
             patch.object(self.i.modulo_cerebro, "recordar_turno"):
            self.i.procesar("Quiero guardar en vídeo lo que estoy haciendo", hablar, {})
            self.assertIn("grabacion_obs(accion:estado/iniciar/detener)", modelo.call_args.args[0])
            proceso.assert_not_called()
            self.i.procesar("adelante", hablar, {})
            proceso.assert_called_once_with("obs", "iniciar")

    def test_rechaza_plan_incompleto(self):
        plan = '{"acciones":[{"habilidad":"ventanas_recientes"},{"habilidad":"enviar_discord"}]}'
        with patch.object(self.i.modulo_cerebro, "consultar", return_value=plan):
            self.assertEqual(self.i.entender("mira lo anterior y avisa")["acciones"], [])

    def test_traduccion_parametros_separados(self):
        with patch.object(c, "procesar", return_value="Good day") as proceso:
            c.HABILIDADES["traducir_local"]["fn"](
                {"origen":"es", "destino":"en", "texto":"Buen día"}, print, {})
            proceso.assert_called_once_with("argos", "es en Buen día")



    def test_orden_real_sin_proveedor(self):
        from unittest.mock import Mock
        hablar = Mock()
        with patch.object(self.i.modulo_cerebro, "consultar") as ia, \
             patch.object(self.i.modulo_cerebro, "recordar_turno"), \
             patch.object(c, "procesar", return_value="Listo") as enviar:
            self.i.procesar("sora envia una notificacion a mi telefono que diga que todo funciona correctamente", hablar, {})
            enviar.assert_not_called()
            self.assertTrue(self.i.hay_confirmacion_pendiente())
            self.i.procesar("sí", hablar, {})
            enviar.assert_called_once_with("ntfy", "que todo funciona correctamente")
            ia.assert_not_called()

    def test_conserva_texto(self):
        self.assertEqual(c.orden("Mándame al móvil: ¡Hola, Ana!"), ("notificar_ntfy", {"mensaje":"¡Hola, Ana!"}))
        self.assertIsNone(c.orden("No envíes una notificación al teléfono que diga hola"))


class InstalacionLocal(unittest.TestCase):
    def test_interruptor_independiente_del_brillo(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as d, patch.object(c.luces, "ZONAS", Path(d)):
            brillo, luz = Path(d, "brightness"), Path(d, "lighting")
            brillo.write_text("100")
            luz.write_text("0")
            c.procesar("omen", "encender")
            self.assertEqual(luz.read_text().strip(), "1")
            c.procesar("omen", "apagar")
            self.assertEqual(luz.read_text().strip(), "0")
            self.assertEqual(brillo.read_text(), "100")

    def test_activar_es_explicito(self):
        pregunta = c.HABILIDADES["teclado_omen"]["confirmar"]({"modo":"activar"})
        self.assertIn("hp_wmi", pregunta)
        with patch.object(c.luces, "activar_controlador") as activar, patch.object(c.luces, "ZONAS") as zonas:
            zonas.is_dir.return_value = False
            with self.assertRaises(c.luces.ErrorLuces):
                c.luces.teclado(["encender"])
            activar.assert_not_called()

    def test_consultar_ventanas_no_inicia_registro(self):
        with patch.object(c, "consultar", return_value={}), patch.object(c.local, "registro") as registro:
            c.procesar("activitywatch", "")
            registro.assert_not_called()

    def test_modelos_aislados(self):
        with patch.object(c.local, "PYTHON") as exe, patch.object(c.local, "inferir", return_value="Hola") as inferir:
            exe.is_file.return_value = True
            self.assertEqual(c.transcribir(b"voz"), "Hola")
            inferir.assert_called_once_with("whisper", b"voz")

    def test_catalogo_local(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        with TemporaryDirectory() as d, patch.object(c.local, "RAIZ", Path(d)), patch("requests.get") as red:
            Path(d, "catalogo.md").write_text("- [Ejemplo](https://example.org)")
            self.assertIn("Ejemplo", c.procesar("catalogo", "ejemplo"))
            red.assert_not_called()


