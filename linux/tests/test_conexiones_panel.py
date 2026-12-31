"""Pruebas sin cuentas, hardware, envíos ni navegador real."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import configurar_sora as c
import conexiones_sora as co


class PanelConexiones(TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(TemporaryDirectory()))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.enterContext(patch.object(c,"CARPETA",self.base))
        self.enterContext(patch.object(c,"INICIO",self.base/"inicio.json"))
        self.panel = c.Panel.__new__(c.Panel)
        self.panel.datos = {}
        self.panel.sesion = {}
        self.panel.estado = Mock()
        self.panel.en_vivo = False
        self.panel.ocupado = False

    def test_llavero_y_reinicio(self):
        clave="SORA_TUYA_KEY"
        valores={clave:"secreto ficticio","SORA_TUYA_HOST":"192.168.0.13","SORA_TUYA_ID":"abcd","SORA_TUYA_VERSION":"3.3"}
        with patch.object(c,"llavero",return_value=valores[clave]) as llavero:
            self.panel.guardar_conexion(valores)
            llavero.assert_called_once_with("store",clave,valores[clave])
            self.assertNotIn(valores[clave],c.INICIO.read_text())
            c.aplicar(c.leer(),{})
            for k,v in valores.items():
                self.assertEqual(os.environ[k],v)
            self.assertNotIn(clave,c.entorno_limpio())

    def test_temporal_conserva_otros_ajustes(self):
        self.panel.guardar_conexion({"SORA_KDE_ID":"tel_1"})
        self.panel.guardar_conexion({"SORA_OBS_PORT":"4455","SORA_OBS_PASSWORD":"solo sesión"},True)
        self.panel.guardar_conexion({"SORA_YT_HISTORIAL":"0"})
        self.assertNotIn("OBS",c.INICIO.read_text())
        c.aplicar(c.leer(),self.panel.sesion)
        self.assertEqual(os.environ["SORA_KDE_ID"],"tel_1")
        self.assertEqual(os.environ["SORA_OBS_PASSWORD"],"solo sesión")
        self.assertEqual(os.environ["SORA_YT_HISTORIAL"],"0")

    def test_no_se_inyectan_variables(self):
        c.aplicar({"conexiones":{"PATH":"/tmp","SORA_OBS_PASSWORD":"plano","SORA_CHATGPT_NAVEGADOR":"/tmp/programa","SORA_OBS_PORT":"-2"}},{})
        self.assertFalse(os.environ)

    def test_secretos_no_se_heredan(self):
        os.environ.update(dict.fromkeys(co.PRIVADOS,"prueba"))
        self.assertFalse(co.PRIVADOS.intersection(c.entorno_limpio()))

    def test_validacion(self):
        for k,v in (("SORA_KDE_ID","../x"),("SORA_NTFY_URL","http://example.org/a"),
                    ("SORA_KASA_HOST","8.8.8.8"),("SORA_TUYA_VERSION","7"),
                    ("SORA_OBS_PORT","65536"),("SORA_LONGITUD","181"),
                    ("SORA_APPRISE_URL","texto"),("SORA_DISCORD_APP","x")):
            with self.subTest(k=k),self.assertRaises(ValueError):
                co.validar(k,v)
        with self.assertRaises(ValueError):
            co.revisar("kasa",{"SORA_KASA_HOST":"192.168.0.2","SORA_KASA_USER":"persona"})
        co.revisar("obs",{})

    def test_llavero_no_disponible(self):
        with patch.object(c,"llavero",side_effect=OSError),self.assertRaises(OSError):
            self.panel.guardar_conexion({"SORA_NTFY_URL":"https://ejemplo.org/tema"})
        self.assertFalse(c.INICIO.exists())

    def test_consulta_aislada(self):
        with patch.object(co.subprocess,"run",return_value=Mock(returncode=0,stdout="Grabación inactiva")) as enviar:
            self.assertIn("inactiva",co.prueba("obs",{"SORA_OBS_PASSWORD":"secreta"}))
            self.assertNotIn("secreta",str(enviar.call_args.args))
            self.assertNotIn("SORA_OBS_PASSWORD",os.environ)

    def test_chatgpt_sin_enviar_pregunta(self):
        import modulo_ia_web as web
        with patch.object(web,"_navegador",return_value="/usr/bin/chromium"),patch.object(
                web,"_lanzar_worker",return_value={"ok":True,"con_sesion":True}) as worker:
            hablar=Mock()
            web.comprobar_cuenta("chromium",hablar)
            cfg=worker.call_args.args[0]
            self.assertEqual((cfg["accion"],cfg["pregunta"]),("estado",""))
            self.assertIn("activa",hablar.call_args.args[0])

    def test_youtube_no_cambia_archivo(self):
        archivo=self.base/"original.txt"
        archivo.write_text("contenido")
        with patch.object(co.subprocess,"run",return_value=Mock(returncode=0,stdout=b"id")) as probar:
            self.assertIn("comprobado",co.youtube("archivo",archivo))
            args=probar.call_args.args[0]
            self.assertNotIn(str(archivo),args)
            self.assertIn("--simulate",args)
            self.assertEqual(archivo.read_text(),"contenido")

    def test_quitar_conserva_otra_cuenta(self):
        self.panel.root=Mock()
        self.panel.tarea=lambda f:f()
        self.panel.refrescar_conexion=Mock()
        self.panel.datos={"llavero":["SORA_OBS_PASSWORD","GITHUB_TOKEN"],"conexiones":{"SORA_OBS_PORT":"4444","SORA_KDE_ID":"abc"}}
        with patch.object(c.messagebox,"askyesno",return_value=True),patch.object(c,"llavero") as l:
            self.panel.retirar(co.SERVICIOS["obs"][3])
            l.assert_called_once_with("clear","SORA_OBS_PASSWORD")
        self.assertEqual(c.leer(),{"llavero":["GITHUB_TOKEN"],"conexiones":{"SORA_KDE_ID":"abc"}})

    def test_cancelar_registro_conserva_perfil(self):
        import modulo_oido as oido
        archivo=self.base/"voz.json"
        archivo.write_text("anterior")
        with patch.object(oido,"PERFIL",archivo),patch("speech_recognition.Microphone") as microfono:
            self.assertFalse(oido.registrar(lambda frase:False))
            microfono.assert_not_called()
        self.assertEqual(archivo.read_text(),"anterior")

    def test_banderas_y_coordenadas(self):
        campos={"SORA_LATITUD":"20.97","SORA_LONGITUD":"-89.62","SORA_YT_HISTORIAL":"0",
                "SORA_TELEGRAM_SINCRONIZAR":"0","SORA_CHATGPT_TEMPORAL":"1"}
        self.panel.guardar_conexion(campos)
        c.aplicar(c.leer(),{})
        for k,v in campos.items():
            self.assertEqual(os.environ[k],v)
        with self.assertRaises(ValueError):
            self.panel.guardar_conexion({"SORA_YT_HISTORIAL":"sí"})

