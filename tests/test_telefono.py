import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch, call
import modulo_conectores as c
import modulo_telefono as t


class Telefono(unittest.TestCase):
    def test_reintento_sin_duplicar(self):
        with patch.object(t, "dispositivo", return_value="tiger"), patch.object(t.time, "sleep"), \
             patch.object(t, "cli", side_effect=["", "", "tiger", ""]) as cli:
            self.assertTrue(t.enviar({"tipo":"texto","contenido":"Hola"}, Mock(), {}))
            self.assertEqual(cli.call_args_list, [call("--list-available","--id-only"), call("--refresh"),
                             call("--list-available","--id-only"), call("--device","tiger","--share-text","Hola")])

    def test_desconectado_no_captura(self):
        with patch.object(t, "dispositivo", return_value="tiger"), patch.object(t.time, "sleep"), \
             patch.object(t, "cli", side_effect=["", "", "", "", "", "tiger"]), patch.object(t, "captura") as cap:
            voz = Mock()
            self.assertFalse(t.enviar({"tipo":"captura"}, voz, {}))
            cap.assert_not_called()
            self.assertIn("desconectado", voz.call_args.args[0])

    def test_nombre_localizado(self):
        with tempfile.TemporaryDirectory() as d, patch("modulo_vision.obtener_ruta_escritorio", return_value=d):
            archivo = Path(d, "Servicio.zip")
            archivo.touch()
            self.assertEqual(t.resolver("escritorio/servicio.zip"), archivo)
            Path(d, "SERVICIO.zip").touch()
            with self.assertRaises(t.Aviso):
                t.resolver("servicio.zip")

    def test_captura_confirmada(self):
        import modulo_inteligencia as i
        with tempfile.TemporaryDirectory() as d, patch("modulo_vision.obtener_ruta_escritorio", return_value=d), \
             patch.object(i, "HABILIDADES", c.HABILIDADES), patch.object(i, "_pendiente", None), \
             patch.object(i, "_tarea", None), patch.object(t, "dispositivo", return_value="tiger"), \
             patch.object(t, "cli", side_effect=["tiger",""]) as cli, \
             patch("modulo_vision._grim", side_effect=lambda path: Path(path).write_bytes(b"prueba")) as grim:
            voz = Mock()
            i.procesar("Sora, toma una captura de pantalla y envíala a mi teléfono", voz, {})
            grim.assert_not_called()
            cli.assert_not_called()
            self.assertTrue(i.hay_confirmacion_pendiente())
            i.procesar("sí", voz, {})
            grim.assert_called_once()
            cli.assert_called_with("--device", "tiger", "--share", grim.call_args.args[0])

    def test_referencias(self):
        self.assertEqual(c.orden("sora eniva esto a mi telefono"), ("enviar_al_telefono", {"tipo":"portapapeles"}))
        self.assertIsNone(c.orden("No mandes esto al celular"))
        self.assertFalse(t.valido({"tipo":"archivo"}))

    def test_ia_sin_frase_fija(self):
        import modulo_inteligencia as i
        plan = '{"acciones":[{"habilidad":"enviar_al_telefono","parametros":{"tipo":"archivo","contenido":"Servicio.zip"}}]}'
        with patch.object(i, "HABILIDADES", {}), patch.object(i, "_grupos", {}), \
             patch.object(i.modulo_cerebro, "consultar", return_value=plan) as modelo:
            i.registrar(c)
            decision = i.entender("Me vendría bien tener Servicio.zip en el móvil")
            self.assertIn("enviar_al_telefono(", modelo.call_args.args[0])
            self.assertEqual(decision["acciones"][0]["parametros"]["contenido"], "Servicio.zip")

    def test_una_sola_captura(self):
        import modulo_inteligencia as i
        plan = '{"acciones":[{"habilidad":"captura_pantalla"},{"habilidad":"enviar_al_telefono","parametros":{"tipo":"ultima_captura"}}]}'
        with patch.dict(i.HABILIDADES, {"captura_pantalla":{}, "enviar_al_telefono":t.HABILIDAD}):
            self.assertEqual(i._interpretar(plan)["acciones"],
                             [{"habilidad":"enviar_al_telefono","parametros":{"tipo":"captura"}}])

    def test_portapapeles_archivo(self):
        with patch.object(t.subprocess,"run",side_effect=[
                Mock(returncode=0,stdout=b"text/uri-list\ntext/plain\n"),
                Mock(returncode=0,stdout=b"file:///tmp/Mi%20archivo.pdf\r\n")]):
            self.assertEqual(t.portapapeles(), ("archivo","/tmp/Mi archivo.pdf"))

    def test_discord_adjunto(self):
        from unittest.mock import AsyncMock
        with tempfile.TemporaryDirectory() as d, patch.object(c, "discord_enviar", new_callable=AsyncMock) as envio:
            archivo = Path(d,"Servicio.zip")
            archivo.touch()
            c.procesar("discord_archivo",str(archivo))
            envio.assert_awaited_once_with(None, archivo)

    def test_volumen_movil(self):
        orden = c.orden("sora sube el volumen de mi telefono al maximo")
        self.assertEqual(orden, ("volumen_telefono", {"nivel":100}))
        self.assertIsNone(c.orden("sube el volumen de mi computadora al máximo"))
        self.assertFalse(t.nivel_valido({"nivel":101}))
        with patch.object(t.time, "sleep"), patch.object(t, "_reproductor", side_effect=[
                "", "Música", "Música", "30", "", "100"]) as remoto:
            self.assertIn("100", t.ajustar_volumen("tiger",100))
            remoto.assert_any_call("tiger", "volume",100)

    def test_sin_reproductor(self):
        with patch.object(t.time, "sleep"), patch.object(t, "_reproductor", return_value=""):
            with self.assertRaisesRegex(t.Aviso, "reproductor"):
                t.ajustar_volumen("tiger",100)

    def test_timeout_transferencia(self):
        mostrar = Mock()
        with patch.object(t.subprocess, "run", return_value=Mock(stdout=
                "CompositeUploadJob::timeoutTriggered() - no connection received, closing port 1739")):
            t.revisar_transferencia(123.0, mostrar)
            self.assertIn("fallo", mostrar.call_args.args[0])

    def test_no_inventa_entrega(self):
        mostrar = Mock()
        with patch.object(t.subprocess, "run", return_value=Mock(stdout="")):
            t.revisar_transferencia(123.0, mostrar)
            mostrar.assert_not_called()
