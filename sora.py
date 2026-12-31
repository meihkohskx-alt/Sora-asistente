# -*- coding: utf-8 -*-
import faulthandler
import os
import signal

if __name__ == "__main__":
    import fcntl
    # Mantener el bloqueo hasta que termine el proceso, incluso sin terminal.
    _instancia = os.open(os.path.dirname(os.path.realpath(__file__)), os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(_instancia, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("[Sora] Ya hay una instancia abierta.")
        raise SystemExit(0)

    from configurar_sora import arranque, abrir_panel
    arranque()

# Si el proceso muere con SIGSEGV, esto escribe en qué hilo/función ocurrió. Se guarda EN UN ARCHIVO
# (sora_crash.log junto a sora.py) porque en la consola no llegó a mostrarse nada.
_CRASH_LOG = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sora_crash.log"), "a", buffering=1)
faulthandler.enable(file=_CRASH_LOG, all_threads=True)

# Silenciamos advertencias rojas de OpenCV a nivel sistema
os.environ["OPENCV_LOG_LEVEL"] = "FATAL"
os.environ["OPENCV_VIDEOIO_DEBUG"] = "0"

import asyncio
import contextlib
import ctypes
import math
import queue
import random
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import modulo_metricas
import traceback
import uuid

# ==========================================
# SILENCIAR MENSAJES DE ALSA ("ALSA lib pcm...", "Unknown PCM...")
# ==========================================
# Los imprime la librería C libasound directamente (no pasan por stdout/stderr de Python),
# así que se les engancha un manejador vacío.
_ALSA_ERROR_HANDLER = ctypes.CFUNCTYPE(
    None, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p
)


def _silenciar_error_alsa(filename, line, function, err, fmt):
    pass


_c_error_handler = _ALSA_ERROR_HANDLER(_silenciar_error_alsa)
try:
    ctypes.cdll.LoadLibrary("libasound.so.2").snd_lib_error_set_handler(_c_error_handler)
except OSError:
    pass

import tkinter as tk
import speech_recognition as sr      # (antes estaba corrompido: "import speech_recogni_webq ... modulo_ia_webtion as sr")
import edge_tts
import pygame

# Módulos de Sora (deben estar en la misma carpeta que este archivo)
import sora_comun
import modulo_cerebro
import modulo_ajustes
ajustes = modulo_ajustes.Ajustes(proveedores={k for k, v in modulo_cerebro.KEYS.items() if v})
import modulo_iniciativa
import modulo_animo
import modulo_personalidad
import modulo_inteligencia
import modulo_agente
import modulo_aportes
import modulo_memoria
import modulo_tiempo
import modulo_sistema
import modulo_apps
import modulo_web
import modulo_vision
import modulo_musica
import modulo_productividad
import modulo_mcp
import modulo_conectores
import modulo_escritorio
import modulo_manana
import modulo_telegram
import modulo_drive
import modulo_obs
import modulo_fotos_sora
import modulo_calendario
import modulo_ia_web
import modulo_terminal
import modulo_steam
import modulo_steam_social
import modulo_proyectos
import modulo_codigo
import modulo_ejecucion
import modulo_entorno
import modulo_fondos       
import modulo_creativo
import modulo_juegos
import modulo_acompanante
import modulo_charla
import modulo_voz
import modulo_oido
import modulo_frases
from pathlib import Path


try:
    from PIL import Image, ImageTk
    PIL_DISPONIBLE = True
except ImportError:
    PIL_DISPONIBLE = False

try:
    import cv2
    import numpy as np
    CV2_DISPONIBLE = True
except ImportError:
    CV2_DISPONIBLE = False

try:
    from google import genai
    GENAI_DISPONIBLE = True
except ImportError:
    GENAI_DISPONIBLE = False

# ==========================================
# CONFIGURACIÓN BASE
# ==========================================
NOMBRE = sora_comun.NOMBRE
# Voz femenina neuronal de Edge. Se puede cambiar en .env con SORA_VOZ (ej. es-ES-ElviraNeural,
# es-US-PalomaNeural, es-AR-ElenaNeural, es-CO-SalomeNeural). `edge-tts --list-voices` muestra todas.
VOZ = os.getenv("SORA_VOZ", "es-MX-DaliaNeural")
VELOCIDAD_VOZ = os.getenv("SORA_VOZ_VELOCIDAD", "+0%")      # ej. "+8%" si la quiere más ágil
TONO_VOZ = os.getenv("SORA_VOZ_TONO", "+0Hz")
SEGUNDOS_MODO_CONVERSACION = int(os.getenv("SORA_CONVERSACION", "75"))
HYPRCTL_DISPONIBLE = shutil.which("hyprctl") is not None

# Primera palabra que permite dar una orden sin decir "Sora" (manos libres)
COMANDOS_DIRECTOS = {
    "cierrate", "ciérrate", "abre", "cierra", "apaga", "pon", "reproduce", "play", "pausa", "pausar", "siguiente", "busca",
    "deten", "detener", "retrocede", "anterior", "regresa", "sube", "baja", "silencio", "minimiza",
    "maximiza", "arriba", "vuelve", "sí", "si", "claro", "instala", "desinstala", "descarga", "ejecuta",
    "actualiza", "fuerza", "mata", "historial",
    "crea", "crear", "entra", "sal", "salir", "sube", "escribe", "programa", "modifica", "vamos",
    "repara", "arregla", "corrige", "explica", "deshaz", "guarda", "prueba",
}

atento_hasta = 0.0
ultima_interaccion = time.time()

try:
    pygame.mixer.pre_init(buffer=4096)
    pygame.mixer.init()
except pygame.error as e:
    print(f"[Aviso] No se pudo iniciar el audio de salida ({e}). Sora hablará solo si hay espeak-ng.")


# ==========================================
# CLIENTE GEMINI (usado por visión)
# ==========================================
gemini_client = None
if GENAI_DISPONIBLE and modulo_cerebro.KEYS.get("gemini"):
    try:
        gemini_client = genai.Client(api_key=modulo_cerebro.KEYS["gemini"])
        print("[Sora]: Cliente Gemini inicializado correctamente.")
    except Exception as e:
        print(f"[Aviso] No se pudo inicializar el cliente Gemini: {e}")
elif not GENAI_DISPONIBLE:
    print("[Aviso] Falta el paquete 'google-genai'. Instálalo con: pip install google-genai --break-system-packages")
else:
    print("[Aviso] No hay GEMINI_API_KEY configurada en .env. La visión por IA quedará deshabilitada.")


def hyprctl(*args):
    """Ejecuta hyprctl de forma segura; no hace nada si Hyprland no está disponible."""
    return sora_comun.hyprctl(*args)


def quitar_nombre(texto):
    if modulo_iniciativa.es_cierre(texto):
        return texto
    return sora_comun.detectar_nombre(texto)[1]


# ==========================================
# MENÚ DE SELECCIÓN DE AVATAR
# ==========================================
def seleccionar_modo_avatar():
    # Se puede saltar el menú con SORA_MODO=1|2|3|4 (o `python sora.py 2`)
    elegido = os.getenv("SORA_MODO") or (sys.argv[1] if len(sys.argv) > 1 else "")
    if elegido in ("1", "2", "3", "4"):
        return elegido
    if not sys.stdin or not sys.stdin.isatty():
        return "1"
    print("\n===============================================")
    print("  INICIANDO SISTEMA SORA - MODO LINUX/HYPRLAND")
    print("===============================================")
    print("1. Modo Clásico (Solo ventana y voz)")
    print("2. Modo PNGTuber (Imágenes 2D en ventana)")
    print("3. Modo VTube Studio (Cámara V4L2 con croma)")
    print("4. Sora VRM (avatar 3D y chat integrado)")
    print("===============================================")
    while True:
        opcion = input("¿Qué modo de interfaz cargo hoy? (1/2/3/4): ").strip()
        if opcion in ("1", "2", "3", "4"):
            return opcion
        print("Opción no válida. Por favor, introduzca 1, 2, 3 o 4.")


MODO_AVATAR = seleccionar_modo_avatar()
print(f"[Sora]: Iniciando protocolos de visualización para el modo {MODO_AVATAR}...")


# ==========================================
# ESCRITORIO
# ==========================================
# Sora se abre en el escritorio donde esté el señor; no se crea ni se cambia de workspace.
def restaurar_sora():
    """Los módulos la llaman tras limpiar o usar otro escritorio; ya no hay uno propio al que volver."""


# ==========================================
# INTERFAZ GRÁFICA (UI)
# ==========================================
class VentanaSora:
    def __init__(self):
        self.ventana = tk.Tk()
        self.ventana.title(NOMBRE)
        self.ventana.geometry("380x650")
        self.ventana.minsize(340, 520)

        self.color_base = "#00ff00" if MODO_AVATAR == "3" else "#0a0a12"
        self.ventana.configure(bg=self.color_base)
        self.modo = "1" if MODO_AVATAR == "4" else MODO_AVATAR

        self.hablando = False
        self.generando = False
        self.voz = os.getenv("SORA_VOZ_INICIO", "1") != "0"
        self.microfono_activo = os.getenv("SORA_MICROFONO_INICIO", "1") != "0"
        self.atento = False

        # Tkinter no es seguro entre hilos: todo cambio de interfaz hecho desde otro hilo
        # se encola y lo ejecuta el hilo principal en _animar().
        self.cola_ui = queue.Queue()
        self.ventana.bind("<Control-comma>", lambda e: abrir_panel(self.ventana, ajustes))

        if self.modo != "3":
            marco_entrada = tk.Frame(self.ventana, bg="#0a0a12")
            marco_entrada.pack(side="bottom", fill="x", padx=10, pady=(0, 12))
            tk.Button(marco_entrada, text="⚙", font=("Sans",16), bg="#2d283b", fg="#cdbaff",
                      activebackground="#8055cf", activeforeground="white", relief="flat", cursor="hand2",
                      command=lambda: abrir_panel(self.ventana, ajustes)).pack(side="right", padx=(6,0))
            self.entrada = tk.Entry(marco_entrada, bg="#1a1c2a", fg="#d8e6f0", insertbackground="#d8e6f0",
                                    relief="flat", font=("Segoe UI", 12))
            self.entrada.pack(fill="x", ipady=12)
            self.entrada.bind("<Return>", self._enviar_texto)

        if self.modo == "3":
            self.canvas = tk.Canvas(self.ventana, width=380, height=650, bg=self.color_base, highlightthickness=0)
            self.canvas.pack(fill="both", expand=True)
            self.avatar_id = self.canvas.create_image(190, 325, image="")
            self.texto_estado = self.canvas.create_text(190, 500, text="Conectando a V4L2...", fill="#FFFFFF",
                                                         font=("Segoe UI", 11, "bold"))
            self.cap = None
            self.nueva_imagen_lista = False
            self.imagen_procesada_pil = None

            if CV2_DISPONIBLE and PIL_DISPONIBLE:
                print("\n[Cámara] Conectando de forma directa en Linux (V4L2)...")
                self.cap = cv2.VideoCapture(0, cv2.CAP_V4L2)
                if not self.cap.isOpened():
                    self.cap = cv2.VideoCapture(2, cv2.CAP_V4L2)
                if self.cap.isOpened():
                    self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
                    self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
                    self.cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
                    threading.Thread(target=self._hilo_procesar_video, daemon=True).start()
                else:
                    self.canvas.itemconfig(self.texto_estado, text="[Error] No se detectó cámara web")
                self.canvas.bind("<Button-1>", self._alternar_microfono)
            else:
                self.canvas.itemconfig(self.texto_estado, text="[Error] Falta opencv-python o pillow")
        else:
            self.canvas = tk.Canvas(self.ventana, width=380, height=320, bg="#0a0a12", highlightthickness=0)
            self.canvas.pack(side="top", fill="x")
            self.cx, self.cy = 190, 155
            self.radio_base = 42
            self.fase = 0
            self.img_cerrada = None
            self.img_abierta = None
            self.avatar_id = None

            if self.modo == "2":
                try:
                    base = os.path.dirname(os.path.abspath(__file__))
                    img_c = Image.open(os.path.join(base, "assets", "sora_cerrada.png")).convert("RGBA").resize((280, 380), Image.Resampling.LANCZOS)
                    img_a = Image.open(os.path.join(base, "assets", "sora_abierta.png")).convert("RGBA").resize((280, 380), Image.Resampling.LANCZOS)
                    self.img_cerrada = ImageTk.PhotoImage(img_c)
                    self.img_abierta = ImageTk.PhotoImage(img_a)
                    self.avatar_id = self.canvas.create_image(self.cx, self.cy, image=self.img_cerrada)
                except Exception as e:
                    print(f"\n[Aviso PNGTuber]: No se encontraron las imágenes. Volviendo al modo clásico. Error: {e}")
                    self.modo = "1"

            if self.modo != "2":
                self.glow2 = self.canvas.create_oval(0, 0, 0, 0, fill="#0e2438", outline="")
                self.glow1 = self.canvas.create_oval(0, 0, 0, 0, fill="#123049", outline="")
                self.orbe = self.canvas.create_oval(0, 0, 0, 0, fill="#112233", outline="#33aaff", width=2)
                self.nucleo = self.canvas.create_oval(0, 0, 0, 0, fill="#7fd8ff", outline="")

            self.texto_estado = self.canvas.create_text(190, 300, text="En espera...", fill="#55ccff", font=("Segoe UI", 10))
            self.canvas.bind("<Button-1>", self._alternar_microfono)

            marco_chat = tk.Frame(self.ventana, bg="#0a0a12")
            marco_chat.pack(side="top", fill="both", expand=True, padx=10, pady=(0, 6))
            self.chat = tk.Text(marco_chat, bg="#11121c", fg="#d8e6f0", relief="flat", wrap="word",
                                state="disabled", font=("Segoe UI", 10), padx=10, pady=8)
            scroll = tk.Scrollbar(marco_chat, command=self.chat.yview, bg="#11121c", troughcolor="#0a0a12", width=8)
            self.chat.configure(yscrollcommand=scroll.set)
            scroll.pack(side="right", fill="y")
            self.chat.pack(side="left", fill="both", expand=True)
            self.chat.tag_configure("tu", foreground="#8fd48f", font=("Segoe UI", 10, "bold"))
            self.chat.tag_configure("sora", foreground="#55ccff", font=("Segoe UI", 10, "bold"))

        self.ventana.after(25, self._animar)

    # ---- hilos -> interfaz ----
    def llamar_en_ui(self, funcion):
        """Pide al hilo principal que ejecute `funcion` (seguro desde cualquier hilo)."""
        self.cola_ui.put(funcion)

    def _vaciar_cola_ui(self):
        while True:
            try:
                f = self.cola_ui.get_nowait()
            except queue.Empty:
                return
            try:
                f()
            except Exception as e:
                print(f"[Aviso UI]: {e}")

    def _hilo_procesar_video(self):
        while True:
            if self.cap and self.cap.isOpened():
                try:
                    ret, frame = self.cap.read()
                    if ret and frame is not None:
                        h, w, _ = frame.shape
                        min_dim = min(h, w)
                        sx, sy = w // 2 - min_dim // 2, h // 2 - min_dim // 2
                        frame = frame[sy:sy + min_dim, sx:sx + min_dim]

                        ancho, alto = self.canvas.winfo_width(), self.canvas.winfo_height()
                        if ancho < 10:
                            ancho, alto = 380, 650
                        frame_rgb = cv2.cvtColor(cv2.resize(frame, (ancho, alto), interpolation=cv2.INTER_LINEAR),
                                                 cv2.COLOR_BGR2RGB)
                        hsv = cv2.cvtColor(frame_rgb, cv2.COLOR_RGB2HSV)
                        mask = cv2.inRange(hsv, np.array([35, 50, 50]), np.array([90, 255, 255]))
                        r, g, b = cv2.split(frame_rgb)
                        self.imagen_procesada_pil = Image.fromarray(cv2.merge([r, g, b, cv2.bitwise_not(mask)]))
                        self.nueva_imagen_lista = True
                        time.sleep(0.015)
                    else:
                        time.sleep(0.01)
                except Exception:
                    time.sleep(0.1)
            else:
                time.sleep(0.5)

    def agregar_chat(self, quien, texto, *, remoto=False):
        if not remoto and getattr(self, "al_publicar", None):
            self.al_publicar(quien, str(texto))
        if self.modo == "3":
            return

        def _hacer():
            self.chat.configure(state="normal")
            self.chat.insert(tk.END, f"{'Tú' if quien == 'tu' else NOMBRE}: ", quien)
            self.chat.insert(tk.END, f"{texto}\n\n")
            self.chat.configure(state="disabled")
            self.chat.see(tk.END)
        self.llamar_en_ui(_hacer)

    def _enviar_texto(self, event=None):
        texto = self.entrada.get().strip()
        if not texto:
            return
        self.entrada.delete(0, tk.END)
        self.agregar_chat("tu", texto)
        print(f"Tú (Teclado): {modulo_memoria.registro(texto)}")
        despachar_texto(quitar_nombre(texto) or texto)

    def _alternar_microfono(self, event=None):
        self.microfono_activo = not self.microfono_activo
        self.set_texto_estado("Escuchando..." if self.microfono_activo else "Micrófono en pausa")

    def _coords_circulo(self, item, r):
        self.canvas.coords(item, self.cx - r, self.cy - r, self.cx + r, self.cy + r)

    def _animar(self):
        self._vaciar_cola_ui()

        if self.modo == "3":
            if self.nueva_imagen_lista and self.imagen_procesada_pil is not None:
                self.vts_tk_img = ImageTk.PhotoImage(self.imagen_procesada_pil)
                self.canvas.itemconfig(self.avatar_id, image=self.vts_tk_img)
                self.canvas.coords(self.avatar_id, self.canvas.winfo_width() // 2, self.canvas.winfo_height() // 2)
                self.nueva_imagen_lista = False
                if self.microfono_activo and not self.hablando:
                    self.canvas.itemconfig(self.texto_estado, text="")
            elif self.cap and not self.cap.isOpened():
                self.canvas.itemconfig(self.texto_estado, text="[Sin señal] Verifica la cámara", fill="#FFFFFF")

        elif self.modo == "2" and self.avatar_id:
            if self.hablando:
                self.fase += 0.25
                offset_y = int(3 * math.sin(self.fase * 0.9))
                self.canvas.itemconfig(self.avatar_id, image=self.img_abierta if math.sin(self.fase * 1.5) > 0 else self.img_cerrada)
            else:
                self.fase += 0.04
                offset_y = int(8 * math.sin(self.fase))
                self.canvas.itemconfig(self.avatar_id, image=self.img_cerrada)
            self.canvas.coords(self.avatar_id, self.cx, self.cy + offset_y)

        elif self.modo == "1":
            if self.hablando:
                self.fase += 0.25
                r = self.radio_base + int(12 * (1 + math.sin(self.fase)))
                color, borde = "#1d5f8a", "#55ddff"
            elif not self.microfono_activo:
                r = self.radio_base
                color, borde = "#4a1a1a", "#ff5555"
            elif self.atento:
                self.fase += 0.08
                r = self.radio_base + int(4 * (1 + math.sin(self.fase)))
                color, borde = "#173a25", "#4fd47f"
            else:
                self.fase += 0.04
                r = self.radio_base + int(2 * (1 + math.sin(self.fase)))
                color, borde = "#112233", modulo_animo.color()      # el orbe muestra su ánimo

            self._coords_circulo(self.glow2, r + 26)
            self._coords_circulo(self.glow1, r + 13)
            self._coords_circulo(self.orbe, r)
            self._coords_circulo(self.nucleo, max(6, int(r * 0.22 + (3 * abs(math.sin(self.fase * 1.5))))))
            self.canvas.itemconfig(self.orbe, fill=color, outline=borde)

        self.ventana.after(25, self._animar)

    def set_texto_estado(self, texto):
        self.llamar_en_ui(lambda: self.canvas.itemconfig(self.texto_estado, text=texto))

    def set_hablando(self, activo, texto=None):
        self.hablando = activo
        self.set_texto_estado(texto or ("Hablando..." if activo else "En espera..."))

    def iniciar(self):
        self.ventana.mainloop()


visor_vrm = None
if MODO_AVATAR == "4":
    import modulo_vrm
    ui = modulo_vrm.PanelSora()
else:
    ui = VentanaSora()
cola_preguntas_texto = queue.Queue()


# ==========================================
# CIERRE ORDENADO
# ==========================================
# Al cerrar la ventana o con Ctrl+C, Python seguía finalizando con hilos de audio (PortAudio/SDL), Tk y
# micrófono todavía vivos y el proceso moría con SIGSEGV. Se libera todo en orden y se sale con os._exit(0),
# que evita esa finalización problemática.
_cerrando = threading.Event()


def apagar_sora(*_args):
    if _cerrando.is_set():
        return
    _cerrando.set()
    CTX["avisos_steam"].cerrar()
    modulo_conectores.local.cerrar_servicios()
    CTX["gestor_obs"].cerrar()
    if getattr(ui, "movimiento", None):
        ui.movimiento.cerrar()
    if visor_vrm is not None and visor_vrm.poll() is None:
        visor_vrm.terminate()
    print("[Sora]: Cerrando de forma ordenada...")
    modulo_acompanante.registrar_uso(set())
    modulo_charla.al_cerrar()
    for limpieza in (lambda: modulo_terminal.limpiar(), lambda: modulo_musica._detener_fondo(), lambda: modulo_fondos.limpiar(),
                     lambda: pygame.mixer.music.stop(), lambda: pygame.mixer.quit()):
        try:
            limpieza()
        except Exception:
            pass
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    except Exception:
        pass
    os._exit(0)





# ==========================================
# VOZ (TTS)
# ==========================================
iniciativa = modulo_iniciativa.Iniciativa()
_metricas = threading.local()
_omitir_saludo = threading.Event()
_ultima_voz = 0
_lock_voz = threading.Lock()     # evita que dos hilos (alarma + respuesta) hablen encima uno del otro


# Estado del servicio de voz de Microsoft. Si responde 403 (Microsoft cambió su validación y la versión
# instalada de edge-tts quedó vieja) no tiene sentido reintentar cada frase: se usa la voz de emergencia
# durante unos minutos y se avisa UNA vez, con la solución.
_estado_tts = {"caido_hasta": 0.0, "avisado": False}


async def _generar(texto, ruta):
    velocidad, tono = modulo_animo.ajustar_voz(VELOCIDAD_VOZ, TONO_VOZ)
    await edge_tts.Communicate(texto, VOZ, rate=velocidad, pitch=tono).save(ruta)


def _limpiar_para_voz(texto):
    t = re.sub(r"\*[^*\n]*\*", "", texto)                                  # *acciones* entre asteriscos
    t = re.sub(r"https?://\S+", "", t)
    t = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]", "", t)        # emojis
    t = re.sub(r"[#`*_>]", "", t)                                           # restos de markdown
    return t.strip()


@modulo_metricas.etapa("respuesta")
def hablar(texto, reaccion=None):
    global _ultima_voz
    texto = modulo_personalidad.pulir(str(texto))
    texto_limpio = _limpiar_para_voz(texto)
    if not texto_limpio:
        return
    inicio = getattr(_metricas, "inicio", None)
    if inicio is not None:
        print(f"[Turno] Primer texto en {time.monotonic()-inicio:.2f} s")
        _metricas.inicio = None
    print(f"{NOMBRE}: {texto}")
    if reaccion is None and hasattr(ui, "animo"):
        import modulo_vrm
        reaccion = modulo_vrm.reaccion_visual("", texto, {})
        reaccion["emocion"] = reaccion["emocion"] or modulo_animo.expresion()
    if reaccion is not None and hasattr(ui, "reaccion"):
        ui.agregar_chat("sora", str(texto), reaccion)
    else:
        ui.agregar_chat("sora", str(texto))
    with _lock_voz:
        if getattr(ui, "voz", True):
            _ultima_voz += 1
            try:
                _reproducir(texto_limpio)
            finally:
                ui.generando = False
                ui.set_hablando(False, "En espera...")


def _reproducir(texto_limpio):
    ui.generando = True
    ui.set_texto_estado("Generando voz...")

    fragmentos = modulo_frases.dividir(texto_limpio)
    cola_audios = queue.Queue(maxsize=2)
    cancelar, fin = threading.Event(), threading.Event()

    if getattr(_metricas, "saludo", False):
        cancelar = _omitir_saludo

    def enviar(audio):
        while not cancelar.is_set() and not fin.is_set():
            try:
                cola_audios.put(audio, timeout=.1)
                return
            except queue.Full:
                continue

    def generar(carpeta):
        for frag in fragmentos:
            if cancelar.is_set() or fin.is_set():
                return
            clave = (frag, modulo_voz.MOTOR, modulo_voz.MODELO, modulo_voz.VOZ,
                     modulo_animo.estado(), VOZ, VELOCIDAD_VOZ, TONO_VOZ)
            guardar = modulo_oido.activo("CACHE_VOZ") and len(frag) <= 240
            base = os.path.join(carpeta, uuid.uuid4().hex)
            wav = modulo_frases.cache.leer((clave, ".wav")) if guardar else None
            if wav:
                enviar((".wav", wav))
                continue
            if modulo_voz.generar(frag, base + ".wav"):
                wav = Path(base + ".wav").read_bytes()
                if guardar:
                    modulo_frases.cache.guardar((clave, ".wav"), wav)
                enviar((".wav", wav))
                continue
            ruta = base + ".mp3"
            mp3 = modulo_frases.cache.leer((clave, ".mp3")) if guardar else None
            if mp3:
                enviar((".mp3", mp3))
                continue
            if time.time() < _estado_tts["caido_hasta"]:
                break                      # Edge está caído: entra la voz de emergencia
            for intento in (1, 2):
                try:
                    inicio_voz = time.monotonic()
                    asyncio.run(_generar(frag, ruta))
                    print(f"[Voz] Edge TTS • {time.monotonic()-inicio_voz:.2f} s por fragmento")
                    mp3 = Path(ruta).read_bytes()
                    if guardar:
                        modulo_frases.cache.guardar((clave, ".mp3"), mp3)
                    enviar((".mp3", mp3))
                    break
                except Exception as e:
                    texto_error = str(e)
                    if "403" in texto_error:
                        _estado_tts["caido_hasta"] = time.time() + 300
                        if not _estado_tts["avisado"]:
                            _estado_tts["avisado"] = True
                            print("[Aviso TTS]: Microsoft rechazó la conexión de voz (403). Casi seguro su versión de "
                                  "edge-tts es vieja (Microsoft cambió el token de validación en oct-2026). "
                                  "Solución: python -m pip install -U edge-tts  y reinicie Sora. "
                                  "Mientras tanto hablo con la voz de emergencia (espeak-ng).")
                        break
                    print(f"[Aviso TTS]: Error al generar '{frag[:20]}...' (intento {intento}): {texto_error[:160]}")
                    time.sleep(0.5)
            else:
                break                      # dos fallos seguidos: no insistir con el resto
            if time.time() < _estado_tts["caido_hasta"]:
                break

    def hilo_descargador():
        try:
            with tempfile.TemporaryDirectory() as carpeta:
                generar(carpeta)
        except Exception as error:
            print("[Voz] Falló la generación", type(error).__name__)
        finally:
            enviar(None)

    threading.Thread(target=hilo_descargador, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as carpeta:
            _reproducir_cola(cola_audios, fragmentos, carpeta, cancelar, fin)
    finally:
        fin.set()


def _reproducir_cola(cola, fragmentos, carpeta, cancelar, fin):
    reproducidos = 0

    def comenzar():
        if not ui.hablando:
            ui.generando = False
            ui.set_hablando(True, "Hablando...")
            if mic is not None:
                modulo_oido.iniciar_monitor(ui, cancelar, fin)

    while not cancelar.is_set():
        try:
            audio = cola.get(timeout=.1)
        except queue.Empty:
            continue
        if audio is None or cancelar.is_set():
            break
        extension, datos = audio
        ruta = Path(carpeta) / ("voz" + extension)
        try:
            ruta.write_bytes(datos)
            comenzar()
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            _tocar(str(ruta), cancelar)
            reproducidos += 1
        except (OSError, pygame.error, ValueError) as error:
            print(f"[Aviso de Audio]: {error}")
            break

    if reproducidos < len(fragmentos) and not cancelar.is_set() and shutil.which("espeak-ng"):
        texto = " ".join(fragmentos[reproducidos:])
        comenzar()
        comando = ["espeak-ng", "-v", "es-419+f3", "-s", "150", "-p", "60"]
        frase = ["--", texto[:600]]
        if pygame.mixer.get_init():
            try:
                wav = os.path.join(carpeta, "respuesta.wav")
                subprocess.run(comando + ["-w", wav] + frase, check=True)
                _tocar(wav, cancelar)
                return
            except (OSError, subprocess.SubprocessError, pygame.error) as error:
                print(f"[VRM] Uso directo de eSpeak: {error}")
        if not cancelar.is_set():
            with subprocess.Popen(comando + frase, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.DEVNULL) as voz:
                while voz.poll() is None:
                    if cancelar.wait(.05):
                        voz.terminate()
                        break


def _tocar(ruta, cancelar):
    if hasattr(ui, "labios") and not getattr(ui, "solo_voz", False):
        import modulo_labios
        return modulo_labios.reproducir(ruta, ui, pygame.mixer, cancelar)
    pygame.mixer.music.load(ruta)
    try:
        if not cancelar.is_set():
            pygame.mixer.music.play()
            modulo_metricas.primer_audio()
            while pygame.mixer.get_init() and pygame.mixer.music.get_busy():
                if cancelar.wait(.03):
                    pygame.mixer.music.stop()
                    break
    finally:
        if pygame.mixer.get_init():
            pygame.mixer.music.unload()


# ==========================================
# OÍDOS (reconocimiento de voz)
# ==========================================
reconocedor = sr.Recognizer()
try:
    mic = sr.Microphone()
except Exception as e:           # sin micrófono o sin PyAudio: Sora sigue funcionando por texto
    mic = None
    print(f"[Aviso] No se pudo abrir el micrófono ({e}). Solo funcionará la entrada por texto.")
_turnos_desde_calibracion = [999]
_lock_mic = threading.Lock()


def _actividad(nombre):
    if hasattr(ui, "actividad"):
        return ui.actividad(nombre)
    return contextlib.nullcontext()


def escuchar():
    if mic is None or not ui.microfono_activo:
        time.sleep(0.5)
        return ""

    if modulo_oido.microfono_silenciado():
        ui.set_texto_estado("Micrófono silenciado en el sistema")
        time.sleep(1)
        return ""
    while ui.hablando or ui.generando:
        time.sleep(0.1)
    time.sleep(0.2)

    ui.set_texto_estado("En conversación…" if ui.atento else "Escuchando...")

    with _lock_mic, _actividad("micro"):
        marca_voz = _ultima_voz
        try:
            with mic as fuente:
                if _turnos_desde_calibracion[0] >= 10:
                    # Se recalibra el ruido ambiente cada cierto tiempo (ventilador, teclado...)
                    reconocedor.adjust_for_ambient_noise(fuente, duration=1.0)
                    reconocedor.energy_threshold = max(reconocedor.energy_threshold, 450)
                    _turnos_desde_calibracion[0] = 0
                else:
                    _turnos_desde_calibracion[0] += 1
                reconocedor.pause_threshold = 1.0
                _metricas.captura = time.monotonic()
                audio = reconocedor.listen(fuente, timeout=5, phrase_time_limit=12)
        except sr.WaitTimeoutError:
            return ""
        except Exception as e:
            print(f"[Aviso micrófono]: {e}")
            time.sleep(1)
            return ""

    if not ui.microfono_activo or marca_voz != _ultima_voz or ui.hablando or ui.generando:
        return ""

    # Un clip menor a ~0.5 s casi nunca es una frase real (golpe de teclado, click): no se manda a la API
    if len(audio.frame_data) / (audio.sample_rate * audio.sample_width) < 0.5:
        return ""

    dormida = (time.time() >= atento_hasta and not _esperando_respuesta.is_set()
               and not modulo_inteligencia.hay_confirmacion_pendiente())
    if not modulo_oido.permitir(audio, dormida):
        return ""
    if not ui.microfono_activo or marca_voz != _ultima_voz:
        return ""
    ui.set_texto_estado("Procesando audio...")
    try:
        with _actividad("audio"):
            if os.getenv("SORA_STT", "").lower() == "whisper":
                try:
                    texto = modulo_conectores.transcribir(audio.get_wav_data()).lower()
                except Exception as error:
                    print("[Whisper]", type(error).__name__, "Revisa el modelo y faster-whisper.")
                    return ""
            else:
                texto = reconocedor.recognize_google(audio, language="es-MX").lower()
            _metricas.escucha = time.monotonic() - _metricas.captura
            return texto
    except sr.UnknownValueError:
        return ""
    except sr.RequestError as e:
        print(f"[Aviso reconocimiento]: no se pudo contactar con el servicio de voz ({e})")
        return ""


@contextlib.contextmanager
def audio_en_pausa():
    """Libera micrófono y salida de audio mientras el equipo está suspendido y los reabre al volver
    (si siguen abiertos durante la suspensión, PortAudio/SDL pueden provocar un SIGSEGV al despertar)."""
    adquirido = _lock_mic.acquire(timeout=10)       # espera a que termine la escucha en curso
    try:
        try:
            pygame.mixer.quit()
        except pygame.error:
            pass
        yield
    finally:
        time.sleep(1.5)                              # deja que PipeWire/ALSA vuelvan a estar listos
        try:
            pygame.mixer.init()
        except pygame.error as e:
            print(f"[Aviso] No pude reabrir el audio de salida tras la suspensión ({e}).")
        if adquirido:
            _lock_mic.release()


cola_respuestas = queue.Queue()
_esperando_respuesta = threading.Event()


def preguntar(pregunta, espera=30):
    """Hace una pregunta en voz alta y devuelve la respuesta del señor, dicha por voz O escrita (o None)."""
    while not cola_respuestas.empty():          # descarta respuestas viejas
        try:
            cola_respuestas.get_nowait()
        except queue.Empty:
            break
    _esperando_respuesta.set()                  # desde ya, lo que se escriba es la respuesta
    try:
        hablar(pregunta)
        limite = time.time() + espera

        def oir():
            while _esperando_respuesta.is_set() and time.time() < limite:
                t = escuchar()
                if t and _parar_escritorio(quitar_nombre(t) or t):
                    continue
                if t:
                    cola_respuestas.put(t)
                    return
        # Durante tareas el bucle de voz sigue disponible para preguntas y cancelación.
        if not modulo_inteligencia.tarea_activa():
            threading.Thread(target=oir, daemon=True).start()
        try:
            return cola_respuestas.get(timeout=espera)
        except queue.Empty:
            return None
    finally:
        _esperando_respuesta.clear()


# ==========================================
# CEREBRO: ENTENDER Y EJECUTAR
# ==========================================
def responder(cmd):
    """Respuesta de charla con el cerebro (se usa también como respaldo cuando una habilidad falla)."""
    try:
        hablar(modulo_cerebro.pensar(cmd, modulo_memoria.contexto(cmd)))
    except Exception as e:
        hablar("No pude procesar esa petición. El detalle está en la terminal.")
        print(f"[Fallo Total Cerebro]: {e}")

def investigar(pregunta):
    """Busca en internet (Gemini + Google) y lo dice. True si respondió."""
    texto = modulo_cerebro.investigar(pregunta)
    if not texto:
        return False
    hablar(texto)
    modulo_cerebro.recordar_turno(pregunta, texto)
    return True




# Lo que las habilidades pueden pedirle a Sora (en vez de importar sora.py, que crearía una importación circular)
CTX = {
    "avisos_steam": modulo_steam_social.Avisos(),

    "nombre": NOMBRE,
    "gemini_client": gemini_client,
    "restaurar_sora": restaurar_sora,
    "proponer": lambda tema, respuesta, aporte: (modulo_animo.anotar_tema(tema, aporte),
                                                  iniciativa.proponer(tema, respuesta, aporte)),
    "contexto_orden": lambda cmd, breve: modulo_memoria.contexto(cmd) + (
        "" if breve else modulo_entorno.texto_router() + (modulo_proyectos.texto_contexto() if modulo_agente.modulo_activo("proyectos") else "")),
    "depurar_historial": modulo_cerebro.depurar_historial,
    "depurar_tema": modulo_animo.olvidar_tema,
    "preguntar": preguntar,
    "encolar_orden": lambda cmd: cola_preguntas_texto.put(quitar_nombre(cmd) or cmd),
    "solo_voz": lambda: MODO_AVATAR == "3" or getattr(ui, "solo_voz", False),
    "cancelar_pregunta": lambda: cola_respuestas.put(None) if _esperando_respuesta.is_set() else None,
    "responder": responder,
    "investigar": investigar,      # <- nueva
    "resumir": modulo_cerebro.resumir_para_voz,
    "recordar_consulta": modulo_cerebro.recordar_turno,
    "mostrar": lambda texto: ui.agregar_chat("sora", texto),
    "gestor_obs": modulo_obs.Gestor(),
    "album_sora": modulo_fotos_sora.Album(),
    "transferencias_drive": modulo_drive.Sesion(mostrar=lambda texto: ui.agregar_chat("sora", texto)),
    "audio_en_pausa": audio_en_pausa,
    "salir": apagar_sora,
}

CTX["avisos_steam"].iniciar()
modulo_inteligencia.registrar_base()

def procesar_comando(cmd, escucha=None):
    with modulo_metricas.turno(escucha):
        return _atender_comando(cmd)


def _atender_comando(cmd):
    if modulo_iniciativa.es_cierre(cmd):
        return apagar_sora()
    if modulo_inteligencia.controlar_tarea(cmd, hablar, CTX):
        return True
    iniciativa.entrada()
    iniciativa.turno(1)
    completado = False
    inicio = _metricas.inicio = time.monotonic()
    try:
        reaccion_propia = modulo_animo.al_escuchar(cmd)
        if reaccion_propia and not (modulo_inteligencia.hay_confirmacion_pendiente() or _esperando_respuesta.is_set()):
            frase, gesto = reaccion_propia
            modulo_cerebro.recordar_turno(cmd, frase)
            return hablar(frase, {"emocion": modulo_animo.expresion(), "gesto": gesto})
        marca = modulo_cerebro.ultimo_mensaje()
        if sora_comun.normalizar(cmd).strip(" .!") == "olvida lo que hablamos":
            modulo_animo.olvidar_temas()
            return hablar("Hecho. Borré los temas que guardé de nuestras charlas.")
        ajuste = iniciativa.configurar(cmd)
        if ajuste:
            return hablar(ajuste)
        completado = _procesar_comando(cmd)
        ultimo = modulo_cerebro.ultimo_mensaje()
        if ultimo and ultimo is not marca and ultimo.get("accion") and not modulo_inteligencia.hay_confirmacion_pendiente():
            coletilla = modulo_animo.comentario_de_tarea()
            if coletilla:
                hablar(coletilla)
        return completado
    except Exception:                     # un fallo suelto no debe matar el hilo de voz
        traceback.print_exc()
        modulo_animo.al_fallar()
        if modulo_personalidad.sin_bromas() or modulo_animo.delicado():
            hablar("No pude completar la orden. El detalle está en la terminal.")
        else:
            hablar("Eso falló. Digamos que era una prueba. El detalle está en la terminal.")
    finally:
        _metricas.inicio = None
        iniciativa.turno(-1, cmd if completado else "")
        print(f"[Turno] {time.monotonic()-inicio:.2f} s desde la orden hasta terminar la respuesta")


def _procesar_comando(cmd):
    global ultima_interaccion, atento_hasta
    ultima_interaccion = time.time()
    cmd = (cmd or "").strip()
    if not cmd:
        return

    if sora_comun.es_despedida(cmd):
        hablar("Hasta la próxima.")
        atento_hasta = 0.0        # vuelve a esperar a que la llamen por su nombre
        return

    with _actividad("orden"):
        return modulo_inteligencia.procesar(cmd, hablar, CTX)


def _parar_escritorio(cmd):
    if not modulo_inteligencia.parar_escritorio(cmd):
        return False
    aviso = "Control del escritorio detenido."
    ui.agregar_chat("sora", aviso)
    print("[Sora]", aviso)
    return True


def despachar_texto(cmd):
    """Orden escrita (ventana o terminal): si Sora está hablando se encola, si no se procesa ya."""
    global atento_hasta
    if modulo_iniciativa.es_cierre(cmd):
        return apagar_sora()
    if _parar_escritorio(cmd):
        return
    iniciativa.entrada()
    if modulo_agente.activo("TAREAS") and modulo_agente.control(cmd):
        threading.Thread(target=procesar_comando, args=(cmd,), daemon=True).start()
        return
    if _esperando_respuesta.is_set():        # es la respuesta a una pregunta de Sora, NO una orden
        cola_respuestas.put(cmd)
        return
    _omitir_saludo.set()
    if ui.hablando:
        cola_preguntas_texto.put(cmd)
    else:
        atento_hasta = time.time() + SEGUNDOS_MODO_CONVERSACION
        threading.Thread(target=procesar_comando, args=(cmd,), daemon=True).start()


# ==========================================
# BUCLES DEL SISTEMA
# ==========================================
def _bloqueo_iniciativa():
    if modulo_inteligencia.tarea_activa():
        return "tarea en curso"
    if modulo_animo.guantes():
        return "guantes puestos"
    if ui.hablando or ui.generando or _lock_voz.locked():
        return "voz en curso"
    if getattr(ui, "escribiendo", False):
        return "escritura reciente"
    if getattr(ui, "actividades", {}).get("audio"):
        return "dictado en proceso"
    if _esperando_respuesta.is_set() or modulo_inteligencia.hay_confirmacion_pendiente():
        return "respuesta pendiente"
    if not cola_preguntas_texto.empty():
        return "mensajes en cola"
    return ""


def _no_molestar():
    """Momentos en los que no conviene hablar sola: pantalla completa (juego, video) o música."""
    if modulo_musica._mpv_activo() and modulo_musica._mpv_cmd(["get_property", "pause"]) is not True:
        return "hay música"
    activa = sora_comun.hyprctl_json("activewindow")
    if isinstance(activa, dict) and activa.get("fullscreen") and not sora_comun.es_ventana_sora(activa):
        return "pantalla completa"
    return ""


_proximo_gesto = [time.time() + 30]
_proximo_aviso = [time.time() + 60]


def _vida_en_reposo():
    """Modo 4: expresión según el ánimo y algún gesto espontáneo de vez en cuando."""
    if not hasattr(ui, "gesticular"):
        return
    ui.animo = modulo_animo.expresion()
    ui.postura = modulo_animo.postura()
    if time.time() >= _proximo_gesto[0]:
        _proximo_gesto[0] = time.time() + random.uniform(25, 70)
        if not (ui.hablando or ui.generando or _esperando_respuesta.is_set()):
            ui.gesticular(modulo_animo.gesto_de_reposo())


def _revisar_iniciativa():
    global atento_hasta
    _vida_en_reposo()
    bloqueo = _bloqueo_iniciativa()
    avisos_steam = CTX.get("avisos_steam")
    if (avisos_steam and avisos_steam.cola and modulo_agente.modulo_activo("steam")
            and not bloqueo and iniciativa.aviso() and not _no_molestar()):
        aviso = avisos_steam.siguiente()
        if aviso and iniciativa.aviso(reservar=True):
            hablar(aviso)
            return
    if not bloqueo and time.time() >= _proximo_aviso[0] and iniciativa.aviso():
        _proximo_aviso[0] = time.time() + 60
        if not _no_molestar():
            aviso = modulo_animo.aviso_equipo() or modulo_acompanante.distraccion()
            if aviso and not _bloqueo_iniciativa() and iniciativa.aviso(reservar=True):
                hablar(aviso)
                return
    # las consultas a Hyprland y mpv solo cuando ya toca hablar
    if (not bloqueo and iniciativa.pendiente
            and iniciativa.reloj() - iniciativa.ultimo >= iniciativa._espera() and iniciativa.aviso()):
        bloqueo = _no_molestar()
    inactiva, frase = iniciativa.revisar(bloqueo)
    if hasattr(ui, "inactiva"):
        ui.inactiva = inactiva
    if frase and not _cerrando.is_set():
        print("[Iniciativa] Comentario espontáneo")
        epoca = iniciativa.epoca
        if not iniciativa.tema:
            frase = modulo_charla.comentario()
        if epoca != iniciativa.epoca or _bloqueo_iniciativa() or iniciativa.en_silencio() or _no_molestar():
            return                                  # le hablaron mientras pensaba
        modulo_cerebro.recordar_comentario(frase)
        reaccion = {"emocion": "relaxed", "gesto": "curiosidad" if frase.endswith("?") else "asentir"}
        reaccion["emocion"] = modulo_animo.expresion()
        hablar(frase, reaccion)
        if frase.endswith("?") or iniciativa.seguidas == 1:      # solo espera respuesta si tiene sentido
            atento_hasta = time.time() + SEGUNDOS_MODO_CONVERSACION


def checkin_periodico():
    print("[Iniciativa]", f"Activa tras {iniciativa.pausa} s de pausa." if iniciativa.activa else "Desactivada.")
    proxima_revision = 0
    while not _cerrando.wait(1):
        try:
            _revisar_iniciativa()
            if time.monotonic() >= proxima_revision:
                proxima_revision = time.monotonic()+30
                if not getattr(ui, "solo_voz", False) and not _bloqueo_iniciativa():
                    modulo_inteligencia.revisar_seguimientos(CTX)
        except Exception as exc:
            print(f"[Iniciativa] Falló una revisión ({type(exc).__name__}). El seguimiento continúa.")


def vigilar_cola_preguntas():
    while True:
        cmd = cola_preguntas_texto.get()
        while ui.hablando:
            time.sleep(0.2)
        print(f"Tú (en cola): {modulo_memoria.registro(cmd)}")
        procesar_comando(cmd)

def entrada_consola():
    while True:
        try:
            texto = input()
        except EOFError:
            return                  # sin terminal interactiva: no hay nada que leer
        except Exception:
            time.sleep(1)
            continue
        if texto.strip():
            print(f"Tú (Terminal): {modulo_memoria.registro(texto)}")
            ui.agregar_chat("tu", texto)
        if modulo_iniciativa.es_cierre(texto):
            return apagar_sora()
        orden = quitar_nombre(texto) or texto
        if _parar_escritorio(orden):
            continue
        if _esperando_respuesta.is_set() and not (modulo_inteligencia.tarea_activa() and modulo_agente.control(orden)):
            cola_respuestas.put(texto)
            continue
        despachar_texto(orden)


def bucle_sora():
    global atento_hasta
    inicio_saludo = time.time()
    if modulo_agente.activo("SALUDO") and not _omitir_saludo.is_set():
        saludo = modulo_charla.apertura()
        if not _omitir_saludo.is_set():
            _metricas.saludo = True
            try:
                hablar(saludo)
            finally:
                _metricas.saludo = False
    modulo_manana.al_iniciar(hablar, CTX)
    iniciativa.seguidas = max(iniciativa.seguidas, 1)       # tras abrir, espera más antes de insistir
    atento_hasta = time.time() + SEGUNDOS_MODO_CONVERSACION
    if not iniciativa.tema and ultima_interaccion <= inicio_saludo:
        iniciativa.proponer("", "", "")
    while True:
        ui.atento = time.time() < atento_hasta
        texto = escuchar()
        if not texto:
            continue
        if modulo_iniciativa.es_cierre(texto):
            return apagar_sora()
        if _parar_escritorio(quitar_nombre(texto) or texto):
            continue
        if modulo_agente.activo("TAREAS") and modulo_agente.control(quitar_nombre(texto) or texto):
            ui.agregar_chat("tu", texto)
            procesar_comando(quitar_nombre(texto) or texto, _metricas.escucha)
            continue
        if _esperando_respuesta.is_set():      # es la respuesta a una pregunta, no una orden nueva
            ui.agregar_chat("tu", texto)
            cola_respuestas.put(texto)
            continue
        en_modo_conversacion = time.time() < atento_hasta
        tiene_nombre, cmd_sin_nombre = sora_comun.detectar_nombre(texto)
        palabras = texto.split()
        es_comando_directo = (bool(palabras) and palabras[0] in COMANDOS_DIRECTOS) or bool(modulo_aportes.consulta_breve(texto))

        # Si Sora acaba de pedir una confirmación, un "sí"/"no" corto vale sin decir su nombre
        if (modulo_inteligencia.hay_confirmacion_pendiente() or CTX["gestor_obs"].espera("pc")) and len(palabras) <= 4:
            es_comando_directo = True

        if sora_comun.normalizar(texto).strip(" .!?") in ("solo responde", "activa la iniciativa", "desactiva la iniciativa", "habla por tu cuenta", "no hables por tu cuenta", "callate", "guarda silencio"):
            es_comando_directo = True
        if not tiene_nombre and not en_modo_conversacion and not es_comando_directo:
            ui.set_hablando(False, f'Diga "{NOMBRE}" para activar')
            time.sleep(1.2)
            continue

        print(f"Tú (Voz): {modulo_memoria.registro(texto)}")
        ui.agregar_chat("tu", texto)
        atento_hasta = time.time() + SEGUNDOS_MODO_CONVERSACION
        procesar_comando(cmd_sin_nombre if tiene_nombre else texto.strip(), _metricas.escucha)


if __name__ == "__main__":
    signal.signal(signal.SIGINT, apagar_sora)       # Ctrl+C en la terminal
    signal.signal(signal.SIGTERM, apagar_sora)
    registrar_uso = modulo_acompanante.registrar_uso if modulo_agente.activo("TIEMPO_JUEGOS") else None
    cuenta_activa = False
    ajustes.iniciativa = iniciativa
    if MODO_AVATAR == "4":
        import modulo_autocorreo
        modulo_autocorreo.iniciar(ajustes, _cerrando)
        import modulo_chat_discord
        modulo_chat_discord.iniciar(ajustes, _cerrando)
        ui.configurar(ajustes)
        ui.progreso = modulo_inteligencia.progreso
        ui.enviar = lambda texto: despachar_texto(quitar_nombre(texto) or texto)
        ui.microfono_disponible = mic is not None
        ui.espera_respuesta = _esperando_respuesta.is_set
        try:
            try:
                import modulo_juego
                automatico = modulo_juego.habilitado()
                if automatico:
                    juego = modulo_juego.detectar()
                    ui.solo_voz = bool(juego)
                    if juego:
                        print(f"[Juego] Solo voz • {juego}")
            except Exception as error:
                automatico = False
                print(f"[Juego] Detección no disponible ({error})")
            visor_vrm = modulo_vrm.iniciar(ui)
            if automatico:
                modulo_juego.vigilar(ui, visor_vrm, _cerrando, registrar_uso)
                cuenta_activa = True
            CTX["respuesta_visual"] = lambda cmd, texto, decision: hablar(
                texto, modulo_vrm.reaccion_visual(cmd, texto, decision))
        except (ImportError, OSError, RuntimeError) as error:
            print(f"[VRM] Continúo con el chat clásico. {error}")
            ui = VentanaSora()
    if visor_vrm is None:
        ui.ventana.protocol("WM_DELETE_WINDOW", apagar_sora)
    if registrar_uso and not cuenta_activa:
        try:
            import modulo_juego
            modulo_juego.contar(_cerrando, registrar_uso)
        except ImportError:
            print("[Juego] Contador no disponible.")
    modulo_tiempo.iniciar_reloj(hablar)
    modulo_conectores.local.iniciar_actividad(_cerrando, CTX["mostrar"])
    modulo_telegram.iniciar(_cerrando, CTX, ui)
    if modulo_agente.modulo_activo("fondos"):
        modulo_fondos.iniciar(hablar)

    threading.Thread(target=bucle_sora, daemon=True).start()
    threading.Thread(target=checkin_periodico, daemon=True).start()
    threading.Thread(target=vigilar_cola_preguntas, daemon=True).start()
    threading.Thread(target=entrada_consola, daemon=True).start()

    if visor_vrm is not None:
        # Tk se ejecuta en el hilo principal. El visor solo solicita la sección.
        while visor_vrm.poll() is None:
            if ui.cuentas.wait(.25):
                try:
                    abrir_panel(None, ajustes, ui.seccion_cuentas, visor_vrm)
                except tk.TclError:
                    ui.agregar_chat("sora", "No pude abrir los ajustes locales. Revisa Tk y XWayland.")
                finally:
                    ui.configurar(ajustes)
                    ui.cuentas.clear()
        apagar_sora()
    else:
        ui.iniciar()
