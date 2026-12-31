"""Prepara los canales de llamada en el servidor vinculado a Sora."""
import asyncio
import os

import discord
from dotenv import load_dotenv


async def preparar(guild, base):
    canales = await guild.fetch_channels()
    objetivo = os.getenv("SORA_DISCORD_CANAL_LLAMADA", "").strip()
    textos = [c for c in canales if isinstance(c, discord.TextChannel)
              and c.name == "sora-llamada" and c.id != base.id
              and (not objetivo or str(c.id) == objetivo)]
    if len(textos) > 1 or (objetivo and not textos):
        raise ValueError("Revisa SORA_DISCORD_CANAL_LLAMADA")
    categoria = next((c for c in canales if c.id == base.category_id), None)
    texto = textos[0] if textos else await guild.create_text_channel(
        "sora-llamada", category=categoria, overwrites=base.overwrites,
        topic="Entra a voz y menciona a Sora con «entra». Transcripción local mientras está conectada.",
        reason="Configurar llamadas de Sora")
    voz = next((c for c in canales if isinstance(c, discord.VoiceChannel)
                and c.name.casefold() in ("sora-llamada", "sora llamada")), None)
    if not voz:
        categoria_voz = next((c for c in canales if isinstance(c, discord.CategoryChannel)
                              and c.name.casefold() == "canales de voz"), None)
        voz = await guild.create_voice_channel("Sora llamada", category=categoria_voz,
                                               reason="Configurar llamadas de Sora")
    return texto, voz


async def main():
    from pathlib import Path
    load_dotenv(Path(__file__).with_name(".env"))
    async with discord.Client(intents=discord.Intents.none()) as cliente:
        await cliente.login(os.environ["SORA_DISCORD_TOKEN"].strip())
        base = await cliente.fetch_channel(int(os.environ["SORA_DISCORD_CANAL"]))
        guild = await cliente.fetch_guild(base.guild.id)
        base = await guild.fetch_channel(base.id)
        print("Servidor:", guild.name, "Canal:", base.name, flush=True)
        if guild.name != "psd" or base.name != "general":
            raise ValueError("El servidor vinculado no coincide con la captura")
        texto, voz = await preparar(guild, base)
        bot = await guild.fetch_member(cliente.user.id)
        for miembro in (bot, guild.default_role):
            t, v = texto.permissions_for(miembro), voz.permissions_for(miembro)
            print(miembro.name, "texto", t.view_channel, t.send_messages,
                  "voz", v.view_channel, v.connect, v.speak)
        print(texto.jump_url, voz.jump_url)


if __name__ == "__main__":
    asyncio.run(main())
