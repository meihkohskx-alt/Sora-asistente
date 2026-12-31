"""Ventana flotante del modo 3."""
import json
import math
import os
from PyQt6.QtGui import QRegion
from PyQt6.QtWebEngineCore import QWebEnginePage
import sys
from PyQt6.QtCore import Qt, QUrl, QObject, QEvent, pyqtSignal
from PyQt6.QtWidgets import QApplication
from PyQt6.QtWebEngineWidgets import QWebEngineView

app = QApplication(sys.argv[:1])
app.setDesktopFileName("sora-vrm")
vista = QWebEngineView()

class Pagina(QWebEnginePage):
    def javaScriptConsoleMessage(self, nivel, mensaje, linea, fuente):
        if not mensaje.startswith("sora-mask "):
            return super().javaScriptConsoleMessage(nivel, mensaje, linea, fuente)
        if not pasante or len(mensaje) > 150000:
            return
        ventana = vista.windowHandle()
        if not ventana:
            return
        try:
            datos = json.loads(mensaje[10:])
            region = QRegion()
            if datos:
                ancho, alto, rects = datos
                sx, sy = vista.width()/ancho, vista.height()/alto
                for x, y, w, h in rects:
                    region |= QRegion(int(x*sx), int(y*sy), math.ceil(w*sx)+1, math.ceil(h*sy)+1)
            ventana.setMask(region)
        except (TypeError, ValueError, ArithmeticError):
            ventana.setMask(QRegion())


pasante = os.getenv("SORA_CLICS_AVATAR", "1").lower() not in ("0","false","off","no")
vista.setPage(Pagina(vista))
if pasante:
    vista.loadFinished.connect(lambda ok: ok and vista.page().runJavaScript("window.soraPasante = true"))

vista.setWindowTitle("Sora VRM")
vista.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
vista.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
vista.page().setBackgroundColor(Qt.GlobalColor.transparent)
alto = min(810, int(app.primaryScreen().availableGeometry().height() * .84))
vista.setFixedSize(min(round(alto * .78), app.primaryScreen().availableGeometry().width()), alto)

vista.page().windowCloseRequested.connect(vista.close)
class Arrastre(QObject):
    def eventFilter(self, objeto, evento):
        if (evento.type() == QEvent.Type.MouseButtonPress
                and evento.button() == Qt.MouseButton.LeftButton):
            punto = vista.mapFromGlobal(evento.globalPosition().toPoint())
            if 0 <= punto.y() < 50 and 0 <= punto.x() < vista.width() - 252:
                return vista.windowHandle().startSystemMove()
        return False


arrastre = Arrastre(vista)
app.installEventFilter(arrastre)
# El proceso padre controla la visibilidad sin cerrar la última ventana.
cargado = False


def mostrar():
    global cargado
    if not cargado:
        vista.load(QUrl(sys.argv[1]))
        cargado = True
    vista.show()


def cambiar_visibilidad(orden):
    if not orden:
        app.quit()
    elif orden.endswith(b"0"):
        vista.hide()
    else:
        mostrar()


class Control(QObject):
    orden = pyqtSignal(bytes)


def escuchar():
    while True:
        datos = os.read(0, 64)
        control.orden.emit(datos)
        if not datos:
            return


import threading
control = Control()
control.orden.connect(cambiar_visibilidad, Qt.ConnectionType.QueuedConnection)
threading.Thread(target=escuchar, daemon=True).start()
if "--oculto" not in sys.argv:
    mostrar()
sys.exit(app.exec())
