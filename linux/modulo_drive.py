"""Selección de adjuntos y resultados de Drive. Solo las órdenes del usuario se interpretan."""
from dataclasses import dataclass, InitVar
from typing import Callable
import json
import mimetypes
import os
import modulo_permisos as permisos
from pathlib import Path
import re
import tempfile
import time
import threading
import unicodedata

from aportes.nova_servicios import servicio_drive
from sora_comun import normalizar
import modulo_telefono as telefono

MAX = 200_000_000
MAX_CHAT = 49_000_000
FOTOS = {".jpg",".jpeg",".png",".webp",".heic",".heif",".gif",".avif",".bmp"}
EXPORTAR = {
    "application/vnd.google-apps.document": ("application/pdf", ".pdf"),
    "application/vnd.google-apps.presentation": ("application/pdf", ".pdf"),
    "application/vnd.google-apps.drawing": ("application/pdf", ".pdf"),
    "application/vnd.google-apps.spreadsheet": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx"),
}
DESTINOS = {"pc":"Descargas/Sora/Drive", "kde":"tu teléfono por KDE Connect", "telegram":"tu chat privado de Telegram"}


class Aviso(Exception):
    pass


@dataclass
class Plan:
    pregunta: str
    ejecutar: Callable[[], str]
    controles: InitVar[tuple[str, ...]] = ()

    def __post_init__(self, controles):
        if controles:
            vigencia = permisos.Vigencia(controles)
            operacion = self.ejecutar

            def confirmada():
                if not vigencia.permite():
                    return permisos.REVOCADA
                return operacion()

            self.ejecutar = confirmada


class TextoCuenta(str):
    """Contenido privado para mostrar en el chat sin sintetizar voz externa."""


class PlanCuenta(Plan):
    def __init__(self, pregunta, ejecutar, *, control):
        def confirmar():
            try:
                return ejecutar()
            except Aviso:
                raise
            except Exception as error:
                print("[Google]", type(error).__name__)
                return "No pude confirmar el resultado. Revisa Gmail o Drive antes de repetir la acción."
        super().__init__(pregunta, confirmar, (control,))


def limpio(nombre):
    nombre = "".join(c if c not in "/\\" and not unicodedata.category(c).startswith("C") else "_" for c in nombre)
    nombre = nombre.strip(" .") or "archivo"
    return nombre.encode()[:200].decode(errors="ignore")


def descargas():
    return Path.home() / "Descargas"


def guardar(nombre, carpeta, escribir, limite):
    base = descargas().resolve()
    directorio = base / "Sora" / carpeta
    if directorio.parent.is_symlink() or directorio.is_symlink():
        raise Aviso("La carpeta de recepción es un enlace. Revisa Descargas/Sora.")
    directorio.mkdir(mode=0o700, parents=True, exist_ok=True)
    nombre = limpio(nombre)
    with tempfile.NamedTemporaryFile(dir=directorio, prefix=".parcial-") as f:
        escribir(f)
        if not 0 < f.tell() <= limite:
            raise Aviso("Archivo vacío o demasiado grande.")
        f.flush()
        for i in range(1000):
            destino = directorio / (nombre if not i else f"{Path(nombre).stem} ({i}){Path(nombre).suffix}")
            try:
                os.link(f.name, destino)
                return destino
            except FileExistsError:
                continue
    raise Aviso("Hay demasiados archivos con ese nombre.")


def buscar(tema):
    # Drive indexa nombres y texto. Un término por cláusula permite coincidencias parciales.
    palabras = re.findall(r"[\w.-]+", tema)[:8]
    palabras = [p for p in palabras if normalizar(p) not in ("de","los","las","un","una","sobre","del","el","la","mis","con","para","y")]
    q = "trashed=false and mimeType!='application/vnd.google-apps.folder' and mimeType!='application/vnd.google-apps.shortcut'"
    base = q
    if palabras:
        q += " and (" + " or ".join(f"(name contains '{p}' or fullText contains '{p}')" for p in palabras) + ")"
    tipos = {"pdf":"application/pdf","fotos":"image/","imagenes":"image/","videos":"video/"}
    if normalizar(tema) in tipos:
        q = base + " and mimeType contains '" + tipos[normalizar(tema)] + "'"
    filas = servicio_drive(interactivo=False).files().list(q=q, orderBy="modifiedTime desc", pageSize=100,
        fields="files(id,name,mimeType,modifiedTime,size,version)").execute().get("files", [])
    def puntuar(f):
        nombre = normalizar(f["name"])
        return (normalizar(tema) in nombre, sum(normalizar(p) in nombre for p in palabras))
    return sorted(filas, key=puntuar, reverse=True)[:10]


def descargar(item, limite):
    archivos = servicio_drive(interactivo=False).files()
    actual = archivos.get(fileId=item["id"],fields="name,version,size,mimeType,trashed").execute()
    if actual.get("trashed") or any(actual.get(k) != item.get(k) for k in ("name","version","mimeType")):
        raise Aviso("El archivo cambió. Vuelve a buscarlo para elegir la versión actual.")
    if int(actual.get("size",0)) > limite:
        raise Aviso("El archivo supera el límite de este destino. Prueba descargar en la PC o usar KDE.")
    nombre, tipo = item["name"], item["mimeType"]
    if tipo in EXPORTAR:
        mime, ext = EXPORTAR[tipo]
        req = archivos.export_media(fileId=item["id"], mimeType=mime)
        if not nombre.lower().endswith(ext):
            nombre += ext
    elif tipo.startswith("application/vnd.google-apps."):
        raise Aviso("Sora todavía no puede exportar este tipo de archivo de Google.")
    else:
        req = archivos.get_media(fileId=item["id"])
    def escribir(f):
        from googleapiclient.http import MediaIoBaseDownload
        descarga = MediaIoBaseDownload(f, req, chunksize=2**20)
        listo = False
        while not listo:
            _, listo = descarga.next_chunk(num_retries=2)
            if f.tell() > limite:
                raise Aviso("La descarga supera el límite permitido para ese destino.")
    return guardar(nombre, "Drive", escribir, limite)


def firma(stat):
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def carpeta_destino(texto):
    if not re.search(r"\bcarpeta\b", texto, re.I):
        return ""
    m = re.search(r'\bcarpeta\s+(?:(?:llamada|con el nombre(?: de)?)\s+)?'
                  r'(?:"([^"]+)"|“([^”]+)”|«([^»]+)»|([\w][\w .-]*?))'
                  r'(?:\s+por favor)?[.!]?\s*$', texto, re.I)
    nombre = next((x.strip() for x in m.groups() if x), "") if m else ""
    if not nombre or limpio(nombre) != nombre or normalizar(nombre) in ("llamada","de drive"):
        raise Aviso('Indica la carpeta entre comillas, por ejemplo «registros de Sora».')
    return nombre


def carpeta_raiz(api, nombre):
    from modulo_cuenta import CARPETA, escapar
    q = f"'root' in parents and trashed=false and mimeType='{CARPETA}' and name='{escapar(nombre)}'"
    resultado = api.list(q=q, pageSize=2, fields="nextPageToken,files(id,name,shared,ownedByMe)").execute()
    filas = resultado.get("files", [])
    if len(filas) > 1 or resultado.get("nextPageToken"):
        raise Aviso("Hay varias carpetas posibles. Usa un nombre único en Mi unidad.")
    if filas:
        if filas[0].get("shared") or not filas[0].get("ownedByMe"):
            raise Aviso("Esa carpeta no es privada y propia. Elige otra para la subida.")
        return filas[0]["id"]
    return api.create(body={"name":nombre, "mimeType":CARPETA, "parents":["root"]},
                      fields="id").execute()["id"]


def subir(ruta, esperado, carpeta=""):
    from googleapiclient.http import MediaIoBaseUpload
    with os.fdopen(os.open(ruta, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb") as f:
        if firma(os.fstat(f.fileno())) != esperado:
            raise Aviso("El archivo cambió desde la confirmación. Vuelve a pedir la subida.")
        medio = MediaIoBaseUpload(f, mimetypes.guess_type(ruta.name)[0] or "application/octet-stream",
                                 chunksize=4*1024*1024, resumable=True)
        api = servicio_drive(interactivo=False).files()
        body = {"name":ruta.name}
        if carpeta:
            body["parents"] = [carpeta_raiz(api, carpeta)]
        archivo = api.create(body=body,
                    media_body=medio,fields="id,name").execute()
    if not archivo.get("id"):
        raise Aviso("Drive no confirmó la subida. Revisa Mi unidad antes de repetir.")
    return "Subí «" + limpio(archivo["name"]) + "» a Mi unidad" + ("/" + carpeta if carpeta else "") + "."


def recientes(foto):
    carpeta = Path(os.getenv("SORA_KDE_DESCARGAS") or descargas()).expanduser()
    if not carpeta.is_dir():
        return []
    archivos = []
    for f in carpeta.iterdir():
        if f.is_symlink() or not f.is_file() or f.name.startswith("."):
            continue
        if foto and f.suffix.lower() not in FOTOS:
            continue
        if re.search(r"client_secret|credentials|token\.json|\.part$|\.crdownload$|\.pem$|\.key$|\.env$", f.name, re.I):
            continue
        info = f.stat()
        # KDE puede conservar la fecha original de la cámara, pero ctime cambia al recibir.
        if 0 < info.st_size <= MAX and 0 <= time.time()-info.st_ctime <= 3600:
            archivos.append((info.st_ctime_ns, f))
    return [f for _,f in sorted(archivos, reverse=True)[:10]]


def destino(frase):
    if re.search(r"\b(telegram|aqui|aca|este chat)\b", frase):
        return "telegram"
    if re.search(r"\b(kde|kdeconnect|celular|movil|telefono|cel)\b", frase):
        return "kde"
    if re.search(r"\b(pc|computadora|laptop|ordenador)\b", frase):
        return "pc"
    return ""


def numero(frase):
    ordinales = "primer segundo tercer cuarto quinto sexto septimo octavo noveno decimo".split()
    for i, palabra in enumerate(ordinales, 1):
        if re.search(r"\b"+palabra.rstrip("o")+r"[ao]?\b", frase):
            return i
    m = re.search(r"\b(\d{1,2})\b", frase)
    return int(m[1]) if m else None


def interpretar(texto, hay_lista, adjunto):
    """Extrae intención y tema, sin enviar al modelo nombres de archivos ni resultados."""
    import modulo_cerebro
    prompt = """Interpreta solo transferencias y búsquedas de archivos de Google Drive.
Devuelve JSON {"accion":"buscar|subir|elegir|otra","tema":"palabras clave literales sin verbos ni destinos","numero":0,"destino":"kde|telegram|pc|","origen":"telegram|kde|","foto":false}.
Buscar incluye localizar para descargar y listar recientes (tema vacío). Para una búsqueda general usa solo las palabras importantes del tema. Si elige un resultado usa elegir con número contando desde 1. Para llevar algo de Drive al teléfono usa kde, para enviarlo a este chat usa telegram. Subir es desde un adjunto de Telegram o una transferencia de KDE a Drive. No inventes rutas, números ni destinatarios. Si solo pregunta por otras cosas usa otra."""
    try:
        salida = modulo_cerebro.consultar(prompt+f" Hay lista: {hay_lista}. Hay adjunto: {adjunto}.",
                          texto, json_mode=True, usar_historial=False, max_tokens=150, timeout=5)
        datos = json.loads(salida or "{}")
        return datos if isinstance(datos,dict) else {}
    except (ValueError,TypeError):
        return {}


class Sesion:
    def __init__(self, enviar_chat=None, mostrar=None):
        from modulo_cuenta import Cuenta
        self.cuenta = Cuenta(self)
        self.enviar_chat = enviar_chat
        self.mostrar = mostrar
        self.lock = threading.RLock()
        self.adjunto = None
        self.candidatos = []
        self.filas = []
        self.hasta = 0
        self.preferido = ""
        self.elegido = None

    def recibir(self, ruta):
        with self.lock:
            self.cuenta.contexto = ""
            self.adjunto = (ruta,time.monotonic()+1800) if ruta else None
            self.filas = []
            self.candidatos = []
            self.elegido = None

    def preparar(self, texto, confirmar_busqueda=False, adjuntar=False):
        with self.lock:
            resultado = self.cuenta.preparar(texto, adjuntar)
            if resultado is not None:
                return TextoCuenta(resultado) if isinstance(resultado, str) else resultado
            return self._preparar(texto, confirmar_busqueda)

    def _preparar(self, texto, confirmar_busqueda):
        frase = normalizar(texto).strip(" .¿?¡!")
        drive = bool(re.search(r"\b(?:drive|mi nube|la nube)\b",frase))
        adj = bool(self.adjunto and self.adjunto[1] > time.monotonic())
        lista = bool((self.filas or self.candidatos) and time.monotonic() < self.hasta)
        dest = destino(frase)
        n = numero(frase)
        origen = "kde" if re.search(r"\b(kde|kdeconnect)\b",frase) else "telegram" if "telegram" in frase else ""
        foto = bool(re.search(r"\b(foto\w*|imagen\w*|captura\w*)\b",frase))
        subida = re.search(r"\b(sub[ie]\w*|guard\w*|carga\w*|respalda\w*)\b",frase)
        referencia = re.search(r"\b(ese|esa|este|esta|mismo|opcion|resultado|numero|archivo|documento)\b|\b(?:descarga|baja|manda|envia|pasa|trae)(?:me|se)?l[oa]\b",frase)
        seleccion = n is not None and (re.fullmatch(r"\d{1,2}",frase) or re.search(
            r"\b(el|la|opcion|resultado|numero|archivo|documento|quiero|elige|selecciona|dame|elegir|descarga\w*|pasa\w*|envia\w*|manda\w*|baja\w*)\b",frase))
        solo_destino = dest and re.fullmatch(r"(?:(?:por|en|a|al|mi|el|la|mejor|aqui|este) )*(?:kde(?: connect)?|telegram|aqui|chat|celular|telefono|movil|pc|computadora|laptop)(?: por favor)?",frase)
        seguimiento = lista and (seleccion or solo_destino or (referencia and (dest or re.search(r"descarg|baj|manda|envia|pasa|trae",frase))))
        aludir_adjunto = adj and subida and re.search(r"\b(?:subel[oa]|subirl[oa]|guardal[oa]|cargal[oa]|respalda(?:lo|la)|foto|imagen|archivo|documento|adjunto|pdf|esto)\b",frase)
        if not (drive or aludir_adjunto or seguimiento or frase.startswith(("/subir","/buscar "))):
            return None
        from modulo_agente import activo
        if not activo("DRIVE"):
            return "Drive está desactivado."
        if drive and re.search(r"\b(crea|crear|lee|leer|redacta)\b",frase) and not subida:
            return None
        if self.candidatos and lista and seleccion and not drive:
            if not 1 <= n <= len(self.candidatos):
                return "Indica un número de la última lista de Descargas."
            ruta, estado, carpeta = self.candidatos[n-1]
            return self._plan_subida(ruta, estado, "Descargas, posible recepción de KDE Connect", carpeta)
        if subida or frase.startswith("/subir"):
            return self._subida(origen, foto, adj, carpeta_destino(texto))
        if seguimiento and (not drive or seleccion):
            return self._elegir(n,dest,frase)
        if frase.startswith("/buscar "):
            tema = texto.split(maxsplit=1)[1]
        elif frase in ("drive","/drive","lista archivos de drive","mis archivos de drive"):
            tema = ""
        else:
            datos = interpretar(texto,lista,adj)
            op = datos.get("accion")
            if op == "otra":
                return None
            if op == "subir":
                return self._subida(origen or datos.get("origen"),foto or datos.get("foto") is True,adj,carpeta_destino(texto))
            if not dest and datos.get("destino") in ("pc","kde","telegram"):
                dest = datos["destino"]
            if op == "elegir" and lista:
                return self._elegir(n,dest,frase)
            tema = datos.get("tema") if op=="buscar" else None
            if not isinstance(tema,str):
                tema = re.sub(r"^.*?\bdrive\b\s*(?:sobre |algo de |algo sobre |relacionado con )?", "", frase)
                tema = re.split(r"\s+y\s+(?:manda|pasa|descarga|envia)",tema)[0]
                if not tema:
                    return "¿Qué tema busco en Drive? También puedes usar /buscar y el tema."
        if confirmar_busqueda:
            def consultar():
                with self.lock:
                    return self._lista(tema, dest)
            pregunta = f"¿Busco «{tema[:140]}» en Drive?" if tema else "¿Listo tus archivos recientes de Drive?"
            return Plan(pregunta, consultar, controles=("DRIVE",))
        return self._lista(tema, dest)

    def _lista(self,tema,dest):
        self.cuenta.contexto="drive"
        self.filas = []
        self.candidatos = []
        self.elegido = None
        self.preferido = dest
        self.filas = buscar(tema[:140])
        self.hasta = time.monotonic()+900
        if not self.filas:
            return "No encontré archivos en Drive. Prueba con otro tema o parte del nombre."
        nombres = [f"{i}. {limpio(f['name'])} · {f.get('modifiedTime','')[:10]}" for i,f in enumerate(self.filas,1)]
        return "Resultados de Drive\n"+"\n".join(nombres)+"\nElige un número. Puedes decir «el 2 por KDE», «el primero aquí» o «descarga el 3 en la PC»."

    def _subida(self, origen, foto, adj, carpeta):
        if origen == "telegram" and not adj:
            return "Envíame el archivo por Telegram de nuevo. Conservo la referencia 30 minutos."
        if origen != "kde" and adj:
            ruta = self.adjunto[0]
            if foto and ruta.suffix.lower() not in FOTOS:
                return "El último adjunto de Telegram no es una foto. Vuelve a enviarla."
            aviso = "Telegram"
        else:
            candidatos = recientes(foto)
            if not candidatos:
                return "No encuentro una transferencia reciente en Descargas. Envíamela por Telegram o revisa la carpeta de KDE Connect."
            if len(candidatos) > 1:
                self.filas = []
                self.elegido = None
                self.candidatos = [(f, firma(f.stat()), carpeta) for f in candidatos]
                self.hasta = time.monotonic()+900
                nombres = [f"{i}. {limpio(f.name)} · {estado[2]:,} bytes"
                           for i,(f,estado,_) in enumerate(self.candidatos,1)]
                return "Hay varias descargas recientes. ¿Cuál llegó por KDE Connect? Elige un número.\n"+"\n".join(nombres)
            ruta = candidatos[0]
            aviso = "Descargas, posible recepción de KDE Connect. Verifica el nombre"
        return self._plan_subida(ruta, firma(ruta.stat()), aviso, carpeta)

    def _plan_subida(self, ruta, estado, aviso, carpeta=""):
        destino = f"Mi unidad/{carpeta} (crearé la carpeta si falta)" if carpeta else "Mi unidad"
        return Plan(f"¿Subo «{limpio(ruta.name)}» ({estado[2]:,} bytes) a {destino}? Origen: {aviso}.", lambda: subir(ruta,estado,carpeta), controles=("DRIVE",))

    def _elegir(self,n,dest,frase):
        if n is None:
            n = self.elegido or (1 if len(self.filas)==1 else None)
        if not n or not 1 <= n <= len(self.filas):
            return "Indica un número de la última lista de Drive."
        self.elegido = n
        item = self.filas[n-1].copy()
        nombre = limpio(item["name"])
        dest = dest or self.preferido or ("pc" if re.search(r"descarg|baja",frase) else "")
        if not dest:
            return f"Elegiste «{nombre}». ¿Lo descargo en la PC, te lo envío por KDE Connect o por Telegram?"
        self.preferido = dest
        if dest=="telegram" and not self.enviar_chat:
            return "Telegram no está vinculado."
        def ejecutar():
            ruta = descargar(item, MAX_CHAT if dest=="telegram" else MAX)
            informe = f"Guardé «{ruta.name}» en Descargas/Sora/Drive."
            if dest=="kde":
                avisos = []
                telefono.enviar({"tipo":"archivo","contenido":str(ruta)},avisos.append,{"mostrar":self.mostrar})
                informe += " " + " ".join(avisos)
            elif dest=="telegram":
                try:
                    self.enviar_chat(ruta)
                    informe += " Telegram aceptó el archivo."
                except Exception:
                    informe += " No pude verificar el envío por Telegram."
            return informe
        formato = EXPORTAR.get(item.get("mimeType"))
        detalle = " como " + formato[1][1:].upper() if formato else ""
        return Plan(f"¿Descargo «{nombre}»{detalle}" + (" en la PC?" if dest=="pc" else " y lo envío a "+DESTINOS[dest]+"?"),ejecutar, controles=("DRIVE",))


def seguro(fn):
    try:
        return fn()
    except (Aviso, telefono.Aviso) as e:
        return str(e)
    except Exception as e:
        print("[Drive]",type(e).__name__)
        return "No pude completar la operación. Revisa la conexión, los permisos de Google y la vinculación en la PC."
