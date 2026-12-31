import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

import modulo_fotos_sora as fotos
import modulo_inteligencia as ia
from modulo_telegram import Bot


class Fotos(unittest.TestCase):
    def setUp(self):
        self.raiz=Path(self.enterContext(TemporaryDirectory()))
        self.carpeta=self.raiz/"Escritorio/sora ia/Sora/10_entrenamiento/10_sora"
        self.carpeta.mkdir(parents=True)
        for i,atributo in enumerate(("smile","smile","red dress","full body")):
            nombre=self.carpeta/f"sora_{i:03}.png"
            nombre.write_bytes(bytes([i]))
            nombre.with_suffix(".txt").write_text("solo, sora_oc, "+atributo)
        self.enterContext(patch.object(Path,"home",return_value=self.raiz))
        self.enterContext(patch.dict(ia.HABILIDADES,fotos.HABILIDADES))
        self.enterContext(patch.object(ia,"_pendiente",None))
        self.enterContext(patch.object(ia.modulo_cerebro,"recordar_turno"))
        self.album=fotos.Album()
        self.ctx={"album_sora":self.album}
        self.bot=Bot("prueba","13",self.ctx)
        self.recibidas=[]
        def api(metodo,datos,archivos):
            self.assertEqual(metodo,"sendPhoto")
            self.assertEqual(datos["chat_id"],13)
            self.recibidas.append(archivos["photo"][1].read())
        self.bot.api=api

    def test_frase_real_y_cancelacion(self):
        self.assertIn("foto mía",self.bot.comando("Sora mándame una foto tuya"))
        self.assertFalse(self.recibidas)
        self.bot.comando("no")
        self.assertFalse(self.recibidas)
        self.bot.comando("Sora mándame una foto tuya")
        self.bot.comando("sí")
        self.assertEqual(len(self.recibidas),1)

    def test_estilo_y_otra(self):
        self.bot.comando("mándame una foto tuya sonriendo")
        self.bot.comando("sí")
        self.bot.comando("otra")
        self.bot.comando("sí")
        self.assertEqual(set(self.recibidas),{bytes([0]),bytes([1])})
        self.bot.comando("otra con vestido rojo")
        self.bot.comando("sí")
        self.assertEqual(self.recibidas[-1],bytes([2]))

    def test_pc(self):
        decir=Mock()
        ia.procesar("envíame dos fotos tuyas sonriendo",decir,self.ctx)
        self.bot.comando("sí")
        self.assertFalse(self.recibidas)
        ia.procesar("sí",decir,self.ctx)
        self.assertEqual(len(self.recibidas),2)

    def test_limites(self):
        for frase in ("mándame una foto de mi escritorio","no me mandes fotos tuyas","sube mi foto a Drive","una captura de pantalla"):
            self.assertIsNone(self.album.orden(frase))
        self.assertEqual(self.album.orden("mándame 7 fotos tuyas")[0],"aviso")
        (self.carpeta/"sora_005.png").symlink_to(self.carpeta/"sora_000.png")
        (self.carpeta/"sora_005.txt").write_text("solo, sora_oc")
        self.assertEqual(len(list(fotos.galeria())),4)
