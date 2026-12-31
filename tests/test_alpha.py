import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import configurar_sora as panel
import modulo_creativo as creativo
import modulo_ejecucion as ejecucion
import modulo_inteligencia as ia
import modulo_oido as oido


class Alpha(TestCase):
    def setUp(self):
        self.raiz = Path(self.enterContext(TemporaryDirectory()))

    def test_inicio_privado_y_migracion(self):
        with patch.object(panel, "RAIZ", self.raiz), patch.dict(os.environ, clear=True):
            panel.inicio_privado({"listo": True})
            self.assertFalse(os.environ)
            os.environ["SORA_MEMORIA"] = "1"
            datos = {}
            panel.inicio_privado(datos)
            self.assertEqual(datos["perfil_inicial"], "privado")
            self.assertEqual(os.environ["SORA_MEMORIA"], "1")
            for opcion in ("MICROFONO_INICIO", "VOZ_INICIO", "MODULO_TERMINAL", "MODULO_CODIGO", "MCP"):
                self.assertEqual(os.environ["SORA_"+opcion], "0")

    def test_cambio_tras_confirmacion(self):
        ruta = self.raiz / "prueba.py"
        ruta.write_text("print(1)")
        hablar = Mock()
        with (patch.dict(ia.HABILIDADES, ejecucion.HABILIDADES),
              patch.object(ia, "_pendiente", None),
              patch.object(ejecucion, "resolver_archivo", return_value=(str(ruta), None)) as resolver,
              patch.object(ejecucion, "ejecutar_archivo") as lanzar,
              patch.dict(os.environ, SORA_MODULO_EJECUCION="1", SORA_ACCION_CODIGO_EJECUTAR="1")):
            accion = dict(habilidad="codigo_ejecutar", parametros=dict(archivo=ruta.name, carpeta="src"))
            ia._ejecutar([accion], 0, "prueba", hablar, {})
            self.assertIsNotNone(ia._pendiente)
            resolver.assert_any_call(ruta.name, "src")
            ruta.write_text("print(2)")
            ia._resolver_pendiente("sí", hablar, {})
            lanzar.assert_not_called()
            self.assertIsNone(ia._pendiente)

    def test_pdf_acepta_path(self):
        ruta = self.raiz / "resultado.pdf"
        creativo._hacer_pdf(dict(titulo="Informe", subtitulo="", autor="", secciones=[]), ruta, {})
        self.assertTrue(ruta.read_bytes().startswith(b"%PDF"))

    def test_microfono(self):
        with patch.object(oido.subprocess, "run", return_value=Mock(stdout="Volume: 1 [MUTED]")) as consulta:
            self.assertTrue(oido.microfono_silenciado())
            consulta.side_effect = FileNotFoundError()
            self.assertIsNone(oido.microfono_silenciado())

    def test_datos_por_categoria(self):
        import sqlite3
        from contextlib import closing
        with patch.object(panel, "RAIZ", self.raiz):
            self.assertEqual(panel.registros_locales("Sesiones guardadas"), [])
            self.assertFalse(list(self.raiz.iterdir()))
            with closing(sqlite3.connect(self.raiz/"memoria.sqlite3")) as db, db:
                db.execute("CREATE VIRTUAL TABLE recuerdos USING fts5(texto, tema, tipo)")
                db.execute("INSERT INTO recuerdos VALUES ('dato ficticio','','dato'), ('breve','estilo','preferencia')")
            datos = panel.registros_locales("Recuerdos y notas")
            self.assertEqual(len(datos), 1)
            destino = self.raiz/"copia.json"
            panel.exportar_registros(destino, datos)
            self.assertEqual(destino.stat().st_mode & 0o777, 0o600)
            with self.assertRaises(FileExistsError):
                panel.exportar_registros(destino, [])
            panel.registros_locales("Recuerdos y notas", borrar=True)
            self.assertEqual(panel.registros_locales("Recuerdos y notas"), [])
            self.assertEqual(panel.registros_locales("Preferencias aprendidas")[0]["texto"], "breve")
            (self.raiz/"habilidades_sora.sqlite3").symlink_to(destino)
            with self.assertRaises(ValueError):
                panel.registros_locales("Habilidades aprendidas", borrar=True)

    def test_cambio_servidor(self):
        import modulo_mcp as mcp
        servidores = {"demo": (["/demo"], ["editar"])}
        with (patch.dict(ia.HABILIDADES, mcp.HABILIDADES),
              patch.object(ia, "_pendiente", None),
              patch.object(mcp, "servidores", return_value=servidores),
              patch.object(mcp, "llamar") as ejecutar,
              patch.dict(os.environ, SORA_MCP="1")):
            accion = dict(habilidad="mcp", parametros=dict(servidor="demo", herramienta="editar"))
            ia._ejecutar([accion], 0, "prueba", Mock(), {})
            self.assertIsNotNone(ia._pendiente)
            servidores["demo"][0][0] = "/otro"
            ia._resolver_pendiente("sí", Mock(), {})
            ejecutar.assert_not_called()

    def test_temporizador_invalido(self):
        import modulo_tiempo as tiempo
        ruta = self.raiz / "temporizadores.json"
        ruta.write_text('{"temporizadores":[{"fin":"mal","duracion_texto":"a"},{"fin":10,"duracion_texto":"b"}]}')
        with patch.object(tiempo, "ARCHIVO", ruta), patch.object(tiempo, "_temporizadores", []), patch.object(tiempo, "_alarmas", []):
            tiempo._cargar()
            self.assertEqual([t["fin"] for t in tiempo._temporizadores], [10])

    def test_perfil_nuevo_permite_reloj_y_paradas(self):
        import modulo_obs as obs
        import modulo_conectores as conectores
        with (patch.object(panel, "RAIZ", self.raiz), patch.dict(os.environ, clear=True),
              patch.dict(ia.HABILIDADES, clear=True), patch.dict(ia._grupos, clear=True)):
            panel.inicio_privado({})
            ia.registrar_base()
            self.assertTrue({"hora_actual", "salir_de_sora"} <= ia.habilitadas())
            from modulo_vrm import PanelSora
            self.assertFalse(PanelSora().voz)
            self.assertFalse(set(conectores.HABILIDADES) & ia.habilitadas())
            self.assertFalse({"abrir_app", "describir_pantalla", "codigo_ejecutar"} & ia.habilitadas())
            for nombre in ("registro_pantalla", "registro_ventanas", "grabacion_obs"):
                for accion in ("iniciar", "detener"):
                    orden = dict(habilidad=nombre, parametros=dict(accion=accion))
                    self.assertEqual(bool(ia.bloqueo_modulo([orden])), accion == "iniciar")
            gestor = obs.Gestor()
            self.assertIn("desactivada", gestor.preparar("graba mi pantalla por 5 segundos", "pc", Mock()))
            self.assertIsNone(gestor.hilo)

    def test_cada_control_bloquea_catalogo_y_ejecucion(self):
        import modulo_permisos as permisos
        import modulo_ajustes as ajustes
        import inspect
        with (patch.dict(ia.HABILIDADES, clear=True), patch.dict(ia._grupos, clear=True),
              patch.dict(os.environ, clear=True)):
            ia.registrar_base()
            for nombre, spec in ia.HABILIDADES.items():
                inspect.signature(spec["fn"]).bind({}, Mock(), {})
                for control in permisos.controles(nombre, ia.grupo_opcional(nombre)):
                    with self.subTest(nombre=nombre, control=control), patch.dict(os.environ, {"SORA_"+control:"0"}):
                        self.assertIn(control, ajustes.CAMPOS)
                        self.assertNotIn(nombre, ia.habilitadas())
                        self.assertTrue(ia.bloqueo_modulo([dict(habilidad=nombre, parametros={})]))

    def test_ejemplo_documentado(self):
        from types import ModuleType
        codigo = (panel.RAIZ/"docs/desarrollo.md").read_text().split("## Añadir una habilidad")[1]
        modulo = ModuleType("modulo_ejemplo")
        exec(codigo.split("```python")[1].split("```")[0], modulo.__dict__)
        with patch.dict(ia.HABILIDADES, clear=True), patch.dict(ia._grupos, clear=True):
            ia.registrar(modulo)
            hablar = Mock()
            ia.HABILIDADES["saludar"]["fn"]({}, hablar, {})
            hablar.assert_called_once_with("Hola, visitante.")

    def test_alarma_tras_reanudar_solo_una_vez(self):
        import datetime
        import modulo_tiempo as tiempo
        fecha = datetime.datetime
        with (patch.object(tiempo, "ARCHIVO", str(self.raiz/"avisos.json")),
              patch.object(tiempo, "_temporizadores", []), patch.object(tiempo, "_alarmas", []),
              patch.object(tiempo, "PSUTIL_DISPONIBLE", False), patch.object(tiempo, "_decir") as avisar,
              patch.object(tiempo.datetime, "datetime") as reloj):
            reloj.now.return_value = fecha(2026, 12, 31, 23, 58)
            tiempo._alarma_crear({"hora": 0, "minuto": 1}, Mock(), {})
            tiempo._revisar_una_vez()
            avisar.assert_not_called()
            reloj.now.return_value = fecha(2027, 1, 1, 0, 12)
            tiempo._cargar()
            tiempo._revisar_una_vez()
            tiempo._cargar()
            tiempo._revisar_una_vez()
            avisar.assert_called_once()

    def test_conversion_sin_pandoc(self):
        with patch.object(creativo.shutil, "which", return_value=None):
            ok, detalle = creativo._convertir(self.raiz/"origen.md", "epub", self.raiz/"destino.epub")
            self.assertFalse(ok)
            self.assertIn("Falta Pandoc", detalle)

    def test_diagnostico_y_cambios_sin_datos_privados(self):
        from collections import deque
        import modulo_permisos as permisos
        with (patch.object(permisos, "_cambios", deque(maxlen=30)),
              patch.object(permisos, "_revision", {}),
              patch.object(panel.shutil, "which", return_value="/privado/ficticio"),
              patch.dict(os.environ, SORA_TELEGRAM_TOKEN="ficticio")):
            permisos.registrar_cambios({}, {"CORREO_PERMITIDOS":"ficticio", "MODULO_APPS":"0"})
            self.assertEqual(permisos.historial_controles(), [("MODULO_APPS",False)])
            self.assertNotIn("ficticio", str(panel.diagnostico_local()))
