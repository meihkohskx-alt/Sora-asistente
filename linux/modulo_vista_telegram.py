"""Directo de video hacia Telegram y órdenes desde el chat privado de Sora."""
import re
import hashlib
import select
import shutil
import tempfile
from pathlib import Path
import os
import subprocess
import sys
import threading
import time


def indicador():
    import tkinter as tk
    ventana = tk.Tk()
    ventana.title("Sora · pantalla compartida")
    ventana.overrideredirect(True)
    ventana.attributes("-topmost", True)
    ventana.geometry("+24+48")
    boton = tk.Button(ventana, bg="#a52235", fg="white", padx=14, pady=7,
                      text="Telegram · Dejar de compartir", command=ventana.destroy)
    boton.pack()
    ventana.after(1815000, ventana.destroy)
    ventana.update()
    if not ventana.winfo_viewable():
        return
    print("visible", flush=True)
    def vigilar():
        if os.getppid() != padre:
            ventana.destroy()
        else:
            ventana.after(500, vigilar)
    padre = os.getppid()
    vigilar()
    ventana.mainloop()


def mostrar_indicador():
    proceso = subprocess.Popen([sys.executable, __file__], stdout=subprocess.PIPE)
    if not select.select([proceso.stdout], [], [], 4)[0] or proceso.stdout.readline().strip() != b"visible":
        proceso.terminate()
        proceso.wait(timeout=3)
        raise RuntimeError("Indicador no disponible")
    return proceso


def disponible():
    from modulo_agente import activo, modulo_activo
    if not activo("ESCRITORIO") or not modulo_activo("vision"):
        return False
    estado = subprocess.run(["loginctl", "show-session", "auto", "-p", "Active", "-p", "LockedHint"],
                            capture_output=True, text=True, timeout=2, check=True)
    return {"Active=yes", "LockedHint=no"} <= set(estado.stdout.splitlines())


CONFIG = Path.home() / ".config" / "sora" / "directo-telegram"
AYUDA = """Video en vivo de la PC · 720p
/configurarpc · Abre el configurador en la PC
/verpc · Iniciar en tu canal privado (máximo 30 minutos)
/pararpc · Cortar la señal
Durante la transmisión puedes usar
/pc ventanas
/pc enfoca Firefox
/pc controles
/pc pulsa Aceptar
/pc escribe aquí Hola
/apagar · Apagar la PC con confirmación
Solo funcionan controles accesibles. Evita mostrar datos privados."""


def validar_destino(url):
    if not re.fullmatch(r"rtmps://(?:[a-z0-9-]+\.)*rtmp\.t\.me(?::443)?/s/[A-Za-z0-9_:=-]{8,256}", url):
        raise ValueError("Se requiere una URL RTMPS de Telegram y su clave.")
    return url


def configurar():
    import tkinter as tk
    from tkinter import simpledialog, messagebox
    raiz = tk.Tk()
    raiz.withdraw()
    titulo = "Sora · Directo privado de Telegram"
    base = simpledialog.askstring(titulo, "Usa un canal privado sin otros miembros.\n"
                                  "En Transmitir con… copia la URL del servidor RTMPS de Telegram.")
    if not base:
        return
    clave = simpledialog.askstring(titulo, "Clave de transmisión del canal privado", show="•")
    if not clave:
        return
    try:
        destino = validar_destino(base.strip().rstrip("/") + "/" + clave.strip())
    except ValueError as error:
        messagebox.showerror(titulo, str(error))
        return
    CONFIG.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with tempfile.NamedTemporaryFile("w", dir=CONFIG.parent, delete=False) as f:
        f.write(destino)
    os.replace(f.name, CONFIG)
    messagebox.showinfo(titulo, "Guardado en esta PC. En el chat de Sora usa /verpc.")


def destino_local():
    if CONFIG.is_symlink() or CONFIG.stat().st_mode & 0o077:
        raise ValueError("Revisa los permisos del archivo de configuración.")
    return validar_destino(CONFIG.read_text().strip())


def grabador(monitor):
    return ["gpu-screen-recorder", "-w", monitor, "-s", "1280x720", "-cursor", "yes",
            "-f", "20", "-fm", "cfr", "-c", "flv", "-k", "h264", "-keyint", "1",
            "-bm", "cbr", "-q", "1800"]


def transmitir(destino):
    """Pasa el flujo FLV del grabador directamente a la salida RTMPS de FFmpeg."""
    import ctypes as c
    from ctypes.util import find_library

    lib = c.CDLL(find_library("avformat"))
    lib.avio_open2.argtypes = [c.POINTER(c.c_void_p), c.c_char_p, c.c_int, c.c_void_p,
                              c.POINTER(c.c_void_p)]
    lib.avio_closep.argtypes = [c.POINTER(c.c_void_p)]
    lib.avio_write.argtypes = [c.c_void_p, c.c_char_p, c.c_int]
    lib.avio_write.restype = None
    lib.avio_flush.argtypes = [c.c_void_p]
    lib.avio_flush.restype = None
    lib.av_dict_set.argtypes = [c.POINTER(c.c_void_p), c.c_char_p, c.c_char_p, c.c_int]
    lib.av_dict_free.argtypes = [c.POINTER(c.c_void_p)]
    lib.av_dict_free.restype = None
    opciones = c.c_void_p()
    conexion = c.c_void_p()
    try:
        for k, v in [(b"tls_verify", b"1"), (b"rw_timeout", b"8000000")]:
            if lib.av_dict_set(c.byref(opciones), k, v, 0) < 0:
                raise RuntimeError("Opción de transporte inválida")
        if lib.avio_open2(c.byref(conexion), destino.encode(), 2, None, c.byref(opciones)) < 0:
            raise ConnectionError("No se pudo conectar al servidor")
        inicio = True
        while bloque := sys.stdin.buffer.read1(65536):
            lib.avio_write(conexion, bloque, len(bloque))
            lib.avio_flush(conexion)
            if inicio:
                print("emitiendo", flush=True)
                inicio = False
    finally:
        lib.av_dict_free(c.byref(opciones))
        if conexion:
            lib.avio_closep(c.byref(conexion))


def cerrar(proceso):
    if proceso is None:
        return
    if proceso.poll() is None:
        proceso.terminate()
        try:
            proceso.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proceso.kill()
            proceso.wait()
    if proceso.stdout:
        proceso.stdout.close()


class Vista:
    def __init__(self, bot):
        self.bot = bot
        self.parar = threading.Event()
        self.hilo = self.barra = None
        self.fin = 0
        self.en_vivo = False
        self.ajustes = None
        self.listo = threading.Event()

    def configurar_pc(self):
        if self.activa() or not disponible():
            return "Detén la transmisión y desbloquea la PC antes de configurar."
        if self.ajustes is None or self.ajustes.poll() is not None:
            self.ajustes = subprocess.Popen([sys.executable, __file__, "configurar"])
        return "Completa la configuración en la ventana de la PC. No envíes la clave al chat."

    def activa(self):
        return (self.bot.sesion.vigente() and not self.parar.is_set() and time.monotonic() < self.fin
                and self.barra is not None and self.barra.poll() is None)

    def preparar(self):
        from modulo_drive import Plan
        from sora_comun import monitor_enfocado
        if self.hilo and self.hilo.is_alive():
            return self.estado()
        try:
            destino = destino_local()
        except (OSError, ValueError):
            return ("Usa /configurarpc para abrir el configurador en la PC. "
                    "No envíes la clave por Telegram.")
        if not shutil.which("gpu-screen-recorder") or not disponible():
            return "Revisa el grabador, la sesión desbloqueada, Control del escritorio y Capturas y visión."
        monitor = (monitor_enfocado() or {}).get("name")
        if not monitor:
            return "No encuentro el monitor activo."
        return Plan(f"¿Transmito {monitor} en vivo a 720p durante un máximo de 30 minutos, sin audio? "
                    "Todos los miembros del canal configurado podrán verlo. Verifica que estés solo.",
                    lambda: self.iniciar(monitor, destino), controles=("ESCRITORIO", "MODULO_VISION"))

    def iniciar(self, monitor, destino):
        if self.hilo and self.hilo.is_alive():
            return "Ya hay una transmisión en curso."
        if not disponible() or destino_local() != destino:
            return "Cambió el destino o la sesión. Vuelve a usar /verpc."
        self.barra = mostrar_indicador()
        self.parar.clear()
        self.listo.clear()
        self.fin = time.monotonic() + 1800
        self.hilo = threading.Thread(target=self._emitir, args=(monitor, destino),
                                     name="telegram-directo", daemon=True)
        self.hilo.start()
        self.listo.wait(5)
        return self.estado()

    def estado(self):
        if self.parar.is_set():
            return "La señal está detenida."
        if self.en_vivo:
            return ("La PC está enviando video. Ahora pulsa «Iniciar transmisión» en el mismo canal "
                    "privado y comprueba la imagen. Usa /pararpc para cortar el envío.")
        return "Conectando. Espera unos segundos y consulta /verpc antes de iniciar el directo en el canal."

    def detener(self):
        self.parar.set()
        return "Deteniendo la señal. Finaliza también el directo en tu canal de Telegram."

    def _emitir(self, monitor, destino):
        captura = envio = None
        aviso = "Terminó la señal de video de la PC."
        try:
            if not self.activa() or not disponible():
                return
            captura = subprocess.Popen(grabador(monitor), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            sello = hashlib.sha256(destino.encode()).hexdigest()
            envio = subprocess.Popen(["/usr/bin/python3", __file__, "emitir", str(os.getpid()), sello],
                                     stdin=captura.stdout,
                                     stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            captura.stdout.close()
            inicio = time.monotonic()
            while self.activa() and disponible():
                if envio.poll() is not None or captura.poll() is not None:
                    raise RuntimeError("Video interrumpido")
                if not self.en_vivo:
                    if select.select([envio.stdout], [], [], 0)[0]:
                        self.en_vivo = envio.stdout.readline().strip() == b"emitiendo"
                        if self.en_vivo:
                            self.listo.set()
                    if time.monotonic() - inicio > 20:
                        raise TimeoutError
                if self.parar.wait(.5):
                    break
        except Exception as error:
            print("[Directo Telegram]", type(error).__name__)
            aviso = "Se interrumpió el video. Revisa el directo del canal, la clave y la conexión."
        finally:
            detenida = self.parar.is_set()
            self.parar.set()
            self.en_vivo = False
            self.listo.set()
            for proceso in (envio, captura, self.barra):
                cerrar(proceso)
            if not detenida:
                try:
                    self.bot._texto(aviso)
                except Exception:
                    print("[Directo Telegram] Sin conexión para avisar del cierre.")

    def control(self, orden):
        import modulo_escritorio as escritorio
        from modulo_drive import Plan, TextoCuenta
        if not self.en_vivo or not self.activa() or not disponible():
            return "Primero inicia /verpc en una sesión desbloqueada."
        resultado = escritorio.orden(orden)
        if not resultado or resultado[0] != "escritorio":
            return "Consulta /controlpc para ver las órdenes disponibles."
        params = resultado[1]
        pregunta = escritorio.preparar(params)
        if params.get("_error"):
            return params["_error"]
        sesion = self.hilo

        def ejecutar():
            if self.hilo is not sesion or not self.activa() or not disponible():
                return "La vista ya terminó. No ejecuté la orden."
            salida = []
            escritorio.ejecutar(params, salida.append, {})
            return TextoCuenta("\n".join(salida) or "Sin resultados.")

        if pregunta:
            return Plan(pregunta, ejecutar, controles=("ESCRITORIO", "MODULO_VISION"))
        if params["operacion"] in ("ventanas", "activa", "controles"):
            return ejecutar()
        return "No pude confirmar el destino."


if __name__ == "__main__":
    if sys.argv[1:] == ["configurar"]:
        configurar()
    elif sys.argv[1:2] == ["emitir"]:
        # En Linux se corta la transmisión incluso si Sora termina de golpe.
        import ctypes
        import signal
        if ctypes.CDLL(None).prctl(1, signal.SIGTERM, 0, 0, 0) or os.getppid() != int(sys.argv[2]):
            sys.exit(1)
        url = destino_local()
        if hashlib.sha256(url.encode()).hexdigest() != sys.argv[3]:
            sys.exit(1)
        transmitir(url)
    else:
        indicador()
