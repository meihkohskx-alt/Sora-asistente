"""Proceso de modelos locales en Python 3.12, separado de la interfaz de Sora."""
import base64
import contextlib
import io
import json
import sys
from functools import lru_cache


@lru_cache(maxsize=1)
def whisper(nombre):
    from faster_whisper import WhisperModel
    return WhisperModel(nombre, device="cpu", compute_type="int8", cpu_threads=4)


@lru_cache(maxsize=1)
def manga():
    from manga_ocr import MangaOcr
    return MangaOcr()


@lru_cache(maxsize=1)
def segmentador_local():
    import spacy
    nlp = spacy.blank("xx")
    nlp.add_pipe("sentencizer")

    class Segmentador:
        def split_sentences(self, text):
            return [s.text for s in nlp(text).sents]

    return Segmentador()


def ejecutar(datos):
    op, valor = datos["op"], datos["valor"]
    if op == "whisper":
        audio = io.BytesIO(base64.b64decode(valor)) if datos.get("wav") else valor
        segmentos, _ = whisper(datos["modelo"]).transcribe(audio, language="es", beam_size=1)
        return " ".join(s.text.strip() for s in segmentos).strip()
    if op == "manga":
        return manga()(valor)
    if op == "argos":
        import argostranslate.translate as traductor
        origen, destino, texto = valor.split(maxsplit=2)
        traduccion = traductor.get_translation_from_codes(origen, destino)
        # Separar frases localmente sin que Stanza descargue recursos en cada arranque.
        base = getattr(traduccion, "underlying", None)
        if hasattr(base, "sentencizer"):
            base.sentencizer = segmentador_local()
        return traduccion.translate(texto)
    raise ValueError("Modelo desconocido")


if __name__ == "__main__":
    for linea in sys.stdin:
        try:
            with contextlib.redirect_stdout(sys.stderr):
                respuesta = {"texto": ejecutar(json.loads(linea))}
        except Exception as error:
            print(type(error).__name__, str(error)[:300], file=sys.stderr)
            respuesta = {"error": type(error).__name__}
        print(json.dumps(respuesta), flush=True)
