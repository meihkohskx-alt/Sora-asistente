"""Chat público de Sora. Solo atiende menciones directas en el canal configurado."""
import asyncio
from collections import deque
import os
import modulo_permisos as permisos
import re
import threading
import time

import modulo_admin_discord as admin
from modulo_drive import Plan
from sora_comun import normalizar


def pregunta(m, bot_id, canal, autorizado=False):
    if (m.guild is None or m.channel.id != canal or m.author.bot or m.webhook_id
            or m.mention_everyone or not m.content):
        return ""
    mencion = rf"<@!?{bot_id}>"
    if not re.search(mencion, m.content):
        return ""
    texto = re.sub(mencion, "", m.content).strip(" \n\t,:;")
    texto = re.sub(r"^sora\b[\s,:;.]*", "", texto, flags=re.I)
    # No resolver ni remitir identificadores de otros miembros o canales.
    filtro = re.sub(r"<(?:@!?|@&|#)\d{17,20}>", "", texto) if autorizado else texto
    if re.search(r"<[@#]|https?://|@|(?:token|contraseña|clave privada)\s*[:=]", filtro, re.I):
        if autorizado and re.match(r"^(?:silencia|aisla|expulsa|banea|mutea)\b", normalizar(texto)) and "@" in filtro:
            return "MENCION_INCOMPLETA"
        return ""
    return texto or "ayuda"


class Chat:
    def __init__(self, ajustes, cierre, canal):
        self.ajustes = ajustes
        self.cierre = cierre
        self.canal = canal
        self.llamada = None
        self.historial = {}
        self.ocupados = set()
        self.recientes = deque(maxlen=100)
        self.tiempos = deque(maxlen=20)
        self.cola_admin = asyncio.Lock()
        self.proximo_aviso = 0.0
        self.pendiente = None

    def activo(self):
        return not self.cierre.is_set() and self.ajustes.valores["DISCORD_CHAT"] == "1"

    def autorizado(self, usuario):
        return self.activo() and str(usuario) == self.ajustes.valores.get("DISCORD_ADMIN_ID", "")

    async def administrar(self, m, texto, llegada, vigencia=None):
        usuario = m.author.id
        vigencia = vigencia or permisos.Vigencia(("DISCORD_CHAT", "DISCORD_ADMIN_ID"))
        comprobar = lambda: vigencia.vigente() and self.autorizado(usuario)
        if not comprobar():
            return None
        f = normalizar(texto).strip(" .¡!¿?")
        es_confirmacion = f in ("si","no","confirmar","cancelar")
        if es_confirmacion and getattr(m, "por_voz", False):
            return "Confirma por escrito con la mención en el canal donde pediste la acción."
        if es_confirmacion and self.pendiente and self.pendiente[3] != m.channel.id:
            return "Confirma en el canal donde pediste la acción."
        if es_confirmacion and self.pendiente and llegada < self.pendiente[1]:
            return "Recibí tu respuesta antes de mostrarte la acción. Confírmala ahora si estás de acuerdo."
        anterior, self.pendiente = self.pendiente, None
        if anterior and anterior[0] == usuario and es_confirmacion:
            if f in ("no","cancelar"):
                return "Acción cancelada."
            if time.monotonic()-anterior[1] >= 60:
                return "La confirmación venció."
            if not anterior[4].vigente():
                return permisos.REVOCADA
            return await asyncio.to_thread(anterior[2].ejecutar)
        if es_confirmacion:
            return "No hay ninguna acción de Discord pendiente."
        if texto == "MENCION_INCOMPLETA":
            return "Escribe @ y elige al miembro en la lista de Discord. También puedes usar su ID numérico."
        if f in ("ayuda","comandos"):
            return admin.AYUDA
        plan = await asyncio.to_thread(admin.preparar, texto, comprobar)
        if not comprobar():
            return ""
        return plan

    async def atender(self, m, bot_id):
        if not self.activo():
            self.historial.clear()
            return
        canal = self.canal
        if self.llamada and m.channel.id == self.llamada.canal.id and m.channel.name == "sora-llamada":
            canal = m.channel.id
        texto = pregunta(m, bot_id, canal, self.autorizado(getattr(m.author, "id", None)))
        if not texto or m.id in self.recientes:
            return
        usuario = m.author.id
        llegada = time.monotonic()
        self.recientes.append(m.id)
        # El administrador tiene un turno FIFO independiente. Nunca consume cupos públicos.
        if self.autorizado(usuario):
            async with self.cola_admin:
                if self.autorizado(usuario):
                    await self._responder(m, texto, llegada, True)
            return

        saturado = len(self.tiempos) == self.tiempos.maxlen and llegada - self.tiempos[0] < 60
        if usuario in self.ocupados or len(self.ocupados) >= 3 or saturado:
            if llegada >= self.proximo_aviso:
                self.proximo_aviso = llegada + 15
                aviso = ("El chat está ocupado. Inténtalo de nuevo en un minuto." if saturado else
                         "Todavía estoy respondiendo. Vuelve a preguntar en unos segundos.")
                import discord
                try:
                    await m.channel.send(aviso, allowed_mentions=discord.AllowedMentions.none())
                except discord.HTTPException as error:
                    print("[Discord] No pude avisar", type(error).__name__)
            return
        self.tiempos.append(llegada)
        self.ocupados.add(usuario)
        try:
            await self._responder(m, texto, llegada, False)
        finally:
            self.ocupados.discard(usuario)

    async def _responder(self, m, texto, llegada, administrador):
        usuario = m.author.id
        try:
            import discord
            llamada = self.llamada if self.llamada and m.channel.id == self.llamada.canal.id else None
            if llamada:
                aviso = await llamada.comando(m, texto)
                if aviso is not None:
                    await m.channel.send(aviso, allowed_mentions=discord.AllowedMentions.none(), suppress_embeds=True)
                    return
                vc = llamada.vc
            vigencia = permisos.Vigencia(("DISCORD_CHAT", "DISCORD_ADMIN_ID")) if administrador else None
            resultado = await self.administrar(m, texto, llegada, vigencia) if administrador else None
            if resultado is not None:
                if resultado and self.autorizado(usuario):
                    try:
                        plan = resultado if isinstance(resultado, Plan) else None
                        if plan:
                            resultado = plan.pregunta+" Mencióname y responde sí o no aquí en 60 segundos."
                        vista = discord.utils.escape_markdown(resultado)
                        if len(vista)>1950 and plan:
                            plan = None
                            vista = "La vista previa es demasiado extensa. Acorta el texto y vuelve a pedirlo."
                        await m.channel.send(vista[:1950],
                                             allowed_mentions=discord.AllowedMentions.none(), suppress_embeds=True)
                        if plan and vigencia.vigente() and self.autorizado(usuario):
                            self.pendiente = (usuario, time.monotonic(), plan, m.channel.id, vigencia)
                    except Exception:
                        self.pendiente = None
                        raise
                return
            from modulo_inteligencia import conversar_discord
            self.historial = {k:v for k,v in self.historial.items() if llegada-v[0] < 1800}
            turnos = self.historial.get(usuario, (0, []))[1]
            respuesta = await asyncio.to_thread(conversar_discord, texto, turnos)
            if not self.activo():
                return
            if not respuesta:
                aviso = "No pude preparar una respuesta. Inténtalo de nuevo en unos segundos."
                await m.channel.send(aviso, allowed_mentions=discord.AllowedMentions.none())
                if llamada and llamada.presente(usuario):
                    await llamada.hablar(aviso, vc)
                return
            await m.channel.send(respuesta[:1900], allowed_mentions=discord.AllowedMentions.none(),
                                 suppress_embeds=True)
            self.historial[usuario] = (time.monotonic(), (turnos + [
                {"pregunta": texto, "respuesta": respuesta}])[-6:])
            if llamada and llamada.presente(usuario):
                await llamada.hablar(respuesta, vc)
        except Exception as error:
            print("[Discord] No pude responder", type(error).__name__)


async def _escuchar(chat, token):
    import discord
    intents = discord.Intents.none()
    intents.guilds = True
    intents.guild_messages = True
    intents.voice_states = True
    async with discord.Client(intents=intents, max_messages=None) as cliente:
        def localizar_llamada():
            base = cliente.get_channel(chat.canal)
            if base and not chat.llamada:
                from modulo_llamada_discord import Llamada
                objetivo = os.getenv("SORA_DISCORD_CANAL_LLAMADA", "").strip()
                canales = [c for c in base.guild.text_channels if c.name == "sora-llamada"
                           and c.id != chat.canal and (not objetivo or str(c.id) == objetivo)]
                if len(canales) == 1:
                    chat.llamada = Llamada(chat, canales[0], cliente.user.id)

        @cliente.event
        async def on_ready():
            localizar_llamada()
            threading.current_thread().name = "sora-discord-ok"
            print("[Discord] Conectado para responder a menciones.")

        @cliente.event
        async def on_disconnect():
            threading.current_thread().name = "sora-discord"

        @cliente.event
        async def on_resumed():
            threading.current_thread().name = "sora-discord-ok"

        @cliente.event
        async def on_message(mensaje):
            if cliente.user:
                if not chat.llamada and getattr(mensaje.channel, "name", "") == "sora-llamada":
                    localizar_llamada()
                await chat.atender(mensaje, cliente.user.id)

        conexion = asyncio.create_task(cliente.start(token))
        try:
            while chat.activo() and not conexion.done():
                await asyncio.sleep(1)
        finally:
            if chat.llamada:
                await chat.llamada.cerrar()
            await cliente.close()
            if not conexion.done():
                conexion.cancel()
            await asyncio.gather(conexion, return_exceptions=True)
        if not conexion.cancelled() and conexion.exception():
            raise conexion.exception()


def iniciar(ajustes, cierre):
    token = os.getenv("SORA_DISCORD_TOKEN", "").strip()
    canal = os.getenv("SORA_DISCORD_CANAL", "").strip()
    if not token or not canal.isdecimal():
        return

    def vigilar():
        while not cierre.is_set():
            chat = Chat(ajustes, cierre, int(canal))
            if not chat.activo():
                cierre.wait(1)
                continue
            try:
                asyncio.run(_escuchar(chat, token))
            except ImportError:
                print("[Discord] Falta discord.py.")
                return
            except Exception as error:
                print("[Discord] Conexión interrumpida", type(error).__name__)
            if chat.activo():
                cierre.wait(60)

    threading.Thread(target=vigilar, daemon=True, name="sora-discord").start()
