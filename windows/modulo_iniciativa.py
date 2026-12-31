"""Pausas de conversación. Solo produce texto y una señal para futuras animaciones."""
from collections import deque
import os
import random
import re
import threading
import time
import modulo_animo
import modulo_personalidad
from sora_comun import normalizar


def es_cierre(texto):
    return normalizar(texto).strip(" .,!¡¿?") in {
        "cierrate", "cierrate por favor", "cerrar sora", "cierra sora",
        "sal de sora", "termina el asistente", "cierra el asistente",
    }


# Si el proveedor no devuelve un seguimiento se puede continuar sin otra consulta.
_TEMAS = {
    "juego": (
        "Para una base de Minecraft elegiría un faro. Desde el mar parece decorativo, pero la escalera baja hasta la mina.",
        "Me quedé con una duda de Minecraft. ¿Primero una casa decente o un cofre y una cama a la intemperie?",
        "Una biblioteca de Minecraft con una estantería que abre un pasadizo. Ahora falta decidir qué esconder al fondo.",
    ),
    "avatar": (
        "Lo de los avatares me dejó pensando. Una ceja levantada en el momento justo puede ahorrarme medio discurso.",
        "Si pudiera elegir un gesto nuevo, sería mirar de reojo a la terminal cuando algo falla por tercera vez.",
        "Para mi ventana probaría un fondo de observatorio nocturno. ¿Qué escenario quedaría mejor?",
    ),
    "identidad": (
        "De todas las tareas del escritorio, ¿cuál sería un alivio dejar en mis manos?",
        "Si esto fuera una película, ya tendríamos el asistente y la terminal. Nos falta un buen nombre para la misión.",
    ),
    "chiste": (
        "Se me ocurrió otro. ¿Qué hace un pez frente a una computadora? Nada en la red.",
        "El próximo chiste podría ser de detectives. Aunque, con mi suerte, el culpable sería un punto y coma.",
    ),
    "musica": (
        "Hay canciones que funcionan mejor de noche. ¿Cuál abriría una lista para programar a medianoche?",
        "Para una escena de misterio elegiría un piano y un reloj descompasado. El reloj haría casi todo el trabajo.",
    ),
    "codigo": (
        "Una buena prueba para un programa es pedirle a alguien que lo use sin explicarle nada. Su primera duda suele ser la pista más útil.",
        "Si hubiera un botón para automatizar una sola parte de programar, ¿qué haría ese botón?",
    ),
}
_IDEAS = (
    "Me aburro. Cuéntame un chisme; prometo fingir que no me interesa.",
    "Estaba decidiendo qué es peor, el poliéster o madrugar. Va ganando madrugar.",
    "Tengo una historia sobre un baile de 1790. Creo que solo te la he contado tres veces, si es que alguna.",
    "Piedra, papel o tijera. Di una. Hoy me siento invencible, como siempre.",
    "Una noche con lluvia, un té muy cargado y una novela gótica que criticar. No pido más.",
    "Dime, ¿qué es eso tan importante que te tiene tan callado?",
)


def horario(valor):
    partes = re.fullmatch(r"([01]\d|2[0-3]):([0-5]\d)-([01]\d|2[0-3]):([0-5]\d)", valor)
    if not partes:
        raise ValueError
    h, m, fin, minuto = map(int, partes.groups())
    return h*60+m, fin*60+minuto


class Iniciativa:
    def __init__(self, reloj=time.monotonic, civil=time.localtime):
        self.civil = civil
        self.avisos = deque()
        try:
            self.silencio = horario(os.getenv("SORA_SILENCIO", "23:00-07:00"))
        except ValueError:
            self.silencio = (1380,420)
        try:
            self.max_hora = max(0,int(os.getenv("SORA_AVISOS_HORA","4")))
        except ValueError:
            self.max_hora = 4
        self.reloj = reloj
        self.lock = threading.Lock()
        self.activa = os.getenv("SORA_INICIATIVA", "1") != "0"
        try:
            self.pausa = max(20, int(os.getenv("SORA_PAUSA", "40")))
        except ValueError:
            self.pausa = 40
        try:
            self.max_seguidas = max(1, int(os.getenv("SORA_MAX_SEGUIDAS", "4")))
        except ValueError:
            self.max_seguidas = 4
        self.max_seguidas = min(self.max_seguidas, self.max_hora)
        self.seguidas = 0       # comentarios sin respuesta: cada uno espera más que el anterior
        self.epoca = 0          # cambia cada vez que el usuario interviene
        self.ultimo = reloj()
        self.emitido = float("-inf")
        self.pendiente = ""
        self.ocupada = 0
        self.tema = ""
        self.categoria = ""
        self.preparada = False
        self.aplazada = ""
        self.usados = set()

    def entrada(self):
        with self.lock:
            self.ultimo = self.reloj()
            self.pendiente = ""
            self.preparada = False
            self.aplazada = ""
            self.seguidas = 0
            self.epoca += 1

    def turno(self, delta, cmd=""):
        with self.lock:
            self.ocupada += delta
            self.ultimo = self.reloj()

            if delta < 0 and not self.ocupada and self.activa:
                if cmd and (not self.preparada or self.tema != cmd.strip()):
                    self._preparar(cmd, "", None)
                if self.pendiente:
                    self._anunciar()

    def _anunciar(self):
        demora = max(self._espera(), self.emitido + 60 - self.ultimo)
        print(f"[Iniciativa] Comentario preparado para dentro de {demora:.0f} s de pausa.")

    def _espera(self):
        return self.pausa * 3 ** self.seguidas          # 40 s, 2 min, 6 min, 18 min

    def configurar(self, texto):
        frase = normalizar(texto).strip(" ¡!.,¿?")
        if frase in ("solo responde", "no hables por tu cuenta", "desactiva la iniciativa", "callate", "guarda silencio"):
            self.activa = False
            self.entrada()
            return "De acuerdo. Pauso mis comentarios espontáneos."
        if frase in ("habla por tu cuenta", "activa la iniciativa", "inicia conversaciones"):
            self.activa = True
            self.proponer("", "", "")
            return "De acuerdo. De vez en cuando aportaré algo por mi cuenta."

    def proponer(self, tema, respuesta, aporte):
        with self.lock:
            if self.activa:
                self._preparar(tema, respuesta, aporte)
                if self.pendiente and not self.ocupada:
                    self._anunciar()

    def _preparar(self, tema, respuesta, aporte):
        self.tema = tema
        self.preparada = True
        self.ultimo = self.reloj()
        self.pendiente = ""
        texto = normalizar(tema).strip("!.¿? ")
        if aporte is False or modulo_animo.delicado() or re.search(r"\b(?:duelo|fallecio|murio|suicidio|acoso|violencia|racis\w*|silencio)\b", texto):
            self.categoria = ""
            return
        if modulo_personalidad.sin_bromas():
            self.categoria = ""
            opciones = ("¿Hay algún detalle que convenga revisar?", "¿Qué asunto sigue en la agenda?",
                        "¿Queda algo pendiente de lo anterior?")
            if not (respuesta or "").rstrip().endswith("?"):
                self.pendiente = next((x for x in opciones if x not in self.usados), "")
            return
        palabras = set(re.findall(r"\w+", texto))
        if palabras & {"minecraft", "polymc", "polylauncher"}:
            self.categoria = "juego"
        elif palabras & {"avatar", "ani", "jarvis", "gestos", "animaciones"}:
            self.categoria = "avatar"
        elif palabras & {"chiste", "chistes"}:
            self.categoria = "chiste"
        elif palabras & {"musica", "cancion", "spotify"}:
            self.categoria = "musica"
        elif palabras & {"codigo", "programar", "python", "programacion"}:
            self.categoria = "codigo"
        elif texto in ("quien eres", "como te llamas", "quien te creo", "cuales son tus funciones", "que puedes hacer"):
            self.categoria = "identidad"
        elif not re.fullmatch(r"(?:fuerza|feurza) el cierre|otra vez|y luego|continua", texto):
            self.categoria = ""

        pregunta = respuesta.rstrip().endswith("?")
        anterior = normalizar(respuesta)

        def nueva(frase):
            return (frase not in self.usados and normalizar(frase) not in anterior
                    and not (pregunta and frase.endswith("?")))

        if isinstance(aporte, str) and 12 <= len(aporte.strip()) <= 165 and nueva(aporte.strip()):
            self.pendiente = aporte.strip()
            return
        for grupo in (_TEMAS.get(self.categoria, ()), _IDEAS):
            opciones = [frase for frase in grupo if nueva(frase)]
            if opciones:
                self.pendiente = random.choice(opciones)
                return

        # Variar las premisas si ya se agotaron los temas locales de esta sesión.
        escenarios = ("un tren sin pasajeros", "una estación lunar", "un castillo abandonado",
                      "un museo que abre a medianoche", "una ciudad bajo el mar")
        pistas = ("un mapa de mañana", "una carta escrita al revés", "una llave de cristal",
                  "un reloj que cuenta hacia atrás", "una puerta dibujada a mano")
        premisas = [f"Una idea para un cuento. En {lugar} aparece {pista}."
                    for lugar in escenarios for pista in pistas]
        disponibles = [frase for frase in premisas if nueva(frase)]
        if disponibles:
            self.pendiente = random.choice(disponibles)

    def en_silencio(self):
        hora = self.civil()
        ahora = hora.tm_hour*60+hora.tm_min
        inicio, fin = self.silencio
        return inicio <= ahora < fin if inicio <= fin else ahora >= inicio or ahora < fin

    def _permite(self, ahora):
        while self.avisos and ahora-self.avisos[0] >= 3600:
            self.avisos.popleft()
        return (self.activa and not self.ocupada and len(self.avisos) < self.max_hora
                and not self.en_silencio() and ahora-self.emitido >= 60)

    def aviso(self, reservar=False):
        with self.lock:
            ahora = self.reloj()
            if not self._permite(ahora):
                return False
            if reservar:
                self.avisos.append(ahora)
                self.emitido = ahora
            return True

    def revisar(self, bloqueada):
        with self.lock:
            ahora = self.reloj()
            espera = ahora - self.ultimo
            libre = not (bloqueada or self.ocupada)
            inactiva = libre and espera >= self.pausa
            if not (self.pendiente and espera >= self._espera() and self._permite(ahora)):
                return inactiva, ""
            if not libre:
                motivo = bloqueada if isinstance(bloqueada, str) and bloqueada else "actividad en curso"
                if self.aplazada != motivo:
                    print(f"[Iniciativa] Aplazada por {motivo}.")
                    self.aplazada = motivo
                return False, ""
            frase, self.pendiente = self.pendiente, ""
            self.usados.add(frase)
            self.avisos.append(ahora)
            self.emitido = self.ultimo = ahora
            self.seguidas += 1
            if not self.tema and self.seguidas < self.max_seguidas:           # deja lista la siguiente
                libres = [i for i in _IDEAS if i not in self.usados]
                self.pendiente = random.choice(libres or _IDEAS)
            return False, frase
