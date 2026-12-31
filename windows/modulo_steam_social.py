"""Órdenes locales de Steam. La presencia se consulta solo con avisos activos o por petición."""
from collections import defaultdict, deque
from datetime import datetime, timedelta
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time

import modulo_steam as steam
from modulo_agente import modulo_activo
from modulo_steam import ErrorSteam
from sora_comun import entorno_limpio, guardar_json_atomico, lanzar, normalizar

_USUARIOS = "https://api.steampowered.com/ISteamUser/"
_ESTADOS = ("sin conexión visible", "en línea", "ocupado", "ausente", "inactivo",
            "buscando intercambio", "buscando partida")
_DATOS = Path(os.getenv("XDG_CONFIG_HOME") or Path.home()/".config") / "sora"


def _archivo(cuenta):
    return _DATOS / f"steam-{cuenta}.json"


def _leer(cuenta):
    try:
        datos = json.loads(_archivo(cuenta).read_text())
    except FileNotFoundError:
        return {"apodos": {}, "seguir": []}
    if not isinstance(datos, dict) or not isinstance(datos.get("apodos"), dict) or not isinstance(datos.get("seguir"), list):
        raise ErrorSteam("No pude leer la configuración local de Steam.")
    return datos


def _guardar(cuenta, datos):
    _DATOS.mkdir(parents=True, mode=0o700, exist_ok=True)
    guardar_json_atomico(_archivo(cuenta), datos)


def amigos(cuenta):
    lista = steam._api(_USUARIOS+"GetFriendList/v1/", cuenta, relationship="friend").get("friendslist")
    if not isinstance(lista, dict) or not isinstance(lista.get("friends"), list):
        raise ErrorSteam("Steam no mostró su lista de amigos. Revise la privacidad del perfil.")
    ids = [f["steamid"] for f in lista["friends"] if isinstance(f, dict) and isinstance(f.get("steamid"), str)
           and re.fullmatch(r"[0-9]{17}", f["steamid"])]
    perfiles = {}
    for inicio in range(0, len(ids), 100):
        lote = ids[inicio:inicio+100]
        respuesta = steam._api(_USUARIOS+"GetPlayerSummaries/v2/", None, steamids=",".join(lote))
        datos = respuesta.get("response")
        if not isinstance(datos, dict) or not isinstance(datos.get("players"), list):
            raise ErrorSteam("Steam no devolvió los perfiles de sus amigos.")
        for p in datos["players"]:
            if isinstance(p, dict) and p.get("steamid") in lote and isinstance(p.get("personaname"), str):
                perfiles[p["steamid"]] = p
    return perfiles


def _nombre(p, datos):
    return datos["apodos"].get(p["steamid"]) or p["personaname"]


def _amigo(texto, perfiles, datos):
    clave = normalizar(texto)
    exactos = [p for uid,p in perfiles.items() if clave in
               (uid, normalizar(p["personaname"]), normalizar(_nombre(p, datos)))]
    candidatos = exactos or [p for p in perfiles.values() if clave in normalizar(p["personaname"])]
    if not candidatos:
        raise ErrorSteam("No encontré esa persona en sus amigos de Steam.")
    if len(candidatos) > 1:
        raise ErrorSteam("Hay varias coincidencias. Indique el SteamID de su amigo.")
    return candidatos[0]


def _estado(p, datos):
    estado = p.get("personastate")
    texto = _ESTADOS[estado] if isinstance(estado, int) and 0 <= estado < len(_ESTADOS) else "estado desconocido"
    juego = p.get("gameextrainfo")
    return f"{_nombre(p, datos)} aparece {texto}" + (f" y juega a {juego}" if juego and estado else "") + "."


def _instalados(cliente):
    carpeta = steam.directorio(cliente) / "steamapps"
    carpetas = {carpeta}
    indice = carpeta / "libraryfolders.vdf"
    if indice.exists():
        for ruta in re.findall(r'"path"\s*"([^"]+)"', indice.read_text(errors="replace")):
            base = Path(ruta.replace("\\\\", "\\"))
            if base.is_absolute() and not str(base).startswith("\\\\"):
                carpetas.add(base/"steamapps")
    juegos = {}
    for base in carpetas:
        for f in base.glob("appmanifest_*.acf"):
            if f.is_symlink():
                continue
            campos = dict(re.findall(r'^\s*"(appid|name|StateFlags)"\s+"([^"]+)"', f.read_text(errors="replace"), re.M))
            app = campos.get("appid", "")
            if (app.isdecimal() and f.stem == "appmanifest_"+app and campos.get("name")
                    and campos.get("StateFlags", "").isdigit() and int(campos["StateFlags"]) & 4
                    and steam._id(int(app))):
                juegos[int(app)] = campos["name"]
    return juegos


def _desinstalar(titulo):
    cliente = steam._cliente()
    coincidencias = [(app, nombre) for app, nombre in _instalados(cliente).items()
                     if normalizar(titulo) in (str(app), normalizar(nombre))]
    if len(coincidencias) != 1:
        raise ErrorSteam("Necesito el título exacto o el AppID de un único juego instalado en Steam.")
    app, nombre = coincidencias[0]
    return {"app": app, "nombre": nombre}


def _quitar(p, hablar, ctx):
    if ctx.get("sin_autorizar") or ctx.get("chat_telegram"):
        return False
    cliente = steam._cliente()
    try:
        if _instalados(cliente).get(p["app"]) != p["nombre"]:
            raise ErrorSteam("La instalación cambió. Repita la orden.")
        if not lanzar(cliente+[f"steam://uninstall/{p['app']}"]):
            raise ErrorSteam("No logré abrir Steam.")
    except (ErrorSteam, OSError):
        hablar("No pude verificar la instalación o abrir Steam. Repita la orden.")
        return False
    hablar(f"Solicité desinstalar {p['nombre']}. Revise el diálogo de Steam.")
    return True


def semana(cliente, ahora, ctx):
    """Suma sesiones completas del cliente local recortadas a los últimos siete días."""
    inicio = ahora - timedelta(days=7)
    carpeta = steam.directorio(cliente)/"logs"
    sesiones = {}
    segundos = defaultdict(float)
    patron = re.compile(r"^\[([0-9: -]+)\] (?:AppID (\d+) adding PID |Remove (\d+) from running list|Client version:)")
    for archivo in ("gameprocess_log.previous.txt", "gameprocess_log.txt"):
        try:
            f = (carpeta/archivo).open(errors="replace")
        except FileNotFoundError:
            continue
        with f:
            for linea in f:
                m = patron.match(linea)
                if not m:
                    continue
                if not m[2] and not m[3]:
                    sesiones.clear()
                    continue
                fecha = datetime.fromisoformat(m[1])
                if m[2]:
                    sesiones.setdefault(int(m[2]), fecha)
                else:
                    app = int(m[3])
                    desde = sesiones.pop(app, None)
                    if desde and inicio < fecha <= ahora:
                        segundos[app] += max(0, (fecha-max(inicio, desde)).total_seconds())
    if not segundos:
        return "No encontré sesiones cerradas en el registro local de Steam de los últimos siete días."
    nombres = _instalados(cliente)
    filas = [f"{nombres.get(app, f'AppID {app}')}: {steam._tiempo(int(segundos[app]//60))}"
             for app in sorted(segundos, key=segundos.get, reverse=True)]
    total = steam._tiempo(int(sum(segundos.values())//60))
    if ctx.get("mostrar"):
        ctx["mostrar"]("Steam en esta PC, sesiones cerradas de los últimos siete días.\n"+"\n".join(filas))
    return f"En los últimos siete días, esta PC registró {total} de sesiones cerradas en Steam. " + ". ".join(filas[:4])


def _invitacion(linea):
    try:
        evento = json.loads(linea)
        campos = evento["payload"]["data"]
        if evento["member"] != "Notify" or campos[0] not in ("Steam", "steam"):
            return False
        texto = normalizar(" ".join(campos[3:5]))
        return bool(re.search(r"\b(?:invitacion (?:para |a )?jugar|te (?:ha )?invit(?:a|o|ado) a (?:jugar|unirte)|"
                              r"invited you to (?:play|join)|game invite|invites you to play)\b", texto))
    except (ValueError, KeyError, IndexError, TypeError):
        return False


def cambios(antes, perfiles, datos):
    for uid, p in perfiles.items():
        if not datos.get("todos") and uid not in datos["seguir"]:
            continue
        viejo = antes.get(uid)
        if not viejo or not p.get("personastate"):
            continue
        nombre = _nombre(p, datos)
        juego = p.get("gameextrainfo")
        if viejo.get("personastate") == 0:
            yield f"{nombre} se conectó a Steam" + (f" y está jugando a {juego}." if juego else ".")
        elif juego and juego != viejo.get("gameextrainfo"):
            yield f"{nombre} está jugando a {juego} en Steam."


class Avisos:
    def __init__(self):
        self.cola = deque(maxlen=20)
        self.parar = threading.Event()
        self.actualizar = threading.Event()
        self.proceso = None
        self.ultima = None
        self.cuenta = None
        self.hilo = None

    def iniciar(self):
        if self.hilo is None:
            self.hilo = threading.Thread(target=self._vigilar, daemon=True)
            self.hilo.start()
        else:
            self.actualizar.set()

    def _detener_bus(self):
        proceso, self.proceso = self.proceso, None
        if proceso is not None:
            proceso.terminate()

    def cerrar(self):
        self.parar.set()
        self.actualizar.set()
        self._detener_bus()

    def _escuchar(self, proceso):
        with proceso, proceso.stdout:
            for linea in proceso.stdout:
                if self.proceso is not proceso:
                    return
                if _invitacion(linea):
                    ahora = time.monotonic()
                    if self.ultima is None or ahora-self.ultima > 10:
                        self.ultima = ahora
                        self.cola.append((ahora, "Steam mostró una invitación para jugar. Revise el cliente."))

    def _bus(self, activo):
        if not activo or self.parar.is_set():
            self._detener_bus()
            return
        if self.proceso is not None and self.proceso.poll() is None:
            return
        filtro = "--match=type=method_call,interface=org.freedesktop.Notifications,member=Notify,arg0="
        try:
            proceso = subprocess.Popen(["busctl", "--user", "--json=short", filtro+"Steam",
                                             filtro+"steam", "monitor"], stdout=subprocess.PIPE,
                                            stderr=subprocess.DEVNULL, text=True, errors="replace",
                                            env=entorno_limpio())
        except OSError:
            self.proceso = None
            return
        self.proceso = proceso
        threading.Thread(target=self._escuchar, args=(proceso,), daemon=True).start()

    def _vigilar(self):
        anteriores = {}
        while not self.parar.is_set():
            self.actualizar.clear()
            if not modulo_activo("steam"):
                self._detener_bus()
                self.cola.clear()
                anteriores = {}
                self.actualizar.wait(10)
                continue
            try:
                cuenta = steam._cuenta(steam._cliente())
                datos = _leer(cuenta)
            except (OSError, ValueError, ErrorSteam):
                self._detener_bus()
                self.cuenta = None
                self.cola.clear()
                self.ultima = None
                anteriores = {}
                self.actualizar.wait(90)
                continue
            try:
                if cuenta != self.cuenta:
                    self._detener_bus()
                    self.cola.clear()
                    self.ultima = None
                    self.cuenta = cuenta
                    anteriores = {}
                self._bus(datos.get("invitaciones"))
                if datos["seguir"] or datos.get("todos"):
                    perfiles = amigos(cuenta)
                    if not self.actualizar.is_set():
                        for frase in cambios(anteriores, perfiles, datos):
                            self.cola.append((time.monotonic(), frase))
                        anteriores = perfiles
                else:
                    anteriores = {}
            except (OSError, ValueError, ErrorSteam):
                anteriores = {}
            self.actualizar.wait(90)
        self._detener_bus()

    def siguiente(self):
        while self.cola:
            try:
                hora, texto = self.cola.popleft()
            except IndexError:
                break
            if time.monotonic()-hora < 300:
                return texto
        return None


def orden(cmd):
    frase = normalizar(cmd).strip(" ¡!¿?.,")
    frase = re.sub(r"^esta (.+?) (en linea|conectad[oa])(?: en steam)?$", r"\1 esta \2", frase)
    frase = re.sub(r"^desinstala (?:de|en) steam (.+)$", r"desinstala \1 de steam", frase)
    frase = re.sub(r"^busca (?:a )?mi amig[oa] (.+?) (?:en|de) steam$", r"busca \1 en mis amigos de steam", frase)
    frase = re.sub(r"^ponle a (.+?) (?:en|de) steam (?:el )?apodo (.+)$", r"ponle el apodo \2 a \1 en steam", frase)
    frase = re.sub(r"^avisame (si|cuando) (.+?) se conect[aeo](?: (?:a|en) steam)? y (?:a )?que (?:esta )?jugando$",
                   r"avisame \1 \2 se conecte a steam", frase)
    quitar = re.fullmatch(r"desinstala(?:r)? (?:el juego )?(.+?) (?:de|en|desde) steam", frase)
    if quitar:
        try:
            return "steam_desinstalar", _desinstalar(quitar[1])
        except (ErrorSteam, OSError):
            return "aviso", "No encontré una instalación única. Indique el título exacto o AppID de Steam."
    patrones = {
        "semana": r"(?:(?:hazme|dame|muestra) (?:un |mi |el )?)?(?:mi )?resumen semanal (?:de|en) (?:mi )?steam",
        "lista": r"(?:(?:busca|muestra|muestrame|lista|dime|quienes son)(?: a)? )?mis amigos (?:de|en) steam",
        "linea": r"(?:quienes|que amigos|cuales de mis amigos) estan (?:en linea|conectados) en steam",
        "estado": r"(?:(?:revisa|mira|comprueba|dime) si )?(.+?) esta (?:en linea|conectad[oa])(?: en steam)?",
        "juego": r"(?:a )?que (?:esta jugando|juega) (.+?)(?: en steam)?",
        "buscar": r"busca (?:a )?(?:mi amigo )?(.+?) en (?:mis )?amigos de steam",
        "apodo": r"(?:ponle|pon|asigna) (?:el )?apodo (.+?) a (.+?)(?: en| de) steam",
        "olvidar": r"(?:quita|borra|elimina) (?:el )?apodo (?:de )?(.+?) (?:de|en) steam",
        "todos": r"(?:activa (?:los )?avisos de amigos de steam|avisame (?:si|cuando) (?:un amigo|alguien) se conect[aeo](?: a steam| en steam)?)",
        "seguir": r"avisame (?:si|cuando) (.+?) se conect(?:e|a)(?: a steam| en steam)?",
        "dejar": r"deja de avisarme (?:si|cuando) (.+?) se conecte(?: a steam| en steam)?",
        "parar": r"desactiva (?:los )?avisos de amigos de steam",
        "invitaciones": r"(?:activa (?:los )?avisos de invitaciones de steam|avisame (?:si|cuando) recib[oa] (?:una )?invitacion (?:a|para) jugar(?: en| de)?(?: steam)?)",
        "silencio": r"desactiva (?:los )?avisos de invitaciones de steam",
        "ultima": r"(?:recibi|tengo) (?:una |alguna )?invitacion (?:a|para) jugar(?: en steam)?",
    }
    for accion, patron in patrones.items():
        m = re.fullmatch(patron, frase)
        if m:
            return "steam_social", {"accion": accion, "args": m.groups()}
    return None


def _social(p, ctx):
    accion, args = p["accion"], p["args"]
    cliente = steam._cliente()
    if accion == "semana":
        return semana(cliente, datetime.now(), ctx)
    cuenta = steam._cuenta(cliente)
    datos = _leer(cuenta)
    monitor = ctx.get("avisos_steam")
    if accion == "ultima":
        if not monitor or not datos.get("invitaciones"):
            return "Los avisos de invitaciones de Steam están apagados."
        if monitor.cuenta == cuenta and monitor.ultima is not None:
            return f"Detecté una invitación hace {int((time.monotonic()-monitor.ultima)/60)} minutos. Revise Steam."
        proceso = monitor.proceso
        if not proceso or proceso.poll() is not None:
            return "No puedo leer los avisos de escritorio de Steam ahora."
        return "No detecté invitaciones en los avisos del escritorio durante esta sesión."
    if accion in ("invitaciones", "silencio"):
        if accion == "invitaciones" and not shutil.which("busctl"):
            raise ErrorSteam("Falta busctl para recibir las notificaciones de Steam del escritorio.")
        datos["invitaciones"] = accion == "invitaciones"
        mensaje = ("Le avisaré si Steam notifica una invitación al escritorio." if datos["invitaciones"]
                   else "Apagué los avisos de invitaciones.")
    elif accion == "parar":
        datos.update(todos=False, seguir=[])
        mensaje = "Apagué los avisos de amigos de Steam."
    else:
        perfiles = amigos(cuenta)
        if accion in ("lista", "linea"):
            filas = [_estado(p, datos) for p in perfiles.values() if accion == "lista" or p.get("personastate")]
            if not filas:
                return "Steam no muestra amigos con ese estado."
            if ctx.get("mostrar"):
                ctx["mostrar"]("\n".join(f"{_estado(p, datos)} [{uid}]" for uid,p in perfiles.items()
                                        if accion == "lista" or p.get("personastate")))
            return " ".join(filas[:5])
        if accion == "todos":
            datos["todos"] = True
            mensaje = "Le avisaré de conexiones y juegos visibles de sus amigos de Steam."
        else:
            amigo = _amigo(args[-1], perfiles, datos)
            uid = amigo["steamid"]
            if accion == "apodo":
                alias = args[0]
                if not re.fullmatch(r"[\w -]{1,40}", alias) or any(
                        alias in (normalizar(p["personaname"]), normalizar(_nombre(p, datos)))
                        for k,p in perfiles.items() if k != uid):
                    raise ErrorSteam("Elija un apodo corto que no coincida con otro amigo.")
                datos["apodos"][uid] = alias
                mensaje = f"Guardé el apodo {alias} solo en Sora."
            elif accion == "olvidar":
                datos["apodos"].pop(uid, None)
                mensaje = "Quité el apodo local."
            elif accion == "dejar":
                if datos.get("todos"):
                    datos["seguir"] = [k for k in perfiles if k != uid]
                    datos["todos"] = False
                elif uid in datos["seguir"]:
                    datos["seguir"].remove(uid)
                mensaje = "Desactivé los avisos de ese amigo."
            elif accion == "seguir":
                if uid not in datos["seguir"]:
                    datos["seguir"].append(uid)
                mensaje = f"Le avisaré cuando {_nombre(amigo, datos)} se conecte o cambie de juego."
            else:
                return _estado(amigo, datos)
    _guardar(cuenta, datos)
    if monitor:
        monitor.cola.clear()
        monitor.iniciar()
    return mensaje


def ejecutar(p, hablar, ctx):
    if ctx.get("chat_telegram") or ctx.get("sin_autorizar"):
        return False
    try:
        hablar(_social(p, ctx))
    except ErrorSteam as exc:
        hablar(str(exc))
        return False
    except (OSError, ValueError):
        hablar("No pude leer o guardar los datos locales de Steam.")
        return False
    return True


HABILIDADES = {
    "steam_social": {"fn": ejecutar},
    "steam_desinstalar": {"fn": _quitar, "confirmar": lambda p:
        f"¿Solicito a Steam desinstalar {p['nombre']} (AppID {p['app']}) de esta PC?"},
}
