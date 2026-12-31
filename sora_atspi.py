"""Puente local de accesibilidad para el Python del sistema (PyGObject)."""
import json
import re
import subprocess
import sys
import time
import unicodedata
from collections import deque


class Bloqueo(Exception):
    pass


def normal(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.casefold()) if not unicodedata.combining(c)).strip()


def protegido(rol, nombre, atributos):
    etiquetas = normal(nombre + " " + " ".join(f"{k} {v}" for k,v in atributos.items()))
    return rol in ("password-text", "terminal") or bool(re.search(
        r"password|passphrase|contrasen|passwd|secreto|clave|credit.card|one.time.code|\b(pin|otp|cvv|cvc)\b", etiquetas))


def hypr(orden):
    return json.loads(subprocess.check_output(["/usr/bin/hyprctl", "-j", orden], timeout=1))


def comprobar(ventana):
    actual = hypr("activewindow")
    if not all(actual.get(k) == v for k, v in ventana.items()):
        raise Bloqueo("La ventana activa cambió.")


def estado(n, valor):
    return n.get_state_set().contains(valor)


def hijos(n, limite=200):
    for i in range(min(n.get_child_count(), limite)):
        hijo = n.get_child_at_index(i)
        if hijo is not None:
            yield hijo


def recorrer(ventana):
    escritorio = A.get_desktop(0)
    marcos = []
    for app in hijos(escritorio):
        if app.get_process_id() != ventana["pid"]:
            continue
        for marco in hijos(app):
            if estado(marco, S.ACTIVE) and marco.get_name() == ventana["title"]:
                marcos.append(marco)
    if len(marcos) != 1:
        raise Bloqueo("AT-SPI no identifica de forma única la ventana activa.")
    cola = deque([(marcos[0], False)])
    visitados = set()
    while cola:
        actual, privado = cola.popleft()
        if actual.path in visitados:
            continue
        visitados.add(actual.path)
        if len(visitados) > 600:
            raise Bloqueo("Hay demasiados controles para identificar el destino con seguridad.")
        rol = actual.get_role().value_nick
        if rol in ("password-text", "terminal"):
            if estado(actual, S.FOCUSED):
                raise Bloqueo("El foco está en un campo protegido o en una terminal.")
            continue
        nombre = actual.get_name() or ""
        privado = privado or protegido(rol, nombre, actual.get_attributes())
        if privado and estado(actual, S.FOCUSED):
            raise Bloqueo("El campo puede contener datos privados.")
        if not privado and estado(actual, S.SHOWING) and estado(actual, S.VISIBLE):
            yield actual, rol, nombre
        if actual.get_child_count() > 200:
            raise Bloqueo("No puedo verificar todos los controles de esta ventana.")
        cola.extend((h, privado) for h in hijos(actual))


BOTONES = {"push-button","button","toggle-button","check-box","radio-button"}
CAMPOS = {"text", "entry"}


def objetivo(ventana, operacion, etiqueta):
    lista = []
    for n, rol, nombre in recorrer(ventana):
        if not estado(n, S.ENABLED) or not estado(n, S.SENSITIVE):
            continue
        if operacion == "escribir":
            if (rol not in CAMPOS or not estado(n, S.FOCUSED) or not estado(n, S.EDITABLE)
                    or estado(n, S.READ_ONLY) or "EditableText" not in n.get_interfaces()):
                continue
        elif rol not in BOTONES or not nombre or normal(nombre) != normal(etiqueta):
            continue
        lista.append((n, rol, nombre))
    if len(lista) != 1:
        raise Bloqueo("No encontré un único control visible, habilitado y compatible.")
    n, rol, nombre = lista[0]
    identidad = dict(ruta=n.path, rol=rol, nombre=nombre, marcado=estado(n, S.CHECKED))
    if operacion == "escribir":
        if A.Text.get_n_selections(n):
            raise Bloqueo("Quita la selección antes de escribir para no reemplazar texto.")
        identidad.update(cursor=A.Text.get_caret_offset(n), longitud=A.Text.get_character_count(n))
        if identidad["cursor"] < 0 or identidad["longitud"] < 0:
            raise Bloqueo("No pude comprobar el cursor.")
    return n, identidad


def ejecutar(p):
    ventana, op = p["ventana"], p["operacion"]
    comprobar(ventana)
    if op == "controles":
        nombres = [(nombre[:80] or "Sin nombre") + " (" + n.get_role_name() + ")"
                   for n, rol, nombre in recorrer(ventana) if rol in BOTONES | CAMPOS]
        comprobar(ventana)
        return {"controles": nombres[:30]}
    n, identidad = objetivo(ventana, op, p.get("control", ""))
    comprobar(ventana)
    if "previo" not in p:
        return identidad
    if identidad != p["previo"]:
        raise Bloqueo("El control o su estado cambió después de la confirmación.")
    if op == "escribir":
        texto, pos = p["texto"], identidad["cursor"]
        if not texto.isprintable() or len(texto) > 300:
            raise Bloqueo("Solo se admite una línea corta de texto.")
        if p.get("teclado"):
            subprocess.run(["/usr/bin/wtype", "-"], input=texto.encode(), check=True, timeout=2)
        elif not A.EditableText.insert_text(n, pos, texto, len(texto.encode())):
            raise Bloqueo("La aplicación no aceptó la inserción.")
        time.sleep(.15)
        comprobar(ventana)
        n.clear_cache()
        actual, despues = objetivo(ventana, op, "")
        ok = (despues["ruta"] == identidad["ruta"] and despues["longitud"] == identidad["longitud"] + len(texto)
              and A.Text.get_text(actual, pos, pos + len(texto)) == texto)
    elif op == "clic":
        acciones = [i for i in range(n.get_n_actions()) if normal(n.get_action_name(i)) in
                    {"click", "press", "activate", "toggle", "pulsar", "activar"}]
        if p.get("raton"):
            if not estado(n, S.FOCUSED):
                raise Bloqueo("El botón debe tener el foco para usar el ratón.")
            rect = n.get_extents(A.CoordType.WINDOW)
            punto, activa = hypr("cursorpos"), hypr("activewindow")
            comprobar(ventana)
            x, y = punto["x"] - activa["at"][0], punto["y"] - activa["at"][1]
            if not (rect.x <= x < rect.x + rect.width and rect.y <= y < rect.y + rect.height):
                raise Bloqueo("El puntero no coincide con el botón.")
            subprocess.run(["/usr/bin/ydotool", "click", "0xC0"], check=True, timeout=2, stdout=subprocess.DEVNULL)
        elif len(acciones) != 1 or not n.do_action(acciones[0]):
            raise Bloqueo("El botón no ofrece una acción accesible inequívoca.")
        time.sleep(.25)
        comprobar(ventana)
        n.clear_cache()
        ok = (estado(n, S.CHECKED) != identidad["marcado"] or not estado(n, S.ENABLED)
              or not estado(n, S.SHOWING) or n.get_name() != identidad["nombre"])
    else:
        raise Bloqueo("Operación no admitida.")
    return {"verificado":ok}


if __name__ == "__main__":
    try:
        import gi
        gi.require_version("Atspi", "2.0")
        from gi.repository import Atspi as A
        S = A.StateType
        A.set_timeout(650, 1000)
        resultado = ejecutar(json.load(sys.stdin))
    except Bloqueo as error:
        resultado = {"error":str(error)}
    except Exception:
        resultado = {"error":"No pude verificar el control con AT-SPI. Comprueba el resultado antes de repetir."}
    print(json.dumps(resultado))
