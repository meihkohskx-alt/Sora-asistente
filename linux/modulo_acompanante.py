"""Cuaderno privado, recomendaciones y sesiones locales de concentración."""
import os
import re
import sqlite3
import subprocess
import threading
import time
from contextlib import contextmanager, closing
from pathlib import Path
from uuid import uuid4

from modulo_agente import activo
from modulo_memoria import sensible
from sora_comun import normalizar, hyprctl_json

CARPETA = Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share") / "sora" / "acompanante"


@contextmanager
def base():
    CARPETA.mkdir(mode=0o700, parents=True, exist_ok=True)
    with closing(sqlite3.connect(CARPETA/"local.db")) as db, db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS notas(id INTEGER PRIMARY KEY, nombre TEXT, archivo TEXT);
        CREATE TABLE IF NOT EXISTS gustos(titulo TEXT PRIMARY KEY, puntos INTEGER, etiquetas TEXT);
        CREATE TABLE IF NOT EXISTS tiempo(juego TEXT PRIMARY KEY, segundos REAL);
        """)
        yield db


def archivo(tipo, texto=""):
    CARPETA.mkdir(mode=0o700, parents=True, exist_ok=True)
    ruta = CARPETA / f"{tipo}-{uuid4().hex}.png"
    comando = ["grim", "-"] if tipo == "captura" else ["qrencode", "-s", "8", "-o", "-"]
    datos = subprocess.run(comando, input=texto.encode(), capture_output=True, timeout=12, check=True).stdout
    if not datos.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError
    with ruta.open("xb") as salida:
        salida.write(datos)
    return str(ruta)


# La puntuación de un título se transfiere solo a los géneros compartidos.
CATALOGO = {
    "pelicula": {
        "El castillo ambulante":"anime fantasia aventura",
        "El viaje de Chihiro":"anime fantasia misterio",
        "Your Name":"anime romance fantasia",
        "Una voz silenciosa":"anime drama",
        "Spider-Man: Un nuevo universo":"animacion accion aventura",
        "Wall-E":"animacion ciencia-ficcion romance",
        "Interestelar":"ciencia-ficcion drama aventura",
        "La llegada":"ciencia-ficcion drama misterio",
        "Klaus":"animacion comedia fantasia",
        "Enola Holmes":"misterio aventura comedia",
        "Mi vecino Totoro":"anime fantasia familia",
    },
    "serie": {
        "Frieren":"anime fantasia aventura",
        "Spy x Family":"anime comedia accion",
        "Haikyu":"anime deporte comedia",
        "Dr. Stone":"anime ciencia-ficcion aventura",
        "Avatar: La leyenda de Aang":"animacion fantasia aventura",
        "Gravity Falls":"animacion misterio comedia",
        "Hilda":"animacion fantasia familia",
        "Anne with an E":"familia drama",
        "Heartstopper":"romance drama",
        "Perdidos en el espacio":"ciencia-ficcion familia aventura",
        "Los diarios de la boticaria":"anime misterio drama",
    },
}


def recomendar(db, tipo):
    gustos = list(db.execute("SELECT * FROM gustos"))
    vistos = {titulo for titulo, _, _ in gustos}
    opciones = []
    for titulo, etiquetas in CATALOGO[tipo].items():
        if normalizar(titulo) in vistos:
            continue
        pesos = {g:sum(p-3 for _, p, tags in gustos if g in tags.split()) for g in etiquetas.split()}
        opciones.append((sum(pesos.values()), titulo, [g for g in pesos if pesos[g] > 0]))
    if not opciones:
        return "Ya calificaste todo el catálogo de esta categoría."
    _, titulo, razones = max(opciones)
    if razones:
        return f"Te recomiendo {titulo} por tus calificaciones de {', '.join(razones)}."
    return f"Una sugerencia del catálogo es {titulo}. Aún no tengo una coincidencia positiva."


class Uso:
    def __init__(self):
        self.anterior = None
        self.juegos = set()
        self.pendiente = {}
        self.guardado = time.monotonic()
        self.lock = threading.Lock()

    def muestra(self, juegos, ahora):
        with self.lock:
            if self.anterior is not None:
                delta = ahora - self.anterior
                if 0 < delta <= 15:
                    for juego in self.juegos:
                        self.pendiente[juego] = self.pendiente.get(juego, 0) + delta
            self.anterior = ahora
            guardar = self.juegos != juegos or ahora-self.guardado >= 60
            self.juegos = set(juegos)
            if guardar:
                self.volcar()
                self.guardado = ahora

    def volcar(self):
        if self.pendiente:
            with base() as db:
                db.executemany("INSERT INTO tiempo VALUES (?,?) ON CONFLICT(juego) DO UPDATE SET segundos=segundos+excluded.segundos",
                               self.pendiente.items())
            self.pendiente.clear()

    def resumen(self, filtro=""):
        with self.lock:
            self.volcar()
            with base() as db:
                filas = list(db.execute("SELECT juego, segundos FROM tiempo ORDER BY segundos DESC"))
        if filtro:
            clave = normalizar(filtro)
            alias = {"pgr":"punishing gray raven", "hsr":"honkai star rail", "wuwa":"wuthering waves"}
            filas = [(j,s) for j,s in filas if alias.get(clave, clave) in normalizar(j)]
        return ", ".join(f"{j}, {int(s)//3600} h {int(s)//60%60} min {int(s)%60} s" for j,s in filas) or "Todavía no registré tiempo de juego."


uso = Uso()


def registrar_uso(juegos):
    if activo("TIEMPO_JUEGOS"):
        try:
            uso.muestra(juegos, time.monotonic())
        except (OSError, sqlite3.Error):
            pass  # El almacenamiento nunca debe impedir restaurar el avatar.


_sesion = (0, "")


def distraccion():
    fin, pagina = _sesion
    if not activo("CONCENTRACION") or time.monotonic() >= fin:
        return ""
    ventana = hyprctl_json("activewindow") or {}
    if not re.search("firefox|brave|chrom|vivaldi|librewolf|opera|zen-browser", ventana.get("class",""), re.I):
        return ""
    if re.search(r"(?<!\w)" + re.escape(pagina) + r"(?!\w)", normalizar(ventana.get("title",""))):
        return "Sigues en una página que querías evitar. ¿Retomamos la tarea?"
    return ""


def orden(cmd):
    frase = cmd.strip(" ¿?¡!")
    for patron, op in (
        (r"guarda (?:una |esta |la )?idea[ :]+(.+)", "idea"),
        (r"guarda (?:una |esta |la )?captura (?:como|llamada) (.+)", "captura"),
        (r"(?:busca|recuerda|recu[eé]rdame|mu[eé]strame|lista) (?:mis |la |las )?(ideas?|capturas?)(?: (?:sobre |de )?(.+))?", "buscar"),
        (r"califica (.+?) (?:con )?([1-5])(?: de 5| estrellas?)?(?: (?:de |g[eé]nero )?([\w -]+))?", "calificar"),
        (r"recomi[eé]ndame (?:una )?(pel[ií]cula|serie)", "recomendar"),
        (r"(?:tiempo de juego|cu[aá]nto he jugado|cu[aá]nto tiempo he jugado)(?: (?:a |en |de )?(.+))?", "tiempo"),
        (r"(?:evita|av[ií]same si abro) (.+?) (?:durante |por )(\d+) minutos?", "foco"),
        (r"(?:termina|cancela) (?:la )?concentraci[oó]n", "fin"),
    ):
        m = re.fullmatch(patron, frase, re.I)
        if m:
            return "acompanante", {"op":op, "args":m.groups("")}


def opcion(op):
    return {"tiempo":"TIEMPO_JUEGOS", "foco":"CONCENTRACION", "fin":"CONCENTRACION",
            "calificar":"RECOMENDACIONES", "recomendar":"RECOMENDACIONES"}.get(op,"CUADERNO")


def resolver(op, args, mostrar):
    global _sesion
    if op == "tiempo":
        return uso.resumen(*args)
    if op in ("fin","foco"):
        if op == "fin":
            _sesion = (0, "")
            return "Terminé la sesión de concentración."
        pagina, minutos = args
        if not 1 <= int(minutos) <= 240:
            return "Elige entre 1 y 240 minutos."
        _sesion = (time.monotonic()+60*int(minutos), normalizar(pagina))
        return f"Durante {minutos} minutos te avisaré si veo {pagina} en el título del navegador, cuando los avisos estén permitidos."
    with base() as db:
        if op in ("idea", "captura"):
            ruta = archivo("captura") if op == "captura" else ""
            db.execute("INSERT INTO notas(nombre,archivo) VALUES (?,?)", (args[0], ruta))
            if ruta:
                mostrar(ruta)
            return "Guardé la " + op + "."
        if op == "buscar":
            tipo, tema = args
            filas = db.execute("SELECT nombre, archivo FROM notas WHERE (archivo != '')=? ORDER BY id DESC",
                               (tipo.lower().startswith("captura"),))
            from itertools import islice
            encontrados = list(islice(((n,a) for n,a in filas if normalizar(tema) in normalizar(n)), 10))
            if not encontrados:
                return "No encontré coincidencias."
            mostrar("\n".join(f"{n} {a}".strip() for n,a in encontrados))
            return "Encontré " + ", ".join(n for n,_ in encontrados[:3]) + "."
        if op == "calificar":
            titulo, nota, tags = map(normalizar,args)
            etiquetas = tags or next((g for grupo in CATALOGO.values() for t,g in grupo.items() if normalizar(t)==titulo), "")
            db.execute("INSERT OR REPLACE INTO gustos VALUES (?,?,?)", (titulo,int(nota),etiquetas))
            return "Guardé la calificación." + ("" if etiquetas else " Añade un género al final para poder usarla en recomendaciones.")
        if op == "recomendar":
            return recomendar(db, normalizar(args[0]))
        raise ValueError


def ejecutar(p, hablar, ctx):
    op, args = p["op"], p["args"]
    if not activo(opcion(op)) or sensible(" ".join(args)):
        hablar("La función está desactivada o la orden contiene datos sensibles.")
        return False
    try:
        hablar(resolver(op, args, ctx.get("mostrar") or (lambda texto: None)))
        return True
    except (sqlite3.Error, OSError, subprocess.SubprocessError, ValueError):
        hablar("No pude completar la operación local. Revisa el almacenamiento y los programas disponibles.")
        return False


HABILIDADES = {"acompanante":dict(desc="Cuaderno y preferencias locales", params={}, fn=ejecutar,
    confirmar=lambda p: "¿Guardo una captura de toda la pantalla en tu cuaderno local?" if p["op"]=="captura" and activo("CUADERNO") else None)}
