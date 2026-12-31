import os
from threading import Event
from types import SimpleNamespace as NS
from unittest import IsolatedAsyncioTestCase, TestCase
from unittest.mock import AsyncMock, Mock, patch
from tempfile import TemporaryDirectory
from pathlib import Path

import discord
import modulo_chat_discord as chat
import modulo_admin_discord as ad
import modulo_ajustes
import modulo_inteligencia as ia
import modulo_telegram as tg

USER = 100000000000000001
CHANNEL = 100000000000000002


class Privado(TestCase):
    def test_id(self):
        with TemporaryDirectory() as d, patch.dict(os.environ, SORA_DISCORD_ADMIN_ID=""):
            a = modulo_ajustes.Ajustes(Path(d)/"ajustes.json")
            for invalido in ("Sora", "123", f"{USER},{USER}", str(USER)+"0"*10):
                self.assertTrue(a.guardar({"DISCORD_ADMIN_ID":invalido})["aviso"])
            self.assertFalse(a.guardar({"DISCORD_ADMIN_ID":str(USER)})["aviso"])
            self.assertEqual(modulo_ajustes.Ajustes(a.ruta).valores["DISCORD_ADMIN_ID"],str(USER))
            self.assertFalse(a.guardar({"DISCORD_ADMIN_ID":""})["aviso"])

    def test_confirmaciones(self):
        bot = tg.Bot("prueba","31")
        ctx={"mostrar":Mock()}
        accion=Mock(return_value="OK")
        with patch.object(ia,"_pendiente",None),patch.object(ad,"preparar",return_value=ad.Plan("¿Crear canal?",accion)):
            ia.procesar("crea un canal de Discord llamado arte",Mock(),ctx)
            bot.comando("sí")
            accion.assert_not_called()
            ia.procesar("sí",Mock(),ctx)
            accion.assert_called_once()
            self.assertIn("Crear canal",bot.comando("crea el canal arte en Discord"))
            bot.comando("no")
            accion.assert_called_once()

    def test_interpretar(self):
        self.assertIsNone(ad.interpretar("crea un canal de voz llamado Arte"))
        self.assertIsNone(ad.interpretar("abre Discord"))
        self.assertEqual(ad.interpretar("crea un canal de voz llamado Arte en Discord")["nombre"],"Arte")
        self.assertEqual(ad.interpretar("lista los roles de Discord")["accion"],"roles")
        self.assertEqual(ad.interpretar("crea un canal llamado avisos",True)["accion"],"crear_canal")


class Servidor(IsolatedAsyncioTestCase):
    def setUp(self):
        self.cfg=NS(valores={"DISCORD_CHAT":"1","DISCORD_ADMIN_ID":str(USER)})
        self.c=chat.Chat(self.cfg,Event(),CHANNEL)
        self.m=NS(id=1,content="<@42> crea un canal llamado juegos",guild=NS(id=3),
                  author=NS(id=USER,bot=False),webhook_id=None,mention_everyone=False,
                  channel=NS(id=CHANNEL,send=AsyncMock()))
        async def directo(fn,*args):
            return fn(*args)
        self.enterContext(patch.object(chat.asyncio,"to_thread",directo))
        self.g=NS(name="Servidor",id=3,owner_id=77,create_text_channel=AsyncMock(),fetch_member=AsyncMock(),
                  kick=AsyncMock(),fetch_ban=AsyncMock())
        self.me=NS(id=42,guild_permissions=discord.Permissions.all(),top_role=10)
        self.canal=NS(id=CHANNEL,name="general",send=AsyncMock(),delete=AsyncMock(),fetch_message=AsyncMock())

    async def resolver(self,p,ident=None):
        return await ad._resolver(p,CHANNEL,None,ident,self.g,self.me,[self.canal])

    async def test_retirar_y_reponer_administrador(self):
        accion = Mock(return_value="OK")
        with TemporaryDirectory() as carpeta, patch.dict(os.environ):
            ajustes = modulo_ajustes.Ajustes(Path(carpeta)/"ajustes.json")
            ajustes.guardar({"DISCORD_CHAT":"1","DISCORD_ADMIN_ID":str(USER)})
            self.c.ajustes = ajustes
            with patch.object(ad,"preparar",return_value=ad.Plan("Crear juegos",accion)):
                await self.c.atender(self.m,42)
                self.assertIsNotNone(self.c.pendiente)
                ajustes.guardar({"DISCORD_ADMIN_ID":""})
                ajustes.guardar({"DISCORD_ADMIN_ID":str(USER)})
                self.m.content="<@42> sí"
                self.m.id+=1
                await self.c.atender(self.m,42)
                self.assertIsNone(self.c.pendiente)
                accion.assert_not_called()

    async def test_autorizacion(self):
        accion=Mock(return_value="OK")
        with patch.object(ad,"preparar",return_value=ad.Plan("Crear juegos",accion)) as preparar, patch.object(ia,"conversar_discord",return_value="Chat"):
            await self.c.atender(self.m,42)
            self.m.content="<@42> sí"
            self.m.id+=1
            self.m.author.id=USER+1
            await self.c.atender(self.m,42)
            accion.assert_not_called()
            preparar.assert_called_once()
            self.m.id+=1
            self.m.author.id=USER
            await self.c.atender(self.m,42)
            accion.assert_called_once()

    async def test_revocar(self):
        accion=Mock(return_value="OK")
        with patch.object(ad,"preparar",return_value=ad.Plan("Crear juegos",accion)),patch.object(ia,"conversar_discord",return_value="Chat"):
            await self.c.atender(self.m,42)
            self.cfg.valores["DISCORD_ADMIN_ID"]=""
            self.m.id+=1
            self.m.content="<@42> sí"
            await self.c.atender(self.m,42)
            accion.assert_not_called()

    async def test_espera_y_revalida(self):
        p={"accion":"crear_canal","nombre":"arte"}
        plan=await self.resolver(p)
        self.g.create_text_channel.assert_not_awaited()
        with self.assertRaises(ad.ErrorDiscord):
            await self.resolver(p,("otro",))
        with patch.object(ad,"_llamada",return_value="OK") as llamada:
            self.assertEqual(plan.ejecutar(),"OK")
            self.assertNotEqual(plan.ejecutar(),"OK")
            llamada.assert_called_once()
        identidad=((3,),("Servidor","crear canal","«arte»"))
        await self.resolver(p,identidad)
        self.g.create_text_channel.assert_awaited_once()

    async def test_sin_permiso(self):
        self.me.guild_permissions=discord.Permissions.none()
        with self.assertRaises(ad.ErrorDiscord):
            await self.resolver({"accion":"crear_canal","nombre":"arte"})
        self.g.create_text_channel.assert_not_called()

    async def test_jerarquia(self):
        self.g.fetch_member.return_value=NS(id=USER,name="otro",top_role=11)
        with self.assertRaises(ad.ErrorDiscord):
            await self.resolver({"accion":"expulsar","usuario":str(USER)})
        self.g.kick.assert_not_called()

    async def test_mensaje(self):
        m=NS(id=USER,author=NS(id=8,name="A"),delete=AsyncMock())
        self.canal.fetch_message.return_value=m
        p=dict(accion="borrar_mensaje",mensaje=str(USER))
        plan=await self.resolver(p)
        self.assertIn("irreversible",plan.pregunta)
        m.delete.assert_not_awaited()
        await self.resolver(p,((3,CHANNEL,USER),("Servidor","borrar mensaje",f"general ({CHANNEL})",f"mensaje {USER} de A","eliminación irreversible")))
        m.delete.assert_awaited_once_with()

    async def test_otro_canal(self):
        with self.assertRaises(ad.ErrorDiscord):
            await self.resolver({"accion":"borrar_canal","canal":str(CHANNEL+1)})
        self.canal.delete.assert_not_called()

    async def test_aislamiento_desde_mencion(self):
        import datetime
        objetivo = USER + 100
        self.m.content = f"<@42> silencia a <@{objetivo}> durante 1 minuto"
        miembro = NS(id=objetivo, name="MiembroSimulado", top_role=1, guild_permissions=discord.Permissions.none(), timeout=AsyncMock())
        self.g.fetch_member.return_value = miembro

        async def simular(p, referencia, autorizado, esperado=None):
            self.assertEqual(referencia, CHANNEL)
            return await ad._resolver(p, referencia, autorizado, esperado, self.g, self.me, [self.canal])

        with patch.dict(os.environ, SORA_DISCORD_CANAL=str(CHANNEL), SORA_DISCORD_TOKEN="prueba"), \
                patch.object(ad, "_operar", simular), patch("modulo_cerebro.consultar", side_effect=AssertionError), \
                patch.object(chat.asyncio, "to_thread", self.hilo_simulado):
            await self.c.atender(self.m, 42)
            self.g.fetch_member.assert_awaited_once_with(objetivo)
            vista = self.m.channel.send.await_args.args[0]
            self.assertIn("MiembroSimulado", vista)
            self.assertIn("1 minuto", vista)
            miembro.timeout.assert_not_awaited()
            self.m.id += 1
            self.m.content = "<@42> sí"
            await self.c.atender(self.m, 42)
            miembro.timeout.assert_awaited_once()
            self.assertEqual(miembro.timeout.await_args.args[0], datetime.timedelta(seconds=60))

    @staticmethod
    async def hilo_simulado(fn, *args):
        # _llamada normalmente ejecuta una corrutina en el hilo de trabajo.
        with patch.object(ad, "_llamada", lambda fabricar: fabricar()):
            resultado = fn(*args)
            return await resultado if hasattr(resultado, "__await__") else resultado

    def test_menciones_y_unidades(self):
        with patch("modulo_cerebro.consultar", side_effect=AssertionError):
            for objetivo, duracion, esperado in [
                (f"<@!{USER}>", "por un minuto", 60),
                (f"<@{USER}>", "30 segundos", 30),
                (str(USER), "durante 2 horas", 7200),
                (f"<@{USER}>", "por 5min", 300),
            ]:
                p = ad.interpretar(f"silencia a {objetivo} {duracion}", True)
                self.assertEqual(p, dict(accion="silenciar",usuario=str(USER),segundos=esperado))

    def test_modelo_omite_o_confunde_miembro(self):
        with patch.dict(os.environ, SORA_DISCORD_CANAL=str(CHANNEL), SORA_DISCORD_TOKEN="prueba"), \
                patch.object(ad, "_llamada", lambda fabricar: fabricar()), \
                patch.object(ad, "_operar", Mock(return_value="vista")) as operar:
            for campos in ({}, {"usuario":"otro"}, {"usuario":str(USER+1)}):
                with patch.object(ad,"interpretar",return_value={"accion":"asignar",**campos}):
                    ad.preparar(f"asigna <@&{CHANNEL}> a <@!{USER}>", lambda:True)
                    self.assertEqual(operar.call_args.args[0]["usuario"],str(USER))
            operar.reset_mock()
            with patch.object(ad,"interpretar",return_value={"accion":"silenciar"}):
                self.assertIn("un solo",ad.preparar(f"silencia a <@{USER}> y <@{USER+1}>", lambda:True))
                self.assertIn("Selecciona",ad.preparar(f"silencia <@&{USER}>", lambda:True))
                operar.assert_not_called()
