"""Órdenes literales para las adaptaciones de aportes/. Sin despacho desde el modelo."""
import datetime
import json
import math
import os
from pathlib import Path
import re
import tempfile

import modulo_extensiones as ext
from modulo_agente import activo
from modulo_memoria import sensible
from sora_comun import detectar_nombre, normalizar

LISTA = Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share")/"sora"/"pendientes.json"
ESTADOS = {"inicia":"in_progress", "completa":"completed", "descarta":"cancelled", "reabre":"pending"}
MARCAS = {"in_progress":"en curso","completed":"hecha","cancelled":"descartada","pending":"pendiente"}
REPO = r"([a-z0-9-]{1,39}/[a-z0-9_][a-z0-9_.-]{0,99})"
EJEMPLOS = {
    "PENDIENTES":"Agrega tarea estudiar · Agrega subtarea a 1 repasar · Lista pendientes · Completa tarea 2",
    "OBSIDIAN":"Exporta mis ideas a Obsidian · Exporta pendientes a Obsidian",
    "BUSQUEDA_CODIGO":"Busca símbolo iniciar · Busca archivo main.py",
    "ARCHIVOS_LOCALES":"Comprime imagen foto.png · Valida JSON datos.json · Lista ZIP fotos.zip",
    "GITHUB_PUBLICO":"Info de GitHub python/cpython · Issues de python/cpython",
    "NOTICIAS_TEMA":"Noticias sobre exploración espacial",
    "CONSULTAS_PUBLICAS":"Hora en Tokio · Clima en Mérida · Wikipedia Linux",
    "VUELOS":"Vuelos de Mérida a Lima el 2027-04-02",
    "FILTROS_LUCY":"Recomiéndame series de anime sin comedia",
    "UTILIDADES_JARVIS":"Color #785aff · Morse Sora · Fase lunar · Tiempo de descarga de 2 GB a 50 Mbps",
    "JUEGOS_JARVIS":"Juguemos al gato · Adivina el número",
}
REGLAS = {
    "AYUDA_APORTES": {"ayuda":r"(?:lista|muestra|dime) (?:las )?(?:funciones nuevas|nuevas funciones|funciones de github)"},
    "JUEGOS_JARVIS": {
        "gato": r"(?:juega|juguemos|inicia) (?:al |el )?(?:gato|tres en raya)",
        "numero": r"(?:juega |juguemos a )?adivina el n[uú]mero( dif[ií]cil)?",
        "casilla": r"casilla (\d{1,2})",
        "intento": r"mi n[uú]mero es (\d{1,3})",
        "terminar": r"termina (?:el gato|el juego de n[uú]meros)",
    },
    "CONSULTAS_PUBLICAS": {
        "wiki":r"(?:wikipedia|busca en wikipedia) (.{1,90})",
        "hora":r"(?:qu[eé] )?hora (?:es )?en ([a-záéíóúüñ -]{2,64})",
        "clima":r"(?:pron[oó]stico|clima|necesito paraguas) (?:del tiempo )?(?:de|en|para) ([a-záéíóúüñ -]{2,64})",
    },
    "OBSIDIAN": {"exportar":r"exporta (?:mis )?(ideas|pendientes) a obsidian"},
    "FILTROS_LUCY": {"filtrar":r"(?:busca|recomi[eé]ndame) (series|pel[ií]culas) de ([\w -]+?)(?: sin ([\w -]+))?"},
    "PENDIENTES": {
        "nueva": r"(?:agrega|anota|crea) (?:una )?(?:tarea|pendiente)[ :]+(.+)",
        "sub": r"(?:agrega|crea) (?:una )?subtarea (?:a |de )?(\d+)[ :]+(.+)",
        "lista": r"(?:lista|muestra|dime) (?:mis |los )?(pendientes|tareas)",
        "estado": r"(inicia|completa|descarta|reabre) (?:la )?tarea (\d+)",
        "editar": r"(?:edita|renombra) (?:la )?tarea (\d+) (?:a |como )?(.+)",
    },
    "BUSQUEDA_CODIGO": {
        "simbolo": r"(?:busca (?:el )?(?:s[ií]mbolo|archivo|c[oó]digo)|d[oó]nde se (?:usa|define)) ([\w.\-/]{1,100})(?: en el proyecto)?",
    },
    "NOTICIAS_TEMA": {"noticias":r"(?:dame |busca )?(?:noticias|titulares) (?:sobre|de) (.{1,100})"},
    "GITHUB_PUBLICO": {
        "repos":r"(?:repos|repositorios) de github de ([a-z0-9-]{1,39})",
        "repo":r"(?:info|detalles) (?:del repo|de github) "+REPO,
        **{k:k+r" (?:de |del repo )?"+REPO for k in ("issues","prs","commits")},
    },
    "VUELOS": {"vuelo":r"(?:busca )?vuelos de (.{2,55}?) a (.{2,55}?) (?:el |para )?(\d{4}-\d\d-\d\d)(?: regreso (\d{4}-\d\d-\d\d))?"
                         r"(?: para ([1-9]) (?:personas?|pasajeros?))?(?: en (?:clase )?(econ[oó]mica|premium|ejecutiva|primera))?"},
    "ARCHIVOS_LOCALES": {
        "resize":r"redimensiona (?:la imagen )?(.+?) a (\d{1,5})(?: px| p[ií]xeles)?",
        "compress":r"comprime (?:la )?imagen (.+?)(?: calidad (\d{1,3}))?",
        "convert":r"convierte (?:la )?imagen (.+?) a (png|webp|jpg|jpeg|tiff|bmp)",
        "info":r"(?:info|datos) de (?:la )?imagen (.+)",
        "zip":r"lista (?:el contenido de |el )?zip (.+)",
        "count":r"cuenta (?:las )?palabras de (.+)",
        "validate":r"valida (?:el )?json (.+)",
        "format":r"formatea (?:el )?json (.+)",
    },
    "UTILIDADES_JARVIS": {
        "morse":r"(?:pasa a |codifica en )?morse[ :]+(.+)",
        "decodificar":r"(?:lee|decodifica) morse[ :]+([. |\-]+)",
        "otan":r"(?:deletrea (?:en )?)?(?:otan|nato)[ :]+(.+)",
        "invertir":r"texto (?:al rev[eé]s|invertido)[ :]+(.+)",
        "color":r"(?:convierte )?color (#?[0-9a-f]{6}|(?:rgb|hsl) [\d, %]+)",
        "luna":r"(?:fase lunar|fase de la luna)(?: (?:el |del )?(\d{4}-\d\d-\d\d))?",
        "descarga":r"(?:cu[aá]nto tarda (?:en )?descargar |tiempo de descarga (?:de )?)(\d*[.,]?\d+) *(kb|mb|gb|tb) a (\d*[.,]?\d+) *(mbps|mb/s)",
        "base":r"(?:convierte )?(-?\d{1,16}) (?:a|en) (binario|hexadecimal|octal)",
        "fecha":r"qu[eé] d[ií]a (?:fue|es|ser[aá]) (?:el )?(\d{4}-\d\d-\d\d|\d{1,2}/\d{1,2}/\d{4})",
        "bisiesto":r"(?:es )?(\d{4}) (?:es )?bisiesto",
    },
}


EJEMPLOS.update(ext.EJEMPLOS)
REGLAS.update(ext.REGLAS)
REGLAS["PENDIENTES"].update({
    "arbol": r"(?:muestra|lista) (?:el )?[aá]rbol de tareas",
    "priorizar": r"prioriza (?:la )?tarea (\d+)",
})


def consulta_breve(cmd):
    # Solo corregir vocales en consultas cerradas. Conserva nombres de archivos y tareas.
    frase = normalizar(detectar_nombre(cmd)[1]).strip(" .,!¡¿?")
    frase = re.sub(r"(?:,? por favor)$", "", frase)
    lectura = re.sub(r"([aiou])\1+", r"\1", frase)
    if re.fullmatch(r"(?:(?:re)?le{2,}(?:me)?|dime) (?:el |ese |mi )?(?:ultimo )?resultado|le{2,}(?:me)?lo", lectura):
        return "AYUDA_APORTES", "leer"
    frase = re.sub(r"e+", "e", lectura)
    if re.fullmatch(REGLAS["AYUDA_APORTES"]["ayuda"], frase) or re.fullmatch(
            r"que (?:funciones nuevas|nuevas funciones) (?:hay|tienes|agregaste)", frase):
        return "AYUDA_APORTES", "ayuda"
    if re.fullmatch(r"(?:(?:cual es|como esta|dime) )?(?:el )?(?:clima|pronostico|tiempo)(?: de| para)? hoy"
                    r"|que (?:clima|tiempo) (?:hay|hace)(?: hoy)?|(?:como esta el |el )?clima"
                    r"|(?:cual es|como esta|dime) el clima|(?:va a llover|llovera|necesito paraguas) hoy", frase):
        return "CONSULTAS_PUBLICAS", "hoy"


def orden(cmd):
    breve = consulta_breve(cmd)
    if breve:
        return "aporte", dict(grupo=breve[0], op=breve[1], args=())
    frase = cmd.strip().lstrip("¿¡").rstrip("?!")
    if normalizar(frase).rstrip(".") in ("noticias de hacker news","noticias de hackernews"):
        frase = "hacker news"
    for grupo, patrones in REGLAS.items():
        for op, patron in patrones.items():
            literal = frase.rstrip(".") if op in ("arbol", "priorizar", "perfil", "lista_sesiones", "seguimientos",
                "retomar_sesion", "ver_sesion", "borrar_sesion", "estado_seguimiento", "leer_seguimiento",
                "borrar_seguimiento", "hn", "asteroides", "drive_lista", "drive_lee", "gmail_leer", "informe",
                "guardar_informe", "prediccion","vuelo","tabla","stats") else frase
            m = re.fullmatch(patron, literal, re.I)
            if m:
                return "aporte", dict(grupo=grupo, op=op, args=m.groups(""))


def pendientes(op, args):
    from aportes.hermes import TodoStore, MAX_TODO_ITEMS
    store = TodoStore()
    if LISTA.exists():
        store.restore(**json.loads(LISTA.read_text(encoding="utf-8")))
    items = store.read()
    ids = {t["id"] for t in items}
    if op == "arbol":
        texto = store.format_for_injection()
        if not texto:
            return "No hay tareas activas."
        texto = texto.split("\n",1)[1]
        for ingles, espanol in MARCAS.items():
            texto = texto.replace("("+ingles+")", "("+espanol+")")
        return texto
    if op == "lista":
        filas = []
        for t in items:
            if args[0].lower()=="pendientes" and t["status"] in ("completed","cancelled"):
                continue
            padre = f" (de {t['parent']})" if t.get("parent") else ""
            filas.append(f"{t['id']}{padre} · {MARCAS[t['status']]} · {t['content']}")
        return "\n".join(filas) or "No hay tareas que mostrar."
    if op == "priorizar":
        numero = args[0]
        if numero not in ids:
            return "No encuentro ese número de tarea."
        items.sort(key=lambda t: t["id"] != numero)
        store.write(items)
    elif op in ("nueva","sub"):
        if len(items) >= MAX_TODO_ITEMS:
            return "La lista llegó a su límite de 256 tareas."
        if op=="sub" and args[0] not in ids:
            return "No existe la tarea principal."
        numero = str(max(map(int,ids),default=0)+1)
        cambio = dict(id=numero, content=args[-1],parent=args[0] if op=="sub" else "")
    else:
        numero = args[0] if op=="editar" else args[1]
        if numero not in ids:
            return "No encuentro ese número de tarea."
        cambio = dict(id=numero,content=args[1]) if op=="editar" else dict(id=numero,status=ESTADOS[args[0].lower()])
    if op != "priorizar":
        store.write([cambio],merge=True)
    LISTA.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile("w",dir=LISTA.parent,delete=False,encoding="utf-8") as f:
        json.dump(store.snapshot(), f, ensure_ascii=False)
    os.replace(f.name,LISTA)
    return f"Tarea {numero} guardada."


def proyecto(op, args):
    import modulo_proyectos as proyectos
    raiz = proyectos.raiz_proyecto()
    if not raiz:
        return "Primero abre un proyecto de Sora."
    if op == "simbolo":
        from aportes.atlas import CodeSearch
        resultado = CodeSearch(raiz).search(args[0])
        if resultado.error:
            return "No pude revisar ese proyecto."
        filas = ["Archivo · "+a for a in resultado.files]
        for titulo, hits in (("Definición",resultado.declarations),("Uso",resultado.references)):
            filas.extend(f"{titulo} · {h.location}" for h in hits)
        if resultado.truncated:
            filas.append("Resultados parciales.")
        return "\n".join(filas) or "No encontré coincidencias."
    import modulo_archivos as archivos
    path = Path(proyectos.directorio_actual() or raiz)/args[0].strip('"')
    if (not path.resolve().is_relative_to(Path(raiz).resolve()) or path.is_symlink()
            or any(p.startswith(".") for p in path.relative_to(raiz).parts)
            or re.search("cookie|token|credential|secret|password|clave",str(path),re.I)
            or not path.is_file() or path.stat().st_size > 24_000_000):
        raise ValueError
    ext = path.suffix.lower()
    if op in ("stats","tabla") and ext in (".csv",".xlsx") and path.stat().st_size <= 2_000_000:
        return archivos.tabla(path, args[1].lower() if op=="tabla" else "")
    if op=="zip" and ext==".zip":
        return archivos.contenido_zip(path)
    if ext in (".png",".jpg",".jpeg",".bmp",".webp",".tiff") and op in ("resize","compress","convert","info"):
        return archivos.imagen(path,op,args[1] if len(args)>1 else "")
    if path.stat().st_size <= 2_000_000 and ((op=="count" and ext in (".txt",".md",".csv",".py"))
            or (op in ("validate","format") and ext==".json")):
        return archivos.texto(path,op)
    raise ValueError


def utilidad(op, args):
    from aportes import jarvis as j
    x = args[0]
    if op=="morse":
        return j.morsecode().encoder(normalizar(x)).strip()
    if op=="decodificar":
        return j.morsecode().decoder(" ".join(x.split()))
    if op=="otan":
        return " ".join(j.nato_alphabet.get(c,c) for c in normalizar(x))
    if op=="invertir":
        return j.convert_input(x.lower())
    if op=="color":
        if x[:3].lower() in ("rgb","hsl"):
            valores = tuple(map(int,re.split("[, ]+",x[4:].replace("%","").strip())))
            hsl = x[:3].lower()=="hsl"
            topes = (360,100,100) if hsl else (255,255,255)
            if len(valores)!=3 or any(v>t for v,t in zip(valores,topes)):
                raise ValueError
            rgb = j.hsl_to_rgb(*valores) if hsl else valores
        else:
            rgb = j.hex_to_rgb(x)
        return f"{j.rgb_to_hex(rgb)} · RGB {rgb} · HSL {j.rgb_to_hsl(*rgb)}"
    if op=="luna":
        fecha = datetime.datetime.fromisoformat(x) if x else None
        pos = j.position(fecha)%1
        fases = ("nueva","creciente","cuarto creciente","gibosa creciente","llena","gibosa menguante","cuarto menguante","menguante")
        return f"Luna {fases[j.phase_calculator(pos)%8]}, iluminación estimada {(1-math.cos(math.tau*float(pos)))*50:.0f} %."
    if op=="descarga":
        cantidad,unidad,velocidad,tipo = args
        mb = j.convert_to_megabytes(float(cantidad.replace(",",".")),unidad.upper())
        tasa = float(velocidad.replace(",","."))/(8 if tipo.lower()=="mbps" else 1)
        if not 0 < tasa < 1e9 or not 0 < mb < 1e12:
            raise ValueError
        return "Tiempo estimado de descarga · "+j.format_time(mb/tasa)
    if op=="base":
        return format(int(x),{"binario":"b","hexadecimal":"X","octal":"o"}[args[1].lower()])
    if op=="fecha":
        dia = datetime.datetime.strptime(x,"%d/%m/%Y" if "/" in x else "%Y-%m-%d")
        return ("lunes","martes","miércoles","jueves","viernes","sábado","domingo")[dia.weekday()]
    if op=="bisiesto":
        import calendar
        return f"{x} es bisiesto." if calendar.isleap(int(x)) else f"{x} no es bisiesto."
    raise ValueError


def resolver(grupo, op, args):
    if op == "hoy":
        from modulo_manana import clima
        return clima()
    if grupo=="AYUDA_APORTES":
        return "\n".join(f"• {ejemplo}" for clave, ejemplo in EJEMPLOS.items() if activo(clave)) or "Todos los grupos de aportes están desactivados."
    if grupo=="OBSIDIAN":
        return exportar(args[0].lower())
    if grupo=="FILTROS_LUCY":
        from aportes.lucy import busqueda_concreta
        import modulo_acompanante as a
        if not activo("RECOMENDACIONES"):
            return "Las recomendaciones están desactivadas."
        datos = {"tipos":[normalizar(args[0])[:-1]],"sigeneros":[normalizar(args[1])],
                 "nogeneros":[normalizar(args[2])]}
        with a.base() as db:
            notas = list(db.execute("SELECT * FROM gustos"))
        titulos = busqueda_concreta(a.CATALOGO,notas,datos)
        return ", ".join(titulos) or "No tengo títulos sin calificar con esos filtros en mi catálogo."
    if grupo=="JUEGOS_JARVIS":
        return jugar(op,args)
    if grupo=="CONSULTAS_PUBLICAS":
        return consultar(op,args)
    if grupo=="PENDIENTES":
        return pendientes(op,args)
    if grupo in ("BUSQUEDA_CODIGO","ARCHIVOS_LOCALES"):
        return proyecto(op,args)
    if grupo=="UTILIDADES_JARVIS":
        return utilidad(op,args)
    if grupo=="VUELOS":
        from urllib.parse import urlencode
        origen, destino, ida, vuelta, pasajeros, clase = args
        adultos = int(pasajeros or 1)
        cabina = {"":1, "economica":1, "premium":2, "ejecutiva":3, "primera":4}[normalizar(clase)]
        if not 1 <= adultos <= 9 or datetime.date.fromisoformat(vuelta or ida) < datetime.date.fromisoformat(ida):
            raise ValueError
        consulta = f"Flights from {origen} to {destino} on {ida}"
        if vuelta:
            consulta += " returning " + vuelta
        return "https://www.google.com/travel/flights?" + urlencode(
            {"q":consulta, "curr":"MXN", "hl":"es", "adults":adultos, "cabin":cabina})
    from aportes import nova
    if grupo=="GITHUB_PUBLICO":
        return nova.github_publico(op,args[0]) or "No hay resultados en la primera página."
    noticias = nova._fetch_google_news_rss(args[0])
    return "\n".join(f"{n['title']} · {n['source']} · {n['pub']}" for n in noticias) or "No encontré noticias."


def ejecutar(p,hablar,ctx):
    grupo, op, args = p["grupo"],p["op"],p["args"]
    if op == "leer":
        ultimo = ctx.get("ultimo_resultado")
        if not ultimo or (ultimo[0] and not activo(ultimo[0])) or sensible(ultimo[1]):
            hablar("Todavía no tengo un resultado disponible para leer.")
            return False
        texto = re.sub(r"https?://\S+", "", ultimo[1]).replace("• ", "").replace(" · ", ". ")
        lectura = texto[:1600].replace("\n", ". ")
        if len(texto) > 1600:
            lectura += "… El resto está en el chat."
        hablar(lectura if lectura.strip() else "El resultado es un enlace. Lo tienes en el chat.")
        return True
    if not activo(grupo) or sensible(" | ".join(args)) or any(len(a)>500 for a in args):
        hablar("La función está desactivada o hay datos sensibles o demasiado largos.")
        return False
    ctx.pop("ultimo_resultado", None)
    try:
        if grupo in ext.REGLAS:
            if grupo in ("DRIVE", "GMAIL_BUSCAR", "MEMORIA_HERMES", "SESIONES") and not ctx.get("mostrar"):
                hablar("Abre el chat de Sora para consultar contenido privado.")
                return False
            texto = ext.ejecutar(grupo,op,args,ctx)
            if grupo in ("PREDICCIONES_LUCY","CIENCIA_JARVIS","SEGUIMIENTOS"):
                ctx["ultimo_resultado"] = (grupo,texto.split("\n\nFuentes\n")[0])
            if ctx.get("mostrar"):
                ctx["mostrar"](texto[:12000])
                hablar("Dejé la respuesta en el chat." if grupo in ("DRIVE","GMAIL_BUSCAR") or op in ("perfil","ver_sesion","lista_sesiones","buscar_sesion") or len(texto)>180 else texto)
            else:
                hablar(texto[:1000])
            return True
        resultado = resolver(grupo,op,args)
        ctx["ultimo_resultado"] = (grupo, resultado[:8000]) if not sensible(resultado) else None
        if op in ("arbol","ayuda","exportar","simbolo","lista","zip","vuelo","morse","decodificar","invertir") or grupo=="GITHUB_PUBLICO":
            if ctx.get("mostrar") and not (op == "ayuda" and ctx.get("solo_voz", lambda: False)()):
                ctx["mostrar"](resultado[:8000])
                if op == "ayuda":
                    hablar("Hay ejemplos de las funciones nuevas en el chat. Di «lee el resultado» para escucharlos.")
                    return True
                hablar("Te dejé la búsqueda de vuelos en el chat." if op=="vuelo" else "Te dejé el resultado en el chat.")
                return True
        hablar(resultado if op=="ayuda" else resultado[:1200])
        return True
    except Exception as error:
        print("[Aportes]",op,type(error).__name__)
        if grupo in ("DRIVE","GITHUB_ISSUES","GMAIL_BUSCAR"):
            hablar("No pude verificar la operación. Revisa los permisos y el servicio antes de volver a intentarlo.")
            return False
        hablar("No pude completar la consulta. Verifica los datos y la conexión." if grupo in ("NOTICIAS_TEMA","GITHUB_PUBLICO","CONSULTAS_PUBLICAS")
               else "No pude completar la operación. Revisa el formato y los límites de la orden.")
        return False


HABILIDADES = {"aporte":dict(desc="Aportes locales de otros asistentes",params={},fn=ejecutar,
    confirmar=ext.confirmar)}


_partida = None


def jugar(op, args):
    global _partida
    from aportes.gato import Gato, Numero
    if op=="gato":
        _partida = Gato()
        return "Tú juegas con X. Di casilla y un número del 1 al 9, de izquierda a derecha y de arriba abajo."
    if op=="numero":
        _partida = Numero(bool(args[0]))
        return f"Elegí un número entre 1 y 100. Di «mi número es» y tu respuesta. Tienes {_partida.lives} intentos."
    if op=="terminar":
        _partida = None
        return "Partida terminada."
    if not isinstance(_partida, Gato if op=="casilla" else Numero):
        return "Primero inicia la partida."
    respuesta = _partida.turno(int(args[0]))
    if _partida.terminado:
        _partida = None
    return respuesta


def consultar(op, args):
    import requests
    from zoneinfo import ZoneInfo
    from urllib.parse import quote
    lugar = args[0]
    if op=="wiki":
        pagina = quote(lugar.replace(" ","_"),safe="")
        respuesta = requests.get("https://es.wikipedia.org/api/rest_v1/page/summary/"+pagina,
                                 headers={"User-Agent":"SoraLocal/1.0 (personal desktop assistant)"},timeout=7)
        respuesta.raise_for_status()
        datos = respuesta.json()
        if datos.get("type")=="disambiguation":
            return "Ese nombre corresponde a varias páginas. Especifica el tema."
        return " ".join(re.split(r"(?<=\.)\s+",datos["extract"])[:3])+"\nhttps://es.wikipedia.org/wiki/"+pagina
    respuesta = requests.get("https://geocoding-api.open-meteo.com/v1/search",
                             params={"name":lugar,"count":1,"language":"es"},timeout=6)
    respuesta.raise_for_status()
    ciudad = respuesta.json()["results"][0]
    nombre = ciudad["name"]+", "+ciudad.get("country","")
    zona = ciudad["timezone"]
    if op=="hora":
        return f"{nombre} · {datetime.datetime.now(ZoneInfo(zona)):%H:%M, %d/%m/%Y}"
    respuesta = requests.get("https://api.open-meteo.com/v1/forecast",
        params={"latitude":ciudad["latitude"],"longitude":ciudad["longitude"],"timezone":zona,
                "daily":"temperature_2m_max,temperature_2m_min,precipitation_probability_max",
                "forecast_days":3},timeout=7)
    respuesta.raise_for_status()
    datos = respuesta.json()["daily"]
    return nombre+" · Open-Meteo\n"+"\n".join(
        f"{dia} · {baja} a {alta} °C, probabilidad de precipitación {lluvia} %"
        for dia,baja,alta,lluvia in zip(datos["time"],datos["temperature_2m_min"],
            datos["temperature_2m_max"],datos["precipitation_probability_max"]))


def exportar(tipo):
    """Instantánea independiente, sin modificar una bóveda existente."""
    import modulo_acompanante as a
    from aportes.atlas import _al_indice, _anadir_enlaces
    if not activo("CUADERNO" if tipo=="ideas" else "PENDIENTES"):
        return "La función de origen está desactivada."
    if tipo=="ideas":
        with a.base() as db:
            filas = [r[0] for r in db.execute("SELECT nombre FROM notas WHERE archivo='' ORDER BY id")]
    else:
        filas = [t["content"] for t in json.loads(LISTA.read_text())["todos"]
                 if t["status"] in ("pending","in_progress")] if LISTA.exists() else []
    if not filas:
        return "No hay notas para exportar."
    raiz = LISTA.parent/"Obsidian"
    raiz.mkdir(mode=0o700,parents=True,exist_ok=True)
    carpeta = Path(tempfile.mkdtemp(prefix=tipo+"-",dir=raiz))
    indice = ""
    for i, texto in enumerate(filas,1):
        nombre = f"{tipo.capitalize()} {i}"
        indice = _al_indice(indice,tipo.capitalize(),f"[[{nombre}]]")
        nota = _anadir_enlaces(f"# {nombre}\n\n{texto}",["[[Índice]]"])
        (carpeta/(nombre+".md")).write_text(nota,encoding="utf-8")
    (carpeta/"Índice.md").write_text(indice,encoding="utf-8")
    return f"Exporté {len(filas)} notas a {carpeta}."
