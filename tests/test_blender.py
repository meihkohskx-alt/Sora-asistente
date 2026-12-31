import ast
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

import modulo_blender as b
import modulo_inteligencia as ia
import modulo_mcp as mcp


class Blender(TestCase):
    def test_medidas_y_formas(self):
        casos = [
            ("Crear un cuadrado de dos metros", [2,2]),
            ("En Blender crea una caja de 20 x 40 x 100 cm azul", [.2,.4,1]),
            ("Crea un cilindro de 30 cm de radio y 1,5 m de altura en Blender", [.6,.6,1.5]),
            ("En Blender crea una estrella de 5 puntas de 1 metro con 2 cm de grosor", [1,1]),
        ]
        for frase, dimensiones in casos:
            with self.subTest(frase=frase):
                self.assertEqual(b.validar(b.orden(frase))["medidas"], dimensiones)
        self.assertIsNone(b.orden("Dime si es fácil crear un cubo en Blender"))

    def test_limites_y_rutas(self):
        for datos in ({"forma":"cubo","medidas":[-1]}, {"forma":"cubo","medidas":[float("nan")]},
                      {"accion":"guardar","nombre":"../archivo"}, {"accion":"exportar","formato":"py"},
                      {"forma":"cono","lados":100000}, {"accion":"crear","forma":"cuadrado","code":"x"},
                      {"forma":"poligono","puntos":[[0,0],[1,1],[0,0]]}):
            with self.subTest(datos=datos), self.assertRaises(ValueError):
                b.validar(datos)
        self.assertEqual(b.validar(b.orden("Exporta Blender a gbl"))["formato"], "glb")

    def test_texto_se_trata_como_dato(self):
        frase = "'); print(1) #"
        script = b.codigo(b.validar({"forma":"texto","texto":frase}))
        llamada = ast.parse(script).body[-1].value.args[1]
        self.assertEqual(ast.literal_eval(llamada.args[0])["texto"],frase)

    def test_control_y_cancelacion(self):
        with (patch.dict(ia.HABILIDADES,mcp.HABILIDADES),patch.object(ia,"_pendiente",None),
              patch.dict(os.environ,SORA_MCP="1",SORA_BLENDER="1",SORA_ACCION_BLENDER="1"),
              patch.object(mcp,"llamar") as llamar):
            voz = Mock()
            ia.procesar("Crea un cuadrado de 2 metros en Blender", voz, {})
            self.assertTrue(ia.hay_confirmacion_pendiente())
            self.assertIn("2.0", voz.call_args.args[0])
            ia.procesar("no",voz,{})
            llamar.assert_not_called()

    def test_exportar_comprueba_archivo_nuevo(self):
        with (TemporaryDirectory() as tmp, patch.object(Path,"home",return_value=Path(tmp)),
              patch.object(mcp,"llamar",return_value=("SORA_RESULTADO Archivo generado.",None)) as llamada):
            p = {"accion":"exportar","formato":"glb","nombre":"Sora"}
            self.assertFalse(mcp._blender(p,Mock(),{}))
            def escribir(servidor, herramienta, args):
                orden = ast.parse(args["code"]).body[-1].value.args[1]
                ruta = Path(ast.literal_eval(orden.args[0])["ruta"])
                self.assertFalse(ruta.exists())
                ruta.write_bytes(b"glTF")
                return "SORA_RESULTADO Archivo generado.",None
            llamada.side_effect = escribir
            for _ in range(2):
                self.assertTrue(mcp._blender(p,Mock(),{}))
            self.assertEqual(len(list(Path(tmp).rglob("Sora.glb"))), 2)

    def test_imagen_exige_proveedor(self):
        with patch.object(mcp,"llamar") as llamar:
            self.assertFalse(mcp._blender({"accion":"vista"},Mock(),{}))
            llamar.assert_not_called()
