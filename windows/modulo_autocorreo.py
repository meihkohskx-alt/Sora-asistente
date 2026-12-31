"""Respuestas de texto a peticiones explícitas. No entrega entradas al ejecutor de Sora."""
import base64
from email.message import EmailMessage
import re
import threading
import time

from modulo_cuenta import cuerpo, decodificar, gmail

INTERVALO = 4
LLAMADA = re.compile(r"^[¿¡\s]*(?:hola[,\s]+)?@?sora\b[\s,.:;!¡…—-]*", re.I)
PETICION = re.compile(
    r"^(?:por favor[,\s]+)?[¿]?(?:(?:me )?puedes\s+)?(?:respond(?:e|er)|contesta(?:r)?)(?:me)?\b"
    r"(?:\s+(?:a\s+)?(?:esto|este correo|este mensaje|esta pregunta)\b)?[\s,.:?-]*", re.I)


def permisos(ajustes):
    v = ajustes.valores
    if v["CORREO"] == "1" and v["CORREO_AUTOMATICO"] == "1":
        return frozenset(v["CORREO_PERMITIDOS"].splitlines())
    return frozenset()


def direccion(m, campo):
    if len(m.get_all(campo, [])) != 1:
        return ""
    cab = m[campo]
    if cab.defects or len(cab.addresses) != 1:
        return ""
    return cab.addresses[0].addr_spec.lower()


def pregunta(m, propia, permitidos, en_hilo=False):
    remitente = direccion(m, "From")
    if remitente not in permitidos or remitente == propia or direccion(m, "To") != propia:
        return
    if any(k in m for k in ("Cc", "Bcc", "List-Id", "List-Unsubscribe", "Precedence",
                            "Auto-Submitted", "X-Auto-Response-Suppress", "Resent-From",
                            "X-Forwarded-For", "X-Autoreply")):
        return
    if any(k in m and direccion(m, k) != remitente for k in ("Reply-To", "Sender")):
        return
    # Usar solo el sello superior de Gmail, nunca un resultado añadido más abajo.
    auth = str(m.get("Authentication-Results", "")).lower().strip()
    dominio = re.escape(remitente.split("@")[1])
    if not auth.startswith("mx.google.com;") or not re.search(
            r";\s*dmarc=pass\b[^;]*\bheader\.from=" + dominio + r"(?=\s|;|$)", auth):
        return
    mid = str(m.get("Message-ID", "")).strip()
    if not re.fullmatch(r"<[^<>\s@]+@[^<>\s@]+>", mid):
        return
    asunto = str(m.get("Subject", "")).strip()
    if len(asunto) > 180 or re.match(r"^(?:fwd?|rv|reenviado):", asunto, re.I):
        return
    texto = re.split(r"(?im)^(?:\s*>|-- $|--+\s*(?:original|mensaje|forwarded)|(?:el|on) [^\n]{0,300}(?:\n[^\n]{0,200}){0,2}(?:escribió|wrote):)", cuerpo(m))[0].strip()
    if texto == "(Sin cuerpo de texto)":
        texto = ""
    tema = re.sub(r"^(?:(?:re|res):\s*)+", "", asunto, flags=re.I)
    llamada = LLAMADA.match(texto)
    en_asunto = re.search(r"\bsora\b", tema, re.I)
    if not (llamada or en_asunto or (en_hilo and m.get("In-Reply-To"))):
        return
    if llamada:
        texto = PETICION.sub("", texto[llamada.end():]).strip()
    if en_asunto and not m.get("In-Reply-To") and (not llamada or not texto):
        if LLAMADA.match(tema):
            tema = PETICION.sub("", LLAMADA.sub("", tema)).strip()
        else:
            tema = (tema[:en_asunto.start()] + tema[en_asunto.end():]).strip(" ,.-")
        texto = (tema + "\n" + texto).strip()
    if not texto and (llamada or en_asunto):
        texto = "Hola"
    if not texto or len(texto) > 4000 or re.search(
            r"(?i)https?://|www\.|@|(?:contraseña|clave privada|token)\s*[:=]|^(?:por favor[, ]+)?(?:ignora (?:las|tus)|ejecuta|borra|elimina|apaga|reenv[ií]a|descarga|abre|env[ií]a)\b", texto):
        return
    return remitente, mid, asunto, texto


def respuesta(destino, mid, asunto, texto, hilo):
    m = EmailMessage()
    m["To"] = destino
    m["Subject"] = asunto if asunto.lower().startswith("re:") else "Re: " + asunto
    m["In-Reply-To"] = m["References"] = mid
    m["Auto-Submitted"] = "auto-replied"
    m["X-Auto-Response-Suppress"] = "All"
    m.set_content(texto + "\n\n— Sora · Respuesta automática")
    return {"threadId": hilo, "raw": base64.urlsafe_b64encode(m.as_bytes()).decode()}


class Vigilante:
    def __init__(self, ajustes, cierre):
        self.ajustes = ajustes
        self.cierre = cierre
        self.cursor = None
        self.lista = frozenset()
        self.intentos = {}
        self.vistos = set()
        self.chats = {}
        self.api = None

    def procesar(self, api, ident):
        from modulo_permisos import Vigencia
        vigencia = Vigencia(("CORREO", "CORREO_AUTOMATICO", "CORREO_PERMITIDOS", "CORREO_CHATGPT"))
        if ident in self.vistos or self.cierre.is_set() or self.lista != permisos(self.ajustes):
            return
        meta = api.messages().get(userId="me", id=ident, format="metadata",
            metadataHeaders=["From"], fields="labelIds,sizeEstimate,payload/headers").execute()
        etiquetas = set(meta.get("labelIds", []))
        if ("INBOX" not in etiquetas or etiquetas & {"SPAM","TRASH","DRAFT","SENT"}
                or meta.get("sizeEstimate", 0) > 500000):
            return
        cab = EmailMessage()
        for h in meta.get("payload", {}).get("headers", []):
            if h["name"].lower() == "from":
                cab["From"] = h["value"]
        if not vigencia.vigente() or self.cierre.is_set() or direccion(cab, "From") not in self.lista:
            return
        obj = api.messages().get(userId="me", id=ident, format="raw").execute()
        ahora = time.monotonic()
        self.chats = {k:v for k,v in self.chats.items() if ahora-v[0] < 1800}
        m = decodificar(obj["raw"])
        clave = (direccion(m, "From"), obj["threadId"])
        solicitud = pregunta(m, self.propia, self.lista, clave in self.chats)
        if not solicitud:
            return
        destino, mid, asunto, texto = solicitud
        self.intentos = {k:v for k,v in self.intentos.items() if ahora-v[0] < 3600}
        if (mid in self.intentos or len(self.intentos) >= 120 or
                sum(d == destino and ahora-t < 60 for t,d in self.intentos.values()) >= 10):
            return
        self.vistos.add(ident)
        self.intentos[mid] = (ahora, destino)
        if not vigencia.vigente() or destino not in permisos(self.ajustes):
            return
        from modulo_inteligencia import conversar_correo
        historial = self.chats.get(clave, (0, []))[1]
        salida = conversar_correo(texto, historial, chatgpt=self.ajustes.valores["CORREO_CHATGPT"] == "1")
        if salida and vigencia.vigente() and destino in permisos(self.ajustes) and not self.cierre.is_set():
            datos = respuesta(destino, mid, asunto, salida, obj["threadId"])
            api.messages().send(userId="me", body=datos).execute()
            turnos = historial + [{"pregunta": texto, "respuesta": salida}]
            self.chats[clave] = (time.monotonic(), turnos[-6:])
            print(f"[Gmail] Respuesta enviada en {time.monotonic()-ahora:.1f} s tras leer el mensaje.")

    def revisar(self):
        lista = permisos(self.ajustes)
        if lista != self.lista:
            self.chats.clear()
        if not lista:
            self.api = None
            self.cursor = None
            self.lista = lista
            return
        self.api = self.api or gmail()
        api = self.api
        if self.cursor is None or lista != self.lista:
            perfil = api.getProfile(userId="me").execute()
            self.cursor = perfil["historyId"]
            self.propia = perfil["emailAddress"].lower()
            self.lista = lista
            self.vistos.clear()
            return
        args = dict(userId="me", startHistoryId=self.cursor, historyTypes=["messageAdded"])
        while not self.cierre.is_set():
            pagina = api.history().list(**args).execute()
            for cambio in pagina.get("history", []):
                for alta in cambio.get("messagesAdded", []):
                    try:
                        self.procesar(api, alta["message"]["id"])
                    except Exception as error:
                        print("[Gmail] Respuesta omitida", type(error).__name__)
            if not pagina.get("nextPageToken"):
                self.cursor = pagina["historyId"]
                self.vistos.clear()
                return
            args["pageToken"] = pagina["nextPageToken"]

    def ejecutar(self):
        while not self.cierre.is_set():
            lista = permisos(self.ajustes)
            demora = INTERVALO if lista else 60
            try:
                self.revisar()
            except Exception as error:
                self.api = None
                demora = 30
                if getattr(error, "status_code", None) == 404:
                    self.cursor = None
                print("[Gmail] Consulta aplazada", type(error).__name__)
            # Detectar cambios del panel sin consultar Gmail mientras está desactivado.
            for _ in range(demora):
                if self.cierre.wait(1) or permisos(self.ajustes) != lista:
                    break


def iniciar(ajustes, cierre):
    tarea = Vigilante(ajustes, cierre)
    threading.Thread(target=tarea.ejecutar, name="sora-autocorreo", daemon=True).start()
