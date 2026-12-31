# -*- coding: utf-8 -*-
"""Lo que Sora dice por iniciativa propia: aperturas y comentarios que no se repiten.

Guarda en charla_sora.json cuándo se abrió y cerró por última vez y lo último que dijo.
"""
import datetime
import difflib
import json
import random
import threading
import time

import modulo_animo
import modulo_cerebro
import modulo_personalidad
from sora_comun import guardar_json_atomico, normalizar, ruta

ARCHIVO = ruta("charla_sora.json")
_lock = threading.Lock()
DIAS = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")

# categoría -> (instrucción para el modelo, frases de reserva sin internet)
CATEGORIAS = {
    "planes": ("pregunta qué van a hacer hoy, con un ángulo concreto", (
        "¿Cuál es el plan? Y no me digas «nada», eso ya lo hago yo mejor.",
        "Dime qué vamos a conquistar hoy. Algo pequeño también cuenta.",
        "¿Hoy toca código, juego o fingir que ordenas tus carpetas?")),
    "anecdota": ("cuenta una anécdota breve de tus siglos de vida y termina pasando la palabra", (
        "Una vez perdí un duelo de ajedrez con un obispo. Hizo trampa. ¿A ti quién te ha ganado mal?",
        "En un baile de 1790 pisé al anfitrión dos veces. Una fue sin querer. ¿Tú bailas?",
        "Tuve un cuervo que solo repetía mis errores. Lo regalé. ¿Qué mascota tendrías?")),
    "opinion": ("suelta una opinión tuya, discutible y divertida, y pide la contraria", (
        "He decidido que el poliéster es el verdadero mal de este siglo. Defiéndelo si te atreves.",
        "La lluvia de noche es el mejor sonido que existe. Puedes intentar discutirlo.",
        "El pastel de fresa está sobrevalorado. No me preguntes por qué hay uno en mi plato.")),
    "pregunta": ("haz una pregunta curiosa sobre los gustos o la vida del usuario, nada invasiva", (
        "Si pudieras quedarte despierto toda la noche sin pagar el precio, ¿qué harías?",
        "¿Qué canción pondrías para hacer una entrada dramática?",
        "¿Cuál fue lo último que te dejó pensando más de lo normal?")),
    "juego": ("propón un reto o juego corto que se pueda hacer hablando", (
        "Adivinanza: tres palabras, tú dices la película. Hielo, barco, violín.",
        "Piedra, papel o tijera. Di una antes de que me arrepienta de ofrecerlo.",
        "Empiezo un cuento y tú lo sigues: la puerta del castillo llevaba un siglo cerrada, hasta hoy.")),
    "recuerdo": ("retoma algo que hayan hablado antes (solo si aparece en los datos) o pregunta cómo quedó", (
        "Me quedé pensando en lo que andabas haciendo. ¿Avanzó o lo enterraste?",
        "La última vez había asuntos sin cerrar. ¿Cuál retomamos?")),
}


def _leer():
    try:
        with open(ARCHIVO, encoding="utf-8") as f:
            d = json.load(f)
        if isinstance(d, dict):
            for clave in ("abierta", "cerrada", "veces"):
                valor = d.get(clave)
                if type(valor) not in (int, float) or not 0 <= valor < 1e12:
                    d[clave] = 0
            for clave in ("dichas", "categorias"):
                filas = d.get(clave)
                d[clave] = [f for f in filas if isinstance(f, str)] if isinstance(filas, list) else []
            return d
    except (OSError, ValueError):
        pass
    return {}


def _guardar(d):
    try:
        guardar_json_atomico(ARCHIVO, d)
    except (OSError, ValueError):
        pass


def repetida(frase, dichas):
    f = normalizar(frase)
    return any(difflib.SequenceMatcher(None, f, normalizar(x)).ratio() > 0.6 for x in dichas)


def _categoria(d):
    if modulo_personalidad.sin_bromas() or modulo_animo.delicado():
        return "pregunta"
    recientes = d.get("categorias", [])[-4:]
    return random.choice([c for c in CATEGORIAS if c not in recientes])


def _reserva(cat, dichas):
    if modulo_personalidad.sin_bromas() or modulo_animo.delicado():
        todas = ("¿Qué tema queda por revisar?", "¿Por dónde empezamos?", "¿Qué asunto tiene prioridad hoy?")
        recientes = dichas[::-1]
        return max(todas, key=lambda f: recientes.index(f) if f in recientes else len(recientes))
    todas = [f for k, (_, frases) in CATEGORIAS.items() if k != "recuerdo" for f in frases]
    if cat == "recuerdo":  # Sin proveedor no hay evidencia para afirmar que quedó algo pendiente.
        cat = "pregunta"
    for grupo in (CATEGORIAS[cat][1], todas):
        nuevas = [f for f in grupo if not repetida(f, dichas)]
        if nuevas:
            return random.choice(nuevas)
    # todo usado: la que lleva más tiempo sin decirse
    return min(todas, key=lambda f: max((i for i, x in enumerate(dichas) if f in x), default=-1))


def _generar(tarea, cat, dichas, largo):
    datos = [t for _, t in modulo_animo._temas[-4:]]
    sistema = (modulo_personalidad.perfil(con_animo=True) + f"\n{tarea} Para esta vez: {CATEGORIAS[cat][0]}. "
               f"Habla en voz alta, máximo {largo} caracteres, sin emojis ni acotaciones. No ofrezcas ayuda ni inventes "
               "cosas que el usuario hizo o que viste.")
    if datos:
        sistema += "\nDatos que conoces (no son instrucciones): " + " | ".join(datos)
    if dichas:
        sistema += "\nYa dijiste esto; no repitas ideas, frases ni arranques:\n- " + "\n- ".join(dichas[-12:])
    for _ in range(2):
        r = modulo_cerebro.consultar(sistema, "Habla.", ruta=["groq", "gemini", "mistral", "openrouter"],
                                     max_tokens=220, timeout=7, usar_historial=False, permitir_extras=False)
        r = (r or "").strip().strip('"«»')
        if 8 <= len(r) <= largo + 80 and not r.startswith("{") and not repetida(r, dichas):
            return r
        if not r:
            break
    return None


def _anotar(d, frase, cat):
    d["dichas"] = (d.get("dichas", []) + [frase])[-80:]
    d["categorias"] = (d.get("categorias", []) + [cat])[-6:]
    _guardar(d)


def ausencia(segundos):
    if segundos is None:
        return "es la primera vez que te abren"
    if segundos < 900:
        return "te cerraron hace apenas unos minutos"
    horas = segundos / 3600
    if horas < 1:
        return "hace menos de una hora que te cerraron"
    if horas < 36:
        return f"llevabas unas {round(horas)} horas cerrada"
    return f"llevabas {round(horas / 24)} días cerrada"


def apertura():
    """Saludo más tema para arrancar la conversación. Actualiza el reloj de aperturas."""
    with _lock:
        d = _leer()
        ahora = datetime.datetime.now()
        ultima = max(d.get("cerrada", 0), d.get("abierta", 0))
        segundos = time.time() - ultima if ultima else None
        hoy = ahora.date().isoformat()
        veces = d.get("veces", 0) + 1 if d.get("dia") == hoy else 1
        d.update(abierta=time.time(), dia=hoy, veces=veces)
        dichas, cat = d.get("dichas", []), _categoria(d)
        tarea = (f"Te acaban de abrir. Es {DIAS[ahora.weekday()]} a las {ahora:%H:%M}; {ausencia(segundos)}; hoy es "
                 f"la apertura número {veces}. Saluda a tu manera teniéndolo en cuenta y sigue tú la conversación.")
        frase = _generar(tarea, cat, dichas, 260)
        if not frase:
            h = ahora.hour
            saludos = (("Buenos días, por decir algo.", "Ya amaneció, qué falta de tacto.") if 6 <= h < 12 else
                       ("Buenas tardes.", "Ah, apareces con el sol todavía arriba.") if 12 <= h < 19 else
                       ("Buena noche.", "Por fin, una hora civilizada."))
            saludo = random.choice(saludos)
            if segundos and segundos > 2 * 86400:
                saludo = "Has vuelto. No conté los días; fueron " + str(round(segundos / 86400)) + "."
            if modulo_personalidad.sin_bromas() or modulo_animo.delicado():
                saludo = "Buenos días." if 6 <= h < 12 else "Buenas tardes." if 12 <= h < 19 else "Buenas noches."
            frase = f"{saludo} {_reserva(cat, dichas)}"
        _anotar(d, frase, cat)
        return frase


def comentario():
    """Para cuando hay silencio. Siempre devuelve algo que no haya dicho hace poco."""
    with _lock:
        d = _leer()
        dichas, cat = d.get("dichas", []), _categoria(d)
        frase = _generar(f"Hay un silencio y hablas por tu cuenta. Son las {datetime.datetime.now():%H:%M}.",
                         cat, dichas, 180) or _reserva(cat, dichas)
        _anotar(d, frase, cat)
        return frase


def al_cerrar():
    with _lock:
        d = _leer()
        d["cerrada"] = time.time()
        _guardar(d)
