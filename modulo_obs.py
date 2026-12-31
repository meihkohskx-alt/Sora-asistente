"""Grabaciones solicitadas por Sora. Las confirmaciones y las copias son por canal."""
from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import signal
import socket
import subprocess
import threading
import time
import tempfile

from configurar_obs import TEMP, NOMBRE
import modulo_drive as drive
import modulo_permisos as permisos
import modulo_telefono as telefono
from sora_comun import normalizar, extraer_numero, entorno_limpio


class Aviso(Exception):
    pass


@dataclass(frozen=True)
class Pedido:
    segundos: int = 0
    sonido: bool = False
    micro: bool = False
    destino: str = ""
    guardar: str = "preguntar"


def interpretar(texto, canal):
    frase = normalizar(texto).strip(" ¿?!.")
    if not re.search(r"\b(grab\w*|obs|clip|filma\w*|registr\w*|video|captura\w*|filmacion)\b", frase):
        return None
    if re.search(r"\b(detener|deten|para|parar|termina|finaliza|corta|deja de)\s+(?:la |el |de )?(?:grab|video|clip|obs)",frase):
        return "detener"
    if re.search(r"\b(pausa|pausar|suspende)\b",frase):
        return "pausar"
    if re.search(r"\b(reanuda\w*|continua\w*|retoma\w*)\b",frase):
        return "reanudar"
    if re.search(r"\b(estado|grabando|cuanto lleva|esta activo)\b",frase) and not re.search(r"\b(graba|empieza|inicia)\b",frase):
        return "estado"
    if re.search(r"\b(no grab\w*|no quiero grabar|no me grabes|no hagas|no inicies)\b",frase):
        return None
    directa = re.search(r"\b(graba|grabame|grabar|grabes|filma|filmame|inicia la grabacion|empieza la grabacion)\b",frase)
    if not directa and not (re.search(r"\b(clip|video|obs|filmacion|grabacion)\b",frase) and
                            re.search(r"pantalla|escritorio|monitor|segundos|minutos|hazme|inicia|empieza",frase)):
        return None
    if re.search(r"\b(camera|camara|webcam)\b",frase) and "sin camara" not in frase:
        raise Aviso("La colección de Sora solo captura la pantalla. No incluye la cámara.")
    if re.search(r"\b(ultimos|anteriores|hace)\b",frase):
        raise Aviso("No tengo una grabación previa. Puedo grabar a partir de ahora.")
    if re.search(r"\b(solo (?:el )?audio|solo (?:la )?voz|nota de voz|audio sin pantalla)\b",frase):
        raise Aviso("Este modo registra vídeo de la pantalla. Puedes añadir sonido o micrófono.")
    neg = r"(?:sin|no(?: (?:grab\w*|incluy\w*|uses|con|actives|quiero))?|ni|excepto) (?:el |mi |la )?"
    micro = bool(re.search(r"\b(microfono|micro|mic|mi voz|mi narracion)\b",frase))
    micro &= not bool(re.search(neg+r"(microfono|micro|mic|voz)\b",frase))
    micro &= not bool(re.search(r"\b(microfono|micro|mic|voz) (?:no|apagado|desactivado|silenciado)\b",frase))
    audio = re.sub(r"\b(?:audio|sonido) (?:del? |de mi )?(?:microfono|micro|mic|voz)\b","",frase)
    sonido = bool(re.search(r"\b(sonido|audio|lo que se escucha|lo que suena|con musica)\b",audio))
    sonido &= not bool(re.search(neg+r"(?:el )?(audio|sonido|musica)\b",audio))
    sonido &= not bool(re.search(r"\b(audio|sonido) (?:no|apagado|desactivado|silenciado)\b",audio))
    if re.search(r"\b(?:solo|solamente|unicamente) (?:la )?pantalla\b",frase):
        micro = sonido = False
    destino = ""
    if "drive" in frase:
        destino = "drive"
    elif re.search(r"\b(kde|kdeconnect)\b",frase):
        destino = "kde"
    elif "telegram" in frase:
        destino = "telegram"
    elif re.search(r"\b(manda\w*|envia\w*|pasam\w*|pasal\w*|compart\w*|hazmel\w* llegar)\b",frase):
        destino = "telegram" if canal=="telegram" else "kde"
    if re.search(r"\b(sin (?:mandar|enviar)|no (?:lo |me lo )?(?:mande|envie|comparta))",frase):
        destino = ""
    guardar = "preguntar"
    if re.search(r"\b(sin guardar|no (?:lo |la )?(?:guard|conserv)|descart|borr(?:a|e)l[oa]|eliminal[oa])",frase):
        guardar = "no"
    elif re.search(r"\b(guard\w*|conserv\w*|deja una copia)\b",frase) and ("drive" not in frase or re.search(r"\b(pc|local|computadora|copia)\b",frase)):
        guardar = "si"
    unidades = re.findall(r"\b(\d+|[a-z]+(?=\s))\s*(horas?|h|minutos?|mins?|m|segundos?|segs?|s)\b",frase)
    total = 0
    incompleto = False
    for valor,unidad in unidades:
        cantidad = extraer_numero(valor)
        if cantidad is None:
            incompleto = True
            continue
        total += cantidad * (3600 if unidad.startswith('h') else 60 if unidad.startswith('m') else 1)
    if incompleto or not directa or re.search(r"\b(media|medio|y medio|y media|(?:treinta|cuarenta|cincuenta) y \w+ segundos?)\b|\d[.,:]\d",frase):
        import modulo_cerebro
        try:
            dato = json.loads(modulo_cerebro.consultar(
                'Interpreta solo si el usuario pide empezar a grabar su pantalla ahora. Devuelve JSON {"grabar":true,"segundos":5}. Convierte la duración completa a segundos. Usa 0 si no da duración. Usa grabar false para preguntas, capturas de imagen, buscar vídeos o negaciones.',
                texto, json_mode=True, usar_historial=False, timeout=5, max_tokens=80) or "{}")
        except (ValueError,TypeError):
            dato = {}
        if not isinstance(dato,dict) or dato.get("grabar") is not True:
            return None
        if type(dato.get("segundos")) is int:
            total = dato["segundos"]
    if total < 0 or total > 3600 or (not total and (unidades or re.search(r"\d",frase))):
        raise Aviso("Indica una duración de 1 segundo a 60 minutos.")
    return Pedido(total,sonido,micro,destino,guardar)


# Solo vigilamos la instancia iniciada por Sora. Una grabación pausada cuenta como activa.
COMANDO_OBS = ["/usr/bin/obs", "--profile", NOMBRE, "--collection", NOMBRE, "--minimize-to-tray"]
_bloqueo_obs = threading.RLock()
_ocupado = False
_ultimo_uso = 0.0


def _minutos_inactivo():
    try:
        return max(0, int(os.getenv("SORA_OBS_CIERRE_MINUTOS", "10")))
    except ValueError:
        return 10


def _visible(pid):
    ventanas = subprocess.check_output(["hyprctl", "clients", "-j"], timeout=3, env=entorno_limpio())
    return any(v.get("pid") == pid and v.get("mapped", True) and not v.get("hidden")
               for v in json.loads(ventanas))


def _libre(c):
    return (c.get_profile_list().current_profile_name == NOMBRE
            and c.get_scene_collection_list().current_scene_collection_name == NOMBRE
            and not c.get_record_status().output_active
            and not c.get_stream_status().output_active
            and not c.get_virtual_cam_status().output_active
            and not any(salida["outputActive"] for salida in c.get_output_list().outputs))


def _vigilar(proceso, plazo):
    desde = time.monotonic()
    cliente = None
    try:
        while proceso.poll() is None:
            time.sleep(min(30, plazo))
            if proceso.poll() is not None:
                return
            try:
                if _ocupado or _visible(proceso.pid):
                    desde = time.monotonic()
                    continue
                cliente = cliente or conectar(False)
                if not _libre(cliente):
                    desde = time.monotonic()
                    continue
                with _bloqueo_obs:
                    if _ocupado or time.monotonic() - max(desde, _ultimo_uso) < plazo:
                        continue
                    if _visible(proceso.pid) or not _libre(cliente):
                        desde = time.monotonic()
                        continue
                    proceso.send_signal(signal.SIGINT)
                    print("[OBS] Solicitado cierre por inactividad.")
                    return
            except Exception as error:
                print("[OBS] Se aplaza el cierre", type(error).__name__)
                desde = time.monotonic()
                _desconectar(cliente)
                cliente = None
    finally:
        _desconectar(cliente)


def _desconectar(cliente):
    if cliente:
        try:
            cliente.disconnect()
        except Exception:
            pass


def _abrir_obs():
    proceso = subprocess.Popen(COMANDO_OBS, env=entorno_limpio(), stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, start_new_session=True)
    plazo = 60 * _minutos_inactivo()
    if plazo:
        threading.Thread(target=_vigilar, args=(proceso, plazo), daemon=True, name="sora-obs-cierre").start()
    return proceso


def conectar(abrir):
    import obsws_python as obs
    archivo = Path.home()/".config/obs-studio/plugin_config/obs-websocket/config.json"
    config = json.loads(archivo.read_text()) if archivo.is_file() else {}
    puerto = int(os.getenv("SORA_OBS_PORT") or config.get("server_port",4455))
    clave = os.getenv("SORA_OBS_PASSWORD") or config.get("server_password","")
    def disponible():
        with socket.socket() as s:
            s.settimeout(.35)
            return s.connect_ex(("127.0.0.1",puerto)) == 0
    if not disponible():
        if not abrir:
            raise Aviso("OBS está cerrado o su conexión local no está disponible.")
        if subprocess.run(["pgrep","-u",str(os.getuid()),"-x","obs"],capture_output=True).returncode:
            _abrir_obs()
        for _ in range(60):
            if disponible():
                break
            time.sleep(.35)
        else:
            raise Aviso("No pude conectar con OBS. Revisa si hay un diálogo pendiente en la PC.")
    return obs.ReqClient(host="127.0.0.1",port=puerto,password=clave,timeout=5)


def comprobar_escena(c):
    if c.get_current_program_scene().current_program_scene_name != NOMBRE:
        raise Aviso("Selecciona la escena Sora Pantalla en OBS.")
    items = [i for i in c.get_scene_item_list(NOMBRE).scene_items if i["sceneItemEnabled"]]
    if len(items)!=1 or items[0]["inputKind"]!="pipewire-screen-capture-source":
        raise Aviso("Necesito una única fuente de pantalla visible y sin cámara en Sora Pantalla.")
    transform = items[0]["sceneItemTransform"]
    return transform["sourceWidth"]>0 and transform["sourceHeight"]>0


def configurar_audio(c,p):
    especiales = c.get_special_inputs()
    activos = {getattr(especiales,k,None) for k in ("desktop1","desktop2","mic1","mic2","mic3","mic4")} - {None}
    if p.sonido and not especiales.desktop1:
        raise Aviso("No hay una entrada de audio del escritorio en OBS.")
    if p.micro and not especiales.mic1:
        raise Aviso("No hay un micrófono en OBS.")
    for nombre in activos:
        silencio = not ((nombre==especiales.desktop1 and p.sonido) or (nombre==especiales.mic1 and p.micro))
        c.set_input_mute(nombre,silencio)
        if c.get_input_mute(nombre).input_muted != silencio:
            raise Aviso("No pude comprobar los permisos de audio. No inicié la grabación.")


def preparar_obs(c):
    if (c.get_record_status().output_active or c.get_stream_status().output_active
            or c.get_virtual_cam_status().output_active):
        raise Aviso("OBS ya tiene una salida activa. No cambié tu sesión.")
    if c.get_profile_list().current_profile_name!=NOMBRE or c.get_scene_collection_list().current_scene_collection_name!=NOMBRE:
        raise Aviso("Selecciona el perfil y la colección «Sora Pantalla» en OBS. Dejé intacta tu sesión.")
    if c.get_profile_parameter("SimpleOutput","RecRB").parameter_value == "true" and c.get_replay_buffer_status().output_active:
        raise Aviso("El búfer de repetición de OBS está activo.")
    if Path(c.get_record_directory().record_directory).resolve()!=TEMP.resolve() or TEMP.is_symlink():
        raise Aviso("Revisa la carpeta temporal del perfil Sora Pantalla.")
    for _ in range(50):
        if comprobar_escena(c):
            return
        time.sleep(.4)
    raise Aviso("OBS aún no recibe imagen. Elige el monitor en el selector de Hyprland y vuelve a intentarlo.")


class Clip:
    def __init__(self,ruta,anteriores):
        self.ruta = Path(ruta)
        if (self.ruta.parent.resolve()!=TEMP.resolve() or self.ruta.is_symlink() or
            self.ruta.name in anteriores or not self.ruta.name.startswith("Sora_") or
            self.ruta.suffix.lower() not in (".mp4",".mkv",".mov",".webm",".flv",".ts") or
            not self.ruta.is_file() or not self.ruta.stat().st_size):
            raise Aviso("OBS devolvió un archivo inesperado. No lo envié ni lo borré.")
        self.firma = drive.firma(self.ruta.stat())

    def verificar(self):
        if self.ruta.is_symlink() or drive.firma(self.ruta.stat())!=self.firma:
            raise Aviso("El vídeo cambió. Lo dejé intacto.")

    def resolver(self, guardar):
        self.verificar()
        if not guardar:
            self.ruta.unlink()
            return "Descarté la copia temporal de la PC."
        destino = Path.home()/"Vídeos"/"Sora"
        destino.mkdir(mode=0o700,parents=True,exist_ok=True)
        for n in range(1000):
            archivo = destino/(self.ruta.name if not n else f"{self.ruta.stem}_{n}{self.ruta.suffix}")
            try:
                os.link(self.ruta,archivo)
            except FileExistsError:
                continue
            self.ruta.unlink()
            return f"Guardé {archivo.name} en Vídeos/Sora."
        raise Aviso("No encontré un nombre disponible para guardar el vídeo.")


def ajustar(clip,p):
    """Recorta la latencia de cierre de OBS y elimina la pista de audio si no se pidió."""
    clip.verificar()
    with tempfile.TemporaryDirectory(dir=TEMP) as trabajo:
        salida = Path(trabajo)/"video.mp4"
        args = ["ffmpeg","-nostdin","-v","error","-y","-i",str(clip.ruta),"-map","0:v:0"]
        args += ["-map","0:a:0"] if p.sonido or p.micro else ["-an"]
        if p.segundos:
            args += ["-t",str(p.segundos)]
        args += ["-c","copy","-movflags","+faststart","-f","mp4",str(salida)]
        subprocess.run(args,check=True,timeout=180,capture_output=True,env=entorno_limpio())
        if not os.stat(salida).st_size:
            raise Aviso("No pude verificar el vídeo procesado.")
        clip.verificar()
        if clip.ruta.suffix.lower() != ".mp4":
            raise Aviso("Selecciona MP4 híbrido en el perfil Sora Pantalla.")
        # Mover el resultado ya terminado sin dejar el original con audio.
        os.replace(salida,clip.ruta)
    return Clip(clip.ruta,set())


def grabar(p, detener, pausa, avisar):
    global _ocupado, _ultimo_uso
    with _bloqueo_obs:
        if _ocupado:
            raise Aviso("Ya hay una grabación de Sora en curso.")
        _ocupado = True
    try:
        return _grabar(p, detener, pausa, avisar)
    finally:
        with _bloqueo_obs:
            _ultimo_uso = time.monotonic()
            _ocupado = False


def _grabar(p, detener, pausa, avisar):
    c = conectar(True)
    propio = audio = False
    try:
        preparar_obs(c)
        audio = True
        configurar_audio(c,p)
        anteriores = {f.name for f in TEMP.iterdir()}
        if detener.is_set():
            raise Aviso("Cancelé el inicio de la grabación.")
        c.start_record()
        propio = True
        inicio = time.monotonic()
        activo = False
        while True:
            estado = c.get_record_status()
            if not estado.output_active:
                if activo or time.monotonic()-inicio>6:
                    propio = False
                    raise Aviso("OBS no sigue grabando. No voy a enviar un archivo sin verificar.")
                time.sleep(.1)
                continue
            if not activo:
                activo = True
                avisar("OBS está grabando la pantalla.")
            if detener.is_set() or time.monotonic()-inicio>7200 or estado.output_duration >= (p.segundos or 3600)*1000:
                break
            if estado.output_paused != pausa.is_set():
                (c.pause_record if pausa.is_set() else c.resume_record)()
            if not comprobar_escena(c):
                raise Aviso("Se perdió la imagen de pantalla. Detuve la grabación.")
            detener.wait(.1 if p.segundos and p.segundos*1000-estado.output_duration<1200 else .4)
        ruta = c.stop_record().output_path
        propio = False
        for _ in range(60):
            if not c.get_record_status().output_active and ruta and Path(ruta).is_file() and Path(ruta).stat().st_size:
                clip = Clip(ruta,anteriores)
                break
            time.sleep(.2)
        else:
            raise Aviso("OBS no terminó de escribir el archivo a tiempo.")
    finally:
        try:
            if propio:
                c.stop_record()
        finally:
            try:
                if audio:
                    configurar_audio(c,Pedido())
            finally:
                c.disconnect()
    return ajustar(clip,p)


class Gestor:
    def __init__(self):
        self.lock = threading.RLock()
        self.detener = threading.Event()
        self.pausa = threading.Event()
        self.hilo = None
        self.pendientes = {}
        self.enviar_chat = None
        self.origen = None
        self.fase = ""

    def cerrar(self):
        self.detener.set()
        if self.hilo and self.hilo.is_alive():
            self.hilo.join(4)

    def espera(self,canal):
        with self.lock:
            return canal in self.pendientes and self.pendientes[canal][1]

    def preparar(self,texto,canal,avisar):
        frase = normalizar(texto).strip(" ¿?¡!.,")
        with self.lock:
            pendiente = self.pendientes.get(canal)
            if pendiente:
                clip, directa = pendiente
                if re.fullmatch(r"(?:manda|envia|pasa|sube)(?:me)?(?:lo|la| (?:la grabacion|el video))(?: (?:por |a |al |a mi )?(?:drive|telegram|kde(?: connect)?|telefono|celular|movil|aqui))?",frase):
                    destino = "drive" if "drive" in frase else drive.destino(frase) or ("telegram" if canal=="telegram" else "kde")
                    if destino=="telegram" and not self.enviar_chat:
                        return "Telegram no está vinculado."
                    def reenviar():
                        with self.lock:
                            if self.pendientes.get(canal,(None,))[0] is not clip:
                                return "La copia temporal ya no está disponible."
                            _,mensaje = self._entregar(Pedido(destino=destino),clip,avisar)
                            self.pendientes[canal]=(clip,True)
                            return mensaje + " ¿Guardo también la grabación en la PC?"
                    self.pendientes[canal]=(clip,False)
                    return drive.Plan(f"¿Envío la última grabación a {destino}?",reenviar,
                                      controles=("DRIVE",) if destino=="drive" else ())
                si = frase in ("si","/si","claro","vale","adelante","si por favor")
                no = frase in ("no","/no","no gracias")
                guarda = re.fullmatch(r"(?:si[, ]+)?(?:guarda|conserva)(?:lo|la| el video| la grabacion| la copia)(?: en (?:mi |la )?pc)?",frase)
                borrar = re.fullmatch(r"(?:no[, ]+)?(?:borr|elimin|descart)(?:alo|ala|a la grabacion|a el video|a la copia)|no (?:lo |la )?guardes",frase)
                if (directa and (si or no)) or guarda or borrar:
                    self.pendientes.pop(canal)
                    try:
                        return clip.resolver(bool(si or guarda) and not borrar)
                    except (OSError,Aviso):
                        return "No pude cambiar la copia. Revisa la carpeta temporal de OBS."
                self.pendientes[canal] = (clip, False)
            grabando = self.origen is not None
        if grabando and frase in ("pausa","pausala","pausalo","reanuda","continua","detenla","detenlo","termina","para de grabar","/detener"):
            accion = "pausar" if frase.startswith("pausa") else "reanudar" if frase in ("reanuda","continua") else "detener"
        else:
            try:
                accion = interpretar(texto,canal)
            except Aviso as e:
                return str(e)
        if accion is None:
            return None
        if accion not in ("detener","pausar","estado") and not permisos.habilitada("grabacion_obs", "conectores"):
            return "La grabación de OBS está desactivada en Configuración → Habilidades."
        if accion == "estado":
            with self.lock:
                if self.origen:
                    return "Grabación pausada." if self.pausa.is_set() else self.fase
            try:
                c = conectar(False)
                try:
                    return "OBS está grabando fuera de Sora." if c.get_record_status().output_active else "OBS abierto, sin grabación."
                finally:
                    c.disconnect()
            except Exception:
                return "OBS no está conectado. Puedo abrirlo cuando me pidas grabar."
        if isinstance(accion,str):
            with self.lock:
                if not self.origen:
                    return "No hay una grabación iniciada por Sora."
                if accion=="detener":
                    self.detener.set()
                    return "Finalizando la grabación."
                if accion=="pausar":
                    self.pausa.set()
                    return "Solicité la pausa de la grabación."
                self.pausa.clear()
                return "Solicité reanudar la grabación."
        if grabando:
            return "Ya hay una grabación o un envío en curso."
        if pendiente:
            return "Primero dime «guarda la grabación» o «descarta la grabación» para resolver el vídeo anterior."
        if accion.destino=="telegram" and not self.enviar_chat:
            return "El chat de Telegram no está conectado."
        duracion = f"durante {accion.segundos} s" if accion.segundos else "hasta que me pidas parar (máximo 60 minutos)"
        fuentes = [nombre for activo,nombre in [(accion.sonido,"sonido del equipo"),(accion.micro,"micrófono")] if activo]
        modo = "con " + " y ".join(fuentes) if fuentes else "sin sonido ni micrófono"
        envio = {"telegram":" y te envío el vídeo por Telegram","kde":" y lo envío por KDE Connect",
                 "drive":" y lo subo a Mi unidad de Drive","":""}[accion.destino]
        copia = {"si":"Guardaré la copia local.","no":"Descartaré la copia local.","preguntar":"Después te preguntaré si guardo la copia local."}[accion.guardar]
        return drive.Plan(f"¿Grabo la pantalla {duracion} {modo}{envio}? {copia}",
                          lambda:self.iniciar(accion,canal,avisar),
                          controles=("ACCION_GRABACION_OBS",) + (("DRIVE",) if accion.destino=="drive" else ()))

    def iniciar(self,p,canal,avisar):
        if not permisos.habilitada("grabacion_obs", "conectores"):
            return permisos.REVOCADA
        with self.lock:
            if self.origen or canal in self.pendientes:
                return "Ya hay una grabación o una copia pendiente."
            self.origen = canal
            self.fase = "Preparando OBS."
            self.detener.clear()
            self.pausa.clear()
            vigencia = permisos.Vigencia(("ACCION_GRABACION_OBS",) + (("DRIVE",) if p.destino=="drive" else ()))
            self.hilo = threading.Thread(target=self._trabajar,args=(p,canal,avisar,vigencia),daemon=True,name="sora-obs")
            self.hilo.start()
        return "Preparando OBS."

    def _vencer(self, canal, clip):
        with self.lock:
            if self.pendientes.get(canal,(None,))[0] is not clip:
                return
            self.pendientes.pop(canal)
            try:
                clip.resolver(False)
            except (OSError,Aviso):
                print("[OBS] No pude limpiar la copia temporal.")

    def _entregar(self,p,clip,avisar):
        clip.verificar()
        if p.destino=="telegram":
            if clip.firma[2]>drive.MAX_CHAT:
                return False, "El vídeo supera 49 MB. Puedes guardarlo en la PC."
            self.enviar_chat(clip.ruta)
            return True,"Telegram aceptó el vídeo."
        if p.destino=="drive":
            return True,drive.subir(clip.ruta,clip.firma)
        if p.destino=="kde":
            mensajes = []
            ok = telefono.enviar({"tipo":"archivo","contenido":str(clip.ruta)},mensajes.append,{"mostrar":avisar})
            return ok, " ".join(mensajes)
        return True, "Grabación terminada."

    def _trabajar(self,p,canal,avisar,vigencia=None):
        def informar(texto):
            try:
                avisar(texto)
            except Exception as e:
                print("[OBS] Falló el aviso",type(e).__name__)
        def inicio(texto):
            self.fase = texto
            threading.Thread(target=informar,args=(texto,),daemon=True).start()
        try:
            if vigencia is not None and not vigencia.permite():
                informar(permisos.REVOCADA)
                return
            clip = grabar(p,self.detener,self.pausa,inicio)
            self.fase = "Grabación terminada. Procesando el vídeo."
            try:
                if vigencia is not None and not vigencia.permite():
                    ok, mensaje = False, permisos.REVOCADA
                else:
                    ok, mensaje = self._entregar(p,clip,informar)
            except Exception as e:
                print("[OBS] Falló la entrega",type(e).__name__)
                ok,mensaje = False,"No pude confirmar la entrega del vídeo."
            if p.guardar=="si":
                mensaje += " " + clip.resolver(True)
            elif p.guardar=="no" and ok and p.destino!="kde":
                mensaje += " " + clip.resolver(False)
            else:
                # KDE acepta la solicitud antes de terminar de leer el vídeo.
                aplazar = p.guardar=="no" and ok and p.destino=="kde"
                clave = object() if aplazar else canal
                with self.lock:
                    self.pendientes[clave] = (clip,not aplazar)
                reloj = threading.Timer(600,self._vencer,args=(clave,clip))
                reloj.daemon=True
                reloj.start()
                if aplazar:
                    mensaje += " Descartaré la copia local en 10 minutos para dar tiempo a KDE."
                else:
                    mensaje += " ¿Guardo la grabación en la PC? Responde sí o no en este chat. Si no respondes, descartaré la copia temporal en 10 minutos."
        except Aviso as e:
            mensaje=str(e)
        except Exception as e:
            print("[OBS] Error de grabación",type(e).__name__)
            mensaje="No pude completar la grabación. Revisa OBS y el permiso para compartir pantalla."
        finally:
            with self.lock:
                self.origen = None
                self.fase = ""
        informar(mensaje)
