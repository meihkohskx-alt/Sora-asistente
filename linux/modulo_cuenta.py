"""Gestión de Gmail y Drive. El intérprete recibe la orden, nunca documentos ni correos."""
import base64
from email import message_from_bytes, policy
from email.message import EmailMessage
from email.utils import parseaddr
from html.parser import HTMLParser
import json
import mimetypes
import re
import time

import modulo_google
from modulo_agente import activo
from modulo_drive import PlanCuenta as Plan, Aviso, limpio, numero, guardar, servicio_drive, MAX_CHAT
from sora_comun import normalizar, extraer_numero

EMAIL = r"[\w.+%-]+@[\w.-]+\.[a-zA-Z]{2,}"
CARPETA = "application/vnd.google-apps.folder"
CAMPOS = "id,name,version,mimeType,modifiedTime,size,trashed,parents,webViewLink,starred"
CAMBIOS = {"archivar":{"removeLabelIds":["INBOX"]},"leido":{"removeLabelIds":["UNREAD"]},
           "no_leido":{"addLabelIds":["UNREAD"]},"destacar":{"addLabelIds":["STARRED"]},
           "desmarcar":{"removeLabelIds":["STARRED"]},"bandeja":{"addLabelIds":["INBOX"]}}
ACCIONES = {"mensajes","borradores","leer","borrador","enviar","enviar_borrador","editar_borrador",
            "borrar_borrador","responder","reenviar","papelera","restaurar","adjunto",*CAMBIOS}
CAMBIOS_DRIVE = {
    "borrar":"Mover a la papelera","recuperar":"Restaurar","eliminar_definitivo":"Eliminar para siempre, sin recuperación",
    "copiar":"Duplicar","renombrar":"Renombrar","mover":"Mover","compartir":"Compartir",
    "favorito":"Destacar","quitar_favorito":"Quitar de destacados"}
GUIA = """Interpreta una orden de Sora sobre Gmail o Drive. Devuelve SOLO un objeto JSON.
Campos: accion, numero (1 para primero, 0 si no lo dijo), cantidad, consulta, para, asunto, cuerpo, nombre, nuevo, carpeta, permiso, adjunto.
Gmail: mensajes (consulta admite sintaxis Gmail, in:inbox por defecto, incluye leídos), borradores, leer, borrador, editar_borrador, enviar, enviar_borrador, borrar_borrador, responder, reenviar, papelera, restaurar, archivar, leido, no_leido, destacar, desmarcar, bandeja, adjunto (descargar, adjunto es su índice).
Escribir o redactar significa borrador salvo petición explícita de enviar. Redacta asunto y cuerpo según instrucciones del usuario, respetando textos literales y sin inventar datos. No inventes destinatarios. Para responder no necesitas dirección.
Drive: carpeta (crear), documento (crear documento de texto), contenido (leer documento), carpetas (listar), papelera_drive (listar), abrir_carpeta (listar hijos), renombrar, mover, copiar, borrar, recuperar, eliminar_definitivo (solo petición explícita), compartir (permiso reader o writer), enlace, favorito, quitar_favorito. nombre identifica origen, nuevo es el nombre nuevo, carpeta es destino. Para subidas, descargas y búsquedas habituales de Drive devuelve otra.
Si la orden es ambigua o no aplica, devuelve accion otra. No añadas campos innecesarios."""


def decidir(texto,contexto):
    import modulo_cerebro
    salida = modulo_cerebro.consultar(GUIA+" Contexto de selección: "+contexto,texto,
              json_mode=True,usar_historial=False,max_tokens=1500,timeout=12)
    try:
        dato=json.loads(salida or "{}")
        return dato if isinstance(dato,dict) else {}
    except (TypeError,ValueError):
        return {}


class TextoHTML(HTMLParser):
    def __init__(self):
        super().__init__()
        self.oculto=0
        self.partes=[]

    def handle_starttag(self,tag,attrs):
        if tag in ("style","script","head","title"):
            self.oculto+=1
        if tag in ("p","br","li","tr","div","h1","h2","h3"):
            self.partes.append("\n")

    def handle_endtag(self,tag):
        if tag in ("style","script","head","title") and self.oculto:
            self.oculto-=1

    def handle_data(self,data):
        if not self.oculto:
            self.partes.append(data)


def decodificar(raw):
    return message_from_bytes(base64.urlsafe_b64decode(raw+"="*(-len(raw)%4)),policy=policy.default)


def cuerpo(m):
    parte=m.get_body(preferencelist=("plain","html"))
    if not parte:
        return "(Sin cuerpo de texto)"
    contenido=parte.get_content()
    if parte.get_content_type()=="text/html":
        html=TextoHTML()
        html.feed(contenido)
        contenido=re.sub(r"\n\s*\n+","\n\n","".join(html.partes))
    return contenido.strip() or "(Sin cuerpo de texto)"


def mostrar(m):
    cabecera="\n".join(f"{k} · {m[k]}" for k in ("Date","From","Reply-To","To","Cc","Bcc","Subject") if m.get(k))
    adjuntos="\n".join(f"Adjunto {i} · {limpio(a.get_filename() or 'archivo')}" for i,a in enumerate(m.iter_attachments(),1))
    return (cabecera+"\n\n"+cuerpo(m)+"\n"+adjuntos).strip()


def literal(texto):
    m=re.fullmatch(r"(env[ií]a|manda|redacta|escribe|prepara) (?:un |el )?(?:correo|email|borrador) (?:a|para) ("+EMAIL+
        r") (?:con )?asunto\s*:?\s*(.+?)\s+(?:y )?(?:dile que|que diga|diciendo|con texto|con el texto|mensaje|cuerpo)\s*:?\s*(.+)",texto.strip(),re.I|re.S)
    if m:
        return dict(accion="enviar" if normalizar(m[1]) in ("envia","manda") else "borrador",
                    para=m[2],asunto=m[3].strip(' "«», '),cuerpo=m[4].strip(' "«»'))


def correo_con_archivo(texto):
    """Extraer una instrucción literal, incluso sin texto para el cuerpo del correo."""
    destinatarios = list(re.finditer(EMAIL, texto))
    if len(destinatarios) != 1 or texto.count("@") != 1:
        raise Aviso("Indica una sola dirección de correo para el adjunto.")
    destino = destinatarios[0]
    inicio = normalizar(texto[:destino.start()])
    if not re.search(r"\b(?:envia\w*|manda\w*|reenvia\w*|pasa\w*|adjunta\w*|prepara|redacta|escribe)\b", inicio):
        return None
    resto = texto[destino.end():].strip(" ,.;:")
    if re.search(r"\b(?:asunto|asusto|diciendo|dile|que diga|mensaje)\b", inicio):
        return None
    campos = re.fullmatch(
        r"(?:(?:con |y )?(?:el |de )?(?:asunto|asusto)(?: ser[áa]| es| sea)?[\s:,-]+(.+?))?"
        r"(?:[\s,;]*(?:y )?(?:que diga|dile que|diciendo|mensaje|cuerpo|con (?:el )?texto)[\s:,-]+(.+))?",
        resto, re.I | re.S)
    if not campos:
        return None
    borrador = re.search(r"\b(?:borrador|prepara|redacta|escribe)\b", inicio)
    return dict(accion="borrador" if borrador else "enviar", para=destino[0],
                asunto=(campos[1] or "").strip(' "«»'), cuerpo=(campos[2] or "").strip(' "«»'))


def direccion(valor):
    if not isinstance(valor,str) or not re.fullmatch(EMAIL,valor):
        raise Aviso("Indica una dirección de correo válida.")
    return valor


def gmail():
    svc=modulo_google.servicio("gmail","v1",lambda _:None,interactivo=False)
    if not svc:
        raise Aviso("Renueva el acceso a Gmail en la PC.")
    return svc.users()


def datos_fichero(api,item):
    actual=api.get(fileId=item["id"],fields=CAMPOS).execute()
    if any(item.get(k)!=actual.get(k) for k in ("version","name","trashed") if k in item):
        raise Aviso("El archivo cambió. Actualiza la lista de Drive.")
    return actual


def escapar(s):
    return s.replace("\\","\\\\").replace("'","\\'")


def por_nombre(api,nombre,carpeta=False,papelera=False):
    if not nombre:
        raise Aviso("Indica el nombre exacto o el número del archivo en la lista de Drive.")
    q=f"name='{escapar(nombre)}' and trashed={str(papelera).lower()}"
    if carpeta:
        q+=f" and mimeType='{CARPETA}'"
    filas=api.list(q=q,pageSize=2,fields=f"files({CAMPOS})").execute().get("files",[])
    if len(filas)!=1:
        raise Aviso("No hay una coincidencia única. Busca el nombre en Drive y elige por número.")
    return filas[0]


def indice(t):
    # No interpretar cantidades, horas o cifras dentro del mensaje como selección.
    m=re.search(r"\b(?:el|la|al|numero|correo|mensaje|borrador|archivo|carpeta|resultado|opcion|lee|leer)\s+(?:numero )?(\d{1,2}|primer[oa]?|segund[oa]|tercer[oa]?|cuart[oa]|quint[oa]|sext[oa]|septim[oa]|octav[oa]|noven[oa]|decim[oa]|uno|dos|tres|cuatro|cinco)\b",t)
    if not m:
        return 0
    return numero(m[1]) or extraer_numero(m[1]) or 0


class Cuenta:
    def __init__(self,sesion):
        self.s=sesion
        self.mensajes=[]
        self.borradores=False
        self.ultimo=None
        self.hasta=0
        self.contexto=""

    def listar(self,borradores=False,consulta="",cantidad=5):
        usuarios=gmail()
        self.mensajes=[]
        self.ultimo=None
        self.borradores=borradores
        self.contexto="borradores" if borradores else "correos"
        n=max(1,min(20,cantidad))
        args=dict(userId="me",maxResults=n)
        if consulta:
            args["q"]=consulta
        elif not borradores:
            args["q"]="in:inbox"
        if borradores:
            items=usuarios.drafts().list(**args).execute().get("drafts",[])
        else:
            items=usuarios.messages().list(**args,includeSpamTrash=bool(consulta and re.search(r"in:(trash|spam|anywhere)",consulta,re.I))).execute().get("messages",[])
        filas=[]
        for i,item in enumerate(items,1):
            mid=item["message"]["id"] if borradores else item["id"]
            info=usuarios.messages().get(userId="me",id=mid,format="metadata",metadataHeaders=["From","To","Date","Subject"]).execute()
            campos={h["name"].lower():h["value"] for h in info.get("payload",{}).get("headers",[])}
            quien=campos.get("to" if borradores else "from","sin dirección")
            marca=" • sin leer" if "UNREAD" in info.get("labelIds",[]) else ""
            filas.append(f"{i}. {campos.get('subject','(sin asunto)')[:140]} · {quien[:110]} · {campos.get('date','')[:24]}{marca}")
        self.mensajes=items
        self.hasta=time.monotonic()+900
        return ("Borradores" if borradores else "Correos")+" de Gmail\n"+("\n".join(filas) or "Sin resultados.")

    def seleccionar(self,n,borrador):
        if not self.mensajes or self.hasta<time.monotonic() or self.borradores!=borrador:
            raise Aviso("Pídeme la lista de "+("borradores" if borrador else "correos")+" y elige por número.")
        n=n or self.ultimo or (1 if len(self.mensajes)==1 else 0)
        if not 1<=n<=len(self.mensajes):
            raise Aviso("¿Qué número de la última lista de Gmail quieres usar?")
        self.ultimo=n
        return self.mensajes[n-1].copy()

    def obtener(self,item,borrador):
        usuarios=gmail()
        if borrador:
            obj=usuarios.drafts().get(userId="me",id=item["id"],format="raw").execute()["message"]
            if obj["id"]!=item["message"]["id"]:
                raise Aviso("El borrador cambió. Vuelve a listar los borradores.")
        else:
            obj=usuarios.messages().get(userId="me",id=item["id"],format="raw").execute()
        return obj,decodificar(obj["raw"])

    def correo(self,op,p,n,frase,adjuntar=False):
        if not activo("CORREO"):
            raise Aviso("El correo está desactivado.")
        if op in ("mensajes","borradores"):
            return self.listar(op=="borradores",p.get("consulta") or "",int(p.get("cantidad") or 5))
        es_borrador=op.endswith("_borrador") or (op in ("leer","adjunto") and ("borrador" in frase or (self.borradores and "correo" not in frase)))
        if op not in ("enviar","borrador"):
            if op=="leer" and not es_borrador and (not self.mensajes or self.borradores or self.hasta<time.monotonic() or "ultimo" in frase or p.get("consulta")):
                self.listar(consulta=p.get("consulta") or "",cantidad=max(5,n or 1))
                if not n and ("ultimo" in frase or "mas reciente" in frase):
                    n=1
            if op=="leer" and es_borrador and (not self.borradores or self.hasta<time.monotonic()):
                self.listar(True,cantidad=max(5,n or 1))
            item=self.seleccionar(n,es_borrador)
            obj,m=self.obtener(item,es_borrador)
            self.contexto="borradores" if es_borrador else "correos"
            asunto=str(m.get("Subject","(sin asunto)"))
            ref=f"«{asunto}» de {m.get('From','remitente desconocido')}"
            if op=="leer":
                return mostrar(m)
            if op=="adjunto":
                adj=list(m.iter_attachments())
                indice=int(p.get("adjunto") or 1)
                if not 1<=indice<=len(adj):
                    return f"El mensaje tiene {len(adj)} adjuntos."
                parte=adj[indice-1]
                nombre=limpio(parte.get_filename() or "adjunto")
                def descargar():
                    ruta=guardar(nombre,"Gmail",lambda f:f.write(parte.get_payload(decode=True)),MAX_CHAT)
                    if self.s.enviar_chat and re.search(r"telegram|aqui|mandame|enviame|pasame",frase):
                        self.s.enviar_chat(ruta)
                        return "Envié el adjunto por Telegram y lo guardé en Descargas/Sora/Gmail."
                    return "Guardé el adjunto en Descargas/Sora/Gmail."
                destino=" y enviarlo al chat de Telegram" if self.s.enviar_chat and re.search(r"telegram|aqui|mandame|enviame|pasame",frase) else ""
                return Plan(f"¿Descargo «{nombre}» del correo {ref}{destino}?",descargar, control="CORREO")
            if op in CAMBIOS or op in ("papelera","restaurar"):
                if self.borradores:
                    raise Aviso("Selecciona un correo de la bandeja.")
                def cambiar():
                    api=gmail().messages()
                    params=dict(userId="me",id=item["id"])
                    if op=="papelera":
                        api.trash(**params).execute()
                    elif op=="restaurar":
                        api.untrash(**params).execute()
                    else:
                        api.modify(**params,body=CAMBIOS[op]).execute()
                    return "Actualicé el correo en Gmail."
                verbo={"papelera":"Mover a la papelera","restaurar":"Restaurar","leido":"Marcar como leído","no_leido":"Marcar como no leído","bandeja":"Mover a Recibidos"}.get(op,op.capitalize())
                return Plan(f"¿{verbo} el correo {ref}?",cambiar, control="CORREO")
            if op in ("enviar_borrador","borrar_borrador"):
                enviar=op=="enviar_borrador"
                if enviar and not m.get("To"):
                    raise Aviso("El borrador no tiene destinatario. Edítalo antes de enviar.")
                def decidir_borrador():
                    self.obtener(item,True)
                    api=gmail().drafts()
                    if enviar:
                        api.send(userId="me",body={"id":item["id"]}).execute()
                    else:
                        api.delete(userId="me",id=item["id"]).execute()
                    self.mensajes=[]
                    return "Gmail aceptó el envío." if enviar else "Eliminé el borrador."
                return Plan(("¿Envío este borrador de Gmail?" if enviar else "¿Elimino definitivamente este borrador?")+"\n"+mostrar(m),decidir_borrador, control="CORREO")

        if op not in ("enviar","borrador","responder","reenviar","editar_borrador"):
            raise Aviso("Indica qué quieres hacer con el correo.")
        para=p.get("para") or ""
        titulo=p.get("asunto") or ""
        texto=p.get("cuerpo") or ""
        if op=="responder":
            para=parseaddr(str(m.get("Reply-To") or m.get("From","")))[1]
            titulo=asunto if asunto.lower().startswith("re:") else "Re: "+asunto
        elif op=="reenviar":
            titulo="Fwd: "+asunto
            texto=texto+"\n\nMensaje reenviado\n"+mostrar(m)
        elif op=="editar_borrador":
            if list(m.iter_attachments()) or m.get("Cc") or m.get("Bcc") or (m.get("To") and len(m["To"].addresses)>1):
                raise Aviso("Este borrador tiene adjuntos o copias. Edítalo en Gmail para conservarlos.")
            para=para or parseaddr(str(m.get("To","")))[1]
            titulo=titulo or asunto
            texto=texto or cuerpo(m)
        if not texto.strip() and not adjuntar:
            return "Dime qué debe decir el correo."
        nuevo=EmailMessage()
        if para:
            nuevo["To"]=direccion(para)
        elif op!="borrador":
            return "¿Cuál es la dirección de correo del destinatario?"
        nuevo["Subject"]=titulo or "(sin asunto)"
        nuevo.set_content(texto)
        if op=="responder" and m.get("Message-ID"):
            nuevo["In-Reply-To"]=m["Message-ID"]
            nuevo["References"]=str(m.get("References",""))+" "+str(m["Message-ID"])
        if op=="reenviar":
            for parte in m.iter_attachments():
                datos=parte.get_payload(decode=True)
                if datos is None:
                    raise Aviso("El mensaje contiene un adjunto que no puedo reenviar correctamente.")
                nuevo.add_attachment(datos,maintype=parte.get_content_maintype(),subtype=parte.get_content_subtype(),filename=parte.get_filename() or "adjunto")
        if op in ("enviar","borrador") and (adjuntar or re.search(r"\b(?:adjunta\w*|con el archivo|con la foto)\b",frase)):
            if not self.s.adjunto or self.s.adjunto[1]<=time.monotonic() or (not adjuntar and not re.search(r"\b(?:telegram|que te (?:mande|envie)|ultimo archivo|ultima foto)\b",frase)):
                raise Aviso("Pásame el archivo por Telegram e indica que adjunte el último archivo de Telegram.")
            ruta=self.s.adjunto[0]
            if ruta.is_symlink() or not ruta.is_file() or ruta.stat().st_size>18_000_000:
                raise Aviso("Necesito un archivo de Telegram de hasta 18 MB.")
            tipo=mimetypes.guess_type(ruta.name)[0] or "application/octet-stream"
            if re.search(r"\b(?:este|ese|ultimo|el) video\b",frase) and not tipo.startswith("video/"):
                raise Aviso("El último adjunto no es un video. Vuelve a enviármelo.")
            mayor,menor=tipo.split("/",1)
            nuevo.add_attachment(ruta.read_bytes(),maintype=mayor,subtype=menor,filename=ruta.name)
        datos={"raw":base64.urlsafe_b64encode(nuevo.as_bytes()).decode()}
        if op=="responder":
            datos["threadId"]=obj["threadId"]
        def ejecutar():
            usuarios=gmail()
            if op in ("borrador","editar_borrador"):
                args=dict(userId="me",body={"message":datos})
                if op=="editar_borrador":
                    self.obtener(item,True)
                    d=usuarios.drafts().update(id=item["id"],**args).execute()
                else:
                    d=usuarios.drafts().create(**args).execute()
                self.mensajes=[d]
                self.ultimo=1
                self.borradores=True
                self.contexto="borradores"
                self.hasta=time.monotonic()+900
                return "Guardé el borrador en Gmail. Puedes decir «envíalo»."
            usuarios.messages().send(userId="me",body=datos).execute()
            return "Gmail aceptó el envío."
        verbo={"borrador":"Guardar en Borradores de Gmail","editar_borrador":"Reemplazar el borrador de Gmail"}.get(op,"Enviar por Gmail")
        return Plan("¿"+verbo+"?\n"+mostrar(nuevo),ejecutar, control="CORREO")

    def archivos(self,op,p,n):
        if not activo("DRIVE"):
            raise Aviso("Drive está desactivado.")
        def files():
            return servicio_drive(interactivo=False).files()
        nombre=str(p.get("nombre") or "").strip()
        nuevo=str(p.get("nuevo") or "").strip()
        carpeta=str(p.get("carpeta") or "").strip()
        if op in ("carpeta","documento"):
            titulo=nuevo or nombre or carpeta
            if not titulo:
                return "¿Qué nombre quieres usar?"
            contenido=p.get("cuerpo") or ""
            def crear():
                if op=="documento":
                    from aportes.nova_servicios import _Drive
                    return "Documento creado. "+_Drive().crear(titulo,contenido)["url"]
                files().create(body={"name":titulo,"mimeType":CARPETA},fields="id").execute()
                return "Creé la carpeta en Mi unidad."
            return Plan(f"¿Creo en Drive {op} «{titulo}»?\n{contenido}",crear, control="DRIVE")
        if op not in ("papelera_drive","carpetas"):
            if not n and not nombre:
                n=self.s.elegido or 0
            if n and 1<=n<=len(self.s.filas) and self.s.hasta>time.monotonic():
                item=self.s.filas[n-1].copy()
            elif n:
                return "Elige un número válido de una lista reciente de Drive."
            else:
                item=por_nombre(files(),nombre,op=="abrir_carpeta",op=="recuperar")
            item=datos_fichero(files(),item)
            if n:
                self.s.elegido=n
            ref=limpio(item["name"])
            if item["mimeType"]==CARPETA:
                ref+=" (carpeta y su contenido)"
        if op in ("papelera_drive","carpetas","abrir_carpeta"):
            q={"papelera_drive":"trashed=true","carpetas":f"trashed=false and mimeType='{CARPETA}'"}.get(op)
            if op=="abrir_carpeta":
                q=f"trashed=false and '{item['id']}' in parents"
            self.s.filas=files().list(q=q,pageSize=20,orderBy="modifiedTime desc",fields=f"files({CAMPOS})").execute().get("files",[])
            self.s.candidatos=[]
            self.s.hasta=time.monotonic()+900
            self.s.elegido=None
            self.s.preferido=""
            self.contexto="drive"
            return "\n".join(f"{i}. {limpio(f['name'])} · {f.get('modifiedTime','')[:10]}" for i,f in enumerate(self.s.filas,1)) or "No encontré elementos."
        if op=="enlace":
            return item.get("webViewLink") or "Ese archivo no tiene enlace de vista disponible."
        if op=="contenido":
            from aportes.nova_servicios import _Drive
            return _Drive().leer(item) or "El documento está vacío."
        if op=="eliminar_definitivo" and (not item.get("trashed") or item["mimeType"]==CARPETA):
            return "Solo puedo eliminar definitivamente archivos individuales que ya estén en la papelera."
        if op=="renombrar" and not nuevo:
            return "¿Qué nombre nuevo le pongo?"
        if op=="mover":
            destino=por_nombre(files(),carpeta,True)
        if op=="compartir":
            para=direccion(p.get("para"))
            permiso="writer" if p.get("permiso")=="writer" else "reader"
        if op not in CAMBIOS_DRIVE:
            return "Indica una operación de Drive."
        detalle=""
        if op=="compartir":
            detalle=f" con {para} como "+("editor" if permiso=="writer" else "lector")
        elif op=="mover":
            detalle=f" a «{limpio(destino['name'])}»"
        elif op in ("copiar","renombrar") and nuevo:
            detalle=f" como «{nuevo}»"
        def modificar():
            api=files()
            datos_fichero(api,item)
            ident=item["id"]
            if op=="eliminar_definitivo":
                api.delete(fileId=ident).execute()
            elif op=="compartir":
                servicio_drive(interactivo=False).permissions().create(fileId=ident,
                    body={"type":"user","role":permiso,"emailAddress":para},sendNotificationEmail=False).execute()
            elif op=="copiar":
                api.copy(fileId=ident,body={"name":nuevo or "Copia de "+item["name"]}).execute()
            elif op=="mover":
                datos_fichero(api,destino)
                api.update(fileId=ident,addParents=destino["id"],removeParents=",".join(item.get("parents",[])),body={}).execute()
            else:
                cambios={"renombrar":{"name":nuevo},"borrar":{"trashed":True},"recuperar":{"trashed":False},
                         "favorito":{"starred":True},"quitar_favorito":{"starred":False}}
                api.update(fileId=ident,body=cambios[op]).execute()
            with self.s.lock:
                self.s.filas=[]
                self.s.elegido=None
            return "Drive confirmó el cambio en «"+ref+"»."
        return Plan(f"¿{CAMBIOS_DRIVE[op]} «{ref}»{detalle}?",modificar, control="DRIVE")

    def preparar(self,texto,adjuntar=False):
        t=normalizar(texto).strip(" .¿?¡!")
        tema=re.sub(EMAIL,"",t)
        correo=bool(re.search(r"\b(correos?|gmail|borradores?|borrador|emails?|e-mails?)\b",tema))
        if not correo and not re.search(r"\b(?:drive|discord|telegram)\b",tema):
            correo=bool(re.search(EMAIL,t) and re.match(r"^(?:escrib|redact|envia|manda)",t))
        nube=bool(re.search(r"\bdrive\b",tema))
        reciente=self.hasta>time.monotonic() and self.contexto in ("correos","borradores")
        con_lista=self.s.hasta>time.monotonic() and bool(self.s.filas)
        accion_archivo=re.search(r"\b(borra\w*|elimina\w*|mueve\w*|renombra\w*|cambia(?:le)? el nombre|restaura\w*|recupera\w*|duplica\w*|copia\w*|compart\w*|papelera|carpetas?|destaca\w*|favorito\w*|enlace|lee\w*|leer|crea\w*|organiza\w*|manda\w* a la papelera|da(?:le)? acceso|quita\w* de destacados)\b",t)
        n=indice(t)
        # Una mención en el cuerpo dictado no debe adjuntar el último archivo.
        instruccion = t.partition("@")[0]
        if "@" in texto and re.match(
                r"^(?:por favor |puedes )?(?:manda|envia|reenvia|pasa)(?:l[oa]\b|(?:le)? "
                r"(?:el|la|este|esta|ese|esa|ultimo|ultima) (?:video|archivo|adjunto|foto|documento)\b)",
                instruccion):
            adjuntar=True
        if adjuntar:
            correo=True
        if not (correo or nube):
            if re.search(r"\b(?:discord|whatsapp|kde|telefono|portapapeles|teclado|pantalla|alarma|temporizador)\b",t):
                return None
            if reciente and re.fullmatch(r"(?:el |la |numero )?(?:\d{1,2}|primer[oa]|segund[oa]|tercer[oa]|cuart[oa]|quint[oa])(?: completo)?",t):
                return self.correo("leer",{},numero(t),t)
            if reciente and (re.match(r"^(?:respondele|respond(e|er)|contestale|envialo|mandalo|leelo|leemelo|archivalo|borralo|eliminalo|reenvi[a-z]*|marcalo|editalo|restauralo|destacalo)\b",t)
                    or re.search(r"\badjunto\b",t)
                    or n and re.match(r"^(?:lee|abre|muestra|responde|contesta|envia|manda|archiva|borra|elimina|marca|edita|restaura|destaca)",t)):
                correo=True
            elif con_lista and self.contexto=="drive" and accion_archivo and (n or re.search(r"\b(?:ese|esa|este|esta|archivo|documento|carpeta)\b|^\w+l[ao]\b",t)):
                nube=True
            else:
                return None
        if nube and not correo and (not accion_archivo or re.search(r"\b(?:sube\w*|subi\w*|descarga\w*|busca\w*)\b",t) and "papelera" not in t):
            self.contexto="drive"
            return None
        if re.search(r"^(?:no |nunca |como puedo |explica|abre gmail|abre el correo|abre google drive)",t) or "borrador local" in t:
            return None
        if nube and not correo:
            self.contexto="drive"
        if correo and not activo("CORREO"):
            raise Aviso("El correo está desactivado.")
        if nube and not activo("DRIVE"):
            raise Aviso("Drive está desactivado.")
        p=(correo_con_archivo(texto) if adjuntar else None) or literal(texto)
        if p:
            n=0
        elif correo and re.fullmatch(r"(?:mis |los |dame |dime |muestra\w* |revisa\w* |lista |lee |ver |quiero ver )*(?:mis |los )?(?:ultimos )?(?:\d+ |cinco |tres |diez )?(?:ultimos )?(?:correos|emails|mensajes de gmail)(?: que me llegaron| recibidos| sin leer| de hoy)?",t):
            p=dict(accion="mensajes",cantidad=extraer_numero(t) or 5,consulta="in:inbox"+(" is:unread" if "sin leer" in t else " newer_than:1d" if "hoy" in t else ""))
        elif "borradores" in t and not re.search(r"borr[aá] |elimina|busca|envia",t):
            p=dict(accion="borradores",cantidad=extraer_numero(t) or 5)
        elif correo and re.fullmatch(r"(?:muestra\w* |ver |lista |mis |los |la )*(?:papelera de gmail|correos (?:eliminados|borrados|enviados|de la papelera))",t):
            p=dict(accion="mensajes",consulta="in:sent" if "enviados" in t else "in:trash")
        elif correo and re.match(r"^(?:lee|leelo|leemelo|leeme|abre|muestrame|quiero leer|ver)\b",t) and not re.search(r"\b(?:de |busca|adjuntos?|correos|emails|enviados|recibidos|papelera)\b",t):
            p=dict(accion="leer")
            if not n and "ultimo" in t:
                n=1
        elif correo and re.fullmatch(r"(?:envia|manda)(?:lo| (?:el |ese )?(?:\w+ )?borrador(?: \d+)?| el \w+)",t) and self.borradores:
            p=dict(accion="enviar_borrador")
        elif correo and re.fullmatch(r"(?:borra|elimina)(?:lo| (?:el )?(?:\w+ )?(?:correo|borrador)(?: \d+)?| el \w+)",t):
            p=dict(accion="borrar_borrador" if "borrador" in t or self.borradores and "correo" not in t else "papelera")
        elif correo and re.match(r"^(?:respondele|contestale) (?:que |diciendo |con )",t):
            p=dict(accion="responder",cuerpo=texto.split(maxsplit=2)[2])
            n=0
        elif nube and not correo and re.fullmatch(r"(?:borra|elimina|restaura|recupera)(?:lo|la| (?:el|la) (?:archivo |carpeta )?\w+)(?: de (?:mi )?drive)?",t) and (n or self.s.elegido):
            p=dict(accion="recuperar" if t.startswith(("restaura","recupera")) else "borrar")
        elif nube and not correo and "papelera" in t and not re.search(r"borra|elimina|manda|envia|mueve|restaura|recupera|vacia",t):
            p=dict(accion="papelera_drive")
        elif nube and not correo and "carpetas" in t and not re.search(r"crea|borra|elimina|mueve",t):
            p=dict(accion="carpetas")
        else:
            p=decidir(texto, self.contexto if reciente or con_lista else "")
        op=p.get("accion")
        if not isinstance(op,str) or not op or op=="otra":
            if nube and not correo and not accion_archivo:
                return None
            return "Necesito la operación y el elemento. Puedes pedirme los últimos correos, tus borradores o una búsqueda en Drive."
        if op=="enviar_borrador" and "borrador" not in t and not re.match(r"^(?:envialo|mandalo|envia el|manda el)",t):
            return "Indica el borrador que quieres enviar."
        if op=="enviar" and re.search(r"\b(?:redacta|prepara|escribe|borrador)\b",t) and not re.match(r"^(?:envia|manda)",t):
            op="borrador"
        if op in ("enviar","enviar_borrador","responder","reenviar") and (not re.search(r"\b(envia\w*|manda\w*|respond\w*|contesta\w*|reenvia\w*|pasa\w*)\b",t) or re.search(r"\b(?:sin|no) (?:lo )?(?:envi|mand)",t)):
            if op=="enviar":
                op="borrador"
            else:
                return "Indica explícitamente si quieres enviar el correo."
        if op in ("papelera","borrar","borrar_borrador","eliminar_definitivo") and not re.search(r"\b(?:borrar?|borral[oa]|elimina\w*|descarta\w*|(?:a|en) la papelera)\b",t):
            return "Para eliminar algo, indica qué quieres borrar."
        if op=="eliminar_definitivo" and not re.search(r"definitiv|para siempre|permanente",t):
            op="borrar"
        if op=="compartir" and not re.search(r"compart|da(?:le)? acceso",t):
            return "¿Con quién deseas compartir el archivo?"
        if p.get("para") and str(p["para"]).lower() not in texto.lower():
            return "Escribe la dirección completa del destinatario en tu petición."
        if correo and op in ACCIONES:
            if adjuntar:
                if op not in ("borrador","enviar"):
                    return "Indica si quieres guardar el archivo en un borrador o enviarlo por correo."
            return self.correo(op,p,n,t,adjuntar=adjuntar)
        if nube and not correo:
            return self.archivos(op,p,n)
        return "Necesito que indiques si te refieres a Gmail o a Drive."
