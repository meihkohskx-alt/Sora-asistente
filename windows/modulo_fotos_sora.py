"""Retratos locales del personaje para el chat privado vinculado."""
from pathlib import Path
import random
import re
import threading
import time

from sora_comun import normalizar, extraer_numero

BASE = Path(__file__).resolve().parent
FILTROS = {
    r"sonri\w*|sonre\w*|feliz|alegre|contenta": {"smile","happy","wide smile","slight smile","laughing"},
    r"riendo|riendo[st]e|risa|carcajadas": {"laughing"},
    r"enojada|molesta|enfadada|furiosa": {"angry","frown"},
    r"triste|melancolica": {"sad"},
    r"seria": {"serious","neutral expression"},
    r"timida|sonrojada": {"shy","blush"},
    r"guinando|guino|guines": {"wink","one eye closed"},
    r"sorprendida": {"surprised"},
    r"leyendo|libro": {"reading","holding book","open book"},
    r"sentada": {"sitting"},
    r"trono": {"throne"},
    r"cuerpo (?:entero|completo)|de pies a cabeza": {"full body"},
    r"primer plano|de cerca|de tu cara|rostro|selfie": {"close-up","portrait"},
    r"de perfil|de lado": {"profile","side view"},
    r"vestido (?:de color )?rojo": {"red dress"},
    r"vestido (?:de color )?blanco": {"white dress"},
    r"vestido (?:de color )?negro": {"black dress","black gothic dress"},
    r"vestido(?! (?:de color )?(?:rojo|negro|blanco))": {"white dress","red dress","black dress","royal dress","black gothic dress","evening gown"},
    r"uniforme|militar": {"navy blue military uniform","black military jacket"},
    r"sudadera": {"black hoodie"},
    r"pelo corto|cabello corto": {"short hair","bob cut"},
    r"trenzas?": {"twin braids","side braid"},
    r"coletas?": {"twintails","high ponytail","low ponytail"},
    r"rosa negra": {"black rose"},
    r"rosa roja": {"red rose"},
}


def galeria():
    raiz = Path.home()/"Escritorio/sora ia/Sora/10_entrenamiento/10_sora"
    for imagen in sorted(raiz.glob("sora_[0-9][0-9][0-9].png")):
        ficha = imagen.with_suffix(".txt")
        if imagen.is_symlink() or ficha.is_symlink() or not ficha.is_file():
            continue
        etiquetas = {t.strip() for t in ficha.read_text(encoding="utf-8").lower().split(",")}
        if {"sora_oc","solo"} <= etiquetas and imagen.is_file() and 0 < imagen.stat().st_size < 10_000_000:
            yield imagen,etiquetas
    carpeta = Path.home()/"Imágenes/Sora"
    if carpeta.is_dir() and not carpeta.is_symlink():
        for imagen in carpeta.iterdir():
            if imagen.suffix.lower() in (".jpg",".png",".jpeg") and not imagen.is_symlink() and imagen.is_file() and not imagen.name.startswith(".") and 0 < imagen.stat().st_size < 10_000_000:
                yield imagen, {normalizar(imagen.stem.replace("_"," "))}


def filtros(texto):
    return [tags for patron,tags in FILTROS.items() if re.search(r"\b(?:"+patron+r")\b",normalizar(texto))]


class Album:
    def __init__(self):
        self.enviar = None
        self.vistas = set()
        self.hasta = 0
        self.estilo = ""
        self.lock = threading.Lock()

    def orden(self,texto):
        frase = normalizar(texto).strip(" ¿?¡!.,")
        if re.search(r"\b(?:discord|drive|kde|camara|webcam|pantalla|no me|no mandes|no envies)\b",frase):
            return None
        foto = re.search(r"\b(?:fotos?|fotografias?|retratos?|imagen(?:es)?|selfies?)\b",frase)
        propia = re.search(r"\b(?:tuy[ao]s?|de ti|de sora|de tu avatar|de tu personaje|tu rostro|tu cara|tus? fotos?|tus? imagenes|tu retrato|selfies?)\b",frase)
        otra = self.hasta > time.monotonic() and re.fullmatch(r"(?:(?:manda|envia|pasa|muestra|enseña|ensena)(?:me)? )?(?:otra|otras|una|otra mas|una mas|dame otra)(?: .{1,72})?",frase)
        if not ((foto and propia) or frase in ("/foto","/selfie") or (otra and (foto or filtros(frase) or frase.endswith(("otra","otra mas","una mas","otra por favor"))))):
            return None
        if re.match(r"^(?:cuantas|donde|por que|como (?:se|puedo)|borra|elimina|edita|cambia)",frase):
            return None
        cantidad = extraer_numero(frase)
        if cantidad is None:
            cantidad = 3 if re.search(r"\b(?:fotos|imagenes|retratos|selfies|varias)\b",frase) else 1
        if not 1 <= cantidad <= 5:
            return "aviso","Pídeme de una a cinco fotos por vez."
        estilo = self.estilo if otra and not filtros(frase) else " ".join(
            m.group(0) for patron in FILTROS if (m:=re.search(r"\b(?:"+patron+r")\b",frase)))
        return "foto_sora",{"cantidad":cantidad,"estilo":estilo[:120]}

    def ejecutar(self,p,hablar):
        if not self.enviar:
            hablar("Necesito el chat privado de Telegram vinculado para enviarte mis fotos.")
            return False
        with self.lock:
            estilo = p.get("estilo","")
            criterios = filtros(estilo)
            fotos = [f for f,tags in galeria() if all(grupo & tags for grupo in criterios)]
            if not fotos and not criterios:
                fotos = [f for f in (BASE/"assets/sora_abierta.png",BASE/"assets/sora_cerrada.png") if f.is_file() and not f.is_symlink()]
            if not fotos:
                hablar("No encontré fotos de Sora con esos detalles. Prueba con otra expresión o ropa.")
                return False
            disponibles = [f for f in fotos if f not in self.vistas]
            if not disponibles:
                if len(fotos)==1 and self.hasta > time.monotonic() and estilo==self.estilo:
                    hablar("Solo tengo esa foto con esos detalles. Pídeme otra para cambiar de estilo.")
                    self.estilo=""
                    return False
                self.vistas.difference_update(fotos)
                disponibles=fotos
            cantidad = int(p.get("cantidad",1))
            elegidas = random.sample(disponibles,min(cantidad,len(disponibles)))
            enviadas = 0
            for foto in elegidas:
                try:
                    self.enviar(foto)
                except Exception as error:
                    print("[Fotos de Sora]",type(error).__name__)
                    hablar(f"Telegram confirmó {enviadas} de {len(elegidas)} fotos. No pude completar el envío.")
                    return False
                self.vistas.add(foto)
                enviadas += 1
            self.estilo = estilo
            self.hasta = time.monotonic()+300
            if enviadas < cantidad:
                hablar(f"Encontré y envié {enviadas} de las {cantidad} fotos que pediste.")
            else:
                hablar("Te envié mi foto por Telegram." if enviadas==1 else f"Te envié {enviadas} fotos por Telegram.")
            return True


def validar(p):
    return (str(p.get("cantidad",1)) in ("1","2","3","4","5") and
            isinstance(p.get("estilo",""),str) and len(p.get("estilo",""))<=120)


def confirmar(p):
    n=int(p.get("cantidad",1))
    detalle = (" ("+p["estilo"]+")") if p.get("estilo") else ""
    return f"¿Te envío {'una foto mía' if n==1 else str(n)+' fotos mías'}{detalle} por tu chat privado de Telegram?"


def ejecutar(p,hablar,ctx):
    album=ctx.get("album_sora")
    if not album or not validar(p):
        hablar("Necesito mi álbum y una cantidad de una a cinco fotos.")
        return False
    return album.ejecutar(p,hablar)


HABILIDADES={"foto_sora":{
    "desc":"Enviar por Telegram una o varias fotos de Sora de su álbum local. Solo retratos del personaje.",
    "params":{"cantidad":"1 a 5 opcional","estilo":"expresión, ropa o pose en español, opcional"},
    "validar":validar,"confirmar":confirmar,"fn":ejecutar,"siempre_visible":True}}
