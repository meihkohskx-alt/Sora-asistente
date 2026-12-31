"""Voz de Sora y preferencias explícitas guardadas localmente."""
import re
import os
from sora_comun import normalizar
import json
from sora_comun import guardar_json_atomico
import threading
import unicodedata
from pathlib import Path

PERFIL = Path(__file__).resolve().parent / "assets/personalidad/sora.txt"
try:
    BASE = PERFIL.read_text(encoding="utf-8").strip()
except OSError:
    BASE = "Eres Sora. Habla en español con naturalidad, precisión y humor discreto. No inventes información."

_lock = threading.Lock()
_preferencias = {}
# Solo instrucciones completas. Una cita o una orden compuesta sigue al intérprete.
_SERIO = "Mantén un tono serio, sin bromas."
_USTED = "Habla de usted."
_AJUSTES = (
    (r"tuteame|hablame de tu|tratame de tu", "trato", "Habla de tú y omite señor.", "Hecho. Te hablo de tú."),
    (r"hablame de usted|tratame de usted", "trato", _USTED, "De acuerdo. Le hablaré de usted."),
    (r"no me (?:digas|llames) senor|no me (?:vuelvas a llamar|vuelvas a decir) senor|deja de (?:decirme|llamarme) senor", "titulo", "Nunca uses el tratamiento señor.", "Entendido. Omitiré ese tratamiento."),
    (r"(?:se|responde) (?:mas )?breve|ve al grano", "detalle", "Prioriza una frase, salvo que pidan detalles.", "Iré al grano."),
    (r"(?:dame mas detalles|explica con mas detalle) de ahora en adelante", "detalle", "Explica con ejemplos y da razones.", "Incluiré el porqué y un ejemplo cuando ayude."),
    (r"(?:se mas seria|sin bromas|deja las bromas)", "humor", _SERIO, "Mantendré un tono serio."),
    (r"(?:usa mas humor|se mas ingeniosa|se mas divertida)", "humor", "Usa más humor sutil cuando encaje.", "Subo el ingenio un punto. Dos sería imprudente."),
)


ARCHIVO = PERFIL.parents[2] / "preferencias_sora.json"


def cargar():
    try:
        datos = json.loads(ARCHIVO.read_text(encoding="utf-8"))
        if isinstance(datos, dict):
            for _, k, valor, _ in _AJUSTES:
                if datos.get(k) == valor:
                    _preferencias[k] = valor
    except (ValueError, OSError):
        pass


def guardar():
    try:
        guardar_json_atomico(ARCHIVO, _preferencias)
        return ""
    except OSError:
        return " El cambio solo durará esta sesión."


cargar()


def ajustar(texto):
    frase = unicodedata.normalize("NFD", texto.casefold())
    frase = re.sub(r"[\u0300-\u036f]", "", frase).strip(" ¡!.,¿?")
    frase = re.sub(r"[, ]+por favor$", "", frase)
    with _lock:
        if frase in ("vuelve a tu estilo normal", "restablece tu personalidad"):
            _preferencias.clear()
            return "Vuelvo a mi estilo habitual." + guardar()
        for patron, clave, regla, acuse in _AJUSTES:
            if re.fullmatch(patron, frase):
                _preferencias[clave] = regla
                return acuse + guardar()
    return None


def sin_bromas():
    with _lock:
        return _preferencias.get("humor") == _SERIO


def perfil(con_animo=False):
    """El perfil guardado se distingue del ánimo temporal que recibe el modelo."""
    with _lock:
        ajustes = " ".join(_preferencias.values())
    import modulo_animo
    try:
        nivel = max(0, min(100, int(os.getenv("SORA_INTENSIDAD", "100"))))
    except ValueError:
        nivel = 100
    perfil_actual = BASE if nivel else "Eres Sora. Responde de forma neutra, directa y precisa, sin teatralidad ni bromas."
    perfil_actual += "\nAutoría real del proyecto. " + origen()
    perfil_actual += f" Intensidad teatral {nivel} de 100. A 50 usa un carácter moderado. Respeta siempre la claridad y las preferencias explícitas."

    if ajustes:
        perfil_actual += "\nPreferencias que prevalecen sobre el estilo base y los ejemplos: " + ajustes
    if con_animo and nivel:
        perfil_actual += modulo_animo.texto_prompt()
    return perfil_actual


def pulir(texto):
    """Solo locuciones conocidas. No dividir nombres de programas en CamelCase."""
    partes = re.split(r"""(«[^»]*»|“[^”]*”|‘[^’]*’|"[^"]*"|(?<!\w)'[^']*'(?!\w)|`[^`]*`)""", texto)
    for pos in range(0, len(partes), 2):
        partes[pos] = _pulir_fragmento(partes[pos], inicial=pos == 0)
    return "".join(partes)


def _pulir_fragmento(texto, inicial):
    # El historial puede inducir los antiguos latiguillos.
    if inicial:
        texto = re.sub(r"^¡?a fe m[ií]a(?:\s+que\b|[,!.:]+)\s*(\S)",
                       lambda m: m[1].upper(), texto, flags=re.I)
    texto = re.sub(r"(?:^|(?<=[.!?])\s+)no (?:te )?presumo[.,;:! ]+te estoy informando[.!]*\s*$",
                   "", texto, flags=re.I) or texto
    texto = re.sub(r"\benMalibú\b", "en Malibú", texto)
    texto = re.sub(r"\bproyectocontinuó\b", "proyecto continuó", texto)
    texto = re.sub(r"\belsistema\b", "el sistema", texto)
    texto = texto.replace("cercana.Aunque", "cercana. Aunque")
    texto = re.sub(r"\beldía\b", "el día", texto)
    # Sora es aristócrata: no llama "señor" a nadie, tampoco en las frases fijas de los módulos.
    texto = re.sub(r", *señor(?=[,.!?;:]|$)", "", texto, flags=re.I)
    if inicial:
        texto = re.sub(r"^señor, +(\w)", lambda m: m[1].upper(), texto, flags=re.I)
    return texto


def origen():
    return "Me creó mei-hko con ayuda de Claude y Codex."


def pregunta_origen(texto, anterior=""):
    frase = normalizar(texto).strip("¿?¡!., ")
    if anterior == origen() and frase in {"y quien te hizo", "y tu creador", "y quien te creo", "y yo"}:
        return True
    return bool(re.fullmatch(
        r"(?:oye[, ]+)?(?:sora[, ]+)?(?:dime[, ]+)?[¿ ]*"
        r"(?:quien (?:te (?:creo|programo|desarrollo|hizo|diseno)|es tu (?:creador|creadora|autor)|"
        r"(?:creo|hizo|programo|desarrollo) a sora)|como naciste|te (?:hice|cree|programe) yo)"
        r"(?:[, ]+sora)?", frase))


def ejemplo_intensidad(valor):
    if valor < 25:
        return "El documento está listo."
    if valor < 75:
        return "Listo. Dejé el documento preparado para ti."
    return "El documento está listo. Hasta el escribano de mi castillo estaría orgulloso."
