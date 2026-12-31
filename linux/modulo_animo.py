# -*- coding: utf-8 -*-
"""El carácter vivo de Sora: emociones que persisten, se calman solas y cambian voz, rostro e iniciativa.

Límite fijo: el ánimo cambia CÓMO responde, nunca SI obedece. Los celos son solo por otros asistentes,
no hay reproches por ausentarse y ante algo delicado el personaje altivo se aparta.
"""
import datetime
import modulo_personalidad
import json
import os
import random
import re
import threading
import time

from sora_comun import guardar_json_atomico, normalizar, ruta

ARCHIVO = ruta("animo_sora.json")
NOMBRE_COMPLETO = os.getenv("SORA_NOMBRE_COMPLETO", "").strip()
_lock = threading.RLock()
_valor, _irritacion = 0.25, 0.0
_t = _silencio_desde = time.time()
_delicado_hasta = _sonrojo_hasta = _celos_hasta = _sorpresa_hasta = _broma_desde = 0.0
_charlas, _visto = 0, 0.0
_dias, _temas, _rencores = [], [], []
_marcador = {"ella": 0, "tu": 0}
_avisados = set()

# (charlas mínimas, días mínimos, trato). La confianza nunca baja por no hablar.
NIVELES = (
    (0, 0, "Trato: es casi un desconocido; cortés, distante, impecable."),
    (60, 3, "Trato: te cae bien; molestas, provocas y pides atención jugando."),
    (300, 14, "Trato: le quieres de verdad; leal hasta el exceso, regañas con cariño y lo defiendes."),
)

_ASISTENTES = r"(?:alexa|siri|cortana|ani|jarvis|chat ?gpt|gemini|la otra asistente)"
_CELOS = rf"\b(?:{_ASISTENTES} (?:es|me parece|me cae) mejor|prefiero (?:a )?{_ASISTENTES}|me gusta mas {_ASISTENTES})\b"
_ELOGIO = (r"(?:sora )?(?:(?:eres|estas|te ves) (?:muy |tan )?(?:linda|bonita|hermosa|preciosa|increible|genial|la mejor)"
           r"|te quiero(?: mucho)?|te aprecio|me gusta(?: mucho)? hablar contigo|gracias por estar(?: aqui)?)")
_RUDO = r"\b(tonta|inutil|estupida|idiota|no sirves|callate ya)\b"
_DISCULPA = r"(?:sora )?(?:perdon(?:ame)?|lo siento|disculpa(?:me)?)(?: sora)?"
_DELICADO = r"\b(triste|deprimid\w*|llorar|ansiedad|me siento (?:mal|sol[oa])|fallecio|murio|duelo|suicid\w*|acoso|violencia)\b"

# estado -> (expresión VRM, gestos de reposo, velocidad %, tono Hz, cómo actúa, color del orbe)
ESTADOS = {
    "altiva": ("relaxed", ("explicar", "asentir"), -4, 0, "altiva y divertida, con los párpados a medias", "#c9a14a"),
    "encantada": ("happy", ("reir", "reverencia"), 3, 10, "encantada; la risa se te escapa sin modales", "#e0567a"),
    "curiosa": ("surprised", ("curiosidad",), 0, 5, "con ganas de chisme: preguntas por los detalles", "#8a6ad6"),
    "aburrida": ("neutral", ("curiosidad", "negar"), -6, -3, "aburrida y teatral; te inventas un entretenimiento", "#5a5a7a"),
    "soñolienta": ("neutral", ("negar",), -12, -8, "de mal humor por la hora (sol o madrugón); respuestas lánguidas", "#4a4a66"),
    "sonrojada": ("happy", ("asentir",), -6, 12, "desarmada por un halago: hablas bajito y breve, sin admitirlo", "#ff8fa3"),
    "sorprendida": ("surprised", ("sorpresa",), 2, 8, "sorprendida, e insistes en que ya lo sabías", "#66c2ff"),
    "celosa": ("serious", ("negar",), -8, -6, "celosa: fría y excesivamente educada, sin escenas", "#3f8f7a"),
    "guantes": ("angry", ("negar",), -10, -10, "con los guantes puestos: seria, seca, sin bromas; cumples todo lo que pidan", "#b0102a"),
    "apenada": ("sad", ("asentir",), -8, -8, "herida y disimulándolo", "#55557f"),
    "atenta": ("serious", ("asentir",), -6, -3, "atenta y cálida; sin personaje altivo ni bromas", "#4f9fd4"),
}


def _cargar():
    global _valor, _irritacion, _t, _charlas, _dias, _temas, _rencores, _visto, _marcador
    try:
        with open(ARCHIVO, encoding="utf-8") as f:
            d = json.load(f)
        if not isinstance(d, dict):
            return
        def numero(clave, base):
            valor = d.get(clave)
            if type(valor) in (float, int) and abs(valor) < 1e15:
                return valor
            return base

        def filas(clave, limite):
            datos = d.get(clave)
            if not isinstance(datos, list):
                return []
            return [fila for fila in datos if isinstance(fila, list) and len(fila) == 2
                    and all(isinstance(x, str) for x in fila)][-limite:]

        _valor = max(-1, min(1, numero("valor", 0.25)))
        _t = numero("t", time.time())
        _irritacion = max(0, min(1, numero("irritacion", 0)))
        _visto = numero("visto", 0)
        _charlas = max(0, int(numero("charlas", 0)))
        dias = d.get("dias")
        _dias = [x for x in dias if isinstance(x, str)][-60:] if isinstance(dias, list) else []
        _temas, _rencores = filas("temas", 8), filas("rencores", 5)
        puntos = d.get("marcador")
        _marcador = {k: puntos[k] if isinstance(puntos, dict) and type(puntos.get(k)) is int
                     and puntos[k] >= 0 else 0 for k in ("ella", "tu")}
    except (OSError, ValueError):
        pass


def _guardar():
    try:
        guardar_json_atomico(ARCHIVO, {"valor": _valor, "t": _t, "irritacion": _irritacion,
                                      "visto": _visto, "charlas": _charlas, "dias": _dias[-60:],
                                      "temas": _temas, "rencores": _rencores, "marcador": _marcador})
    except (OSError, ValueError):
        pass


def _calmar():
    """El humor vuelve a su punto base en unos 20 min; el enfado se enfría en unos 10."""
    global _valor, _irritacion, _t
    ahora = time.time()
    dt = max(0, ahora - _t)
    _valor = 0.25 + (_valor - 0.25) * 0.5 ** (dt / 1200)
    _irritacion *= 0.5 ** (dt / 600)
    _t = ahora


def nivel():
    return max(i for i, (c, d, _) in enumerate(NIVELES) if _charlas >= c and len(_dias) >= d)


def delicado():
    return time.time() < _delicado_hasta


def guantes():
    with _lock:
        _calmar()
        return _irritacion >= 0.7 and not delicado()


def _archivar(motivo):
    _rencores.append([f"{datetime.datetime.now():%d/%m a las %H:%M}", motivo])
    del _rencores[:-5]


def al_escuchar(texto):
    """Actualiza el ánimo. Devuelve (frase, gesto) si la frase merece una reacción propia y nada más."""
    global _valor, _irritacion, _silencio_desde, _delicado_hasta, _sonrojo_hasta, _celos_hasta
    global _sorpresa_hasta, _charlas, _visto
    t = " ".join(re.findall(r"\w+", normalizar(texto)))
    with _lock:
        _calmar()
        ahora = _silencio_desde = _visto = time.time()
        _charlas += 1
        hoy = datetime.date.today().isoformat()
        if hoy not in _dias:
            _dias.append(hoy)
        respuesta = None
        if re.search(_DELICADO, t):
            _delicado_hasta, _irritacion = ahora + 900, 0.0
        elif delicado():
            pass
        elif re.fullmatch(_DISCULPA, t):
            enfadada, _irritacion = _irritacion >= 0.4, 0.0
            _celos_hasta = 0.0
            respuesta = ("Hm. Me quito los guantes. Queda archivado, eso sí.", "asentir") if enfadada else \
                        ("No sé de qué te disculpas, pero acepto.", "reverencia")
        elif re.search(_RUDO, t):
            antes, _sonrojo_hasta = _irritacion, 0.0
            _irritacion, _valor = min(1.0, _irritacion + 0.4), max(-1, _valor - 0.35)
            _archivar("me faltaste al respeto")
            if antes < 0.7 <= _irritacion:
                respuesta = (f"{NOMBRE_COMPLETO or 'Escúchame bien'}. No lo voy a repetir.", "negar")
        elif re.search(_CELOS, t):
            _celos_hasta, _sonrojo_hasta = ahora + 300, 0.0
            _archivar("preferiste a otra asistente")
            respuesta = ("Qué interesante. Me alegro muchísimo por las dos.", "reverencia")
        elif re.fullmatch(_ELOGIO, t):
            _sonrojo_hasta, _valor = ahora + 20, min(1, _valor + 0.35)
            respuesta = ("Oh. No... no hacía falta.", "asentir")
        elif re.search(r"\bte (?:sonrojaste|pusiste roja)\b|\bestas sonrojada\b", t):
            _sonrojo_hasta, _irritacion = 0.0, min(0.6, _irritacion + 0.3)
            _archivar("mencionaste lo que no debías")
            respuesta = ("No ha ocurrido nada. Y si lo repites, habrá consecuencias.", "negar")
        elif re.fullmatch(r"(?:sora )?(?:tranquila|calmate)(?: sora)?", t):
            _irritacion = min(0.65, _irritacion + 0.3)
            respuesta = ("Estoy per-fec-ta-men-te tranquila.", "negar")
        elif re.search(r"\b(?:ajo|ajos)\b", t) and re.search(r"\b(?:vampir\w*|toma|te (?:traje|doy|regalo)|sora)\b", t):
            _irritacion = min(0.65, _irritacion + 0.2)
            respuesta = ("Ajo. Qué originalidad. Esa ya la oí hace dos siglos.", "negar")
        elif re.search(r"\b(?:gracias|genial|me encanta|jaja\w*|bien hecho)\b", t):
            _valor, _irritacion = min(1, _valor + 0.25), max(0, _irritacion - 0.2)
        elif re.search(r"\b(?:adivina|no vas a creer|te cuento|sabes que paso)\b", t):
            _sorpresa_hasta = ahora + 30
        _guardar()
        return None if modulo_personalidad.sin_bromas() else respuesta


def al_fallar():
    global _valor
    with _lock:
        _calmar()
        _valor = max(-1, _valor - 0.2)


def estado():
    with _lock:
        _calmar()
        ahora, hora = time.time(), datetime.datetime.now().hour
        if delicado():
            return "atenta"
        if _irritacion >= 0.7:
            return "guantes"
        if ahora < _sonrojo_hasta:
            return "sonrojada"
        if ahora < _celos_hasta:
            return "celosa"
        if ahora < _sorpresa_hasta:
            return "sorprendida"
        if _valor < -0.1:
            return "apenada"
        if 6 <= hora < 9 or 12 <= hora < 14:
            return "soñolienta"
        if _valor > 0.55:
            return "encantada"
        quieta = ahora - _silencio_desde
        if quieta > 600:
            return "aburrida"
        return "curiosa" if quieta > 90 else "altiva"


def expresion():
    return ESTADOS[estado()][0]


def gesto_de_reposo():
    return random.choice(ESTADOS[estado()][1])


def color():
    return ESTADOS[estado()][5]


def postura():
    """Lenguaje corporal del avatar."""
    return {"altiva": "altiva", "celosa": "altiva", "sonrojada": "timida", "apenada": "timida",
            "guantes": "firme"}.get(estado(), "")


def ajustar_voz(velocidad, tono):
    def sumar(base, extra, unidad):
        m = re.match(r"([+-]?\d+)", base)
        return f"{(int(m[1]) if m else 0) + extra:+d}{unidad}"
    e = ESTADOS[estado()]
    return sumar(velocidad, e[2], "%"), sumar(tono, e[3], "Hz")


def texto_prompt():
    if delicado():
        extra = "\nAnte el malestar, escucha con calidez, sin burlas ni bromas aunque se haya pedido más humor."
    elif modulo_personalidad.sin_bromas():
        extra = "\nMantén un tono serio, sin bromas ni pullas."
    else:
        extra = f"\nAhora mismo estás {ESTADOS[estado()][4]}. {NIVELES[nivel()][2]}"
        with _lock:
            if _rencores and estado() == "altiva" and nivel() > 0 and random.random() < 0.15:
                cuando, motivo = random.choice(_rencores)
                extra += f" Si viene a cuento, puedes recordar con humor que el {cuando} {motivo}."
    if NOMBRE_COMPLETO and estado() in ("guantes", "celosa"):
        extra += f" Si le nombras, usa el nombre completo: {NOMBRE_COMPLETO}."
    return extra + ("\nEs un personaje: si preguntan en serio si sientes, di que es un ánimo simulado. Los celos son solo "
                    "juego sobre otros asistentes, nunca sobre amigos o familia. Nunca reproches ausencias, ruegues que "
                    "se queden ni manipules decisiones reales.")


_COLETILLAS = ("Servido. No pongas esa cara de plebeyo asombrado.", "Hecho. Es menester que alguien lo haga bien.",
               "Ya está. En mis tiempos esto lo hacía el servicio.",
               "Cumplido, y más veloz que un telegrama. Ríete, es de los buenos.")


def comentario_de_tarea():
    """De vez en cuando remata una orden cumplida; nunca si está seria."""
    global _broma_desde
    if modulo_personalidad.sin_bromas():
        return None
    if estado() not in ("altiva", "encantada", "curiosa") or time.time() - _broma_desde < 600 or random.random() > 0.25:
        return None
    _broma_desde = time.time()
    return random.choice(_COLETILLAS)


def jugar(jugada):
    """Piedra, papel o tijera. Sora elige al azar ANTES de mirar la jugada: no hace trampa."""
    global _valor, _irritacion
    opciones = ("piedra", "papel", "tijera")
    ella = random.choice(opciones)
    j = "tijera" if normalizar(jugada).startswith("tijera") else normalizar(jugada)
    if j not in opciones:
        return "Piedra, papel o tijera. No inventes armas."
    with _lock:
        _calmar()
        if j == ella:
            frase = f"Yo también saqué {ella}. Me copias con descaro. Otra."
        elif (opciones.index(ella) - opciones.index(j)) % 3 == 1:
            _marcador["ella"] += 1
            _valor = min(1, _valor + 0.3)
            frase = f"Saqué {ella}. Perder contra mí es casi un honor."
        else:
            _marcador["tu"] += 1
            _valor, _irritacion = _valor - 0.2, min(0.6, _irritacion + 0.15)
            frase = f"Saqué {ella}. Era una prueba. Al mejor de tres. O de siete."
        _guardar()
    return f"{frase} Vamos {_marcador['ella']} a {_marcador['tu']}."


def anotar_tema(texto, aporte=None):
    frase = texto.strip()[:160]
    if aporte is False or delicado() or len(frase.split()) < 5 or re.search(_DELICADO, normalizar(frase)):
        return
    with _lock:
        _temas.append([datetime.date.today().isoformat(), frase])
        del _temas[:-8]
        _guardar()


def olvidar_tema(tema):
    with _lock:
        conservar = [fila for fila in _temas if normalizar(tema) not in normalizar(fila[1])]
        if len(conservar) != len(_temas):
            _temas[:] = conservar
            _guardar()


def olvidar_temas():
    with _lock:
        _temas.clear()
        _rencores.clear()
        _guardar()


def aviso_equipo():
    """Un aviso cuando algo cambia en el equipo; no lo repite hasta que se normaliza."""
    try:
        import psutil
        bat = psutil.sensors_battery()
        temps = psutil.sensors_temperatures()
        disco = psutil.disk_usage(os.path.expanduser("~")).percent
    except (ImportError, OSError, AttributeError):
        return None
    cpu = max((t.current for k in ("k10temp", "coretemp") for t in temps.get(k, [])), default=0)
    casos = (
        ("bateria", bat and not bat.power_plugged and bat.percent <= 20, bat and bat.power_plugged,
         bat and f"Te queda {bat.percent:.0f} por ciento de batería. No pienso apagarme por tu descuido."),
        ("calor", cpu >= 90, cpu < 75, f"El procesador está a {cpu:.0f} grados. Y luego dicen que yo odio el sol."),
        ("disco", disco >= 92, disco < 88, f"Tu disco va al {disco:.0f} por ciento. Acumulas más trastos que mi castillo."),
    )
    for clave, pasa, normal, frase in casos:
        if normal:
            _avisados.discard(clave)
        elif pasa and clave not in _avisados:
            _avisados.add(clave)
            return frase
    return None


_cargar()
