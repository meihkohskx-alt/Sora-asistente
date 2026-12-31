"""Habilidades personales de cálculo y texto con revisión antes de probar y guardar."""
import ast
import builtins
import re
import sqlite3
import subprocess
import sys
import tempfile
from contextlib import contextmanager, closing
from pathlib import Path

from modulo_agente import activo
from modulo_memoria import sensible
from sora_comun import normalizar, ruta

BASE = Path(ruta("habilidades_sora.sqlite3"))
FUNCIONES = {"print", "str", "int", "float", "round", "len", "min", "max", "sum", "sorted",
             "abs", "range", "enumerate", "list", "tuple", "set", "dict", "zip", "bool", "all", "any"}
METODOS = {"lower", "upper", "title", "capitalize", "casefold", "strip", "split", "join", "count",
           "replace", "startswith", "endswith", "isdigit", "isalpha", "append", "get", "items",
           "sqrt", "floor", "ceil", "sin", "cos", "pi", "log", "radians", "degrees", "choice", "randint"}
NODOS = (ast.Module, ast.Import, ast.alias, ast.Expr, ast.Call, ast.Name, ast.Constant, ast.List,
         ast.Dict, ast.Tuple, ast.Set, ast.Assign, ast.AugAssign, ast.BinOp, ast.UnaryOp, ast.BoolOp,
         ast.Compare, ast.operator, ast.unaryop, ast.boolop, ast.cmpop, ast.Load, ast.Store,
         ast.Attribute, ast.Subscript, ast.Slice, ast.If, ast.IfExp, ast.For, ast.ListComp,
         ast.GeneratorExp, ast.comprehension, ast.JoinedStr, ast.FormattedValue, ast.keyword)
INSTRUCCION = """Escribe solo un script Python breve de cálculo o manipulación de texto.
La variable entrada es un str ya definido. Admite entrada vacía con un ejemplo predeterminado.
Imprime un resultado breve con print. Sin funciones propias, clases, archivos, red, comandos,
privilegios ni interacción. Solo import math o import random. Usa estas funciones y métodos:
""" + ", ".join(sorted(FUNCIONES | METODOS))


@contextmanager
def conexion():
    if not BASE.exists():
        BASE.touch(mode=0o600, exist_ok=True)
    with closing(sqlite3.connect(BASE, timeout=3)) as db, db:
        db.execute("PRAGMA secure_delete=ON")
        db.execute("""CREATE TABLE IF NOT EXISTS aprendidas(
            nombre TEXT PRIMARY KEY, codigo TEXT NOT NULL, activa INTEGER NOT NULL DEFAULT 1)""")
        yield db


def validar(codigo):
    if not codigo or len(codigo) > 4000 or sensible(codigo) or re.search(r"\b(?:sudo|doas|pkexec)\b", codigo, re.I):
        raise ValueError("Código no admitido")
    arbol = ast.parse(codigo)
    # Las llamadas admitidas no se pueden redefinir y no hay acceso a otros builtins.
    reservados = set(vars(builtins)) - FUNCIONES
    for n in ast.walk(arbol):
        if not isinstance(n, NODOS):
            raise ValueError("Esta operación no está admitida.")
        if isinstance(n, ast.alias) and (n.name not in ("math", "random") or n.asname):
            raise ValueError("Importación no admitida.")
        if isinstance(n, ast.Name) and (n.id.startswith("_") or n.id in reservados or
                (isinstance(n.ctx, ast.Store) and n.id in FUNCIONES)):
            raise ValueError("Nombre reservado.")
        if isinstance(n, ast.Attribute) and (n.attr not in METODOS or not isinstance(n.ctx, ast.Load)):
            raise ValueError("Atributo no admitido.")
        if isinstance(n, ast.Call) and not (isinstance(n.func, ast.Attribute) or
                isinstance(n.func, ast.Name) and n.func.id in FUNCIONES):
            raise ValueError("Llamada no admitida.")


def probar(codigo, entrada=""):
    validar(codigo)
    if sensible(entrada) or len(entrada) > 1000:
        raise ValueError("Entrada no admitida.")
    with tempfile.TemporaryDirectory(prefix="sora-prueba-") as carpeta:
        programa = Path(carpeta) / "habilidad.py"
        programa.write_text("import resource\n"
                            "resource.setrlimit(resource.RLIMIT_CPU,(2,2))\n"
                            "resource.setrlimit(resource.RLIMIT_AS,(128*1024**2,128*1024**2))\n"
                            "resource.setrlimit(resource.RLIMIT_FSIZE,(8192,8192))\n"
                            "del resource\n" + f"entrada = {entrada!r}\n" + codigo, encoding="utf8")
        with tempfile.TemporaryFile(dir=carpeta) as salida:
            resultado = subprocess.run([sys.executable, "-I", "-S", "-B", str(programa)], cwd=carpeta,
                                       env={"LANG":"C.UTF-8"}, timeout=4, stdin=subprocess.DEVNULL,
                                       stdout=salida, stderr=subprocess.DEVNULL)
            salida.seek(0)
            texto = salida.read(8192).decode("utf8", errors="replace").strip()
        if resultado.returncode or not texto or sensible(texto):
            raise ValueError("El script no produjo una respuesta válida.")
        return texto[:500]


def orden(cmd):
    frase = cmd.strip(" ¿?¡!.")
    if normalizar(frase) in ("lista mis habilidades", "lista las habilidades aprendidas",
                             "que habilidades aprendiste", "mis habilidades aprendidas"):
        return "aprendidas_listar", {}
    if normalizar(frase).startswith("aprende a "):
        objetivo = frase[10:].strip()
        return "aprendida_proponer", {"nombre": normalizar(objetivo), "objetivo": objetivo}
    m = re.fullmatch(r"aprende (?:la |una )?habilidad (.+?) para (.+)", frase, re.I)
    if m:
        return "aprendida_proponer", {"nombre": normalizar(m[1]), "objetivo": m[2]}
    m = re.fullmatch(r"(activa|desactiva|borra|elimina|usa|ejecuta) (?:la )?habilidad (.+?)(?: con (.+))?", frase, re.I)
    if m:
        operacion = {"activa":"activar", "desactiva":"desactivar", "borra":"borrar", "elimina":"borrar",
                     "usa":"usar", "ejecuta":"usar"}[m[1].lower()]
        return "aprendida_" + operacion, {"nombre": normalizar(m[2]), "entrada": m[3] or ""}


def _aprobar(ctx, pregunta):
    from modulo_inteligencia import interpretar_confirmacion
    respuesta = ctx["preguntar"](pregunta)
    return bool(respuesta) and interpretar_confirmacion(respuesta) is True


def _proponer(p, hablar, ctx):
    import modulo_codigo
    from modulo_permisos import Vigencia
    vigencia = Vigencia(("HABILIDADES_APRENDIDAS",))
    nombre, objetivo = p["nombre"], p["objetivo"]
    if not ctx.get("preguntar") or not ctx.get("mostrar"):
        hablar("Necesito el chat y la confirmación para aprender una habilidad.")
        return False
    with conexion() as db:
        if db.execute("SELECT 1 FROM aprendidas WHERE nombre=?", (nombre,)).fetchone():
            hablar("Ya existe una habilidad con ese nombre. Elige otro nombre.")
            return False
    crudo = modulo_codigo.generar(INSTRUCCION, objetivo)
    if not crudo:
        hablar("No pude generar una propuesta.")
        return False
    codigo = modulo_codigo.extraer_codigo(crudo)
    validar(codigo)
    ctx["mostrar"](f"Propuesta para {nombre}\n{codigo}")
    if not _aprobar(ctx, "Revisa el código en el chat. La carpeta temporal no es un aislamiento de seguridad. ¿Autorizas la prueba local?") or not vigencia.permite():
        hablar("Prueba cancelada. No guardé el código.")
        return False
    resultado = probar(codigo)
    ctx["mostrar"]("Resultado de la prueba local\n" + resultado)
    if not _aprobar(ctx, f"Revisa el resultado en el chat. ¿Guardo la habilidad {nombre}?") or not vigencia.permite():
        hablar("No guardé la habilidad.")
        return False
    with conexion() as db:
        db.execute("INSERT INTO aprendidas(nombre,codigo) VALUES(?,?)", (nombre,codigo))
    hablar(f"Guardé la habilidad {nombre}. Puedes decir usa la habilidad {nombre}.")
    return True


def _gestionar(accion, p, hablar, ctx):
    nombre = p.get("nombre", "")
    if not activo("HABILIDADES_APRENDIDAS"):
        hablar("El aprendizaje de habilidades está desactivado.")
        return False
    if accion != "aprendidas_listar" and not re.fullmatch(r"[a-z0-9][a-z0-9 _-]{0,49}", nombre):
        hablar("Usa un nombre corto con letras y números.")
        return False
    if sensible(str(p)):
        hablar("Evita incluir claves o credenciales.")
        return False
    if accion == "aprendida_proponer":
        return _proponer(p, hablar, ctx)
    with conexion() as db:
        if accion == "aprendidas_listar":
            filas = db.execute("SELECT nombre,activa FROM aprendidas ORDER BY nombre").fetchall()
            mensaje = ", ".join(n if a else n + " (desactivada)" for n, a in filas) or "Aún no aprendí ninguna habilidad."
        else:
            fila = db.execute("SELECT codigo,activa FROM aprendidas WHERE nombre=?", (nombre,)).fetchone()
            if not fila:
                hablar("No encuentro esa habilidad. Puedes decir aprende la habilidad, su nombre y para qué sirve.")
                return False
            if accion == "aprendida_usar":
                if not fila[1]:
                    hablar("Esa habilidad está desactivada.")
                    return False
                mensaje = probar(fila[0], p.get("entrada", ""))
            elif accion == "aprendida_borrar":
                db.execute("DELETE FROM aprendidas WHERE nombre=?", (nombre,))
                mensaje = "Habilidad eliminada."
            else:
                activar = accion == "aprendida_activar"
                db.execute("UPDATE aprendidas SET activa=? WHERE nombre=?", (activar,nombre))
                mensaje = "Habilidad activada." if activar else "Habilidad desactivada."
    hablar(mensaje)
    return True


def especificacion(accion):
    def ejecutar(p, hablar, ctx):
        try:
            return _gestionar(accion, p, hablar, ctx)
        except (OSError, ValueError, SyntaxError, sqlite3.Error, subprocess.SubprocessError, RecursionError):
            hablar("No pude completar la habilidad. Revisa que sea un cálculo o una transformación de texto admitida.")
            return False
    preguntas = {"aprendida_usar":"¿Ejecuto la habilidad local {}?",
                 "aprendida_borrar":"¿Borro definitivamente la habilidad {}?",
                 "aprendida_activar":"¿Vuelvo a activar la habilidad {}?"}
    spec = {"fn": ejecutar}
    if accion in preguntas:
        spec["confirmar"] = lambda p: preguntas[accion].format(p["nombre"])
    return spec


# El modelo no puede proponer ni invocar estas acciones. Solo las órdenes locales.
LOCALES = {n: especificacion(n) for n in ("aprendidas_listar", "aprendida_proponer",
           "aprendida_usar", "aprendida_borrar", "aprendida_activar", "aprendida_desactivar")}
