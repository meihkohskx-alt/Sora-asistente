"""Órdenes explícitas de los módulos ampliados. No están disponibles como herramientas del modelo."""
import datetime
import re

from modulo_agente import activo
from modulo_memoria import sensible
from sora_comun import normalizar

EJEMPLOS = {
    "AGENTE_ATLAS":"Agente Atlas compara baterías de litio y sodio · Delega a Atlas revisar el estado del equipo y la hora",
    "INVESTIGACION":"Investiga a fondo energía solar · Investigación rápida sobre Marte · Muestra el último informe",
    "MEMORIA_HERMES":"Guarda recuerdos: prefiero té; estudio música · Guarda notas: revisar la libreta · Muestra mi perfil de memoria",
    "SESIONES":"Guarda esta conversación como Viaje · Busca en conversaciones viaje · Retoma conversación 1",
    "SEGUIMIENTOS":"Investiga cada día a las 09:00 sobre robótica · Lista seguimientos · Lee seguimiento 1",
    "GMAIL_BUSCAR":"Busca en Gmail subject:escuela · Muestra correo 1 de la búsqueda",
    "DRIVE":"Lista archivos de Drive · Busca en Drive apuntes · Lee el archivo 1 de Drive · Crea documento en Drive Título con texto Hola",
    "GITHUB_ISSUES":"Crea issue en usuario/proyecto con título Revisar documentación",
    "CIENCIA_JARVIS":"Asteroides de hoy · Portada de Hacker News",
    "TABLAS":"Estadísticas de datos.csv · Convierte tabla datos.xlsx a JSON",
    "PREDICCIONES_LUCY":"Predice mis notas de series · Predice mis notas de películas",
}
REGLAS = {
    "INVESTIGACION":{
        "informe": r"(?:muestra|abre|dime) (?:el |mi )?[uú]ltimo informe(?: de investigaci[oó]n)?",
        "guardar_informe":r"(?:guarda|exporta) (?:el )?(?:[uú]ltimo )?informe(?: de investigaci[oó]n)? en obsidian",
    },
    "MEMORIA_HERMES":{
        "perfil":r"(?:muestra|lista) (?:mi |el )?perfil de memoria",
        "lote":r"guarda (recuerdos|notas)[ :]+(.+)",
        "parche":r'en mi memoria[ ,]+(?:cambia|reemplaza) "([^"]+)" por "([^"]+)"',
    },
    "SESIONES":{
        "guardar_sesion":r"guarda (?:esta |la )?conversaci[oó]n como (.{1,80})",
        "lista_sesiones":r"(?:lista|muestra) (?:mis |las )?conversaciones guardadas",
        "buscar_sesion":r"busca en (?:mis )?conversaciones (?:guardadas )?(.{1,100})",
        "ver_sesion":r"(?:muestra|abre) (?:la )?conversaci[oó]n (\d{1,8})",
        "retomar_sesion":r"retoma (?:la )?conversaci[oó]n (\d{1,8})",
        "borrar_sesion":r"borra (?:la )?conversaci[oó]n (\d{1,8})",
    },
    "SEGUIMIENTOS":{
        "programar":r"investiga (?:cada d[ií]a|diariamente) a las ((?:[01]\d|2[0-3]):[0-5]\d) (?:sobre )?(.{2,150})",
        "seguimientos":r"(?:lista|muestra) (?:mis |los )?seguimientos",
        "leer_seguimiento":r"(?:lee|muestra) (?:el )?seguimiento (\d{1,8})",
        "estado_seguimiento":r"(pausa|reanuda) (?:el )?seguimiento (\d{1,8})",
        "borrar_seguimiento":r"(?:borra|elimina) (?:el )?seguimiento (\d{1,8})",
    },
    "GMAIL_BUSCAR":{
        "gmail_buscar":r"busca en gmail (.{1,200})",
        "gmail_leer":r"muestra (?:el )?correo (\d{1,2}) de la b[uú]squeda",
    },
    "DRIVE":{
        "drive_lista":r"(?:lista|muestra) (?:mis |los )?archivos (?:de|en) (?:google )?drive",
        "drive_busca":r"busca en (?:google )?drive (.{1,100})",
        "drive_lee":r"lee (?:el )?archivo (\d{1,2}) de (?:google )?drive",
        "drive_crea":r"crea (?:un )?documento en (?:google )?drive (.{1,95}?) con texto (.+)",
    },
    "GITHUB_ISSUES":{
        "issue":r"crea (?:un )?issue en ([a-z0-9-]{1,39}/[a-z0-9_][a-z0-9_.-]{0,99}) con t[ií]tulo (.{1,160}?)(?: y descripci[oó]n (.+))?"
    },
    "CIENCIA_JARVIS":{
        "asteroides":r"asteroides (?:de |del )?(hoy|mañana|\d{4}-\d\d-\d\d)",
        "hn":r"(?:portada de |noticias de )?hacker ?news",
    },
    "TABLAS":{
        "stats":r"estad[ií]sticas de (.+\.(?:xlsx|csv))",
        "tabla":r"convierte (?:la )?tabla (.+\.(?:xlsx|csv)) a (json|xlsx|csv)",
    },
    "PREDICCIONES_LUCY":{"prediccion":r"predice mis notas de (series|pel[ií]culas)"},
}


def confirmar(p):
    grupo, op, args = p["grupo"], p["op"], p["args"]
    if not activo(grupo) or sensible(" ".join(args)) or any(len(a)>500 for a in args):
        return None
    if op == "programar":
        return f"¿Consulto fuentes públicas y tu proveedor de IA cada día a las {args[0]} sobre «{args[1]}»? Puede consumir cuota."
    if op == "borrar_seguimiento":
        return f"¿Elimino el seguimiento {args[0]} y su último informe?"
    if op == "borrar_sesion":
        return f"¿Elimino la conversación archivada {args[0]}?"
    if op == "retomar_sesion":
        return f"¿Sustituyo el contexto por la conversación {args[0]}? Puede compartirse con la IA en consultas posteriores."
    if op == "issue":
        return f"¿Publico en GitHub en {args[0]} la incidencia «{args[1]}» con esta descripción «{args[2]}»?"
    if op == "drive_crea":
        return f"¿Creo el documento «{args[0]}» en Google Drive con el texto de tu orden?"
    if op.startswith("gmail_") and activo("CORREO"):
        return "¿Autorizas la consulta en Gmail? El resultado solo se mostrará en tu chat."
    if op.startswith("drive_"):
        return "¿Autorizas esta consulta a Google Drive? Puede pedirte iniciar sesión en el navegador."
    if op == "exportar":
        return "¿Creo una copia en Markdown de tus "+args[0]+" en la carpeta local de Sora?"
    if op == "guardar_informe":
        return "¿Guardo una copia local del último informe en formato Markdown?"
    if op == "parche":
        return "¿Cambio solo el fragmento indicado del recuerdo?"


def ejecutar(grupo, op, args, ctx):
    if grupo == "SESIONES":
        from modulo_memoria import sesiones
        return sesiones(op,args)
    if grupo == "SEGUIMIENTOS":
        from modulo_seguimiento import gestionar
        return gestionar(op,args)
    if grupo == "MEMORIA_HERMES":
        from modulo_memoria import avanzada
        return avanzada(op, args, ctx)
    if grupo == "PREDICCIONES_LUCY":
        import modulo_acompanante as a
        from aportes.lucy import predicciones
        if not activo("RECOMENDACIONES"):
            return "Las recomendaciones están desactivadas."
        with a.base() as db:
            notas = list(db.execute("SELECT * FROM gustos"))
        return predicciones(a.CATALOGO, notas, normalizar(args[0])[:-1])
    if grupo == "INVESTIGACION":
        informe = ctx.get("ultimo_informe")
        if not informe:
            return "Todavía no hay un informe de investigación en esta sesión."
        if op == "informe":
            ctx["ultimo_resultado"] = (grupo,informe.split("\n\nFuentes\n")[0])
            return informe
        if not activo("OBSIDIAN"):
            return "La exportación a Obsidian está desactivada."
        from modulo_aportes import LISTA
        import tempfile
        carpeta = LISTA.parent/"Obsidian"/"Informes"
        carpeta.mkdir(parents=True, mode=0o700, exist_ok=True)
        with tempfile.NamedTemporaryFile("w",dir=carpeta,encoding="utf8",prefix="Informe-",suffix=".md",delete=False) as archivo:
            archivo.write("# " + informe)
        return f"Informe guardado en {archivo.name}"
    if grupo == "CIENCIA_JARVIS":
        from aportes import jarvis
        if op == "hn":
            return jarvis.hackernews()
        fecha = normalizar(args[0])
        if fecha in ("hoy","manana"):
            dia = datetime.date.today()+datetime.timedelta(days=int(fecha=="manana"))
        else:
            dia = datetime.date.fromisoformat(fecha)
        return jarvis.asteroides(dia.isoformat())
    if grupo == "TABLAS":
        from modulo_aportes import proyecto
        return proyecto(op,args) if activo("ARCHIVOS_LOCALES") else "Los archivos locales están desactivados."
    if grupo == "GMAIL_BUSCAR":
        import modulo_google
        from aportes.nova_servicios import buscar_gmail, leer_gmail
        if not activo("CORREO"):
            return "El correo está desactivado."
        if op == "gmail_leer" and not 1 <= int(args[0]) <= len(ctx.get("gmail_resultados",[])):
            return "Busca primero en Gmail y elige un número de esa búsqueda."
        if op == "gmail_buscar":
            ctx["gmail_resultados"] = []
        mensajes = []
        svc = modulo_google.servicio("gmail","v1",mensajes.append)
        if not svc:
            return mensajes[-1] if mensajes else "Falta vincular Gmail."
        if op == "gmail_leer":
            return leer_gmail(svc,ctx["gmail_resultados"][int(args[0])-1])
        filas = ctx["gmail_resultados"] = buscar_gmail(svc,args[0])
        return "\n".join(f"{i}. {m['asunto']} · {m['de']} · {m['fecha']}"
                         for i,m in enumerate(filas,1)) or "No encontré mensajes."
    from aportes.nova_servicios import _Drive, crear_issue
    if op == "issue":
        return crear_issue(*args)
    drive = _Drive()
    if op in ("drive_lista","drive_busca"):
        ctx["drive"] = []
        items = drive.listar() if op == "drive_lista" else drive.buscar(args[0])
        ctx["drive"] = items
        return "\n".join(f"{n}. {r['name']} · {r.get('modifiedTime','')[:10]}"
                         for n,r in enumerate(items,1)) or "No encontré archivos."
    if op == "drive_lee":
        n = int(args[0])
        if not 1 <= n <= len(ctx.get("drive",[])):
            return "Primero lista tus archivos de Drive y elige un número de la lista."
        return drive.leer(ctx["drive"][n-1]) or "Documento vacío."
    if op == "drive_crea":
        return "Documento creado en " + drive.crear(*args)["url"]
    raise ValueError
