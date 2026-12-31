"""Vista asistida en el chat privado. La aprobación y el corte pertenecen a la PC."""
import io
import json
import os
import subprocess
import sys
import threading
import time

AYUDA = """Control de Windows en tu chat privado
/configurarpc · Requisitos
/verpc · Solicita compartir la pantalla principal durante 10 minutos
/pc ventanas · /pc ventana activa · /pc enfoca Firefox
/pc controles · /pc pulsa Aceptar · /pc escribe aquí Hola
/pararpc · Finaliza la sesión. También puedes detenerla en la PC.
Confirma el inicio en la PC. La imagen se actualiza cada pocos segundos, sin audio."""


def disponible():
    from modulo_agente import activo, modulo_activo
    if os.name != "nt" or not activo("ESCRITORIO") or not modulo_activo("vision"):
        return False
    import ctypes as c
    import win32ts
    try:
        numero = c.c_ulong()
        if not c.windll.kernel32.ProcessIdToSessionId(os.getpid(), c.byref(numero)):
            return False
        sesion = numero.value
        if win32ts.WTSQuerySessionInformation(win32ts.WTS_CURRENT_SERVER_HANDLE, sesion, win32ts.WTSConnectState) != win32ts.WTSActive:
            return False
        user = c.WinDLL("user32")
        user.OpenInputDesktop.restype = c.c_void_p
        # DESKTOP_READOBJECTS. Rechaza bloqueo y escritorio seguro de UAC.
        escritorio = user.OpenInputDesktop(0, False, 1)
        if not escritorio:
            return False
        try:
            nombre = c.create_unicode_buffer(256)
            longitud = c.c_ulong()
            return bool(user.GetUserObjectInformationW(c.c_void_p(escritorio), 2, nombre,
                        c.sizeof(nombre), c.byref(longitud)) and nombre.value.lower() == "default")
        finally:
            user.CloseDesktop(c.c_void_p(escritorio))
    except Exception:
        return False


def indicador(usuario):
    import tkinter as tk
    import psutil
    padre = psutil.Process().parent()
    if not padre:
        return
    root = tk.Tk()
    root.title("Sora · Telegram")
    root.attributes("-topmost", True)
    root.geometry("+24+48")
    root.resizable(False, False)
    texto = tk.Label(root, padx=16, pady=10, text=(
        f"Telegram · cuenta {usuario}\n¿Compartir tu pantalla principal y permitir control de ventanas\n"
        "durante 10 minutos? El chat recibirá imágenes de tu escritorio.\nCierra los datos privados antes de aceptar."))
    texto.pack()
    def permitir():
        root.after_cancel(limite)
        aceptar.destroy()
        texto.config(text=f"Compartiendo pantalla · Telegram {usuario}")
        detener.config(text="Dejar de compartir")
        root.update_idletasks()
        if root.winfo_viewable():
            print("aceptado", flush=True)
            root.after(600000, root.destroy)
    aceptar = tk.Button(root, text="Compartir y permitir control", command=permitir)
    aceptar.pack(fill="x")
    detener = tk.Button(root, bg="#a52235", fg="white", text="Rechazar", command=root.destroy)
    detener.pack(fill="x")
    limite = root.after(60000, root.destroy)
    def vigilar():
        if not padre.is_running() or root.state() == "iconic":
            root.destroy()
        else:
            root.after(300, vigilar)
    root.after(300, vigilar)
    root.mainloop()


def imagen():
    from PIL import ImageGrab
    foto = ImageGrab.grab(all_screens=False)
    foto.thumbnail((1280, 720))
    datos = io.BytesIO()
    foto.convert("RGB").save(datos, format="JPEG", quality=78)
    return datos.getvalue()


class Vista:
    def __init__(self, bot):
        self.bot = bot
        self.parar = threading.Event()
        self.hilo = self.barra = None
        self.fin = 0
        self.en_vivo = False

    def configurar_pc(self):
        return ("Activa Control del escritorio y Capturas y visión en Sora, reinicia y usa /verpc. "
                "Confirma en Windows. No necesitas un canal ni una clave de transmisión.")

    def activa(self):
        return (not self.parar.is_set() and time.monotonic() < self.fin and self.bot.sesion.vigente()
                and self.permisos.permite() and self.barra is not None and self.barra.poll() is None
                and disponible())

    def preparar(self):
        from modulo_drive import Plan
        if self.hilo and self.hilo.is_alive():
            return "Sesión en curso. Usa /pararpc para cerrarla."
        if not disponible():
            return "Desbloquea la PC. " + self.configurar_pc()
        return Plan("¿Pido permiso en la PC para compartir la pantalla principal en este chat y controlar "
                    "ventanas durante 10 minutos?", self.iniciar, controles=("ESCRITORIO","MODULO_VISION"))

    def iniciar(self):
        from modulo_permisos import Vigencia
        from sora_comun import entorno_limpio
        if (self.hilo and self.hilo.is_alive()) or not disponible() or not self.bot.sesion.vigente():
            return "No se puede iniciar otra sesión."
        self.permisos = Vigencia(("ESCRITORIO","MODULO_VISION"))
        self.barra = subprocess.Popen([sys.executable, __file__, str(self.bot.usuario)],
                                      stdout=subprocess.PIPE, env=entorno_limpio())
        self.parar.clear()
        self.fin = time.monotonic() + 60
        self.hilo = threading.Thread(target=self._compartir, daemon=True, name="telegram-vista")
        self.hilo.start()
        return "Confirma en la PC durante el próximo minuto. /pararpc cancela la solicitud."

    def detener(self):
        self.parar.set()
        if self.barra and self.barra.poll() is None:
            self.barra.terminate()
        return "Control detenido. Se intentará retirar la última imagen del chat."

    def _compartir(self):
        mensaje = None
        try:
            if self.barra.stdout.readline().strip() != b"aceptado" or not self.activa():
                return
            self.fin = time.monotonic() + 600
            anterior = None
            while self.activa():
                foto = imagen()
                if not self.activa():
                    break
                if foto != anterior:
                    datos = {"chat_id": self.bot.usuario}
                    archivos = {"photo": ("pantalla.jpg", foto, "image/jpeg")}
                    if mensaje is None:
                        datos.update(protect_content=True, disable_notification=True)
                        mensaje = self.bot.api("sendPhoto", datos, archivos)["message_id"]
                        self.en_vivo = True
                    else:
                        datos.update(message_id=mensaje, media=json.dumps({"type":"photo","media":"attach://photo"}))
                        self.bot.api("editMessageMedia", datos, archivos)
                    anterior = foto
                for _ in range(12):
                    if self.parar.wait(.25) or not self.activa():
                        return
        except Exception as error:
            print("[Telegram] Vista interrumpida", type(error).__name__)
        finally:
            self.en_vivo = False
            self.detener()
            self.barra.stdout.close()
            self.barra.wait()
            if mensaje is not None:
                try:
                    self.bot.api("deleteMessage", {"chat_id":self.bot.usuario,"message_id":mensaje})
                except Exception:
                    print("[Telegram] Revisa si queda una imagen en tu chat.")
            try:
                self.bot._texto("Vista cerrada. Comprueba que la última imagen se haya retirado del chat.")
            except Exception:
                pass

    def control(self, orden):
        import modulo_escritorio as escritorio
        from modulo_drive import Plan, TextoCuenta
        if not self.en_vivo or not self.activa():
            return "Primero inicia /verpc en una sesión desbloqueada."
        from sora_comun import normalizar
        if "reanuda" in normalizar(orden):
            return "Reactiva el control desde la PC."
        resultado = escritorio.orden(orden)
        if not resultado or resultado[0] != "escritorio":
            return "Consulta /controlpc para ver las órdenes disponibles."
        params = resultado[1]
        pregunta = escritorio.preparar(params)
        if params.get("_error"):
            return params["_error"]
        sesion = self.hilo

        def ejecutar():
            if self.hilo is not sesion or not self.en_vivo or not self.activa():
                return "La vista ya terminó. No ejecuté la orden."
            salida = []
            escritorio.ejecutar(params, salida.append, {})
            return TextoCuenta("\n".join(salida) or "Sin resultados.")

        if pregunta:
            return Plan(pregunta, ejecutar, controles=("ESCRITORIO", "MODULO_VISION"))
        if params["operacion"] in ("ventanas", "activa", "controles"):
            return ejecutar()
        return "No pude confirmar el destino."


if __name__ == "__main__" and len(sys.argv) == 2 and sys.argv[1].isdecimal():
    indicador(sys.argv[1])
