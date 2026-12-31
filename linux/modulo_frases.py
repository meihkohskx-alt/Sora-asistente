"""División de respuestas y caché de voz en memoria de la sesión."""
from collections import OrderedDict
import re
import threading

from modulo_oido import activo


def dividir(texto):
    lineas = [p.strip() for p in texto.splitlines() if p.strip()]
    if not activo("POR_FRASES"):
        bloques = []
        for linea in lineas:
            if bloques and len(bloques[-1]) + len(linea) < 400:
                bloques[-1] += " " + linea + "..."
            else:
                bloques.append(linea + "...")
        return bloques
    frases = []
    for linea in lineas:
        for parte in re.split(r'(?<=[.!?…])\s+', linea):
            if frases and re.search(r'\b(?:Sr|Sra|Dr|Dra|Ud|pág|ej)\.$', frases[-1], re.I):
                frases[-1] += " " + parte
            else:
                frases.append(parte)
    return frases


class Cache:
    def __init__(self, limite=16 * 1024**2):
        self.limite = limite
        self.usado = 0
        self.datos = OrderedDict()
        self.lock = threading.Lock()

    def leer(self, clave):
        with self.lock:
            if clave in self.datos:
                self.datos.move_to_end(clave)
                return self.datos[clave]

    def guardar(self, clave, audio):
        if not audio or len(audio) > self.limite:
            return
        with self.lock:
            self.usado -= len(self.datos.pop(clave, b""))
            self.datos[clave] = audio
            self.usado += len(audio)
            while self.usado > self.limite or len(self.datos) > 128:
                self.usado -= len(self.datos.popitem(last=False)[1])


cache = Cache()
