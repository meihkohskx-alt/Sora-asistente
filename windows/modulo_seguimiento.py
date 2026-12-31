"""Investigación diaria de temas públicos pedida por el usuario. Sin ejecutar acciones del informe."""
import datetime
import os
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

from modulo_agente import activo
from modulo_memoria import sensible

RUTA = Path(os.getenv("XDG_DATA_HOME") or Path.home()/".local/share")/"sora"/"seguimientos.sqlite3"


@contextmanager
def conexion():
    RUTA.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    if not RUTA.exists():
        RUTA.touch(mode=0o600)
    with closing(sqlite3.connect(RUTA,timeout=2)) as db, db:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("""CREATE TABLE IF NOT EXISTS seguimientos(
            id INTEGER PRIMARY KEY AUTOINCREMENT, tema TEXT, hora TEXT, proxima REAL,
            estado TEXT, informe TEXT DEFAULT '')""")
        db.execute("BEGIN IMMEDIATE")
        yield db


def siguiente(hora, ahora):
    fecha = datetime.datetime.combine(ahora.date(), datetime.time.fromisoformat(hora))
    if fecha <= ahora:
        fecha += datetime.timedelta(days=1)
    return fecha.timestamp()


def habilitado():
    return all(activo(k) for k in ("SEGUIMIENTOS","AGENTE_ATLAS","INVESTIGACION","TAREAS"))


def gestionar(op, args, ahora=None):
    ahora = ahora or datetime.datetime.now()
    with conexion() as db:
        if op == "programar":
            if not habilitado():
                return "Activa las tareas, el agente Atlas y la investigación."
            hora, tema = args
            if db.execute("SELECT 1 FROM seguimientos WHERE tema=? AND hora=?", (tema,hora)).fetchone():
                return "Ya existe ese seguimiento."
            if db.execute("SELECT COUNT(*) FROM seguimientos").fetchone()[0] >= 10:
                return "Ya tienes diez seguimientos."
            fila = db.execute("INSERT INTO seguimientos(tema,hora,proxima,estado) VALUES(?,?,?,'activa')",
                              (tema,hora,siguiente(hora, ahora)))
            return f"Seguimiento {fila.lastrowid} programado a las {hora}."
        if op == "seguimientos":
            return "\n".join(f"{n} · {hora} · {tema} · {estado}" for n,tema,hora,estado in db.execute(
                "SELECT id,tema,hora,estado FROM seguimientos ORDER BY hora")) or "No hay seguimientos."
        n = int(args[-1])
        fila = db.execute("SELECT hora,informe FROM seguimientos WHERE id=?", (n,)).fetchone()
        if not fila:
            return "No existe ese seguimiento."
        if op == "leer_seguimiento":
            return fila[1] or "Todavía no hay informe."
        if op == "borrar_seguimiento":
            db.execute("DELETE FROM seguimientos WHERE id=?", (n,))
            return "Seguimiento eliminado."
        estado = "activa" if args[0].lower()=="reanuda" else "pausada"
        db.execute("UPDATE seguimientos SET estado=?,proxima=? WHERE id=?",
                   (estado, siguiente(fila[0],ahora),n))
        return "Seguimiento reanudado." if estado=="activa" else "Seguimiento pausado."


def reservar(ahora):
    from aportes.atlas import le_toca
    if not RUTA.is_file() or not habilitado():
        return
    with conexion() as db:
        for n,tema,hora,proxima,estado in db.execute(
                "SELECT id,tema,hora,proxima,estado FROM seguimientos ORDER BY proxima"):
            if le_toca(dict(estado=estado, proxima=proxima), ahora.timestamp()) is None:
                continue
            db.execute("UPDATE seguimientos SET proxima=? WHERE id=?", (siguiente(hora,ahora),n))
            if tema and len(tema)<=150 and not sensible(tema):
                return n,tema


def guardar(n, informe):
    with conexion() as db:
        db.execute("UPDATE seguimientos SET informe=? WHERE id=? AND estado='activa'",
                   (datetime.datetime.now().isoformat(timespec="minutes")+"\n"+informe[:12000],n))
