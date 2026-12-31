"""Envíos al dispositivo configurado. No se elige otro teléfono si se desconecta."""
import os
from pathlib import Path
import re
import subprocess
import time
import threading
from urllib.parse import unquote, urlsplit

from modulo_local import programa
from sora_comun import entorno_limpio, normalizar


class Aviso(Exception):
    pass


def dispositivo():
    valor = os.getenv("SORA_KDE_ID", "").strip()
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", valor):
        raise Aviso("Elige el teléfono emparejado en Configuración → Conexiones → Teléfono.")
    return valor


def cli(*args):
    exe, env = programa("kdeconnect-cli")
    try:
        r = subprocess.run([exe, *args], capture_output=True, text=True, env=env, timeout=15)
    except FileNotFoundError as error:
        raise Aviso("Falta instalar KDE Connect en la computadora.") from error
    except subprocess.TimeoutExpired as error:
        raise Aviso("KDE Connect tardó demasiado. Revisa el teléfono antes de repetir el envío.") from error
    if r.returncode:
        detalle = normalizar(r.stderr + r.stdout)
        if "dbus" in detalle or "d-bus" in detalle:
            raise Aviso("No puedo acceder a KDE Connect desde esta sesión del escritorio.")
        if "plugin" in detalle or "complemento" in detalle:
            raise Aviso("Comprueba que el complemento solicitado esté activo en KDE Connect en ambos equipos.")
        raise Aviso("KDE Connect rechazó la operación. Revisa la conexión y el complemento en el teléfono.")
    return r.stdout.strip()


def conectado(ident):
    return ident in cli("--list-available", "--id-only").splitlines()


def asegurar(ident, refrescar=False):
    if not refrescar and conectado(ident):
        return
    cli("--refresh")
    for espera in (.4, .8, 1.5):
        time.sleep(espera)
        if conectado(ident):
            return
    conocido = ident in cli("--list-devices", "--id-only").splitlines()
    estado = "El teléfono sigue registrado pero está desconectado." if conocido else "No encuentro el teléfono configurado."
    raise Aviso(estado + " Abre KDE Connect en el celular y comprueba que ambos equipos estén en la misma red.")


def bateria(ident):
    def propiedad(nombre):
        r = subprocess.run(["qdbus6", "org.kde.kdeconnect", "/modules/kdeconnect/devices/"+ident+"/battery",
                            "org.kde.kdeconnect.device.battery."+nombre], capture_output=True,
                           text=True, timeout=5, env=entorno_limpio())
        if r.returncode:
            raise Aviso("No recibí la batería. Revisa el complemento de batería en KDE Connect.")
        return r.stdout.strip()
    carga = propiedad("charge")
    if not carga.isdigit() or int(carga) > 100:
        raise Aviso("El teléfono aún no ha informado la carga.")
    return f"Batería del teléfono al {carga} %." + (" Está cargando." if propiedad("isCharging") == "true" else "")


def control(accion):
    if accion == "listar":
        return cli("--list-devices", "--name-only") or "No hay dispositivos registrados."
    ident = dispositivo()
    asegurar(ident, accion == "reconectar")
    if accion in ("estado", "reconectar"):
        return "El teléfono está vinculado y conectado."
    if accion == "bateria":
        return bateria(ident)
    opciones = {"ping":"--ping", "sonar":"--ring", "notificaciones":"--list-notifications",
                "bloquear":"--lock", "comandos":"--list-commands", "cifrado":"--encryption-info",
                "montar":"--mount", "carpeta":"--get-mount-point"}
    if accion not in opciones:
        raise Aviso("Acción de teléfono desconocida.")
    salida = cli("--device", ident, opciones[accion])
    if accion == "notificaciones":
        return salida or "No hay notificaciones disponibles."
    return salida or "KDE Connect aceptó la solicitud."


def resolver(valor):
    """Respeta la ruta exacta y solo corrige nombres con una coincidencia inequívoca."""
    from modulo_vision import obtener_ruta_escritorio
    ruta = Path(valor.strip().strip('"')).expanduser()
    if not ruta.name or ".." in ruta.parts:
        raise Aviso("Indica la ruta del archivo.")
    escritorio = Path(obtener_ruta_escritorio())
    if not ruta.is_absolute():
        if normalizar(ruta.parts[0]) in ("escritorio", "desktop"):
            ruta = escritorio.joinpath(*ruta.parts[1:])
        elif len(ruta.parts) == 1:
            opciones = [d for d in (escritorio, Path.home()/"Descargas", Path.home()/"Documentos")
                        if d.is_dir() and any(f.name.casefold() == ruta.name.casefold() for f in d.iterdir())]
            if len(opciones) > 1:
                raise Aviso("Hay varios archivos con ese nombre. Indica la carpeta.")
            ruta = (opciones or [escritorio])[0] / ruta
        else:
            ruta = Path.home() / ruta
    actual = Path(ruta.anchor)
    for parte in ruta.parts[1:]:
        siguiente = actual / parte
        if not siguiente.exists():
            candidatos = [f for f in actual.iterdir() if f.name.casefold() == parte.casefold()]
            if len(candidatos) != 1:
                raise Aviso("No pude identificar un único archivo. Revisa el nombre y la carpeta.")
            siguiente = candidatos[0]
        actual = siguiente
    if not actual.is_file():
        raise Aviso("Necesito un archivo, no una carpeta.")
    return actual.resolve(strict=True)


def captura():
    from datetime import datetime
    from modulo_vision import _grim, obtener_ruta_escritorio
    ruta = Path(obtener_ruta_escritorio()) / datetime.now().strftime("Captura_Sora_%Y%m%d_%H%M%S_%f.png")
    if not _grim(str(ruta)) or not ruta.is_file() or not ruta.stat().st_size:
        raise Aviso("No pude tomar la captura de la pantalla activa.")
    return ruta


def portapapeles():
    def pegar(*opciones):
        r = subprocess.run(["wl-paste", *opciones], capture_output=True, timeout=5, env=entorno_limpio())
        if r.returncode:
            raise Aviso("Copia un texto, enlace, imagen o archivo y vuelve a pedir el envío.")
        return r.stdout
    tipos = pegar("--list-types").decode().splitlines()
    if "text/uri-list" in tipos:
        enlaces = [l for l in pegar("--type", "text/uri-list").decode().splitlines() if l and not l.startswith("#")]
        if len(enlaces) != 1:
            raise Aviso("Selecciona un solo archivo o enlace.")
        uri = urlsplit(enlaces[0])
        if uri.scheme == "file" and uri.netloc in ("", "localhost"):
            return "archivo", unquote(uri.path)
        return "enlace", enlaces[0]
    if "image/png" in tipos:
        from modulo_vision import obtener_ruta_escritorio
        from tempfile import NamedTemporaryFile
        datos = pegar("--type", "image/png")
        if not datos.startswith(b"\x89PNG\r\n\x1a\n"):
            raise Aviso("No pude leer la imagen copiada.")
        with NamedTemporaryFile(dir=obtener_ruta_escritorio(), prefix="Portapapeles_Sora_", suffix=".png", delete=False) as f:
            f.write(datos)
            return "archivo", f.name
    if any(t.startswith("text/plain") for t in tipos):
        texto = pegar("--no-newline", "--type", "text").decode()
        return ("enlace" if texto.startswith(("https://", "http://")) else "texto"), texto
    raise Aviso("Copia primero el texto, enlace, imagen o archivo al que te refieres.")


def ultima_captura():
    from modulo_vision import obtener_ruta_escritorio
    archivos = [f for f in Path(obtener_ruta_escritorio()).glob("Captura_Sora_*.png")
                if f.is_file() and not f.is_symlink()]
    if not archivos:
        raise Aviso("No encontré capturas de Sora en el escritorio.")
    return max(archivos, key=lambda f: f.stat().st_mtime_ns)


TIPOS = {"archivo", "captura", "ultima_captura", "portapapeles", "texto", "enlace", "aviso"}


def valido(p):
    tipo = p.get("tipo")
    contenido = p.get("contenido", "")
    return (isinstance(tipo, str) and tipo in TIPOS and isinstance(contenido, str)
            and (not contenido if tipo in ("captura", "ultima_captura", "portapapeles") else bool(contenido.strip())))


def confirmar(p):
    tipo = p.get("tipo")
    if tipo == "ultima_captura":
        return "¿Envío al teléfono la captura más reciente que guardó Sora en el escritorio?"
    if tipo == "captura":
        return "¿Tomo una captura del monitor activo, la guardo en el escritorio y la envío a tu teléfono?"
    if tipo == "portapapeles":
        return "¿Envío al teléfono lo que haya en el portapapeles al confirmar? Las imágenes se guardan en el escritorio."
    return f"¿Envío a tu teléfono este {tipo}? {p.get('contenido', '')}"


def revisar_transferencia(inicio, mostrar):
    # El registro de KDE no identifica el archivo. No atribuir el error a un envío concreto.
    try:
        r = subprocess.run(["journalctl", "--user", "_COMM=kdeconnectd", "--no-pager", "-o", "cat",
                            "--since", f"@{inicio:.6f}", "--grep", "CompositeUploadJob::"],
                           capture_output=True, text=True, timeout=5, env=entorno_limpio())
    except (OSError, subprocess.SubprocessError):
        return
    if "no connection received" in r.stdout:
        mostrar("KDE Connect registró un fallo de transferencia. El teléfono no se conectó al puerto de envío. Revisa la red y el cortafuegos.")
    elif "Error opening a port" in r.stdout:
        mostrar("KDE Connect no pudo abrir un puerto para transferir archivos.")


def enviar(p, hablar, ctx):
    try:
        if not valido(p):
            raise Aviso("¿Qué quieres enviar al teléfono?")
        ident = dispositivo()
        asegurar(ident)
        tipo, dato = p["tipo"], p.get("contenido", "")
        if tipo == "portapapeles":
            tipo, dato = portapapeles()
        if tipo == "captura":
            tipo, dato = "archivo", str(captura())
        if tipo == "ultima_captura":
            tipo, dato = "archivo", str(ultima_captura())
        if tipo == "archivo":
            dato = str(resolver(dato))
        if tipo == "enlace":
            url = urlsplit(dato)
            if url.scheme not in ("https", "http") or not url.hostname or any(c.isspace() for c in dato):
                raise Aviso("Necesito un enlace web válido.")
        if not dato.strip() or len(dato.encode()) > 64000 or "\x00" in dato:
            raise Aviso("El contenido está vacío o es demasiado largo. Prueba enviar un archivo.")
        opcion = {"archivo":"--share", "enlace":"--share", "texto":"--share-text", "aviso":"--ping-msg"}[tipo]
        inicio = time.time()
        cli("--device", ident, opcion, dato)
        if tipo == "archivo":
            if ctx.get("mostrar"):
                aviso = threading.Timer(24, revisar_transferencia, args=(inicio, ctx["mostrar"]))
                aviso.daemon = True
                aviso.start()
            hablar("KDE Connect inició la transferencia. La recepción aún no está confirmada.")
        else:
            hablar("KDE Connect aceptó la solicitud.")
        return True
    except Aviso as error:
        hablar(str(error))
    except (OSError, ValueError, subprocess.SubprocessError):
        hablar("No pude leer o compartir ese contenido. Revisa la ruta y los permisos.")
    return False


HABILIDAD = {"params":{"tipo":"archivo/captura/ultima_captura/portapapeles/texto/enlace/aviso",
                       "contenido":"ruta o texto literal. Omitir en ambas capturas y portapapeles"},
             "desc":"Compartir directamente con mi teléfono por KDE Connect. Captura y envío en una acción.",
             "siempre_visible":True, "validar":valido, "confirmar":confirmar, "fn":enviar}


def _reproductor(ident, nombre, valor=None):
    ruta = "/modules/kdeconnect/devices/" + ident + "/mprisremote"
    interfaz = "org.kde.kdeconnect.device.mprisremote"
    if valor is None:
        args = ["qdbus6", "org.kde.kdeconnect", ruta, interfaz + "." + nombre]
    else:
        args = ["busctl", "--user", "set-property", "org.kde.kdeconnect", ruta, interfaz,
                nombre, "i" if nombre == "volume" else "s", str(valor)]
    r = subprocess.run(args, env=entorno_limpio(), capture_output=True, text=True, timeout=5)
    if r.returncode:
        raise Aviso("No pude acceder al reproductor del teléfono. Revisa el control multimedia en KDE Connect.")
    return r.stdout.strip()


def ajustar_volumen(ident, nivel):
    _reproductor(ident, "requestPlayerList")
    for _ in range(4):
        time.sleep(.25)
        disponibles = _reproductor(ident, "playerList").splitlines()
        if disponibles:
            break
    if not disponibles:
        raise Aviso("El teléfono no anuncia un reproductor. Inicia música o un vídeo en él y revisa el control multimedia de KDE Connect.")
    actual = _reproductor(ident, "player")
    if actual not in disponibles:
        if len(disponibles) != 1:
            raise Aviso("Hay varios reproductores. Deja uno activo en el teléfono.")
        _reproductor(ident, "player", disponibles[0])
        time.sleep(.5)
    previo = int(_reproductor(ident, "volume"))
    if nivel == "consultar":
        return f"El reproductor del teléfono informa un volumen de {previo} %."
    if nivel in ("subir", "bajar"):
        nivel = min(100, max(0, previo + (10 if nivel == "subir" else -10)))
    _reproductor(ident, "volume", nivel)
    for _ in range(5):
        time.sleep(.4)
        if _reproductor(ident, "volume") == str(nivel):
            return f"El reproductor del teléfono informa un volumen de {nivel} %."
    raise Aviso("El reproductor no confirmó el nivel solicitado. KDE Connect no controla el volumen general de Android.")


def nivel_valido(p):
    nivel = p.get("nivel")
    return (type(nivel) is int and 0 <= nivel <= 100) or nivel in ("subir", "bajar", "consultar")


def volumen(p, hablar, ctx):
    try:
        if not nivel_valido(p):
            raise Aviso("Indica un volumen de 0 a 100.")
        ident = dispositivo()
        asegurar(ident)
        hablar(ajustar_volumen(ident, p["nivel"]))
        return True
    except Aviso as error:
        hablar(str(error))
    except (ValueError, OSError, subprocess.SubprocessError):
        hablar("No pude comprobar el volumen del reproductor del teléfono.")
    return False


def confirmar_volumen(p):
    nivel = p.get("nivel")
    if nivel == "consultar":
        return None
    if nivel in ("subir", "bajar"):
        return f"¿Quieres {nivel} diez puntos el volumen multimedia del teléfono?"
    return f"¿Ajusto el volumen multimedia del teléfono al {nivel} %?"


VOLUMEN = {"params":{"nivel":"entero 0 a 100 o subir/bajar/consultar"},
           "desc":"Volumen multimedia del celular mediante su reproductor activo. Máximo 100.",
           "siempre_visible":True, "validar":nivel_valido, "confirmar":confirmar_volumen, "fn":volumen}
