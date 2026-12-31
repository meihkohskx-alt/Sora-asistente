"""Administración exclusivamente en el servidor del canal configurado."""
import asyncio
import datetime
import json
import os
import re
import threading
import time

from modulo_drive import Plan
from sora_comun import extraer_numero, normalizar

ACCIONES = {
    "estado": "ver permisos del bot y estado del servidor",
    "canales": "listar canales", "roles": "listar roles",
    "crear_canal": "crear canal de texto (nombre, categoria opcional)",
    "crear_voz": "crear canal de voz (nombre, categoria opcional)",
    "crear_categoria": "crear categoría (nombre)",
    "renombrar_canal": "renombrar (canal, nombre)",
    "mover_canal": "mover (canal, categoria)",
    "tema": "establecer tema (canal, texto)", "lento": "modo lento (canal, segundos, 0 lo desactiva)",
    "borrar_canal": "eliminar canal (canal)",
    "publicar": "publicar (canal, texto literal)",
    "fijar": "fijar mensaje (canal, mensaje ID)", "desfijar": "desfijar mensaje (canal, mensaje ID)",
    "borrar_mensaje": "eliminar mensaje (canal, mensaje ID)",
    "editar_mensaje": "editar mensaje de Sora (canal, mensaje ID, texto)",
    "crear_rol": "crear rol (nombre, color hexadecimal opcional)",
    "renombrar_rol": "renombrar rol (rol, nombre)", "color_rol": "color del rol (rol, color hexadecimal)",
    "borrar_rol": "eliminar rol (rol)", "asignar": "dar rol (rol, usuario ID)",
    "quitar": "quitar rol (rol, usuario ID)",
    "silenciar": "aislar temporalmente (usuario ID, segundos)", "habilitar": "quitar aislamiento (usuario ID)",
    "apodo": "cambiar apodo (usuario ID, nombre)", "expulsar": "expulsar (usuario ID)",
    "banear": "vetar (usuario ID)", "desbanear": "retirar veto (usuario ID)",
    "bloquear": "bloquear escritura de todos en un canal (canal)",
    "desbloquear": "restablecer escritura heredada del canal (canal)",
    "permiso_rol": "editar permiso de un rol normal (rol, permiso en inglés según discord.py, permitir booleano)",
    "permiso_canal": "editar permiso de rol en canal (canal, rol, permiso en inglés según discord.py, permitir booleano o null para heredar)",
    "mover_voz": "mover miembro a canal de voz (usuario ID, canal)",
    "desconectar": "desconectar de voz (usuario ID)",
    "mutear_voz": "silenciar micrófono en servidor (usuario ID)",
    "activar_voz": "permitir micrófono en servidor (usuario ID)",
    "nombre_servidor": "renombrar servidor (nombre)",
}
ACCIONES_MIEMBRO = {"mover_voz","desconectar","mutear_voz","activar_voz","asignar","quitar",
                     "silenciar","habilitar","expulsar","banear","desbanear","apodo"}
MENCION = re.compile(r"<@!?([1-9][0-9]{16,19})>")
AISLAMIENTO = re.compile(
    r"(?:por favor,? )?(?:silencia|aisla|mutea)(?: en discord)? (?:a )?"
    r"(?P<miembro><@!?[1-9][0-9]{16,19}>|[1-9][0-9]{16,19})"
    r"(?: en discord)? (?:durante |por )?(?P<cantidad>[0-9]{1,8}|[a-z]+)\s*"
    r"(?P<unidad>segundos?|segs?|s|minutos?|mins?|m|horas?|h|dias?|d)"
    r"(?: en discord)?(?:,? por favor)?")
LECTURAS = {"estado", "canales", "roles"}
AYUDA = ("Puedo consultar permisos, canales y roles de este servidor. Con los permisos necesarios "
         "puedo gestionar canales de texto y voz, categorías, temas, modo lento y roles y permisos, publicar, "
         "editar mis mensajes, fijar o borrar mensajes y moderar miembros y gestionar voz. Para identificar a "
         "un miembro usa su mención o ID. Cada cambio requiere confirmación.")
GUIA = """Interpreta una solicitud de administración de Discord. Devuelve solo JSON con accion
y los campos indicados entre paréntesis, sin anidar. Usa strings para IDs exactos, nunca los
inventes. canal, rol y categoria aceptan nombre exacto o ID. nombre siempre es el nuevo nombre.
Para mensajes usa el ID en mensaje. Si no se indica canal para una acción de mensajes, omítelo.
No conviertas conversaciones ni explicaciones en órdenes. Si hay varias acciones, dudas o no aplica,
devuelve {"accion":"otra"}. Acciones permitidas:\n""" + json.dumps(ACCIONES, ensure_ascii=False)


class ErrorDiscord(Exception):
    pass


def interpretar(texto, desde_discord=False):
    f = normalizar(texto).strip(" .¡!¿?")
    if not desde_discord and not re.search(r"\bdiscord\b", f):
        return
    if re.match(r"^(?:no |nunca |explica|como (?:puedo|se) |que es |por que )", f):
        return
    if re.search(r"\b(?:que puedes hacer|que comandos|que sabes hacer|ayuda de administracion|que puedes administrar)\b", f):
        return {"accion":"ayuda"}
    if re.search(r"\b(?:estado (?:del servidor|de discord)|permisos (?:de sora|del bot|tienes|tiene sora|tiene el bot)|mis permisos de discord)\b",f):
        return {"accion":"estado"}
    if re.search(r"\b(?:lista|enumera|ver|dime|muestra\w*|que|cuales)\b", f) and not re.search(r"\b(?:crea|elimina|borra|asigna|quita|cambia|renombra)\b", f):
        for k in ("canales","roles"):
            if re.search(r"\b"+k+r"\b", f):
                return {"accion":k}
    if not re.search(r"\b(?:canal\w*|rol(?:es)?|categoria\w*|modo lento|servidor|expulsa\w*|desbanea\w*|banea\w*|veta\w*|aisla\w*|silencia\w*|apodo|fija\w*|desfija\w*|ancla\w*|desancla\w*|modera\w*|desilencia\w*|desconecta\w*|mutea\w*|voz|desmutea\w*|publica\w*|borra\w*|elimina\w*|edita\w*)\b|<#",f):
        return
    if not desde_discord and re.search(r"\b(?:archivo|adjunto|captura|foto|video|zip)\b",f):
        return
    # La mención ya contiene el ID exacto. No hace falta inferirlo ni enviarlo a la IA.
    aislamiento = AISLAMIENTO.fullmatch(f)
    if aislamiento:
        cantidad = extraer_numero(aislamiento["cantidad"])
        if cantidad is not None:
            factor = {"s":1, "m":60, "h":3600, "d":86400}[aislamiento["unidad"][0]]
            return {"accion":"silenciar", "usuario":str(_id(aislamiento["miembro"])),
                    "segundos":cantidad * factor}
    crear = re.fullmatch(r"(?:crea|crear|haz|abre) (?:un |una )?(canal(?: de (?:texto|voz))?|categoria|rol) "
                          r"(?:(?:de|en) discord )?(?:llamado |llamada |con el nombre )?([\w-]{1,60})(?: en discord)?", f)
    if crear:
        op = {"canal de voz":"crear_voz","categoria":"crear_categoria","rol":"crear_rol"}.get(crear[1],"crear_canal")
        nombre = texto.strip(" .¡!¿?").split()[-3 if f.endswith(" en discord") else -1]
        if normalizar(nombre) not in ("en","de","discord","llamado","llamada","privado","publico"):
            return {"accion":op,"nombre":nombre}
    import modulo_cerebro
    raw = modulo_cerebro.consultar(GUIA, texto, json_mode=True, usar_historial=False,
                                    max_tokens=350, timeout=7)
    try:
        datos = json.loads(raw or "{}")
    except ValueError:
        return
    if isinstance(datos,dict) and isinstance(datos.get("accion"),str) and datos["accion"] in ACCIONES:
        return datos


def _id(valor):
    m = re.fullmatch(r"(?:<[@#][!&]?)?([1-9][0-9]{16,19})>?", str(valor).strip())
    return int(m[1]) if m else None


def _elegir(elementos, valor, clase):
    clave = normalizar(valor).lstrip("#")
    ident = _id(valor)
    opciones = [x for x in elementos if (x.id == ident if ident else normalizar(x.name) == clave)]
    if len(opciones) != 1:
        raise ErrorDiscord(f"Indica el nombre exacto o ID de un único {clase} del servidor.")
    return opciones[0]


def _campo(p, k, maximo=100):
    valor = p.get(k)
    if not isinstance(valor,str) or not valor.strip() or len(valor)>maximo:
        raise ErrorDiscord(f"Indica {k} de hasta {maximo} caracteres.")
    return valor.strip()


def _llamada(fn):
    import discord
    try:
        return asyncio.run(asyncio.wait_for(fn(), 22))
    except ErrorDiscord as e:
        return str(e)
    except discord.Forbidden:
        return "Discord denegó la operación. Revisa los permisos del bot y la jerarquía de roles."
    except discord.NotFound:
        return "El elemento no está disponible en el servidor configurado."
    except Exception as error:
        print("[Discord] Administración",type(error).__name__)
        return "No pude verificar la operación. Revisa Discord antes de repetirla."


def preparar(texto, autorizado=None):
    desde_discord = autorizado is not None
    if desde_discord and not autorizado():
        return
    p = interpretar(texto, desde_discord)
    if not p:
        return
    op = p["accion"]
    if op == "ayuda":
        return AYUDA
    if op in ACCIONES_MIEMBRO:
        # La IA puede omitir o redondear los IDs. Separar usuarios de roles y canales.
        usuarios = set(MENCION.findall(texto))
        numeros = set(re.findall(r"(?<![\w@#!&])([1-9][0-9]{16,19})(?![\w>])", texto))
        for campo in ("canal", "rol", "categoria", "mensaje"):
            numeros.discard(str(_id(p.get(campo))))
        if len(usuarios) > 1:
            return "Menciona a un solo miembro por orden."
        if usuarios:
            p["usuario"] = next(iter(usuarios))
        elif len(numeros) == 1 and (op not in {"asignar","quitar","mover_voz"} or str(p.get("usuario")) in numeros):
            p["usuario"] = next(iter(numeros))
        elif str(p.get("usuario")) not in numeros:
            return "Selecciona al miembro con @ en Discord o indica su ID numérico."
    ref = os.getenv("SORA_DISCORD_CANAL","").strip()
    if not _id(ref) or not os.getenv("SORA_DISCORD_TOKEN"):
        return "Falta vincular el bot y su canal de Discord."
    for k in ("usuario","mensaje","rol","canal","categoria"):
        valor = p.get(k)
        ident = _id(valor)
        if k in ("usuario","mensaje") and valor is not None and not ident:
            return f"Necesito el ID numérico de {k}."
        if ident and not re.search(r"(?<!\d)"+str(ident)+r"(?!\d)",texto):
            return "Indica explícitamente el ID o la mención del destino."
    if op == "banear" and not re.search(r"\b(?:banea\w*|veta\w*|ban|prohibe\w*)\b",normalizar(texto)):
        return "Para vetar a alguien, pide el veto explícitamente."
    if op.startswith("borrar_") and not re.search(r"\b(?:borra\w*|elimina\w*|suprim\w*)\b",normalizar(texto)):
        return "Para borrar un elemento, especifica qué quieres eliminar."
    return _llamada(lambda: _operar(p, int(ref), autorizado))


async def _operar(p, referencia, autorizado, esperado=None):
    import discord
    async with discord.Client(intents=discord.Intents.none()) as bot:
        await bot.login(os.environ["SORA_DISCORD_TOKEN"])
        base = await bot.fetch_channel(referencia)
        if not getattr(base,"guild",None):
            raise ErrorDiscord("El canal configurado debe pertenecer a un servidor.")
        g = await bot.fetch_guild(base.guild.id)
        me = await g.fetch_member(bot.user.id)
        canales = await g.fetch_channels()
        return await _resolver(p, referencia, autorizado, esperado, g, me, canales)


async def _resolver(p, referencia, autorizado, esperado, g, me, canales):
    import discord
    if autorizado and not autorizado():
        raise ErrorDiscord("Autorización retirada.")
    op = p["accion"]
    if op == "estado":
        permisos = me.guild_permissions
        resumen = ", ".join(n for n,k in (("canales","manage_channels"),("roles","manage_roles"),
            ("mensajes","manage_messages"),("aislamiento","moderate_members"),("expulsión","kick_members"),
            ("vetos","ban_members"),("servidor","manage_guild")) if getattr(permisos,k))
        return f"{g.name} · Administrador {'sí' if permisos.administrator else 'no'}. Gestión disponible: {resumen or 'sin permisos de gestión generales'}."
    if op in ("canales","roles"):
        if autorizado:
            canales = [c for c in canales if c.permissions_for(g.default_role).view_channel or c.id==referencia]
        return (op.capitalize()+" de "+g.name+"\n"+"\n".join(f"{x.name} · {x.id}" for x in
                (canales if op=="canales" else g.roles)))[:1800]
    razon = "Sora · confirmado desde "+("Discord" if autorizado else "el asistente privado")
    datos = {"reason":razon}
    vista = [g.name, op.replace("_"," ")]
    objetos = [g.id]
    permiso = None
    def usar(obj):
        objetos.append(obj.id)
        vista.append(f"{obj.name} ({obj.id})")
        return obj

    if op in {"bloquear","desbloquear","permiso_canal","mover_voz","renombrar_canal","mover_canal","tema","lento","borrar_canal","publicar","fijar","desfijar","borrar_mensaje","editar_mensaje"}:
        destino = p.get("canal") or (str(referencia) if op in {"publicar","fijar","desfijar","borrar_mensaje","editar_mensaje","lento","tema"} else "")
        canal = usar(_elegir(canales,destino,"canal"))
    if op in {"crear_canal","crear_voz","mover_canal"} and (p.get("categoria") or op=="mover_canal"):
        categoria = usar(_elegir(canales,p.get("categoria"),"canal de categoría"))
        if not isinstance(categoria,discord.CategoryChannel):
            raise ErrorDiscord("El destino debe ser una categoría.")
        datos["category"] = categoria
    if op in {"crear_canal","crear_voz","crear_categoria","renombrar_canal","crear_rol","renombrar_rol","nombre_servidor","apodo"}:
        nombre = _campo(p,"nombre",32 if op=="apodo" else 100)
        datos["name" if op!="apodo" else "nick"] = nombre
        vista.append("«"+nombre+"»")
    if op in {"renombrar_rol","color_rol","borrar_rol","asignar","quitar","permiso_canal","permiso_rol"}:
        rol = usar(_elegir(g.roles,p.get("rol"),"rol"))
        if rol.is_default() or rol.managed or rol >= me.top_role:
            raise ErrorDiscord("El bot solo puede gestionar roles normales por debajo del suyo.")
    if op in ACCIONES_MIEMBRO:
        uid = _id(p.get("usuario"))
        if not uid:
            raise ErrorDiscord("Menciona al miembro o indica su ID numérico.")
        if op=="desbanear":
            miembro = (await g.fetch_ban(discord.Object(id=uid))).user
            usar(miembro)
        else:
            miembro = usar(await g.fetch_member(uid))
            if uid in (g.owner_id,me.id) or miembro.top_role >= me.top_role:
                raise ErrorDiscord("El bot no puede gestionar a ese miembro por la jerarquía de roles.")
            if op == "silenciar" and miembro.guild_permissions.administrator:
                raise ErrorDiscord("Discord no permite aislar a un miembro con permiso de administrador.")
    if op=="mover_voz" and not isinstance(canal,(discord.VoiceChannel,discord.StageChannel)):
        raise ErrorDiscord("El destino debe ser un canal de voz.")
    if op in {"permiso_rol","permiso_canal"}:
        clave = _campo(p,"permiso")
        valor = p.get("permitir")
        if (clave not in discord.Permissions.VALID_FLAGS or "permitir" not in p or
                not (type(valor) is bool or (valor is None and op=="permiso_canal"))):
            raise ErrorDiscord("Especifica un permiso de Discord y si quieres permitirlo o denegarlo.")
        if op=="permiso_canal" and not getattr(discord.Permissions.all_channel(),clave):
            raise ErrorDiscord("Ese permiso se gestiona a nivel del servidor.")
        vista.append(f"{clave} → "+{True:"permitir",False:"denegar",None:"heredar"}[valor])
    if op in {"tema","publicar","editar_mensaje"}:
        texto = _campo(p,"texto",1200 if op!="tema" else 1024)
        vista.append("«"+texto+"»")
    if op in {"fijar","desfijar","borrar_mensaje","editar_mensaje"}:
        mid = _id(p.get("mensaje"))
        if not mid or not hasattr(canal,"fetch_message"):
            raise ErrorDiscord("Indica el canal y el ID del mensaje.")
        mensaje = await canal.fetch_message(mid)
        objetos.append(mensaje.id)
        vista.append(f"mensaje {mensaje.id} de {mensaje.author.name}")
        if op=="editar_mensaje" and mensaje.author.id!=me.id:
            raise ErrorDiscord("Solo puedo editar mis propios mensajes.")
    if op in {"silenciar","lento"}:
        segundos = p.get("segundos")
        minimo,maximo = (1,2419200) if op=="silenciar" else (0,21600)
        if type(segundos) is not int or not minimo<=segundos<=maximo:
            raise ErrorDiscord("Indica una duración válida.")
        if op == "silenciar":
            vista[1] = "aislar temporalmente"
        vista.append("1 minuto" if segundos == 60 else f"{segundos} segundos")
    if op=="color_rol" or op=="crear_rol" and p.get("color"):
        color = _campo(p,"color",7).lstrip("#")
        if not re.fullmatch("[0-9a-fA-F]{6}",color):
            raise ErrorDiscord("Indica el color en hexadecimal.")
        datos["colour"] = discord.Colour(int(color,16))
        vista.append("#"+color)
    if op.startswith("crear_") or op in ("renombrar_canal","mover_canal","borrar_canal","tema","lento"):
        permiso="manage_channels"
    if op.endswith("_rol") or op in ("asignar","quitar"):
        permiso="manage_roles"
    permiso = {"bloquear":"manage_roles","desbloquear":"manage_roles","permiso_canal":"manage_roles",
               "mover_voz":"move_members","desconectar":"move_members",
               "mutear_voz":"mute_members","activar_voz":"mute_members","nombre_servidor":"manage_guild","expulsar":"kick_members","banear":"ban_members",
               "desbanear":"ban_members","apodo":"manage_nicknames","silenciar":"moderate_members",
               "habilitar":"moderate_members"}.get(op,permiso)
    if permiso and not getattr(me.guild_permissions,permiso) and permiso!="manage_channels":
        raise ErrorDiscord("Falta el permiso de Discord "+permiso+".")
    if op.startswith("crear_") and permiso=="manage_channels" and not me.guild_permissions.manage_channels:
        raise ErrorDiscord("Sora necesita Gestionar canales en el servidor.")
    if op=="borrar_canal" and canal.id == referencia:
        vista.append("Se perderá la conexión al canal configurado hasta reconfigurarlo")
    if op.startswith("borrar_"):
        vista.append("eliminación irreversible")
    if op in ("asignar","quitar") and rol.permissions.administrator:
        vista.append("rol con ADMINISTRADOR")
    identidad = (tuple(objetos),tuple(vista))
    if esperado is None:
        limite = time.monotonic()+60
        lock = threading.Lock()
        def confirmar():
            nonlocal limite
            with lock:
                if time.monotonic() >= limite or (autorizado and not autorizado()):
                    return "La confirmación venció o se revocó el acceso."
                limite = 0
            return _llamada(lambda: _operar(p,referencia,autorizado,identidad))
        pregunta = "¿Confirmas este cambio en Discord? "+" · ".join(vista)
        if autorizado and len(pregunta)>1550:
            raise ErrorDiscord("La vista previa es demasiado extensa. Acorta el texto antes de confirmar.")
        return Plan(pregunta,confirmar)
    if esperado!=identidad or (autorizado and not autorizado()):
        raise ErrorDiscord("El destino o la autorización cambió. Vuelve a pedir la operación.")
    sin_menciones = discord.AllowedMentions.none()
    if op=="crear_canal":
        await g.create_text_channel(**datos)
    elif op=="crear_voz":
        await g.create_voice_channel(**datos)
    elif op=="crear_categoria":
        await g.create_category(**datos)
    elif op=="crear_rol":
        await g.create_role(**datos)
    elif op=="nombre_servidor":
        await g.edit(**datos)
    elif op in ("renombrar_canal","mover_canal","tema","lento"):
        if op=="tema":
            datos["topic"]=texto
        if op=="lento":
            datos["slowmode_delay"]=segundos
        await canal.edit(**datos)
    elif op=="borrar_canal":
        await canal.delete(**datos)
    elif op=="publicar":
        await canal.send(texto,allowed_mentions=sin_menciones)
    elif op=="editar_mensaje":
        await mensaje.edit(content=texto,allowed_mentions=sin_menciones)
    elif op=="borrar_mensaje":
        await mensaje.delete()
    elif op in ("fijar","desfijar"):
        await (mensaje.pin if op=="fijar" else mensaje.unpin)(**datos)
    elif op in ("bloquear","desbloquear","permiso_canal"):
        grupo = rol if op=="permiso_canal" else g.default_role
        cambios = canal.overwrites_for(grupo)
        if op=="permiso_canal":
            setattr(cambios,clave,valor)
        else:
            cambios.send_messages = False if op=="bloquear" else None
        await canal.set_permissions(grupo, overwrite=None if cambios.is_empty() else cambios, **datos)
    elif op=="permiso_rol":
        permisos = rol.permissions
        setattr(permisos,clave,valor)
        await rol.edit(permissions=permisos,**datos)
    elif op in ("mover_voz","desconectar"):
        await miembro.move_to(canal if op=="mover_voz" else None,**datos)
    elif op in ("mutear_voz","activar_voz"):
        await miembro.edit(mute=op=="mutear_voz",**datos)
    elif op in ("renombrar_rol","color_rol"):
        await rol.edit(**datos)
    elif op=="borrar_rol":
        await rol.delete(**datos)
    elif op in ("asignar","quitar"):
        await (miembro.add_roles if op=="asignar" else miembro.remove_roles)(rol,**datos)
    elif op=="apodo":
        await miembro.edit(**datos)
    elif op in ("silenciar","habilitar"):
        await miembro.timeout(datetime.timedelta(seconds=segundos) if op=="silenciar" else None,**datos)
    elif op=="expulsar":
        await g.kick(miembro,**datos)
    elif op=="banear":
        await g.ban(miembro,delete_message_seconds=0,**datos)
    elif op=="desbanear":
        await g.unban(miembro,**datos)
    else:
        raise ErrorDiscord("Operación no reconocida.")
    return "Discord confirmó la operación."
