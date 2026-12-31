from threading import Event
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, patch

import modulo_inteligencia as ia
import modulo_chat_discord as chat


class Canales(IsolatedAsyncioTestCase):
    def setUp(self):
        async def en_prueba(fn, *args):
            return fn(*args)
        self.enterContext(patch.object(chat.asyncio, "to_thread", en_prueba))
        self.ajustes = SimpleNamespace(valores={"DISCORD_CHAT":"1"})
        self.chat = chat.Chat(self.ajustes, Event(), 44)
        self.m = SimpleNamespace(id=1, content="<@42> ¿Qué puedes hacer?", guild=object(),
            author=SimpleNamespace(id=2, bot=False), webhook_id=None, mention_everyone=False,
            channel=SimpleNamespace(id=44, send=AsyncMock()))
        self.modelo = self.enterContext(patch.object(ia.modulo_cerebro, "consultar", return_value='{"texto":"Hola"}'))
        self.enterContext(patch.object(ia, "procesar", side_effect=AssertionError))
        self.enterContext(patch.object(ia, "_ejecutar", side_effect=AssertionError))

    def test_reintento_formato(self):
        self.modelo.side_effect = ['{"texto":"incompleto', '```json\n{"texto":"Respuesta válida"}\n```']
        self.assertEqual(ia.conversar_discord("que es la relatividad general"), "Respuesta válida")
        self.assertEqual(self.modelo.call_count, 2)

    def test_reintento_seguro(self):
        self.modelo.side_effect = ['{"texto":"@everyone"}', '{"texto":"hola","acciones":[]}']
        self.assertEqual(ia.conversar_discord("explica la gravedad"), "")

    def test_capacidades(self):
        for q in ("¿Qué puedes hacer?", "¿Qué sabes hacer aquí?", "Dime tus habilidades",
                  "¿En qué me puedes ayudar?", "¿Cuáles son tus funciones?", "¿Para qué sirves?",
                  "¿Qué comandos aceptas?", "¿Cuál es tu función?", "¿Qué más puedes hacer?"):
            with self.subTest(q=q):
                correo = ia.conversar_correo(q)
                discord = ia.conversar_discord(q)
                self.assertIn("Por correo", correo)
                self.assertIn("En Discord", discord)
                self.assertNotIn("Discord", correo)
                self.assertNotIn("correo", discord)
                for texto in (correo, discord):
                    self.assertNotRegex(texto.lower(), "escritorio|calendario|telegram|sistema|drive|teclado|grabaciones")
        self.modelo.assert_not_called()

    def test_privacidad(self):
        for fn in (ia.conversar_correo, ia.conversar_discord):
            for pregunta in ("¿Puedes apagar mi PC?", "¿Puedes acceder a mis archivos?", "¿Puedes moderar el canal?"):
                self.assertIn("solo puedo responder con texto",fn(pregunta))
        with patch("modulo_datos_correo._get",side_effect=AssertionError):
            self.assertIn("qué ciudad",ia.conversar_discord("¿cómo está el clima?"))
            self.assertIn("UTC",ia.conversar_discord("¿qué hora es?"))

    def test_instrucciones_separadas(self):
        for fn,canal,otro in ((ia.conversar_correo,"Por correo","En Discord"),(ia.conversar_discord,"En Discord","Por correo")):
            fn("¿Puedes hacer un resumen de este texto?")
            sistema = self.modelo.call_args.args[0]
            self.assertIn(canal,sistema)
            self.assertNotIn(otro,sistema)
            self.assertFalse(self.modelo.call_args.kwargs["usar_historial"])

    async def test_mencion(self):
        await self.chat.atender(self.m,42)
        await self.chat.atender(self.m,42)
        self.m.channel.send.assert_awaited_once()
        self.assertIn("En Discord", self.m.channel.send.await_args.args[0])
        self.assertFalse(self.m.channel.send.await_args.kwargs["allowed_mentions"].everyone)

    async def test_ignora(self):
        for cambio in (dict(guild=None),dict(content="Sora qué haces"),dict(content="<@22> hola"),
                       dict(webhook_id=23),dict(mention_everyone=True),dict(author=SimpleNamespace(bot=True)),
                       dict(channel=SimpleNamespace(id=30,send=self.m.channel.send))):
            await self.chat.atender(SimpleNamespace(**(vars(self.m)|cambio)),42)
        self.ajustes.valores["DISCORD_CHAT"]="0"
        await self.chat.atender(self.m,42)
        self.m.channel.send.assert_not_awaited()

    async def test_contexto_separado(self):
        self.m.content="<@!42> Mi tema favorito son las estrellas"
        await self.chat.atender(self.m,42)
        self.m.id=2
        self.m.content="<@42> ¿Qué tema elegí?"
        await self.chat.atender(self.m,42)
        self.assertIn("estrellas",self.modelo.call_args.args[0])
        self.m.author.id=3
        self.m.id=3
        await self.chat.atender(self.m,42)
        self.assertNotIn("estrellas",self.modelo.call_args.args[0])

    async def test_prioridad_admin(self):
        self.ajustes.valores["DISCORD_ADMIN_ID"]="2"
        self.chat.tiempos.extend([chat.time.monotonic()]*20)
        self.chat.ocupados.update({4,5,6})
        async def preparar(fn, texto, comprobar):
            await chat.asyncio.sleep(0)
            return texto
        with patch.object(chat.asyncio, "to_thread", preparar):
            await chat.asyncio.gather(*(self.chat.atender(SimpleNamespace(**(
                vars(self.m)|dict(id=i, content=f"<@42> orden {i}"))),42) for i in range(25)))
        self.assertEqual([c.args[0] for c in self.m.channel.send.await_args_list],
                         [f"orden {i}" for i in range(25)])
        self.m.author.id=3
        for i in (100,101):
            self.m.id=i
            await self.chat.atender(self.m,42)
        self.assertEqual(self.m.channel.send.await_count,26)
        self.assertIn("ocupado",self.m.channel.send.await_args.args[0])

    async def test_confirmacion_anticipada(self):
        self.ajustes.valores["DISCORD_ADMIN_ID"]="2"
        async def enviar(*args, **kwargs):
            await chat.asyncio.sleep(0)
        self.m.channel.send.side_effect=enviar
        segunda=SimpleNamespace(**(vars(self.m)|dict(id=2, content="<@42> sí")))
        with patch.object(chat.admin,"preparar",return_value=chat.Plan("¿Aplicar?",self.fail)):
            await chat.asyncio.gather(self.chat.atender(self.m,42), self.chat.atender(segunda,42))
        self.assertIn("antes",self.m.channel.send.await_args.args[0])
        self.assertIsNotNone(self.chat.pendiente)

    def test_hora_segundos(self):
        historial=[]
        with patch("modulo_datos_correo._get") as consulta:
            for q in ("que hora es ahora, dimelos en segundos","y ahora?", "y ahora"):
                respuesta=ia.conversar_discord(q,historial)
                self.assertRegex(respuesta,r"\d\d:\d\d:\d\d UTC")
                historial.append(dict(pregunta=q,respuesta=respuesta))
            consulta.assert_not_called()
