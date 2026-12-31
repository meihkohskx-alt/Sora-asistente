import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import modulo_apps as apps
import modulo_inteligencia as ia
import modulo_sistema as sistema
import modulo_terminal as terminal
import win_escritorios as escritorios


class Windows(unittest.TestCase):
    def test_migrar_visor(self):
        import configurar_sora as c
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp, patch.object(c, "INICIO", Path(tmp)/"inicio.json"):
            c.INICIO.write_text('{"modo":4}')
            self.assertEqual(c.leer()["modo"], "3")
            self.assertIsNone(c.modo_interfaz(4))
            self.assertEqual(c.modo_interfaz(3), "3")

    def test_plan_descargas(self):
        import descargas_sora as d
        with patch.object(d, "detectado", return_value=False):
            self.assertEqual(d.plan(["visor","mcp"]), ["node","visor","mcp"])
            self.assertEqual(d.plan(["llamadas"]), ["git","ffmpeg","llamadas"])
            self.assertRaises(ValueError, d.plan, ["arbitrario"])
        with patch.object(d, "detectado", return_value=True):
            self.assertEqual(d.plan(["visor"]), ["visor"])

    def test_portatil(self):
        import descargas_sora as d
        from tempfile import TemporaryDirectory
        def paquete(url, archivo, suma, avisar):
            with d.zipfile.ZipFile(archivo, "w") as z:
                z.writestr(nombre, b"prueba")
        with TemporaryDirectory() as tmp, patch.object(d,"RAIZ",Path(tmp)), patch.object(d,"descargar",paquete), patch.object(d.platform,"machine",return_value="AMD64"), patch("shutil.which",return_value=None):
            for nombre in ("../escape.exe","incompleto.exe"):
                self.assertRaises(ValueError, d.binario,"stockfish",Mock())
                self.assertFalse((Path(tmp)/"stockfish").exists())
            nombre = "motor/"+d.ARCHIVOS["stockfish"][2][0]
            d.binario("stockfish", Mock())
            self.assertTrue(d.detectado("stockfish"))

    def test_reintento(self):
        import descargas_sora as d
        from tempfile import TemporaryDirectory
        from threading import Event
        with TemporaryDirectory() as tmp, patch.object(d,"RAIZ",Path(tmp)), patch.object(d,"PY",Path(__file__)), patch.dict(sys.modules,msvcrt=Mock()), patch.object(d,"instalar",side_effect=[ValueError("Red"),None,None,None]) as instalar:
            fallos = d.lote(["node","visor","voz"], Mock(), Event())
            self.assertEqual(list(fallos), ["node","visor"])
            self.assertEqual(d.lote(list(fallos),Mock(),Event()), {})
            self.assertEqual([a.args[0] for a in instalar.call_args_list],["node","voz","node","visor"])

    def test_telegram_privado(self):
        import time
        from modulo_telegram import Bot
        bot = Bot("prueba","123")
        bot.api = Mock()
        bot.vista.preparar = Mock(return_value="prueba")
        msg = {"chat":{"type":"private","id":123},"from":{"id":123},"text":"/verpc","date":int(time.time())}
        for cambio in ({"from":{"id":456}}, {"chat":{"type":"group","id":123}}, {"forward_origin":{"type":"user"}}):
            bot.atender(msg | cambio)
        bot.vista.preparar.assert_not_called()
        bot.atender(msg)
        bot.vista.preparar.assert_called_once()

    def test_telegram_permiso_local(self):
        import modulo_vista_telegram as vista
        v = vista.Vista(Mock())
        v.barra = Mock()
        v.barra.stdout.readline.return_value = b""
        with patch.object(vista,"imagen") as imagen:
            v._compartir()
            imagen.assert_not_called()
            v.bot.api.assert_not_called()
        self.assertIn("/verpc", v.control("lista las ventanas"))

    def test_telegram_fin_de_sesion(self):
        import modulo_vista_telegram as vista
        import modulo_escritorio as escritorio
        v = vista.Vista(Mock())
        v.hilo = Mock()
        v.en_vivo = True
        with patch.object(v, "activa",return_value=True), patch.object(escritorio,"preparar",return_value="¿Confirmas?"), patch.object(escritorio,"ejecutar") as ejecutar, patch.dict(os.environ,SORA_ESCRITORIO="1",SORA_MODULO_VISION="1"):
            plan = v.control("enfoca Firefox")
            v.hilo = Mock()
            self.assertIn("terminó",plan.ejecutar())
            ejecutar.assert_not_called()

    def test_vista_telegram_actualiza_un_mensaje(self):
        import modulo_vista_telegram as vista
        v = vista.Vista(Mock(usuario=123))
        v.barra = Mock()
        v.barra.stdout.readline.return_value = b"aceptado"
        v.bot.api.side_effect = [{"message_id":7}, True, True]
        with patch.object(v,"activa", return_value=True), patch.object(vista,"imagen",side_effect=[b"A",b"B"]), patch.object(v.parar,"wait",side_effect=[False]*12+[True]):
            v._compartir()
        self.assertEqual([c.args[0] for c in v.bot.api.call_args_list],["sendPhoto","editMessageMedia","deleteMessage"])
        for llamada in v.bot.api.call_args_list[1:]:
            self.assertEqual(llamada.args[1]["message_id"],7)
        self.assertFalse(v.en_vivo)

    def test_winget_catalogo(self):
        import win_dependencias as d
        instalar = Mock()
        with patch.object(d,"disponible",side_effect=[False,True]), patch.object(d,"preparar_rutas"), patch("shutil.which",return_value="winget.exe"):
            d.instalar_programa("node", instalar, Mock())
        self.assertEqual(instalar.call_args.args[:7],("winget.exe","install","--id","OpenJS.NodeJS.LTS","--exact","--source","winget"))

    def test_ordenes(self):
        for texto, esperado in [
            ("Abre la calculadora en este escritorio", ("abrir_app", {"app":"calculadora","entorno":"actual"})),
            ("crea un escritorio virtual", ("entorno_crear", {})),
            ("ve al escritorio 2", ("entorno_ir", {"numero": 2})),
            ("mueve Firefox al escritorio tres", ("mover_app_a_entorno", {"app":"firefox","numero":3})),
            ("quita el escritorio actual", ("entorno_eliminar", {})),
        ]:
            with self.subTest(texto=texto):
                self.assertEqual(ia._orden_directa(texto), esperado)

    def test_escritorios(self):
        uno, dos = [SimpleNamespace(number=i, id=i, name=str(i), go=Mock(), remove=Mock()) for i in (1,2)]
        api = Mock()
        api.VirtualDesktop.current.return_value = uno
        api.get_virtual_desktops.return_value = [uno,dos]
        with patch.dict(sys.modules, pyvda=api), patch.object(escritorios, "inicializar"):
            self.assertFalse(escritorios.ejecutar("workspace", "0"))
            self.assertFalse(escritorios.ejecutar("workspace", "3"))
            api.VirtualDesktop.create.assert_not_called()
            self.assertTrue(escritorios.ejecutar("workspace", "2"))
            dos.go.assert_called_once()
            self.assertTrue(escritorios.ejecutar("remove", "current"))
            uno.remove.assert_called_once_with(dos)
            api.get_virtual_desktops.return_value = [uno]
            self.assertFalse(escritorios.ejecutar("remove", "current"))
            uno.remove.assert_called_once()

    def test_mover(self):
        with patch.object(sistema, "buscar_ventanas", return_value=[{"address":"0x15"}]), patch.object(sistema,"dispatch",return_value="") as enviar:
            self.assertFalse(sistema._mover_app({"app":"Firefox","numero":2},print,{}))
            enviar.assert_called_once_with("movetoworkspacesilent","2,address:0x15")

    def test_volumen(self):
        audio = Mock()
        audio.GetMasterVolumeLevelScalar.side_effect = [.96, 1]
        audio.GetMute.return_value = False
        with patch.object(sistema, "_audio", return_value=audio):
            self.assertTrue(sistema._volumen({"accion":"subir"},print,{}))
            audio.SetMasterVolumeLevelScalar.assert_called_once_with(1, None)

    def test_aplicacion(self):
        with patch.object(apps.subprocess,"run",return_value=SimpleNamespace(stdout='[{"Name":"Mozilla Firefox","AppID":"Firefox.Test"}]')):
            self.assertEqual(apps.resolver_app("firefox")["argv"], ["explorer.exe",r"shell:AppsFolder\Firefox.Test"])
            self.assertIsNone(apps.resolver_app("noexiste"))

    def test_powershell(self):
        self.assertTrue(terminal._confirmar_comando({"comando":"Get-Process"}))
        self.assertEqual(terminal._guion("Get-Date","")[0],"powershell.exe")
        self.assertTrue(terminal._SECRETO_EN_SALIDA.search("TOKEN=oculto"))

    def test_catalogo(self):
        ia.registrar_base()
        self.assertTrue({"abrir_app","entorno_crear","entorno_ir","entorno_eliminar","mover_app_a_entorno"} <= ia.HABILIDADES.keys())
        self.assertFalse(any(n.startswith("fondo_") for n in ia.HABILIDADES))
        self.assertIn("confirmar",ia.HABILIDADES["entorno_eliminar"])

    def test_diagnostico(self):
        import modulo_agente
        with patch("importlib.util.find_spec", return_value=True), patch("shutil.which",return_value=None):
            for accion in ("volumen","silenciar","brillo","captura_pantalla"):
                self.assertEqual(modulo_agente.faltantes({"habilidad":accion},{}), [])

    def test_avatar(self):
        from modulo_openani import validar_avatar
        validar_avatar(Path(__file__).parent/"assets/Sora.vrm")

    @unittest.skipUnless(sys.platform=="win32","Requiere Windows")
    def test_windows_nativo(self):
        import descargas_sora
        import win32gui, pycaw, pywinauto, keyring, msvcrt
        from PyQt6.QtWebEngineWidgets import QWebEngineView
        self.assertTrue(descargas_sora.PY.is_file())
        self.assertIsInstance(escritorios.consulta("clients"),list)
        self.assertTrue(Path("visor/node_modules/three").is_dir())


if __name__ == "__main__":
    unittest.main()
