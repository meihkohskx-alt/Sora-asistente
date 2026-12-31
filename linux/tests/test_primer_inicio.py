"""Primer inicio sin servicios externos, escritorio ni credenciales reales."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, patch

import configurar_sora as c


class PrimerInicio(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(c, "CARPETA", self.base))
        self.enterContext(patch.object(c, "INICIO", self.base/"inicio.json"))
        self.enterContext(patch.dict(os.environ, {}, clear=True))
        self.panel = c.Panel.__new__(c.Panel)
        self.panel.datos = {}
        self.panel.sesion = {}
        self.panel.estado = Mock()

    def test_migrar_visor(self):
        c.INICIO.write_text('{"modo":"4"}')
        self.assertEqual(c.leer()["modo"], "3")
        self.assertIsNone(c.modo_interfaz("4"))
        self.assertEqual([c.modo_interfaz(i) for i in range(1,4)], ["1","2","3"])

    def test_persistencia_sin_clave(self):
        with patch.object(c, "llavero", return_value="ficticia") as servicio:
            self.panel.secreto("OPENAI_API_KEY","ficticia",False)
            self.assertNotIn("ficticia", c.INICIO.read_text())
            self.assertEqual(c.INICIO.stat().st_mode & 0o777, 0o600)
            c.aplicar(c.leer(), {})
            servicio.assert_called_with("lookup","OPENAI_API_KEY")
            self.assertEqual(os.environ["SORA_OPENAI"],"1")
            self.assertNotIn("OPENAI_API_KEY", c.entorno_limpio())

    def test_temporal_sin_archivos(self):
        self.panel.secreto("SORA_TELEGRAM_TOKEN","prueba",True, TELEGRAM="123", telegram_activo=True)
        c.aplicar({},self.panel.sesion)
        self.assertEqual(os.environ["SORA_TELEGRAM_ID"],"123")
        self.assertEqual(os.environ["SORA_TELEGRAM"],"1")
        self.assertNotIn("SORA_TELEGRAM_TOKEN", c.entorno_limpio())
        self.assertFalse(c.INICIO.exists())

    def test_llavero_cerrado_no_sustituye_destino(self):
        with patch.object(c, "llavero", side_effect=OSError):
            c.aplicar({"llavero":["SORA_TELEGRAM_TOKEN"],"TELEGRAM":"123","telegram_activo":True}, {})
        self.assertNotIn("SORA_TELEGRAM_ID", os.environ)
        self.assertNotIn("SORA_TELEGRAM", os.environ)

    def test_cookies_solo_youtube(self):
        archivo = self.base/"cookies.txt"
        archivo.write_text("# Netscape HTTP Cookie File\n.example.org\tTRUE\t/\tTRUE\t0\tx\totra\n"
                           "#HttpOnly_.youtube.com\tTRUE\t/\tTRUE\t0\ty\tprueba\n")
        c.importar_cookies(archivo)
        destino = self.base/"youtube.txt"
        self.assertNotIn("otra", destino.read_text())
        self.assertIn("prueba", destino.read_text())
        self.assertEqual(destino.stat().st_mode & 0o777, 0o600)
        archivo.write_text("incorrecto")
        with self.assertRaises(ValueError):
            c.importar_cookies(archivo)
        self.assertIn("prueba", destino.read_text())

    def test_sin_cuenta_no_hereda_cookies(self):
        import modulo_musica as musica
        archivo = self.base/"cookies.txt"
        archivo.touch()
        with patch.object(musica,"COOKIES_POR_DEFECTO",str(archivo)):
            c.aplicar({"youtube":"ninguno"}, {})
            self.assertIsNone(musica._cookies_archivo())
            self.assertNotIn("--cookies-from-browser", musica._args_ytdlp())

    def test_clave_solo_por_entrada_estandar(self):
        with patch.object(subprocess,"run") as run:
            c.llavero("store","GROQ_API_KEY","ejemplo")
        self.assertNotIn("ejemplo",str(run.call_args.args))
        self.assertEqual(run.call_args.kwargs["input"],"ejemplo")

    def test_instalador_en_ruta_con_espacios(self):
        import shutil
        carpeta = self.base/"mi sora"
        binarios = carpeta/".venv/bin"
        binarios.mkdir(parents=True)
        shutil.copy(c.RAIZ/"instalar.sh",carpeta)
        for nombre, cuerpo in {"python3":"exit 0", "pacman":"exit 0", "npm":"exit 0", "sudo":"exit 0",
                               "python":'echo "$*" >> registro\nif [[ $2 == pip && $3 == install ]]; then exit "$FALLO"; fi'}.items():
            f = binarios/nombre
            f.write_text("#!/bin/bash\n"+cuerpo+"\n")
            f.chmod(0o700)
        env = {"PATH":str(binarios)+":/usr/bin", "FALLO":"0"}
        subprocess.run(["bash",carpeta/"instalar.sh"],env=env,check=True)
        lineas = (carpeta/"registro").read_text().splitlines()
        self.assertEqual(lineas,["-m pip install -r requirements.txt","-m pip check","preparar_oido.py","sora.py --configurar"])
        (binarios/"python3").write_text('#!/bin/bash\necho "$*" >> registro\n')
        subprocess.run(["bash",carpeta/"instalar.sh"],env=env|{"FALLO":"1"},check=True)
        self.assertEqual((carpeta/"registro").read_text().splitlines()[-1],"sora.py --incompleta")

    def test_importacion_no_concede_permisos(self):
        from modulo_ajustes import Ajustes
        self.panel.ajustes = Ajustes(ruta=self.base/"ajustes.json")
        self.assertNotIn("VOZ_INICIO", self.panel.portatiles())
        archivo = self.base/"preferencias.json"
        with patch.object(c.filedialog, "askopenfilename",return_value=str(archivo)), \
                patch.object(c.messagebox,"askyesno",return_value=True):
            archivo.write_text('{"CORREO_AUTOMATICO":"1","VAD":"0"}')
            self.panel.importar()
            self.assertFalse(self.panel.ajustes.ruta.exists())
            archivo.write_text('{"VAD":"0"}')
            self.panel.importar()
            self.assertEqual(self.panel.ajustes.valores["VAD"],"0")

    def test_sesion_respeta_modo_y_microfono(self):
        with patch.object(c.sys,"argv",["sora.py"]):
            c.aplicar({"modo":"2","microfono":False}, {})
            self.assertEqual(os.environ["SORA_MODO"],"2")
            self.assertEqual(os.environ["SORA_MICROFONO_INICIO"],"0")

    def test_telegram_gui_exige_confirmacion(self):
        import configurar_telegram as tg
        mensaje = {"from":{"id":123}, "chat":{"id":123,"type":"private"}, "text":"/start enlace"}
        guardar = Mock()
        with patch.object(tg, "Bot") as bot, patch.object(tg.secrets,"token_urlsafe", return_value="enlace"):
            for respuesta in ("no","sí"):
                bot.return_value.api.side_effect = [{"username":"prueba"}, {}, [{"message":mensaje,"update_id":1}]]
                tg.vincular("prueba", Mock(), Mock(return_value=respuesta), guardar)
                self.assertEqual(guardar.called, respuesta == "sí")
        guardar.assert_called_once_with("prueba","123")
