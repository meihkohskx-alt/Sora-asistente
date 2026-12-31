# -*- coding: utf-8 -*-
"""Juegos con Sora."""
import random
import re
from modulo_agente import activo
from sora_comun import normalizar
import modulo_animo


def _ppt(p, hablar, ctx):
    hablar(modulo_animo.jugar(str(p.get("jugada", ""))))


HABILIDADES = {
    "jugar_piedra_papel_tijera": {
        "desc": "Juega una ronda de piedra, papel o tijera con Sora, con marcador.",
        "params": {"jugada": "piedra | papel | tijera"}, "fn": _ppt},
}


PALABRAS = "brisa lunar reloj barco cristal bosque nube trigo pixel tinta magia farol papel playa mundo llave torre cielo rosa tren piano fuego coral isla libro metal selva motor".split()
_partida = None


class Partida:
    def __init__(self, modo, palabra):
        self.modo = modo
        self.palabra = palabra
        self.intentos = set()
        self.vidas = 6

    def turno(self, intento):
        if intento in self.intentos:
            return "Ya probaste eso."
        if self.modo == "ahorcado":
            if len(intento) != 1:
                return "Di una sola letra."
            self.intentos.add(intento)
            if intento not in self.palabra:
                self.vidas -= 1
            pista = " ".join(c if c in self.intentos else "_" for c in self.palabra)
            acierto = "_" not in pista
        else:
            if len(intento) != 5:
                return "Prueba una palabra de cinco letras."
            self.intentos.add(intento)
            self.vidas -= 1
            libres = list(self.palabra)
            marcas = [""] * 5
            for i,c in enumerate(intento):
                if c == self.palabra[i]:
                    marcas[i] = "exacta"
                    libres[i] = None
            for i,c in enumerate(intento):
                if not marcas[i] and c in libres:
                    marcas[i] = "otra posición"
                    libres.remove(c)
            pista = ", ".join(f"{c} {marca or 'ausente'}" for c,marca in zip(intento,marcas))
            acierto = intento == self.palabra
        if acierto or not self.vidas:
            self.vidas = 0
            return ("¡Acertaste! " if acierto else "Fin de la partida. ") + "La palabra era " + self.palabra + "."
        return f"{pista}. Te quedan {self.vidas} intentos."


def orden(cmd):
    frase = normalizar(cmd).strip(" ¡!¿?.,")
    inicio = re.fullmatch(r"(?:juega|juguemos|inicia|vamos a jugar) (?:al |el |a )?(ahorcado|wordle|cinco letras)", frase)
    if inicio:
        return "palabras", {"inicio":inicio[1]}
    if _partida:
        if frase in ("termina la partida", "me rindo", "sal del juego"):
            return "palabras", {"fin":True}
        intento = re.fullmatch(r"(?:letra |palabra |pruebo |intento )([a-z]+)", frase)
        if intento or re.fullmatch("[a-z]",frase):
            return "palabras", {"intento":intento[1] if intento else frase}


def palabras(p, hablar, ctx):
    global _partida
    if not activo("PALABRAS"):
        hablar("Los juegos de palabras están desactivados.")
        return False
    if "inicio" in p:
        modo = p["inicio"]
        opciones = [w for w in PALABRAS if modo=="ahorcado" or len(w)==5]
        _partida = Partida(modo, random.choice(opciones))
        hablar(f"Ahorcado. Tiene {len(_partida.palabra)} letras. Di letra y tu propuesta." if modo=="ahorcado"
               else "Cinco letras. Tienes seis intentos. Di palabra y tu propuesta.")
    elif p.get("fin"):
        _partida = None
        hablar("Partida terminada.")
    elif _partida:
        resultado = _partida.turno(p["intento"])
        if not _partida.vidas:
            _partida = None
        hablar(resultado)
    return True


PALABRAS_SPEC = dict(desc="Ahorcado y Cinco letras", params={}, fn=palabras)
