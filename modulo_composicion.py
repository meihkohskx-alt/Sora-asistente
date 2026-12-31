"""Planes con dependencias explícitas. Solo el ejecutor conoce las rutas de salida."""
import asyncio
import base64
from email.message import EmailMessage
import mimetypes
from pathlib import Path
import re

import modulo_agente as agente
import modulo_permisos as permisos
import modulo_cerebro
import modulo_drive as drive
from sora_comun import normalizar

PRODUCTORES = {"crear_archivo", "documento_crear", "imagen_crear", "documento_convertir"}
DESTINOS = {
    "telegram": "enviar al chat privado de Telegram",
    "discord": "adjuntar al canal configurado de Discord",
    "drive": "subir a Mi unidad de Google Drive",
    "kde": "transferir al teléfono por KDE Connect",
    "gmail": "enviar por Gmail",
}
CREAR = re.compile(r"\b(?:crea\w*|haz(?:me)?|genera\w*|prepara\w*|redacta\w*|escribe\w*|dibuja\w*|arma\w*|elabora\w*|convierte\w*|convertir|disena\w*|construye\w*)\b")
ENVIAR = re.compile(r"\b(?:envi\w+|mand\w+|pasam\w*|pasal\w*|compart\w+|sube\w*|subir\w*|adjunt\w+|entreg\w+|hazmel\w* llegar|remite\w*)\b")
OBJETO = re.compile(r"\b(?:pdf|docx?|word|epub|excel|xlsx|powerpoint|pptx|presentacion|texto|txt|archivo|informe|documento|imagen|ilustracion|logo|dibujo|tabla|hoja|reporte|lista|resumen|ensayo|cuento|poema|nota|markdown|csv|guia|manual|carta|libro|grafico|cartel|folleto)\b|\.(?:txt|md|csv)\b")


def candidata(texto):
    f = normalizar(texto)
    if re.match(r"^crea (?:un )?documento en drive ", f) and not ENVIAR.search(f):
        return False
    return bool((CREAR.search(f) or re.search(r"\b(?:quiero|necesito|me gustaria|quisiera)\b", f)) and OBJETO.search(f) and (
        ENVIAR.search(f) or re.search(r"\b(?:telegram|drive|discord|kde|gmail)\b|\by (?:luego )?convierte", f)))


def _destinos(f, remoto):
    nombres = {d for d in DESTINOS if re.search(rf"\b{d}\b", f)}
    if "@" in f or re.search(r"\b(?:correo|email)\b", f):
        nombres.add("gmail")
    if not nombres and ENVIAR.search(f):
        if remoto:
            nombres.add("telegram")
        elif re.search(r"\b(?:telefono|celular|movil)\b", f):
            nombres.add("kde")
    return nombres


def requiere_flujo(datos):
    if not datos:
        return False
    if datos.get("flujo_archivo") is True:
        return True
    acciones = datos.get("acciones")
    if not isinstance(acciones, list):
        return False
    nombres = {a["habilidad"] for a in acciones if isinstance(a,dict) and isinstance(a.get("habilidad"),str)}
    return bool(nombres & PRODUCTORES and nombres & {
        "compartir_archivo_local","archivo_discord","enviar_al_telefono","enviar_discord"})


def controles_destinos(destinos):
    return {clave for destino, clave in (("gmail", "CORREO"), ("drive", "DRIVE")) if destino in destinos}


def preparar(texto, ia, ctx, enviar=None, *, solicitado=False):
    if not solicitado and not candidata(texto):
        return None
    if not agente.activo("TAREAS"):
        return "Activa las tareas para combinar habilidades."
    remoto = enviar is not None
    f = normalizar(texto)
    destinos = _destinos(f, remoto)
    if solicitado and remoto and not destinos:
        destinos.add("telegram")
    if not destinos and ENVIAR.search(f):
        return "¿Adónde envío el resultado? Puedes elegir Telegram, Discord, Drive, Gmail o KDE Connect."
    claves = controles_destinos(destinos)
    for destino, nombre in (("discord","archivo_discord"), ("kde","enviar_al_telefono")):
        if destino in destinos:
            claves.update(permisos.controles(nombre, ia.grupo_opcional(nombre)))
    if any(not agente.activo(k) for k in claves):
        return "El destino está desactivado. Revisa Correo o Google Drive en Configuración."
    if "telegram" in destinos and not enviar:
        enviar = getattr(ctx.get("transferencias_drive"), "enviar_chat", None)
        if not enviar:
            return "Necesito el chat privado de Telegram vinculado para este envío."
    if "gmail" in destinos:
        from modulo_cuenta import EMAIL
        correos = re.findall(EMAIL, texto)
        if len(correos) != 1:
            return "Indica una dirección de correo para el adjunto."
    disponibles = PRODUCTORES.intersection(ia.habilitadas())
    sistema = """Planifica la petición completa en JSON. No ejecutes ni anuncies resultados.
Usa pasos numerados desde 1. Cada productor devuelve un archivo nuevo. Puedes reutilizarlo.
Ejemplo {"pasos":[{"habilidad":"documento_crear","parametros":{"tipo":"docx","tema":"Luna"}},
{"habilidad":"documento_convertir","de":1,"parametros":{"a":"pdf"}},
{"habilidad":"telegram","de":2},{"habilidad":"drive","de":2}]}.
Incluye solo lo solicitado. Si faltan datos, hay negaciones ambiguas o no puedes cubrir todo,
devuelve {"pregunta":"aclaración breve"}. Máximo ocho pasos.
crear_archivo para texto corto .txt .md .csv con nombre y contenido literal o redactado.
documento_crear para PDF, Word, Excel, EPUB o presentación. imagen_crear para una imagen.
documento_convertir solo desde un paso anterior. No incluyas rutas, carpeta, ubicación ni portapapeles.
Cada destino recibe de (número del productor), sin parametros salvo gmail con asunto y cuerpo opcionales.
Destinos requeridos: """ + ", ".join(sorted(destinos)) + "\n" + ia.construir_catalogo(disponibles)
    try:
        crudo = modulo_cerebro.consultar(sistema, texto, json_mode=True, usar_historial=False,
                                     max_tokens=1600, timeout=8, modo_historial="composicion")
    except Exception as error:
        print("[Composición] Planificación",type(error).__name__)
        crudo = None
    if not crudo:
        return "No pude consultar al planificador. No inicié la tarea."
    datos = ia._extraer_json(crudo) or {}
    if datos.get("pregunta"):
        return "Necesito aclarar el plan. " + str(datos["pregunta"])[:400]
    try:
        pasos, resumen = validar(datos.get("pasos"), disponibles, destinos, ia, ctx,
                                 correos[0] if "gmail" in destinos else "")
    except (ValueError, TypeError, KeyError, AttributeError):
        return "No pude validar todos los pasos. Indícame el formato, el contenido y el destino. No ejecuté nada."
    if len(resumen) > 3200:
        return "El plan es demasiado largo para revisarlo. Divide la solicitud."
    claves.add("TAREAS")
    if remoto or "telegram" in destinos:
        claves.add("SESION_TELEGRAM")
    for nombre, _, _ in pasos:
        if nombre not in DESTINOS:
            claves.update(permisos.controles(nombre, ia.grupo_opcional(nombre)))
    vigencia = permisos.Vigencia(claves)

    def ejecutar():
        with ia._lock:
            if ia.tarea_activa() or ia.hay_confirmacion_pendiente():
                return "Hay otra tarea pendiente. No inicié el plan."
            return ejecutar_pasos(pasos, ia, ctx, enviar, vigencia)
    return drive.Plan("¿Confirmas este plan?\n" + resumen, ejecutar)


def validar(lista, disponibles, destinos, ia, ctx, correo):
    if not isinstance(lista, list) or not 2 <= len(lista) <= 8:
        raise ValueError
    salidas, entregas, pasos, vista = {}, set(), [], []
    for i, paso in enumerate(lista, 1):
        n, p, origen = paso["habilidad"], paso.get("parametros", {}), paso.get("de")
        if not isinstance(p, dict) or paso.keys() - {"habilidad","parametros","de"}:
            raise ValueError
        if any(not isinstance(v, (str,int,bool)) or "\x00" in str(v) for v in p.values()):
            raise ValueError
        if n in destinos or n == "documento_convertir":
            if type(origen) is not int or origen not in salidas:
                raise ValueError
            salidas[origen] = True
        elif origen is not None:
            raise ValueError
        if n in destinos:
            if (n,origen) in entregas or p.keys() - ({"asunto","cuerpo"} if n=="gmail" else set()):
                raise ValueError
            entregas.add((n,origen))
            accion = DESTINOS[n] + f" el resultado del paso {origen}"
            if n == "gmail":
                if re.search(r"[\r\n]", str(p.get("asunto",""))):
                    raise ValueError
                p = dict(p, para=correo)
        elif n in disponibles:
            spec = ia.HABILIDADES[n]
            if p.keys() - spec["params"].keys() or {"ubicacion","carpeta"} & p.keys():
                raise ValueError
            for k in ("archivo","nombre","salida"):
                if k in p and not re.fullmatch(r"[\w -][\w .()-]{0,120}", p[k]):
                    raise ValueError
            if normalizar(str(p.get("contenido",""))) in ("portapapeles","clipboard","lo copiado","lo que copie"):
                raise ValueError
            if n == "crear_archivo":
                if Path(p["nombre"]).suffix.lower() not in (".txt",".md",".csv") or not str(p.get("contenido","")).strip():
                    raise ValueError
                p = dict(p, ubicacion="documentos")
            if n == "documento_convertir" and ("archivo" in p or not p.get("a")):
                raise ValueError
            if n == "imagen_crear" and (str(p.get("cantidad",1))!="1" or not p.get("descripcion")):
                raise ValueError
            if n == "documento_crear" and (p.get("tipo") not in agente.FORMATOS or not (p.get("tema") or p.get("contenido"))):
                raise ValueError
            if agente.faltantes(dict(habilidad=n,parametros=p),ctx):
                raise ValueError
            salidas[i] = False
            accion = n.replace("_"," ") + (f" del paso {origen}" if origen else "")
        else:
            raise ValueError
        detalle = ", ".join(f"{k}={v}" for k,v in p.items())
        vista.append(f"{i}. {accion}" + (" · " + detalle if detalle else ""))
        pasos.append((n,p,origen))
    if {n for n,_ in entregas} != destinos or any(not usado and (destinos or i!=len(lista)) for i,usado in salidas.items()):
        raise ValueError
    return pasos, "\n".join(vista)


def comprobar(ruta):
    if not ruta.is_absolute() or ruta.is_symlink() or not ruta.is_file() or not ruta.stat().st_size:
        raise ValueError
    ext = ruta.suffix.lower()
    if ext == ".pdf":
        with ruta.open("rb") as f:
            if f.read(5) != b"%PDF-":
                raise ValueError
            f.seek(max(0, ruta.stat().st_size - 1024))
            if b"%%EOF" not in f.read():
                raise ValueError
    elif ext in (".docx",".xlsx",".pptx",".epub"):
        from zipfile import ZipFile
        esperada = {".docx":"word/document.xml", ".xlsx":"xl/workbook.xml",
                    ".pptx":"ppt/presentation.xml", ".epub":"META-INF/container.xml"}
        with ZipFile(ruta) as z:
            if esperada[ext] not in z.namelist() or z.testzip() is not None:
                raise ValueError
    elif ext in (".png",".jpg",".jpeg"):
        from PIL import Image
        with Image.open(ruta) as imagen:
            imagen.verify()
    return drive.firma(ruta.stat())


def entregar(n, p, ruta, firma, enviar):
    if n == "telegram":
        if firma[2] > 49_000_000:
            raise ValueError
        recibo = enviar(ruta)
        if not recibo.get("message_id") or not recibo.get("document",{}).get("file_id"):
            raise ValueError
        return "Telegram confirmó el adjunto."
    if n == "drive":
        return drive.subir(ruta, firma)
    if n == "discord":
        import modulo_conectores
        mensaje = asyncio.run(asyncio.wait_for(modulo_conectores.discord_enviar(None,ruta),90))
        if not mensaje.id or not mensaje.attachments:
            raise ValueError
        return "Discord confirmó el adjunto."
    if n == "gmail":
        from modulo_cuenta import gmail
        if firma[2] > 18_000_000:
            raise ValueError
        m = EmailMessage()
        m["To"], m["Subject"] = p["para"], str(p.get("asunto",""))
        m.set_content(str(p.get("cuerpo","")))
        tipo, subtipo = (mimetypes.guess_type(ruta.name)[0] or "application/octet-stream").split("/")
        m.add_attachment(ruta.read_bytes(),maintype=tipo,subtype=subtipo,filename=ruta.name)
        datos = {"raw":base64.urlsafe_b64encode(m.as_bytes()).decode()}
        if not gmail().messages().send(userId="me",body=datos).execute().get("id"):
            raise ValueError
        return "Gmail aceptó el envío."
    if n == "kde":
        import modulo_telefono
        avisos = []
        if modulo_telefono.enviar(dict(tipo="archivo",contenido=str(ruta)), avisos.append, {}) is True:
            return "KDE Connect inició la transferencia. Recepción sin confirmar."
    raise ValueError


def ejecutar_pasos(pasos, ia, ctx, enviar, vigencia=None):
    archivos, informe = {}, []
    destinos = controles_destinos({nombre for nombre, _, _ in pasos})
    bloqueo = ia.bloqueo_modulo([{"habilidad":n,"parametros":p} for n,p,_ in pasos if n not in DESTINOS])
    if bloqueo:
        return bloqueo
    for i,(n,p,origen) in enumerate(pasos,1):
        if not agente.activo("TAREAS"):
            informe.append("Detuve el plan porque se desactivaron las tareas.")
            break
        if (vigencia and not vigencia.vigente()) or not all(agente.activo(k) for k in destinos):
            informe.append(permisos.REVOCADA)
            break
        try:
            if origen:
                ruta, firma = archivos[origen]
                if drive.firma(ruta.lstat()) != firma:
                    raise ValueError
            if n in DESTINOS:
                resultado = entregar(n,p,ruta,firma,enviar)
            else:
                salidas = []
                entorno = dict(ctx, en_tarea=True, resultado_archivo=salidas.append)
                if origen:
                    p = dict(p,archivo=str(ruta))
                bloqueo = ia.bloqueo_modulo([{"habilidad":n,"parametros":p}])
                if bloqueo:
                    informe.append(bloqueo)
                    break
                spec = ia.HABILIDADES[n]
                ok = spec["fn"](p,lambda *a,**k:None,entorno)
                if ok is not True or len(salidas)!=1:
                    raise ValueError
                ruta = Path(salidas[0])
                archivos[i] = ruta, comprobar(ruta)
                resultado = f"Archivo comprobado · {ruta.name} ({archivos[i][1][2]} bytes)."
            informe.append(f"{i}. {resultado}")
        except Exception as error:
            print("[Composición]",i,n,type(error).__name__)
            informe.append(f"No pude verificar el paso {i} ({n.replace('_',' ')}). Detuve el plan. Revisa el resultado antes de repetirlo.")
            break
    return "\n".join(informe)
