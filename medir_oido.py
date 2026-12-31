"""Prueba sintética y local. No abre el micrófono ni usa las API de Sora."""
import subprocess

import numpy as np

import modulo_oido as oido


def sintetizar(frase):
    wav = subprocess.check_output(["espeak-ng", "-v", "es-419+f3", "-s", "145", "--stdout", frase])
    return subprocess.check_output(["ffmpeg", "-v", "error", "-i", "pipe:0", "-ar", "16000",
                                    "-ac", "1", "-f", "s16le", "pipe:1"], input=wav)


def evaluar():
    positivas = ["Sora", "Sora dime la hora", "Hola Sora", "Oye Sora abre la calculadora",
                 "Sora enciende la luz"]
    negativas = ["Hola", "Dime la hora", "Abre la calculadora", "Buenos días", "Enciende la luz",
                 "la zona horaria", "ya es hora", "ahora"]
    for grupo, esperado in ((positivas, True), (negativas, False)):
        errores = 0
        for frase in grupo:
            pcm = sintetizar(frase)
            pasa = oido.hay_voz(pcm) and oido.llamada(oido.local(pcm, despertar=True)["text"])
            if pasa != esperado:
                errores += 1
                print("Resultado inesperado para", frase)
        print("Omisiones" if esperado else "Falsos positivos", errores, "de", len(grupo))
    ruido = np.random.default_rng(1).integers(-3000, 3000, 16000, dtype=np.int16).tobytes()
    print("Ruido y silencio aceptados", sum(map(oido.hay_voz, [ruido, bytes(32000)])), "de 2")


if __name__ == "__main__":
    evaluar()
