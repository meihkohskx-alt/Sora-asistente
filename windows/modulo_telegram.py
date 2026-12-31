"""Bot opcional de un único usuario. Las confirmaciones no cruzan canales."""
import json
import queue
import re
from pathlib import Path
import os
import subprocess
import threading
import time

import requests
import modulo_drive as drive
import modulo_obs
from modulo_permisos import Vigencia
import modulo_vista_telegram as directo
import modulo_composicion
import modulo_admin_discord
import modulo_fotos_sora

from sora_comun import normalizar, detectar_nombre

LECTURA = {"estado_historial","hora_actual", "fecha_actual", "temporizador_estado", "alarma_estado", "tiempo_encendido"}
CAMBIOS = {"temporizador_crear", "temporizador_cancelar", "alarma_crear", "alarma_cancelar", "volumen", "silenciar", "brillo"}


LECTURA |= {"estado_equipo", "entorno_info", "dias_hasta", "fondo_info", "ajedrez_jugadas_legales",
            "ajedrez_mejor_jugada", "jugar_piedra_papel_tijera"}
ADJUNTOS = {"captura_pantalla", "compartir_archivo_local"}
PERMITIDAS = LECTURA | CAMBIOS | ADJUNTOS | set("""
registro_pantalla registro_ventanas buscar_en_historial_pantalla ventanas_recientes tiempo_por_aplicacion
foto_sora abrir_app cerrar_app minimizar_todo restaurar_ventanas apps_instaladas procesos_top
entorno_crear entorno_ir entorno_eliminar mover_app_a_entorno bloquear_pantalla filtro_luz_azul
apagar_equipo reiniciar_equipo suspender_equipo cancelar_apagado pomodoro
fondo_cambiar fondo_automatico fondo_marcar fondo_video fondo_colores fondo_reiniciar
musica_fondo musica_youtube video_youtube musica_control buscar_en_web abrir_pagina_web
calendario_crear calendario_consultar calendario_borrar recordar olvidar corregir_recuerdo que_sabes_de_mi
teclado_omen color_rgb telefono_vinculado volumen_telefono grabacion_obs actividad_discord
notificar_ntfy notificar_apprise enviar_discord enchufe_kasa enchufe_tuya traducir_local
buscar_servidores_mcp proyecto_estado proyecto_salir creativo_diagnostico documento_crear
""".split())
DIRECTAS = {
    "/apagar": ("apagar_equipo", {}),
    "/estado": ("estado_equipo", {}), "/captura": ("captura_pantalla", {}),
    "mis alarmas": ("alarma_estado", {}), "mis temporizadores": ("temporizador_estado", {}),
    "/bateria": ("telefono_vinculado", {"accion":"bateria"}),
    "/hora": ("hora_actual", {}), "/alarmas": ("alarma_estado", {}),
    "/temporizadores": ("temporizador_estado", {}),
}
NO_DISPONIBLE = "Esa operación no está disponible por Telegram. Usa /habilidades."
AYUDA = """Soy Sora. Puedes hablarme o escribirme sin decir mi nombre.
Prueba «abre Krita», «pon el teclado morado» o «baja el volumen al 30 %».
/estado · Estado de la computadora
/historial · Estado de Screenpipe y ActivityWatch
/actividad · Tiempo en primer plano por aplicación
/captura · Captura en este chat
/verpc · Vista de Windows · /pararpc · /controlpc
/apagar · Apagar la PC con confirmación
/foto · Una foto de Sora de su álbum local
/archivo Servicio.zip · Archivo del escritorio, descargas o documentos
/temporizadores · /alarmas · /bateria · /hora
Prueba «Graba mi pantalla 5 segundos y mándamelo». Solo incluye sonido o micrófono si lo pides.
Envíame una foto, video o documento con «súbelo a Drive» o «mándalo a persona@example.org con asunto Recuerdo».
Telegram admite hasta 20 MB en esta descarga. Para adjuntarlo a Gmail usa hasta 18 MB.
/buscar tema · Buscar en Drive. Elige «el segundo por KDE» o «el 1 aquí».
Gmail · «Mis últimos correos», «lee el segundo», «respóndele que sí», «mis borradores».
Drive · «Mis carpetas de Drive», «renombra la segunda», «papelera de Drive».
Discord · «Lista los canales de Discord», «crea un canal de Discord llamado tareas».
/habilidades · Ver acciones disponibles
/cancelar · Descartar la confirmación de Telegram"""


def requiere_confirmacion(nombre, spec, parametros):
    if nombre in ("estado_historial", "tiempo_por_aplicacion"):
        return False
    if nombre in ("registro_pantalla", "registro_ventanas"):
        return parametros.get("accion") not in ("estado", "detener")
    return nombre not in LECTURA or bool(spec.get("confirmar"))


def admitida(accion, catalogo):
    nombre, params = accion.get("habilidad"), accion.get("parametros", {})
    if nombre not in PERMITIDAS or nombre not in catalogo or not isinstance(params, dict):
        return False
    spec = catalogo[nombre]
    if "params" in spec and not params.keys() <= (spec["params"] or {}).keys():
        return False
    if spec.get("validar") and not spec["validar"](params):
        return False
    if nombre == "compartir_archivo_local":
        return isinstance(params.get("archivo"), str) and bool(params["archivo"].strip())
    if nombre == "captura_pantalla":
        return not params.get("area")
    if nombre == "teclado_omen":
        return normalizar(params.get("modo")) != "activar"
    if nombre == "abrir_app":
        return not re.search(r"terminal|powershell|pwsh|cmd|bash|shell|kitty|konsole|alacritty|wezterm|xterm|foot|ghostty", normalizar(params.get("app")))
    return True


def pcm_voz(datos):
    return subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-protocol_whitelist", "pipe",
                           "-f", "ogg", "-i", "pipe:0", "-t", "30", "-ac", "1", "-ar", "16000",
                           "-f", "s16le", "pipe:1"], input=datos, capture_output=True, timeout=8, check=True).stdout


def respuesta_voz(texto):
    wav = subprocess.run(["espeak-ng", "-v", "es-419+f3", "--stdout", "--", texto[:500]],
                         capture_output=True, timeout=8, check=True).stdout
    return subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-i", "pipe:0", "-c:a", "libopus",
                           "-f", "ogg", "pipe:1"], input=wav, capture_output=True, timeout=8, check=True).stdout


class Bot:
    def __init__(self, token, usuario, ctx=None):
        self.ctx = ctx or {}
        if not token or not usuario.isdecimal() or int(usuario) <= 0:
            raise ValueError("Faltan credenciales de Telegram")
        self.sesion = Vigencia(("SESION_TELEGRAM",))
        self.usuario = int(usuario)
        self.base = "https://api.telegram.org/bot" + token + "/"
        self.archivos = "https://api.telegram.org/file/bot" + token + "/"
        self.pendiente = None
        self.vista = directo.Vista(self)
        self.inicio = int(time.time())
        self.ui = None
        self.album = self.ctx.get("album_sora") or modulo_fotos_sora.Album()
        self.album.enviar = self._enviar_foto
        self.obs = self.ctx.get("gestor_obs") or modulo_obs.Gestor()
        self.obs.enviar_chat = self._enviar_archivo
        self.drive = drive.Sesion(self._enviar_archivo, self._aviso_chat)
        self.salida = queue.Queue(maxsize=100)

    def _aviso_chat(self, texto):
        self._mostrar("sora", texto)
        self._texto(texto)

    def _enviar_foto(self, archivo):
        from sora_comun import abrir_regular
        with abrir_regular(archivo) as f:
            self.api("sendPhoto", {"chat_id":self.usuario}, {"photo":("Sora"+archivo.suffix, f)})

    def _enviar_archivo(self, archivo):
        with archivo.open("rb") as f:
            return self.api("sendDocument", {"chat_id":self.usuario}, {"document":(archivo.name, f)})

    def _recibir_archivo(self, mensaje):
        self.pendiente = None
        self.drive.recibir(None)
        foto = mensaje.get("photo")
        video = mensaje.get("video") or mensaje.get("video_note")
        adjunto = foto[-1] if foto else video or mensaje["document"]
        limite = 20_000_000
        if adjunto.get("file_size", 0) > limite:
            return "Supera los 20 MB. Pásamelo por KDE Connect."
        info = self.api("getFile", {"file_id":adjunto["file_id"]})
        if info.get("file_size", 0) > limite:
            return "Supera los 20 MB. Pásamelo por KDE Connect."
        def escribir(f):
            with requests.get(self.archivos + info["file_path"], timeout=(5,30), stream=True, allow_redirects=False) as r:
                r.raise_for_status()
                if r.status_code != 200:
                    raise drive.Aviso("Telegram no entregó el archivo.")
                for bloque in r.iter_content(65536):
                    if f.tell()+len(bloque) > limite:
                        raise drive.Aviso("El archivo supera los 20 MB.")
                    f.write(bloque)
                esperado = info.get("file_size") or adjunto.get("file_size")
                if esperado and f.tell() != esperado:
                    raise drive.Aviso("La transferencia quedó incompleta. Reenvíame el archivo.")
        ident = mensaje.get("message_id", "Telegram")
        nombre = adjunto.get("file_name") or (f"Foto_{ident}.jpg" if foto else "Adjunto")
        if video:
            extension = {"video/quicktime": ".mov", "video/webm": ".webm",
                         "video/x-matroska": ".mkv"}.get(video.get("mime_type"), ".mp4")
            nombre = adjunto.get("file_name") or f"Video_{ident}"
            if not Path(nombre).suffix:
                nombre += extension
        ruta = drive.guardar(nombre, "Telegram", escribir, limite)
        self.drive.recibir(ruta)
        pie = mensaje.get("caption", "").strip()
        self._mostrar("tu", f"Adjunto · {ruta.name}" + (" · "+pie if pie else ""))
        # Quitar solo el vocativo inicial. «Respuesta de Sora» puede ser el asunto.
        pie = re.sub(r"^(?:oye\s+)?sora\b[\s,.:;!?]*", "", pie, flags=re.I)
        frase = normalizar(pie)
        if (("@" in pie or re.search(r"\b(?:correo|email|borrador|gmail)\b", frase))
                and re.search(r"\b(?:envia\w*|manda\w*|reenvi\w*|redacta|prepara|escribe|adjunta\w*|pasa\w*)\b", frase)
                and not re.match(r"^(?:no |nunca )", frase)):
            plan = self.drive.preparar(pie, adjuntar=True)
            if isinstance(plan, drive.Plan):
                return self._confirmar_plan(plan)
            if plan:
                return plan
        if pie and re.search(r"\b(drive|subi\w*|sube\w*)\b",normalizar(pie)):
            plan = self.drive.preparar(pie)
            if isinstance(plan,drive.Plan):
                return self._confirmar_plan(plan)
        return f"Recibí «{ruta.name}» en Descargas/Sora/Telegram. Puedes pedirme que lo suba a Drive o que lo envíe por correo."

    def _confirmar_plan(self, plan):
        self.pendiente = (time.monotonic(), plan, "")
        vista = plan.pregunta + " Responde sí o no en 60 segundos."
        return drive.TextoCuenta(vista) if isinstance(plan, drive.PlanCuenta) else vista

    def publicar(self, quien, texto):
        """El hilo de la interfaz nunca espera a la red."""
        if not self.sesion.vigente():
            return
        try:
            self.salida.put_nowait((quien, texto))
        except queue.Full:
            print("[Telegram] Cola llena. Se omitió un mensaje del escritorio.")

    def _texto(self, texto):
        for i in range(0, len(texto), 4000):
            self.api("sendMessage", {"chat_id": self.usuario, "text": texto[i:i+4000]})

    def sincronizar(self, cierre):
        import modulo_memoria
        while not cierre.is_set() and self.sesion.vigente():
            try:
                quien, texto = self.salida.get(timeout=1)
            except queue.Empty:
                continue
            try:
                prefijo = "Tú (PC) · " if quien == "tu" else "Sora (PC) · "
                self._texto(prefijo + modulo_memoria.registro(texto))
            except Exception as error:
                print("[Telegram] No pude copiar un mensaje del escritorio.", type(error).__name__)

    def _mostrar(self, quien, texto):
        if self.ui is not None:
            try:
                self.ui.agregar_chat(quien, texto, remoto=True)
            except Exception as error:
                print("[Telegram] Falló la vista local.", type(error).__name__)

    def api(self, metodo, datos, archivos=None):
        if not self.sesion.vigente():
            raise PermissionError("Se cerró la sesión de Telegram.")
        r = requests.post(self.base + metodo, data=datos, files=archivos, timeout=(5, 32), allow_redirects=False)
        r.raise_for_status()
        cuerpo = r.json()
        if not cuerpo.get("ok"):
            raise ValueError
        return cuerpo["result"]

    def transcribir(self, voz):
        import modulo_oido
        if voz.get("duration", 31) > 30 or voz.get("file_size", 0) > 2000000:
            return ""
        info = self.api("getFile", {"file_id":voz["file_id"]})
        if info.get("file_size", 0) > 2000000:
            return ""
        with requests.get(self.archivos + info["file_path"], timeout=12, stream=True, allow_redirects=False) as r:
            r.raise_for_status()
            datos = bytearray()
            for bloque in r.iter_content(65536):
                datos.extend(bloque)
                if len(datos) > 2000000:
                    return ""
        if os.getenv("SORA_STT", "").lower() == "whisper":
            import modulo_conectores
            return modulo_conectores.transcribir(bytes(datos))
        return modulo_oido.local(pcm_voz(bytes(datos))).get("text", "")

    def _plan(self, texto, frase):
        import modulo_inteligencia as ia
        if ia.modulo_personalidad.pregunta_origen(texto):
            return [], ia.modulo_personalidad.origen()
        if frase in DIRECTAS:
            nombre, params = DIRECTAS[frase]
            return [{"habilidad":nombre, "parametros":dict(params)}], ""
        if re.search(r"\b(terminal|bash|sudo|consola|shell|kitty|konsole|powershell)\b", frase):
            return [], NO_DISPONIBLE
        if frase.startswith("/archivo "):
            return [{"habilidad":"compartir_archivo_local", "parametros":{"archivo":texto.split(maxsplit=1)[1]}}], ""
        local = ia._orden_directa(texto)
        if local and local[0] in PERMITIDAS:
            return [{"habilidad":local[0], "parametros":local[1]}], ""
        # Las frases simples de reloj y brillo siguen funcionando sin un proveedor.
        reglas = ia.intencion_por_reglas(texto)
        if (len(reglas) == 1 and reglas[0]["habilidad"] in LECTURA | CAMBIOS
                and not re.search(r"\b(y|luego|despues|telefono|celular|movil)\b", frase)):
            return reglas, ""
        proveedor = self.ctx.get("contexto_orden")
        contexto = proveedor(texto, ia._charla_breve(texto)) if proveedor else ""
        decision = ia.entender(texto, contexto, permitidas=PERMITIDAS)
        if decision is None:
            return reglas, "" if reglas else "No pude conectar con la inteligencia de Sora."
        if decision.get("flujo_archivo"):
            plan = modulo_composicion.preparar(texto, ia, self.ctx, self._enviar_archivo, solicitado=True)
            return [], self._confirmar_plan(plan) if isinstance(plan,drive.Plan) else plan
        if decision["acciones"]:
            return decision["acciones"], ""
        respuesta = ia.modulo_personalidad.pulir(decision["respuesta"]) if decision["respuesta"] else NO_DISPONIBLE
        ia.modulo_cerebro.recordar_turno(texto, respuesta)
        return [], respuesta

    def _adjunto(self, nombre, params):
        import modulo_telefono
        if nombre == "captura_pantalla":
            archivo = modulo_telefono.captura()
        else:
            archivo = modulo_telefono.resolver(params["archivo"])
        permitidas = [Path.home()/d for d in ("Escritorio", "Desktop", "Descargas", "Downloads", "Documentos", "Documents")]
        if not any(archivo.is_relative_to(d) for d in permitidas) or any(x.startswith(".") for x in archivo.parts):
            raise ValueError("Ruta fuera de las carpetas compartidas")
        if not 0 < archivo.stat().st_size <= 49_000_000:
            raise ValueError("Tamaño de archivo no admitido")
        self._enviar_archivo(archivo)
        return "Archivo enviado."

    def _ejecutar(self, acciones, texto, vigencia=None):
        import modulo_inteligencia as ia
        respuestas = []
        def responder(valor, *args, **kwargs):
            if valor:
                respuestas.append(str(valor))
        ctx = {k:self.ctx[k] for k in ("gemini_client", "audio_en_pausa", "resumir", "nombre") if k in self.ctx}
        ctx.update(mostrar=responder, sin_autorizar=True, solo_voz=lambda:False, en_tarea=True,
                   album_sora=self.album, gestor_obs=self.obs, chat_telegram=True, canal_obs="telegram", avisar_obs=self._aviso_chat)
        with ia._lock:
            if ia.tarea_activa() or ia.hay_confirmacion_pendiente():
                return "Hay una tarea o confirmación local pendiente. Inténtalo después."
            vigencia = vigencia or ia.vigencia_plan(acciones)
            bloqueo = ia.bloqueo_plan(acciones, vigencia=vigencia)
            if bloqueo:
                return bloqueo
            for accion in acciones:
                nombre, params = accion["habilidad"], accion["parametros"]
                faltan = ia.agente.faltantes(accion, ctx)
                if faltan:
                    return "Falta " + ", ".join(faltan)
            for indice, accion in enumerate(acciones):
                nombre, params = accion["habilidad"], accion["parametros"]
                try:
                    if not self.sesion.vigente() or not admitida(accion, ia.HABILIDADES):
                        return NO_DISPONIBLE
                    bloqueo = ia.bloqueo_plan(acciones, indice, vigencia=vigencia)
                    if bloqueo:
                        return bloqueo
                    if nombre in ADJUNTOS:
                        responder(self._adjunto(nombre, params))
                        continue
                    spec = ia.HABILIDADES[nombre]
                    resultado = spec["fn"](params, responder, ctx)
                    if resultado is not False and callable(spec.get("comprobar")):
                        resultado = spec["comprobar"](params, ctx)
                    if len(acciones)>1 and resultado is not True:
                        responder("No pude verificar " + nombre.replace("_"," ") + ". Detuve el plan.")
                        break
                    if resultado is False:
                        responder("Detuve la tarea en " + nombre.replace("_", " ") + ".")
                        break
                except Exception as error:
                    print("[Telegram]", nombre, type(error).__name__)
                    responder("No se pudo completar " + nombre.replace("_", " ") + ". Revisa el estado antes de repetir.")
                    break
            else:
                if self.ctx and not any(a["habilidad"] in ADJUNTOS for a in acciones):
                    ia.modulo_cerebro.recordar_turno(texto, "(hecho)", acciones=acciones)
        return "\n".join(respuestas) or "Orden procesada."

    def comando(self, texto):
        if not self.sesion.vigente():
            self.pendiente = None
            return "Sesión de Telegram cerrada."
        import modulo_inteligencia as ia
        if texto.startswith("/pc ") or "@" in texto or re.search(r"\bcarpeta\b", texto, re.I):
            texto = re.sub(r"^(?:oye\s+)?sora\b[\s,.:;!?]*", "", texto, flags=re.I)
        else:
            texto = detectar_nombre(texto)[1] or texto
        frase = normalizar(texto).strip(" ¿?¡!.")
        if re.fullmatch(
                r"(?:por favor,? )?(?:puedes )?(?:manda(?:me)?|envia(?:me)?|enviar(?:me)?|mandar(?:me)?|toma|haz|saca) "
                r"(?:una |la )?(?:captura(?: de (?:la )?pantalla)?|screenshot)"
                r"(?: de lo que se esta haciendo| de lo que pasa)?(?: ahora)?"
                r"(?: (?:en|de) (?:la |mi |el )?(?:pc|computadora|laptop))?(?: por favor)?", frase):
            texto = frase = "/captura"
        anterior, self.pendiente = self.pendiente, None
        if frase in ("/pararpc", "deten la transmision de mi pc", "deja de transmitir mi pc"):
            return self.vista.detener()
        if frase == "/configurarpc":
            return self.vista.configurar_pc()
        if frase in ("/controlpc", "/pc"):
            return directo.AYUDA
        if frase in ("/verpc", "ver mi pc en vivo", "quiero ver mi pc en vivo",
                     "muestrame mi pc en vivo", "transmite mi pantalla en vivo"):
            plan = self.vista.preparar()
            return self._confirmar_plan(plan) if isinstance(plan, drive.Plan) else plan
        if frase.startswith("/pc "):
            orden = texto.split(maxsplit=1)[1]
            if normalizar(orden) == "ventanas":
                orden = "lista las ventanas"
            elif normalizar(orden) == "controles":
                orden = "lista los controles"
            plan = self.vista.control(orden)
            return drive.TextoCuenta(self._confirmar_plan(plan)) if isinstance(plan, drive.Plan) else drive.TextoCuenta(plan)
        if frase in ("/apagar", "apaga la pc", "apaga mi pc", "apaga la computadora"):
            frase = texto = "/apagar"
        if not anterior or frase not in ("si","no","cancelar","/cancelar","/si","/no"):
            obs = self.obs.preparar(texto,"telegram",self._aviso_chat)
            if isinstance(obs,drive.Plan):
                return self._confirmar_plan(obs)
            if obs is not None:
                return obs
        if frase in ("si","no","cancelar","/cancelar","/si","/no"):
            if not anterior or time.monotonic() - anterior[0] >= 60:
                return "No hay ninguna confirmación remota vigente."
            if frase not in ("si","/si"):
                return "Acción cancelada."
            if isinstance(anterior[1], drive.Plan):
                return drive.seguro(anterior[1].ejecutar)
            return self._ejecutar(anterior[1], anterior[2], anterior[3])
        if frase in ("/start", "/help", "/ayuda", "ayuda"):
            return AYUDA
        if frase == "/habilidades":
            return "Habilidades remotas disponibles\nGmail · mensajes, borradores, envíos, adjuntos y papelera\nDrive · archivos, carpetas, permisos y papelera\n" + "\n".join(sorted(PERMITIDAS.intersection(ia.habilitadas())))
        if frase.startswith("/start "):
            return "Cuenta vinculada. Usa /ayuda."
        compuesto = modulo_composicion.preparar(texto, ia, self.ctx, self._enviar_archivo)
        if isinstance(compuesto, drive.Plan):
            return self._confirmar_plan(compuesto)
        if compuesto is not None:
            return compuesto
        administracion = modulo_admin_discord.preparar(texto)
        if isinstance(administracion, drive.Plan):
            return self._confirmar_plan(administracion)
        if administracion is not None:
            return administracion
        foto = self.album.orden(texto)
        if foto and foto[0]=="aviso":
            return foto[1]
        plan = None if foto else drive.seguro(lambda: self.drive.preparar(texto))
        if isinstance(plan, drive.Plan):
            return self._confirmar_plan(plan)
        if plan is not None:
            return plan
        if foto:
            acciones = [{"habilidad":foto[0],"parametros":foto[1]}]
        else:
            acciones, respuesta = self._plan(texto, frase)
        if not acciones:
            return respuesta
        if len(acciones) > ia.MAX_ACCIONES or not all(admitida(a, ia.HABILIDADES) for a in acciones):
            return NO_DISPONIBLE
        bloqueo = ia.bloqueo_plan(acciones)
        if bloqueo:
            return bloqueo
        if any(requiere_confirmacion(a["habilidad"], ia.HABILIDADES[a["habilidad"]], a["parametros"])
               for a in acciones):
            pasos = []
            for a in acciones:
                nombre = a["habilidad"]
                if nombre in ("registro_pantalla","registro_ventanas","tiempo_por_aplicacion","ventanas_recientes","buscar_en_historial_pantalla"):
                    paso = ia.HABILIDADES[nombre]["confirmar"](a["parametros"]) or ia._describir(a)
                elif nombre == "foto_sora":
                    paso = modulo_fotos_sora.confirmar(a["parametros"])
                elif nombre == "apagar_equipo":
                    paso = "Apagar ahora la computadora. Podrías perder cambios sin guardar"
                elif nombre == "captura_pantalla":
                    paso = "Capturar el monitor activo y enviarlo a este chat"
                elif nombre == "compartir_archivo_local":
                    paso = "Enviar a este chat el archivo " + a["parametros"]["archivo"]
                else:
                    paso = ia._describir(a).replace("_", " ")
                pasos.append(paso)
            resumen = "\n".join(pasos)
            if len(resumen) > 3000:
                return "La orden es demasiado larga para revisarla. Divídela en varias."
            self.pendiente = (time.monotonic(), acciones, texto, ia.vigencia_plan(acciones))
            return f"¿Confirmas este plan?\n{resumen}\nResponde sí o no en 60 segundos."
        return self._ejecutar(acciones, texto)

    def atender(self, mensaje):
        if not self.sesion.vigente():
            return
        autor = mensaje.get("from", {})
        chat = mensaje.get("chat", {})
        if (autor.get("id") != self.usuario or autor.get("is_bot") or chat.get("id") != self.usuario
                or chat.get("type") != "private" or mensaje.get("forward_origin") or mensaje.get("via_bot")
                or mensaje.get("date", 0) < max(self.inicio, time.time()-90)):
            return
        voz = mensaje.get("voice")
        try:
            texto = self.transcribir(voz) if voz else mensaje.get("text", "")
            if "rtmp://" in texto.lower() or "rtmps://" in texto.lower():
                self.pendiente = None
                self._texto("Windows usa el chat privado. Si enviaste una clave, renuévala.")
                return
            if texto and not texto.startswith("/start "):
                self._mostrar("tu", texto)
            if any(mensaje.get(k) for k in ("document", "photo", "video", "video_note")):
                respuesta = drive.seguro(lambda: self._recibir_archivo(mensaje))
            elif not texto:
                respuesta = "Envíame texto, una foto, un video, un documento o una nota de voz de hasta 30 segundos y 2 MB."
            elif len(texto) > 1000:
                respuesta = "La orden supera los 1000 caracteres. Divídela en varias."
            else:
                respuesta = self.comando(texto)
        except Exception as error:
            self.pendiente = None
            print("[Telegram] Error de procesamiento", type(error).__name__)
            respuesta = "No pude procesar la solicitud. Comprueba el estado antes de repetirla."
        self._mostrar("sora", respuesta)
        try:
            self._texto(respuesta)
        except Exception:
            self.pendiente = None
            raise
        if voz and not isinstance(respuesta, drive.TextoCuenta):
            self.api("sendVoice", {"chat_id":self.usuario}, {"voice":("voz.ogg",respuesta_voz(respuesta),"audio/ogg")})

    def escuchar(self, cierre):
        offset = 0
        conectado = False
        while not cierre.is_set() and self.sesion.vigente():
            try:
                lote = self.api("getUpdates", {"offset":offset, "timeout":20 if conectado else 0, "allowed_updates":json.dumps(["message"])})
                if not self.sesion.vigente():
                    break
                if not conectado and not cierre.is_set():
                    conectado = True
                    print("[Telegram] Conectado al chat privado.", flush=True)
                    if os.getenv("SORA_TELEGRAM_AVISO", "1") == "1":
                        try:
                            self.api("sendMessage", {"chat_id":self.usuario,
                                "text":"Sora está lista. Escríbeme o envíame una nota de voz. Prueba /estado o /ayuda."})
                            print("[Telegram] Aviso de inicio aceptado.", flush=True)
                        except Exception as error:
                            print("[Telegram] Falló el aviso de inicio.", type(error).__name__)
                for evento in lote:
                    if cierre.is_set() or not self.sesion.vigente():
                        break
                    offset = evento["update_id"] + 1
                    self.atender(evento.get("message", {}))
            except Exception as error:
                print("[Telegram] No pude procesar la actualización.", type(error).__name__)
                cierre.wait(8)


def iniciar(cierre, ctx=None, ui=None):
    if os.getenv("SORA_TELEGRAM") != "1":
        return
    try:
        bot = Bot(os.getenv("SORA_TELEGRAM_TOKEN", ""), os.getenv("SORA_TELEGRAM_ID", "").strip(), ctx)
    except ValueError:
        print("[Telegram] Configura el token y el ID personal.")
        return
    if ui is not None and os.getenv("SORA_TELEGRAM_SINCRONIZAR", "1") == "1":
        if ctx is not None:
            ctx["transferencias_drive"] = bot.drive
        bot.ui = ui
        ui.al_publicar = bot.publicar
        threading.Thread(target=bot.sincronizar, args=(cierre,), daemon=True, name="telegram-chat").start()
    threading.Thread(target=bot.escuchar, args=(cierre,), daemon=True, name="telegram-sora").start()
