import io
import os
import shutil
import tempfile
import wave
from pathlib import Path
from threading import Event
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, skipUnless
from unittest.mock import AsyncMock, Mock, patch

from modulo_chat_discord import Chat
from modulo_llamada_discord import Llamada, Salida, canciones, orden_voz


class Pruebas(IsolatedAsyncioTestCase):
    def setUp(self):
        self.chat = Chat(NS(valores={"DISCORD_CHAT":"1", "DISCORD_ADMIN_ID":"5"}), Event(), 1)
        self.canal = NS(id=2, name="sora-llamada", send=AsyncMock())
        self.llamada = self.chat.llamada = Llamada(self.chat, self.canal, 42)
        self.m = NS(id=8, author=NS(id=4, bot=False), guild=NS(id=7), channel=self.canal,
                    webhook_id=None, mention_everyone=False, content="<@42> entra")

    def test_dave(self):
        from modulo_llamada_discord import dave_listo
        estado = NS(can_encrypt=False, dave_session=None)
        self.assertFalse(dave_listo(estado))
        estado.can_encrypt = True
        estado.dave_session = NS(ready=True)
        self.assertTrue(dave_listo(estado))
        estado.dave_session.can_encrypt = False
        self.assertFalse(dave_listo(estado))

    def test_nombre(self):
        self.assertEqual(orden_voz("¡Sora, pon Luna!"), "pon Luna!")
        for frase in ("hola", "hablé con Sora", "Soraya", "Sora"):
            self.assertFalse(orden_voz(frase))

    async def test_canales(self):
        self.llamada.conectar = AsyncMock(return_value="ok")
        for canal in (NS(id=3), NS(id=2, name="otro")):
            self.m.channel = canal
            await self.chat.atender(self.m, 42)
        self.llamada.conectar.assert_not_called()
        self.m.channel = self.canal
        await self.chat.atender(self.m, 42)
        self.llamada.conectar.assert_awaited_once()

    async def test_titulo_artista(self):
        self.llamada.vc = Mock(channel=NS(voice_states={4:None}))
        self.llamada.enviar = Mock(return_value="Listo.")
        archivo = Path("Zoé - Luna.mp3")
        with patch("modulo_llamada_discord.canciones", return_value=[Path("Otro - Luna.wav"),archivo]):
            orden = orden_voz("Sora, reproduce Luna de Zoe.")
            resultado = await self.llamada.comando(self.m, orden)
            self.assertIn("Zoé", resultado)
            self.llamada.enviar.assert_called_once_with("pon", archivo)

    async def test_youtube(self):
        self.llamada.vc = Mock(channel=NS(voice_states={4:None}))
        enlace = await self.llamada.comando(self.m, "busca en YouTube Luna & Sol")
        self.assertEqual(enlace, "https://music.youtube.com/search?q=Luna+%26+Sol")
        self.llamada.vc.play.assert_not_called()

    async def test_publico(self):
        self.llamada.vc = Mock(channel=NS(voice_states={4:None}))
        self.llamada.hablar = AsyncMock()
        self.m.content = "<@42> hola"
        with patch("asyncio.to_thread", AsyncMock(return_value="Hola")), patch.object(self.chat, "administrar") as admin:
            await self.chat.atender(self.m, 42)
            admin.assert_not_called()
            self.llamada.hablar.assert_awaited_once_with("Hola", self.llamada.vc)

    async def test_voz_por_fragmentos(self):
        llamada = self.llamada
        vc = llamada.vc = Mock()
        vc.guild.me.voice = None
        llamada.sintetizar = AsyncMock(return_value=b"voz")
        llamada.enviar = Mock(return_value="Listo.")
        await llamada.hablar("Una frase de prueba. " * 20, vc)
        self.assertGreater(llamada.enviar.call_count, 1)
        self.assertEqual(llamada.enviar.call_count, llamada.sintetizar.await_count)
        vc.guild.me.voice = NS(mute=True)
        await llamada.hablar("Hola", vc)
        self.canal.send.assert_awaited_once()
        self.assertIn("silenciada", self.canal.send.await_args.args[0])

    async def test_confirmacion(self):
        self.m.author.id = 5
        self.m.por_voz = True
        self.chat.pendiente = (5, 0, Mock(), 2)
        self.assertIn("escrito", await self.chat.administrar(self.m, "sí", 1))
        self.chat.pendiente[2].ejecutar.assert_not_called()

    async def test_separacion(self):
        vc = self.llamada.vc = Mock(channel=NS(voice_states={4:None, 5:None}))
        for uid in (4,5,6):
            self.llamada.fragmento(vc, uid, bytes([uid])*48000)
        for uid in (4,5):
            self.llamada.terminar(uid)
            self.assertEqual(self.llamada.pendientes.get_nowait(), (uid, bytes([uid])*48000))
        self.assertFalse(self.llamada.buffers)

    @skipUnless(shutil.which("ffmpeg"), "Falta FFmpeg")
    def test_audio(self):
        datos = io.BytesIO()
        with wave.open(datos, "wb") as wav:
            wav.setparams((1,2,48000,0,"NONE",""))
            wav.writeframes(b"\x00\x20"*48000)
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, SORA_DISCORD_MUSICA=d):
            ruta = Path(d)/"prueba.wav"
            ruta.write_bytes(datos.getvalue())
            (Path(d)/"enlace.wav").symlink_to(ruta)
            self.assertEqual(canciones(), [ruta])
            salida = Salida()
            self.addCleanup(salida.cerrar)
            salida.ordenes.append(("pon", ruta))
            self.assertEqual(len(salida.read()),3840)
            salida.ordenes.append(("pausa",None))
            self.assertFalse(salida.read())
            salida.ordenes.append(("voz", datos.getvalue()))
            self.assertEqual(len(salida.read()),3840)
