"""Una llamada en el servidor de Sora. El audio entrante solo vive en memoria."""
import asyncio
from collections import deque
import io
import subprocess
import textwrap
import os
from pathlib import Path
import re
from urllib.parse import quote_plus
from types import SimpleNamespace

import discord
from sora_comun import normalizar


def dave_listo(estado):
    sesion = estado.dave_session
    return bool(estado.can_encrypt and sesion and getattr(sesion, "can_encrypt", sesion.ready))


def cliente_voz():
    from discord.ext import voice_recv
    from discord.ext.voice_recv import opus, router

    # La revisión fijada activa passthrough al recibir el primer paquete de
    # cada participante. La negociación de DAVE le corresponde a discord.py.
    class DecoderDAVE(opus.PacketDecoder):
        def _sync_dave_session(self):
            sesion = self.vc._connection.dave_session
            if self._configured_dave_session is not sesion:
                self._configured_dave_session = sesion
                self._dave_drop_warned = False
            return sesion

    router.PacketDecoder = DecoderDAVE

    class VozDAVE(voice_recv.VoiceRecvClient):
        def _get_voice_packet(self, data):
            if not dave_listo(self._connection):
                raise RuntimeError("La sesión de voz DAVE aún no está lista")
            return super()._get_voice_packet(data)

    return VozDAVE


def orden_voz(texto):
    m = re.match(r"^[¿¡\s]*sora\b[\s,.:;!?¿¡-]*(.+)", texto.strip(), re.I)
    return m[1].strip() if m else ""


def canciones():
    carpeta = Path(os.getenv("SORA_DISCORD_MUSICA") or "musica_discord")
    if not carpeta.is_dir():
        return []
    return sorted(p for p in carpeta.iterdir() if not p.is_symlink() and p.is_file()
                  and p.suffix.lower() in {".mp3", ".wav", ".ogg", ".flac", ".m4a"})


def buscar_pistas(pedido, pistas):
    """Acepta título de artista, artista - título y nombres sin acentos."""
    def clave(s):
        return " ".join(re.findall(r"[^\W_]+", normalizar(s)))

    consulta = clave(pedido)
    if not consulta:
        return []
    variantes = {consulta}
    for corte in re.finditer(" de ", consulta):
        titulo, artista = consulta[:corte.start()], consulta[corte.end():]
        variantes.update((f"{artista} {titulo}", f"{titulo} {artista}"))
    exactas, parciales = [], []
    for pista in pistas:
        nombre = clave(pista.stem)
        if nombre in variantes:
            exactas.append(pista)
        elif any(f" {v} " in f" {nombre} " for v in variantes):
            parciales.append(pista)
    return exactas or parciales


class Salida(discord.AudioSource):
    """El hilo de reproducción conserva la posición de la pista mientras habla."""
    def __init__(self):
        self.ordenes = deque()
        self.cola = deque()
        self.voces = deque()
        self.voz = self.pista = None
        self.pausa = False

    def read(self):
        while self.ordenes:
            accion, valor = self.ordenes.popleft()
            if accion == "voz":
                self.voces.append(valor)
            elif accion == "pon":
                self.cola.append(valor)
            elif accion in ("pausa", "continua"):
                self.pausa = accion == "pausa"
            else:
                if self.pista:
                    self.pista.cleanup()
                    self.pista = None
                elif self.cola:
                    self.cola.popleft()
                if accion == "deten":
                    self.cola.clear()
                    self.pausa = False
        if not self.voz and self.voces:
            self.voz = discord.FFmpegPCMAudio(io.BytesIO(self.voces.popleft()), pipe=True)
        if not self.voz and not self.pausa and not self.pista and self.cola:
            self.pista = discord.FFmpegPCMAudio(str(self.cola.popleft().resolve()),
                                               before_options="-protocol_whitelist file")
        fuente = self.voz or (None if self.pausa else self.pista)
        if fuente:
            datos = fuente.read()
            if datos:
                return datos
            fuente.cleanup()
            if self.voz:
                self.voz = None
            else:
                self.pista = None
        if fuente or self.voces or (self.cola and not self.pausa):
            return bytes(3840)
        return b""

    def cerrar(self):
        for fuente in (self.voz, self.pista):
            if fuente:
                fuente.cleanup()


class Llamada:
    def __init__(self, chat, canal, bot_id):
        self.chat, self.canal, self.bot_id = chat, canal, bot_id
        self.vc = self.oido = self.modelo = None
        self.salida = Salida()
        self.buffers = {}
        self.timers = {}
        self.pendientes = asyncio.Queue(6)
        self.lock = asyncio.Lock()
        self.turno_voz = asyncio.Lock()
        self.reproduciendo = False

    def presente(self, uid):
        return (self.vc and self.vc.is_connected() and self.vc.channel
                and uid in self.vc.channel.voice_states)

    async def cerrar(self):
        if self.oido:
            self.oido.cancel()
            await asyncio.gather(self.oido, return_exceptions=True)
            self.oido = None
        for timer in self.timers.values():
            timer.cancel()
        self.timers.clear()
        self.buffers.clear()
        if self.vc:
            vc, self.vc = self.vc, None
            await vc.disconnect(force=True)
            self.salida.cerrar()

    async def conectar(self, autor):
        canal = getattr(getattr(autor, "voice", None), "channel", None)
        if not isinstance(canal, discord.VoiceChannel):
            return "Entra primero en un canal de voz."
        if self.vc and self.vc.is_connected():
            return "Ya estoy en una llamada."
        await self.canal.send("Recibí tu pedido. Estoy preparando la conexión de voz…")
        await self.cerrar()
        try:
            import shutil
            from discord.ext import voice_recv
            from faster_whisper import WhisperModel
            if not shutil.which("ffmpeg"):
                return "Falta FFmpeg."
            if self.modelo is None:
                try:
                    self.modelo = await asyncio.to_thread(WhisperModel, "base", device="cpu",
                                                          compute_type="int8", local_files_only=True)
                except (OSError, ValueError):
                    await self.canal.send("Descargando Whisper por primera vez. Puede tardar unos minutos.")
                    self.modelo = await asyncio.wait_for(asyncio.to_thread(
                        WhisperModel, "base", device="cpu", compute_type="int8"), 180)
            if getattr(autor.voice, "channel", None) != canal:
                return "Cambiaste de canal. Vuelve a pedirme que entre."
            await self.canal.send("Voy a escuchar y transcribir localmente en la llamada. "
                                  "Di «Sora» al inicio. Las respuestas se publican aquí y se oyen en voz.")
            self.vc = await canal.connect(cls=cliente_voz(), self_deaf=False, timeout=20, reconnect=False)
            for _ in range(100):
                if dave_listo(self.vc._connection):
                    break
                await asyncio.sleep(.1)
            else:
                print("[Discord audio] DAVE no disponible", self.vc._connection.dave_protocol_version)
                await self.cerrar()
                return "No se pudo iniciar la sesión cifrada de voz."
            print("[Discord audio] DAVE listo")
            self.salida = Salida()
            self.reproduciendo = False
            self.pendientes = asyncio.Queue(6)
            loop = asyncio.get_running_loop()
            vc = self.vc

            def recibir(user, data):
                if user and not user.bot and data.pcm:
                    loop.call_soon_threadsafe(self.fragmento, vc, user.id, data.pcm)

            vc.listen(voice_recv.BasicSink(recibir))
            self.oido = asyncio.create_task(self.escuchar())
            await self.hablar("Hola, soy Sora. Ya estoy en la llamada.", vc)
            return "Conectada. Di «Sora, …» o escríbeme con @Sora aquí."
        except Exception as error:
            await self.cerrar()
            print("[Discord voz]", type(error).__name__)
            return f"No pude entrar ({type(error).__name__}). Revisa permisos, modelo y dependencias de voz."

    def fragmento(self, vc, uid, pcm):
        if vc is not self.vc or not self.presente(uid):
            return
        datos = self.buffers.setdefault(uid, bytearray())
        datos.extend(pcm)
        if uid in self.timers:
            self.timers[uid].cancel()
        self.timers[uid] = asyncio.get_running_loop().call_later(.65, self.terminar, uid)
        if len(datos) >= 192000 * 15:
            self.terminar(uid)

    def terminar(self, uid):
        datos = self.buffers.pop(uid)
        self.timers.pop(uid).cancel()
        if len(datos) >= 48000 and not self.pendientes.full():
            self.pendientes.put_nowait((uid, datos))

    def transcribir(self, datos):
        import numpy as np
        import audioop
        mono = audioop.tomono(datos, 2, .5, .5)
        audio = audioop.ratecv(mono, 2, 1, 48000, 16000, None)[0]
        partes, _ = self.modelo.transcribe(np.frombuffer(audio, "<i2").astype("float32") / 32768,
                                           language="es", beam_size=1, vad_filter=True)
        return orden_voz("".join(p.text for p in partes))

    async def escuchar(self):
        while self.vc and self.vc.is_connected():
            try:
                uid, datos = await self.pendientes.get()
                texto = await asyncio.to_thread(self.transcribir, datos)
                if texto and self.presente(uid):
                    autor = self.canal.guild.get_member(uid)
                    if autor and self.canal.permissions_for(autor).view_channel:
                        m = SimpleNamespace(author=autor, channel=self.canal, guild=self.canal.guild,
                                            id=object(), webhook_id=None, mention_everyone=False,
                                            content=f"<@{self.bot_id}> {texto}", por_voz=True)
                        await self.chat.atender(m, self.bot_id)
            except Exception as error:
                print("[Discord oído]", type(error).__name__)

    def enviar(self, accion, valor=None):
        if len(self.salida.ordenes) >= 30:
            return "La cola está llena."
        self.salida.ordenes.append((accion, valor))
        if not self.reproduciendo:
            self.reproducir()
        return "Listo."

    def reproducir(self):
        loop = asyncio.get_running_loop()
        salida = self.salida
        vc = self.vc
        inicio = vc.sequence

        def fin(error):
            if salida is not self.salida:
                return
            self.reproduciendo = False
            print("[Discord audio] Paquetes procesados:", (vc.sequence - inicio) % 65536)
            if error:
                asyncio.create_task(self.canal.send(f"Falló la reproducción ({type(error).__name__})."))
                print("[Discord reproducción]", type(error).__name__)
            if salida.ordenes and self.vc and self.vc.is_connected():
                self.reproducir()

        self.vc.play(salida, after=lambda error: loop.call_soon_threadsafe(fin, error))
        self.reproduciendo = True

    async def sintetizar(self, frase):
        try:
            import edge_tts
            async with asyncio.timeout(7):
                voz = edge_tts.Communicate(frase, os.getenv("SORA_VOZ") or "es-MX-DaliaNeural")
                audio = bytearray()
                async for parte in voz.stream():
                    if parte["type"] == "audio":
                        audio.extend(parte["data"])
                if audio:
                    return audio
        except Exception as error:
            print("[Discord audio] Edge TTS:", type(error).__name__)
        local = await asyncio.to_thread(
            subprocess.run, ["espeak-ng", "-v", "es-la", "--stdout", "--stdin"],
            input=frase.encode(), capture_output=True, check=True, timeout=5)
        return local.stdout

    async def hablar(self, texto, vc):
        async with self.turno_voz:
            if not vc or vc is not self.vc:
                return
            try:
                estado = vc.guild.me.voice
                if estado and (estado.mute or estado.self_mute or estado.suppress):
                    await self.canal.send("Discord me tiene silenciada en esta sala.")
                    return
                for frase in textwrap.wrap(texto[:1900], width=140):
                    audio = await self.sintetizar(frase)
                    if vc is not self.vc or not vc.is_connected() or not self.chat.activo():
                        return
                    print("[Discord audio] Bytes de voz:", len(audio))
                    if self.enviar("voz", audio) != "Listo.":
                        await self.canal.send("La cola de audio está llena.")
                        return
            except Exception as error:
                print("[Discord audio]", type(error).__name__)
                await self.canal.send(f"No pude emitir la voz ({type(error).__name__}).")

    async def comando(self, m, texto):
        f = normalizar(texto).strip(" .¡!¿?")
        async with self.lock:
            if f in ("entra", "unete", "ven", "entra a la llamada"):
                return await self.conectar(m.author)
            if not self.presente(m.author.id):
                return "Entra a mi canal de voz o usa @Sora entra para iniciar la llamada."
            if f in ("sal", "desconectate", "sal de la llamada"):
                await self.cerrar()
                return "Desconectada."
            if f in ("pausa", "continua", "siguiente", "deten"):
                return self.enviar(f)
            if f.startswith(("busca en youtube ", "youtube ")):
                consulta = re.sub(r"^(?:busca en )?youtube\s+", "", texto.strip(), flags=re.I)
                return "https://music.youtube.com/search?q=" + quote_plus(consulta[:180])
            if f == "musica":
                lista = canciones()
                return ("Disponibles: " + ", ".join(p.stem for p in lista))[:1900] if lista else "La biblioteca está vacía."
            if re.match(r"^(pon|ponme|reproduce) ", f):
                nombre = f.split(" ", 1)[1]
                nombre = re.sub(r"^(?:la cancion|musica de) ", "", nombre)
                pistas = buscar_pistas(nombre, canciones())
                if not pistas:
                    return "No está en la biblioteca de Discord. Búsqueda en YouTube Music: https://music.youtube.com/search?q=" + quote_plus(nombre[:180])
                if len(pistas) > 1:
                    return "Indica cuál quieres por su nombre completo. " + " · ".join(p.stem for p in pistas)[:1700]
                if len(self.salida.cola) >= 25:
                    return "La cola está llena."
                resultado = self.enviar("pon", pistas[0])
                return f"En cola · {pistas[0].stem}" if resultado == "Listo." else resultado
            return None
