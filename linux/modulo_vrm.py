"""Visor local opcional para Sora. El servidor vive mientras exista la ventana."""
import json
import modulo_memoria
import modulo_local
from collections import Counter, deque
from contextlib import contextmanager
import os
import secrets
import subprocess
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

BASE = Path(__file__).resolve().parent
VISOR = BASE / "visor"


GESTOS = ("saludar", "asentir", "negar", "reverencia", "reir", "curiosidad", "sorpresa", "explicar")
EMOCIONES = ("happy", "sad", "angry", "relaxed", "surprised", "serious", "neutral")


def catalogo_vrma(raiz):
    """Indexa clips del proyecto sin usar las rutas como parámetros HTTP."""
    archivos = {}
    extras = {}
    for carpeta, directorios, nombres in os.walk(raiz):
        directorios[:] = sorted(d for d in directorios if d not in {
            ".git", ".venv", ".integraciones", "__pycache__", "node_modules"
        })
        for nombre in sorted(nombres):
            archivo = Path(carpeta) / nombre
            if archivo.suffix.lower() != ".vrma" or archivo.is_symlink() or not archivo.is_file():
                continue
            clave = archivo.stem
            if archivo.parent != raiz / "visor" / "gestos" or clave not in GESTOS:
                # Hay paquetes japoneses extraídos con nombres Shift JIS en Linux.
                try:
                    titulo = os.fsencode(clave).decode("utf8")
                except UnicodeDecodeError:
                    titulo = os.fsencode(clave).decode("cp932", errors="replace")
                clave = f"clip-{len(extras)}"
                extras[clave] = titulo
            archivos[f"/gestos/{clave}.vrma"] = archivo
    return archivos, extras


def reaccion_visual(peticion, respuesta, decision):
    """El avatar recibe solo identificadores conocidos, nunca rutas del modelo."""
    import re
    texto = (peticion + " " + respuesta).casefold()
    emocion = decision.get("emocion")
    gesto = decision.get("gesto")
    if emocion == "curious":
        emocion = "relaxed"
        gesto = gesto or "curiosidad"
    if re.search(r"\b(racis\w*|discriminaci[oó]n|prejuicios|acoso|violencia)\b", texto):
        emocion = "serious"
        if re.search(r"\bno (soy|tengo|apoyo|acepto)\b", respuesta.lower()):
            gesto = "negar"
        elif gesto not in ("explicar", "negar"):
            gesto = "ninguno"
    elif re.search(r"\b(reverencia|realeza|majestad|alteza|monarca)\b", texto) and re.search(
            r"\b(salud\w*|reverencia|a sus órdenes|a su entera disposición)\b", texto):
        emocion, gesto = "relaxed", "reverencia"
    elif re.search(r"\b(chiste|broma|jajaja)\b", texto) and not re.search(r"\b(no|sin)\b", peticion.lower()):
        emocion, gesto = "happy", "reir"
    if re.search(r"\b(sin gestos?|sin (hacer )?(una )?reverencia|no (hagas|te inclines))\b", peticion.lower()):
        gesto = "ninguno"
    if respuesta.startswith(("Sora en línea.", "Todo listo. ¿Por dónde")):
        emocion, gesto = "happy", "saludar"
    return {"emocion": emocion if emocion in EMOCIONES else "",
            "gesto": gesto if gesto in GESTOS or gesto == "ninguno" else ""}


class PanelSora:
    """Interfaz de Sora para el modo 3, sin crear una ventana Tk."""
    def __init__(self):
        self.hablando = self.generando = self.atento = False
        self.microfono_activo = os.getenv("SORA_MICROFONO_INICIO", "1") != "0"
        self.voz = os.getenv("SORA_VOZ_INICIO", "1") != "0"
        self.movimiento = None
        self.musica = False
        self._solo_voz = False
        self.inactiva = False
        self._escribiendo_hasta = 0.
        self.actividades = Counter()
        self.espera_respuesta = lambda: False
        self.labios = (0.,) * 5
        self.estado = "En espera..."
        self.reaccion = {}
        self.animo = "neutral"
        self.postura = ""
        self.gesto_libre = [0, ""]
        self.historial = deque(maxlen=200)
        self.lock = threading.Lock()
        self.enviar = None
        self.config = None
        self.progreso = lambda: ""
        self.editando_ajustes = False
        self.cuentas = threading.Event()
        self.seccion_cuentas = None
        self.microfono_disponible = False

    @property
    def solo_voz(self):
        return self._solo_voz

    @solo_voz.setter
    def solo_voz(self, valor):
        self._solo_voz = bool(valor)
        if self.movimiento:
            self.movimiento.pausar(self._solo_voz)

    def agregar_chat(self, quien, texto, reaccion=None, *, remoto=False):
        with self.lock:
            self.reaccion = reaccion or (reaccion_visual("", str(texto), {}) if quien == "sora" else {})
            self.historial.append((quien, str(texto)))
            if not remoto and getattr(self, "al_publicar", None):
                self.al_publicar(quien, str(texto))
            if quien == "sora":
                print("[Avatar] Propuesta • expresión:", self.reaccion.get("emocion") or "automática",
                      "• gesto:", self.reaccion.get("gesto") or "automático")

    def gesticular(self, gesto):
        self.gesto_libre = [self.gesto_libre[0] + 1, gesto]

    def set_texto_estado(self, texto):
        self.estado = texto

    def set_hablando(self, activo, texto=None):
        self.hablando = activo
        self.estado = texto or ("Hablando..." if activo else "En espera...")

    @contextmanager
    def actividad(self, nombre):
        # La escucha puede solaparse con órdenes escritas o con la síntesis.
        with self.lock:
            self.actividades[nombre] += 1
        try:
            yield
        finally:
            with self.lock:
                self.actividades[nombre] -= 1

    def estado_visual(self):
        if self.hablando:
            return "hablando", "Hablando…"
        if self.generando:
            return "pensando", "Preparando voz…"
        if self.actividades["audio"]:
            return "pensando", "Procesando audio…"
        if self.espera_respuesta():
            return "escuchando", "Esperando respuesta…"
        if self.actividades["orden"]:
            return "pensando", "Pensando…"
        if self.estoy_activa() and self.actividades["micro"]:
            return "escuchando", "Te escucho…" if self.atento else "Escuchando…"
        return "reposo", self.estado if self.estado.startswith("Diga ") else "En espera…"

    def estoy_activa(self):
        return self.microfono_activo and self.microfono_disponible

    def datos(self):
        with self.lock:
            fase, estado = self.estado_visual()
            motor = self.movimiento
            return dict(registros=modulo_local.registros_activos(), musica=self.musica, progreso=self.progreso(), config=self.config, openani=motor.estado if motor else "deshabilitado",
                        rotaciones=motor.pose if motor and not self.solo_voz else None,
                        postura=self.postura, animo=self.animo, gesto_libre=self.gesto_libre, inactiva=self.inactiva, chat=list(self.historial), reaccion=self.reaccion, estado=estado, fase=fase,
                        micro=self.microfono_activo, disponible=self.microfono_disponible,
                        voz=self.voz, labios=self.labios, conectado=self.enviar is not None)

    @property
    def escribiendo(self):
        # Un borrador abandonado no debe suspender la conversación indefinidamente.
        return self.cuentas.is_set() or (self.editando_ajustes and not self.solo_voz) or time.monotonic() < self._escribiendo_hasta

    def configurar(self, ajustes):
        self.ajustes = ajustes
        self.config = ajustes.datos()

    def recibir(self, dato):
        if not self.enviar or not isinstance(dato, dict):
            return
        accion = dato.get("accion")
        if accion == "cuentas" and self.config is not None and not self.cuentas.is_set():
            destino = dato.get("texto")
            if destino in ("Inicio", "Descargas", "ChatGPT", "Conexiones", "Inteligencia artificial", "Google", "Telegram", "YouTube", "Bot de Discord", "Personalidad", "Diagnóstico"):
                self.seccion_cuentas = destino
                self.cuentas.set()
        elif accion == "ajustes" and self.config is not None and not self.cuentas.is_set():
            self.config = self.ajustes.guardar(dato.get("texto"))
        elif accion == "openani" and self.movimiento and isinstance(dato.get("texto"), bool):
            self.movimiento.seleccionar(dato["texto"])
        elif accion == "panel_ajustes":
            self.editando_ajustes = dato.get("texto") is True
        elif accion == "escribiendo":
            self._escribiendo_hasta = time.monotonic() + 30 if dato.get("texto") else 0.
        elif accion == "texto" and isinstance(dato.get("texto"), str):
            texto = dato["texto"].strip()
            if texto:
                self._escribiendo_hasta = 0.
                print(f"Tú (VRM): {modulo_memoria.registro(texto)}", flush=True)
                self.agregar_chat("tu", texto)
                self.enviar(texto)
        elif accion == "micro" and self.microfono_disponible:
            self.microfono_activo = not self.microfono_activo
        elif accion == "voz":
            self.voz = not self.voz


def iniciar(panel=None):
    panel = panel or PanelSora()
    from websockets.exceptions import ConnectionClosed
    from websockets.sync.server import serve

    modelo = Path(os.getenv("SORA_VRM", str(BASE / "assets/Sora.vrm"))).expanduser()
    from modulo_openani import validar_avatar
    validar_avatar(modelo)
    if any(not (VISOR / f"node_modules/@pixiv/{paquete}/lib/{paquete}.module.js").is_file()
           for paquete in ("three-vrm", "three-vrm-animation")):
        raise RuntimeError("Ejecuta npm ci --ignore-scripts --prefix visor")

    clave = secrets.token_urlsafe(24)
    archivos, extras = catalogo_vrma(BASE)

    def responder(conexion, peticion):
        ruta = urlsplit(peticion.path).path
        if ruta == "/" + clave:
            if peticion.headers.get("Origin") == f"http://127.0.0.1:{puerto}":
                return None
        if ruta in archivos:
            archivo = archivos[ruta]
            if not archivo.is_file() or archivo.is_symlink() or not archivo.resolve().is_relative_to(BASE):
                return conexion.respond(404, "Gesto no encontrado")
            respuesta = conexion.respond(200, "")
            respuesta.body = archivo.read_bytes()
            for cabecera in ("Content-Type", "Content-Length"):
                del respuesta.headers[cabecera]
            respuesta.headers["Content-Type"] = "application/octet-stream"
            respuesta.headers["Content-Length"] = str(len(respuesta.body))
            return respuesta
        if ruta in ("/", "/avatar.js", "/arkit.js", "/gestos.js", "/ajustes.js") or (
            ruta.startswith("/node_modules/") and ruta.endswith(".js")
        ):
            archivo = (VISOR / (ruta[1:] or "index.html")).resolve()
            if archivo.is_relative_to(VISOR) and archivo.is_file():
                respuesta = conexion.respond(200, archivo.read_text(encoding="utf8"))
                del respuesta.headers["Content-Type"]
                respuesta.headers["Content-Type"] = (
                    "text/html; charset=utf-8" if ruta == "/" else "text/javascript"
                )
                return respuesta
        return conexion.respond(404, "No encontrado")

    def atender(ws):
        try:
            ws.send(modelo.read_bytes())
            ws.send(json.dumps({"catalogo": extras}))
            previo = {}
            while True:
                if panel.solo_voz:
                    previo.pop("rotaciones", None)
                    time.sleep(.5)
                    continue
                datos = panel.datos()
                cambios = {k: v for k, v in datos.items() if previo.get(k) != v}
                if cambios:
                    ws.send(json.dumps(cambios, ensure_ascii=False))
                    previo = datos
                try:
                    mensaje = ws.recv(timeout=0.02 if panel.hablando or datos["rotaciones"] else 0.06)
                except TimeoutError:
                    continue
                try:
                    panel.recibir(json.loads(mensaje))
                except ValueError:
                    print("[VRM]", str(mensaje)[:300], flush=True)
        except ConnectionClosed:
            pass  # Qt puede terminar antes del intercambio de cierre.

    servidor = serve(atender, "127.0.0.1", 0, process_request=responder,
                     compression=None, max_size=32768)
    puerto = servidor.socket.getsockname()[1]
    url = f"http://127.0.0.1:{puerto}/#{clave}"
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    try:
        entorno = os.environ.copy()
        entorno["QT_QPA_PLATFORMTHEME"] = os.getenv("SORA_TEMA_QT", "generic")
        args = ["/usr/bin/python3", str(VISOR / "ventana.py"), url]
        if panel.solo_voz:
            args.append("--oculto")
        ventana = subprocess.Popen(args, env=entorno, stdin=subprocess.PIPE)
    except OSError:
        servidor.shutdown()
        raise

    from modulo_openani import Movimiento
    panel.movimiento = Movimiento(modelo, panel.solo_voz)

    fin = threading.Event()

    def vigilar_musica():
        from modulo_musica import musica_sonando
        while not fin.is_set():
            panel.musica = not panel.solo_voz and musica_sonando()
            fin.wait(1)

    threading.Thread(target=vigilar_musica, daemon=True).start()

    def esperar():
        ventana.wait()
        fin.set()
        panel.movimiento.cerrar()
        servidor.shutdown()

    threading.Thread(target=esperar, daemon=True).start()
    return ventana


if __name__ == "__main__":
    proceso = iniciar()
    try:
        raise SystemExit(proceso.wait())
    except KeyboardInterrupt:
        proceso.terminate()
