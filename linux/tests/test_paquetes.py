import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import modulo_inteligencia as I
import modulo_terminal as T


class Paquetes(unittest.TestCase):
    def setUp(self):
        self.voz = Mock()
        self.grupo = {"nombre": "visor", "desc": "visor de fotos",
                      "fuentes": {"pacman": {"id": "visor"}}}
        self.enterContext(patch.dict(T._opciones, t=time.time(), lista=[self.grupo]))

    def test_busqueda_sin_resultados_descarta_eleccion_anterior(self):
        with patch.object(T, "_buscar_paquetes", return_value=[]):
            T.ofrecer_instalacion("inexistente", self.voz, {})
        self.assertIsNone(T._elegir("primero"))

    def test_traduccion_y_eleccion_separadas(self):
        with patch.object(T, "_buscar_paquetes", side_effect=[[], [self.grupo]]) as buscar, \
                patch.object(T.modulo_cerebro, "consultar", return_value="photo viewer"), \
                patch.object(T, "_instalar_grupo") as instalar:
            T._paquete_instalar({"eleccion": "visor de fotos"}, self.voz, {})
            buscar.assert_called_with("photo viewer")
            instalar.assert_not_called()
            T._paquete_instalar({"eleccion": "el primero"}, self.voz, {})
            instalar.assert_called_once_with(self.grupo, None, self.voz, {})

    def test_ordenes_de_eleccion(self):
        T._opciones["lista"].append({"nombre": "otro", "fuentes": {}})
        for texto in ("instala el segundo", "instala la segunda", "instala la opción 2 con pacman"):
            nombre, datos = I._orden_directa(texto)
            self.assertEqual(nombre, "paquete_instalar")
            self.assertEqual(T._elegir(datos["eleccion"])["nombre"], "otro")
        for texto in ("", "vis", "programa2", "0", "3"):
            self.assertIsNone(T._elegir(texto))

    def test_no_cambia_fuente_sin_eleccion(self):
        with patch.object(T, "ejecutar") as ejecutar:
            T._paquete_instalar({"eleccion": "1", "origen": "flatpak"}, self.voz, {})
            ejecutar.assert_not_called()
            self.assertIs(T._elegir("1"), self.grupo)

    def test_colaboracion_de_fuentes(self):
        def resultado(origen, nombre):
            return dict(origen=origen, nombre=nombre, id=nombre, votos=500 if origen=="aur" else 0, desc="")
        with patch.object(T, "_buscar_pacman", return_value=[resultado("pacman", "visor")]) as buscar, \
                patch.object(T, "_buscar_aur", return_value=[resultado("aur", "otro")]), \
                patch.object(T, "_buscar_flatpak", return_value=[resultado("flatpak", "visor")]):
            grupos = T._buscar_paquetes("herramienta para contar líneas de código")
            buscar.assert_called_once_with("lines of code")
            self.assertEqual(set(grupos[0]["fuentes"]), {"pacman", "flatpak"})
            self.assertEqual(grupos[1]["nombre"], "otro")

    def test_error_propone_alternativa_sin_ejecutarla(self):
        self.grupo["fuentes"]["flatpak"] = {"id": "org.example.visor"}
        with patch.object(T, "_falta_sudo", return_value=False), patch.object(T, "ejecutar") as ejecutar:
            T._instalar_grupo(self.grupo, None, self.voz, {})
            fin = ejecutar.call_args.kwargs["al_terminar"]
            self.assertIn("con flatpak", fin(Mock(rc=1, salida="404", cancelado=False)))
            ejecutar.assert_called_once()
            self.assertIs(T._elegir("1"), self.grupo)

    def test_timeout_real(self):
        aviso = threading.Event()
        with tempfile.TemporaryDirectory() as carpeta, patch.multiple(
                T, SUDO_PASSWORD="", REGISTRO=str(Path(carpeta)/"log"), _cwd=carpeta,
                modulo_proyectos=None, SEGUNDOS_ESPERA_INICIAL=.05, TIMEOUT_MAXIMO=.1):
            def hablar(mensaje):
                if "tiempo máximo" in mensaje:
                    aviso.set()

            trabajo = T.ejecutar("sleep 10", hablar, {})
            self.assertTrue(aviso.wait(6))
            self.assertNotIn(trabajo, T._trabajos.values())
            self.assertNotEqual(trabajo.rc, 0)
            self.assertEqual(Path(T.REGISTRO).read_text().count("sleep 10"), 1)
