"""Cronómetro por orden, sin guardar texto ni audio."""
import os
import time
from contextlib import contextmanager
from contextvars import ContextVar

_actual = ContextVar("turno", default=None)


@contextmanager
def turno(escucha=None):
    if os.getenv("SORA_METRICAS", "1").lower() in ("0", "false", "no", "off"):
        yield
        return
    inicio = time.monotonic()
    datos = {"inicio": inicio, "etapa": "entender", "desde": inicio,
             "entender": 0., "ejecutar": 0., "respuesta": 0.}
    token = _actual.set(datos)
    try:
        yield
    finally:
        _actual.reset(token)
        fin = time.monotonic()
        datos[datos["etapa"]] += fin - datos["desde"]
        valores = {"escuchar": escucha, "entender": datos["entender"],
                   "ejecutar": datos["ejecutar"], "primer_audio": datos.get("audio"),
                   "total": fin - inicio}
        try:
            print("[Tiempos ms] " + " ".join(
                f"{k}={v*1000:.0f}" if v is not None else f"{k}=-"
                for k, v in valores.items()))
        except OSError:
            pass


@contextmanager
def etapa(nombre):
    datos = _actual.get()
    if datos is None:
        yield
        return
    previa = datos["etapa"]
    ahora = time.monotonic()
    datos[previa] += ahora - datos["desde"]
    datos.update(etapa=nombre, desde=ahora)
    try:
        yield
    finally:
        fin = time.monotonic()
        datos[nombre] = datos.get(nombre, 0.) + fin - datos["desde"]
        datos.update(etapa=previa, desde=fin)


def primer_audio():
    datos = _actual.get()
    if datos is not None and "audio" not in datos:
        datos["audio"] = time.monotonic() - datos["inicio"]
