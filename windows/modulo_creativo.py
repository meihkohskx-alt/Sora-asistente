# -*- coding: utf-8 -*-
"""Creativo: Sora crea imágenes, edita vídeos y crea/convierte documentos (docx, pdf, epub, pptx, xlsx).

HABILIDADES
  imagen_crear          genera imágenes con IA (Pollinations -> Hugging Face -> Gemini, en el orden que se configure)
  imagen_editar         redimensionar, recortar, rotar, filtros, texto, quitar fondo (rembg) y edición con IA (Gemini)
  video_editar          ffmpeg: cortar, unir, extraer/quitar/mezclar audio, convertir, comprimir, redimensionar,
                        velocidad, rotar, gif, fotograma, texto
  documento_crear       el modelo de IA redacta el contenido (JSON) y Sora lo convierte en docx / pdf / epub / pptx / xlsx
  documento_convertir   docx -> pdf, md -> epub, xlsx -> pdf... (LibreOffice y pandoc)
  creativo_diagnostico  dice qué herramientas, librerías y claves tiene o le faltan

PRINCIPIOS
  * NUNCA se sobrescribe un original: todo sale con un nombre nuevo (_2, _3... si ya existe).
  * Lo pesado corre en segundo plano: Sora sigue escuchando y avisa por voz al terminar.
  * Las librerías de Python se instalan solas en el venv de Sora (nunca pip global; PEP 668).

CONFIGURACIÓN (.env junto a sora.py; todo opcional)
    SORA_IMAGEN_PROVEEDORES=pollinations,huggingface,gemini   <- orden de preferencia
    HF_TOKEN=hf_...                                            <- token (gratis) de huggingface.co
    SORA_HF_IMAGEN_URL=...                                     <- por defecto FLUX.1-schnell en el router de HF
    SORA_IMAGEN_GEMINI_MODEL=gemini-2.5-flash-image            <- modelo de imagen de Gemini (cámbielo si lo retiran)
    SORA_POLLINATIONS_URL=https://image.pollinations.ai/prompt/{prompt}
    POLLINATIONS_TOKEN=...                                     <- solo si Pollinations le pide clave
    SORA_VIDEO_NVENC=1                                         <- codificar con la GPU Nvidia (h264_nvenc)
"""
import difflib
import html
import importlib
import importlib.util
import io
import json
import os
import random
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import threading
import time
import traceback
import urllib.parse
import uuid
from xml.sax.saxutils import escape

import requests

from sora_comun import a_int, a_texto, normalizar, entorno_limpio, lanzar, dispatch, ruta
import modulo_cerebro
import modulo_proyectos

try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=ruta(".env"))
except ImportError:
    pass

HOME = os.path.expanduser("~")
PROVEEDORES_IMAGEN = [x.strip().lower() for x in
                      os.getenv("SORA_IMAGEN_PROVEEDORES", "pollinations,huggingface,gemini").split(",") if x.strip()]
GEMINI_IMG = os.getenv("SORA_IMAGEN_GEMINI_MODEL", "gemini-2.5-flash-image")
HF_TOKEN = os.getenv("HF_TOKEN", "")
HF_URL = os.getenv("SORA_HF_IMAGEN_URL",
                   "https://router.huggingface.co/hf-inference/models/black-forest-labs/FLUX.1-schnell")
POLL_URL = os.getenv("SORA_POLLINATIONS_URL", "https://image.pollinations.ai/prompt/{prompt}")
POLL_TOKEN = os.getenv("POLLINATIONS_TOKEN", "")
NVENC = os.getenv("SORA_VIDEO_NVENC", "0") == "1"
RUTA_LLM_DOCS = ["gemini", "mistral", "openrouter", "groq"]     # Groq al final: es el más limitado de cuota

_EXT_VIDEO = (".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".flv", ".gif")
_EXT_AUDIO = (".mp3", ".wav", ".flac", ".m4a", ".ogg", ".opus", ".aac")
_EXT_IMAGEN = (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tiff")
_EXT_DOC = (".docx", ".doc", ".odt", ".rtf", ".txt", ".md", ".html", ".htm", ".pdf", ".epub", ".xlsx", ".xls",
            ".ods", ".csv", ".pptx", ".ppt", ".odp")
_CONOCIDAS = {e.lstrip(".") for e in _EXT_VIDEO + _EXT_AUDIO + _EXT_IMAGEN + _EXT_DOC}
_ULTIMO = {"", "ultimo", "ultima", "el ultimo", "la ultima", "reciente", "el reciente", "la reciente", "el mas reciente",
           "la mas reciente", "ese", "este", "esa", "esta", "el video", "la imagen", "el archivo", "el documento"}

_sem = threading.Semaphore(2)          # como mucho dos trabajos pesados a la vez (la laptop tiene 16 GB)
_lock_pip = threading.Lock()


# ==========================================
# UTILIDADES
# ==========================================
def _voz(t):
    return str(t).replace("_", " ")


def _slug(txt, defecto="sora"):
    s = re.sub(r"[^a-z0-9]+", "_", normalizar(txt)).strip("_")
    return s[:40].strip("_") or defecto


def _mb(path):
    try:
        return os.path.getsize(path) / 1048576
    except OSError:
        return 0.0


def _segundo_plano(nombre, fn, hablar, esperar=False):
    """Ejecuta `fn` en un hilo (con tope de trabajos simultáneos) y avisa si revienta."""
    def correr():
        with _sem:
            try:
                return fn()
            except Exception:
                traceback.print_exc()
                hablar(f"Tuve un problema con {nombre}, señor. Dejé el detalle en la consola.")
                return False
    if esperar:
        return correr()
    threading.Thread(target=correr, daemon=True, name=f"sora-creativo-{_slug(nombre)}").start()


def _importar(modulo, pip, hablar):
    """Importa una librería; si falta y Sora corre en un venv, la instala ahí. None si no se pudo."""
    try:
        return importlib.import_module(modulo)
    except ImportError:
        pass
    if sys.prefix == getattr(sys, "base_prefix", sys.prefix):
        hablar(f"Señor, me falta la librería {pip}. Instálela en el entorno de Sora con: pip install {pip}")
        return None
    with _lock_pip:
        try:
            return importlib.import_module(modulo)          # otro hilo pudo instalarla mientras esperaba
        except ImportError:
            pass
        hablar(f"Instalando {pip} en mi entorno, señor. Un momento.")
        try:
            r = subprocess.run([sys.executable, "-m", "pip", "install", pip], capture_output=True, text=True,
                               timeout=900, env=entorno_limpio(), stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            print(f"[Creativo] pip falló: {e}")
            hablar(f"No pude instalar {pip}, señor.")
            return None
        if r.returncode != 0:
            print(f"[Creativo] pip install {pip}:\n{(r.stdout + r.stderr)[-800:]}")
            hablar(f"No pude instalar {pip}, señor. El detalle quedó en la consola.")
            return None
        importlib.invalidate_caches()
        try:
            return importlib.import_module(modulo)
        except ImportError:
            hablar(f"Instalé {pip} pero no logro cargarlo, señor. Reinicie mi programa.")
            return None


def _accion(texto, canon, sinonimos):
    t = normalizar(texto)
    if t.replace(" ", "_") in canon:
        return t.replace(" ", "_")
    for nombre, claves in sinonimos.items():
        if any(c in t for c in claves):
            return nombre
    return None


def _a_segundos(v, defecto=None):
    """'90', '1:30', '1:02:03', '2 minutos 10 segundos' -> segundos (float)."""
    if v is None or (isinstance(v, str) and not v.strip()):
        return defecto
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    t = normalizar(v).replace(",", ".")
    m = re.fullmatch(r"(?:(\d+):)?(\d+):(\d+(?:\.\d+)?)", t)
    if m:
        return int(m.group(1) or 0) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    total, hallado = 0.0, False
    for num, unidad in re.findall(r"(\d+(?:\.\d+)?)\s*(horas?|h|minutos?|min|segundos?|seg|s)?\b", t):
        hallado = True
        mult = 3600 if unidad.startswith("h") else 60 if unidad.startswith("m") else 1
        total += float(num) * mult
    return total if hallado else defecto


def _t(x):
    return str(round(float(x), 3))


def _numero(v, defecto=None):
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    t = normalizar(v)
    for palabra, valor in (("doble", 2.0), ("triple", 3.0), ("mitad", 0.5)):
        if palabra in t:
            return valor
    m = re.search(r"\d+(?:[.,]\d+)?", t)
    return float(m.group(0).replace(",", ".")) if m else defecto


def _extraer_json(texto):
    t = re.sub(r"```(?:json)?", "", texto or "").strip()
    i = t.find("{")
    if i < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(t[i:])
        return obj if isinstance(obj, dict) else None
    except ValueError:
        return None


def _fuente_ttf(negrita=True):
    """Ruta de una fuente TrueType del sistema (fc-match, o DejaVu si no hay fontconfig)."""
    if shutil.which("fc-match"):
        try:
            r = subprocess.run(["fc-match", "-f", "%{file}", "sans:bold" if negrita else "sans"],
                               capture_output=True, text=True, timeout=5)
            if r.returncode == 0 and os.path.isfile(r.stdout.strip()):
                return r.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    for c in ("C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf", "/usr/share/fonts/TTF/DejaVuSans.ttf",
              "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf", "/usr/share/fonts/noto/NotoSans-Bold.ttf"):
        if os.path.isfile(c):
            return c
    return None


# ==========================================
# DÓNDE GUARDAR Y DÓNDE BUSCAR
# ==========================================
_CARPETAS = {"imagen": "PICTURES", "video": "VIDEOS", "documento": "DOCUMENTS"}


def _unico(path):
    base, ext = os.path.splitext(path)
    cand, n = path, 2
    while os.path.exists(cand):
        cand = f"{base}_{n}{ext}"
        n += 1
    return cand


def _destino(tipo, nombre, ext, p, sugerencia="", junto_a=None):
    """(ruta_nueva, error_hablado). Respeta el proyecto / carpeta actual; si no, ~/Imágenes|Vídeos|Documentos/Sora
    (o, con junto_a, la carpeta del archivo original)."""
    nombre = a_texto(nombre) or _slug(sugerencia)
    nombre = re.sub(r"[\x00-\x1f/\\]", "", nombre).strip()
    nombre = re.sub(r"\s+", "_", nombre)
    base_n, e = os.path.splitext(nombre)
    if e.lstrip(".").lower() in _CONOCIDAS:
        nombre = base_n
    nombre = (nombre or "sora") + "." + ext
    ubic, carp = a_texto(p.get("ubicacion")), a_texto(p.get("carpeta"))
    if modulo_proyectos.directorio_actual() or ubic or carp:
        destino, err = modulo_proyectos.preparar_archivo(nombre, carp, ubic)
        if err:
            return None, err
    elif junto_a:
        destino = os.path.join(os.path.dirname(os.path.abspath(junto_a)), nombre)
    else:
        base = modulo_proyectos._xdg_dir(_CARPETAS[tipo]) or HOME
        destino = os.path.join(base, "Sora", nombre)
    destino = _unico(destino)
    try:
        os.makedirs(os.path.dirname(destino), exist_ok=True)
    except OSError:
        return None, "No pude crear la carpeta de salida, señor. Revise los permisos."
    return destino, None


def _lugar(path):
    return modulo_proyectos._lugar(os.path.dirname(path))


def _zonas():
    zonas = []
    d = modulo_proyectos.directorio_actual()
    if d:
        zonas.append((d, 3))
    for k in ("VIDEOS", "PICTURES", "DOWNLOAD", "DOCUMENTS", "DESKTOP", "MUSIC"):
        x = modulo_proyectos._xdg_dir(k)
        if x:
            zonas.append((x, 3))
    zonas.append((HOME, 1))
    return zonas


def _recorrer(raiz, prof_max, exts):
    cola, vistos = [(raiz, 0)], 0
    while cola:
        d, prof = cola.pop(0)
        try:
            entradas = list(os.scandir(d))
        except OSError:
            continue
        for e in entradas:
            if e.name.startswith("."):
                continue
            vistos += 1
            if vistos > 25000:
                return
            try:
                if e.is_dir(follow_symlinks=False):
                    if prof + 1 < prof_max and e.name not in modulo_proyectos._IGNORAR and e.name != "Sora_respaldos":
                        cola.append((e.path, prof + 1))
                elif e.name.lower().endswith(exts):
                    yield e.path
            except OSError:
                continue


def _clave(nombre):
    n = normalizar(nombre)
    for ext in sorted(_CONOCIDAS, key=len, reverse=True):
        if n.endswith("." + ext) or n.endswith(" " + ext):
            n = n[:-(len(ext) + 1)]
            break
    return re.sub(r"[\s_\-.]+", " ", n).strip()


def _mt(path):
    try:
        return os.path.getmtime(path)
    except OSError:
        return 0.0


def _buscar_medio(nombre, exts, ubicacion=""):
    """(ruta, error_hablado). Busca por nombre aproximado en el proyecto, Vídeos, Imágenes, Descargas, Documentos..."""
    nombre = a_texto(nombre)
    if nombre.startswith(("~", "/")):
        r = os.path.expanduser(nombre)
        return (r, None) if os.path.isfile(r) else (None, f"No encontré {nombre}, señor.")
    zonas = _zonas()
    if a_texto(ubicacion):
        base = modulo_proyectos.resolver_ubicacion(ubicacion)
        if base:
            zonas = [(base, 3)]
    candidatos = set()
    for raiz, prof in zonas:
        for f in _recorrer(raiz, prof, exts):
            candidatos.add(os.path.realpath(f))
    if not candidatos:
        return None, "No encontré archivos de ese tipo en sus carpetas, señor. Dígame dónde están."
    por_fecha = sorted(candidatos, key=_mt, reverse=True)
    if normalizar(nombre) in _ULTIMO:
        return por_fecha[0], None
    q = _clave(nombre)
    tokens = q.split()
    mejor, mejor_p = None, 0.0
    for c in por_fecha:                                  # el más reciente gana los empates
        stem = _clave(os.path.basename(c))
        if stem == q:
            pt = 4.0
        elif q and q in stem:
            pt = 3.0
        elif tokens and all(t in stem for t in tokens):
            pt = 2.5
        else:
            r = difflib.SequenceMatcher(None, q, stem).ratio()
            pt = 2.0 if r >= 0.82 else 0.0
        if pt > mejor_p:
            mejor, mejor_p = c, pt
    if mejor:
        return mejor, None
    return None, f"No encontré ningún archivo llamado {_voz(nombre)}, señor. Dígame su nombre completo o dónde está."


def _abrir(path, visor=False):
    """Abre el archivo en su visor (visor=True) o el gestor de archivos con el archivo seleccionado."""
    if visor:
        dispatch("workspace", "empty")
        time.sleep(0.35)
        lanzar(["xdg-open", path])
    else:
        modulo_proyectos.abrir_en_gestor(path)


# ==========================================
# IMÁGENES: GENERAR
# ==========================================
def _tamano(formato):
    t = normalizar(a_texto(formato))
    m = re.search(r"(\d{3,4})\s*x\s*(\d{3,4})", t)
    if m:
        w, h = int(m.group(1)), int(m.group(2))
        return max(256, min(w, 2048)), max(256, min(h, 2048))
    if re.search(r"horizontal|panoram|16:9|paisaje|wallpaper|fondo|banner", t):
        return 1344, 768
    if re.search(r"vertical|retrato|9:16|celular|movil|portada|poster", t):
        return 768, 1344
    return 1024, 1024


def _prompt_en_ingles(desc, estilo):
    sistema = ("Convierte la petición en un prompt para un generador de imágenes, en INGLÉS, en una sola línea de "
               "máximo 60 palabras: sujeto, escena, iluminación, estilo y composición. Sin comillas ni explicaciones. "
               "Respeta la intención original y no añadas texto escrito dentro de la imagen salvo que se pida.")
    r = modulo_cerebro.consultar(sistema, f"Petición: {desc}\nEstilo: {estilo or 'el que mejor encaje'}",
                                 ruta=["groq", "mistral", "gemini", "openrouter"], max_tokens=200,
                                 usar_historial=False, timeout=12)
    r = (r or "").strip().strip('"')
    return r if len(r) > 10 else (desc + (f", {estilo}" if estilo else ""))


def _img_pollinations(prompt, w, h, seed):
    url = POLL_URL.format(prompt=urllib.parse.quote(prompt, safe=""))
    headers = {"Authorization": f"Bearer {POLL_TOKEN}"} if POLL_TOKEN else {}
    r = requests.get(url, params={"width": w, "height": h, "seed": seed, "model": "flux", "nologo": "true"},
                     headers=headers, timeout=(5, 150))
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image"):
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:120]}")
    return r.content


def _img_huggingface(prompt, w, h, seed):
    r = requests.post(HF_URL, headers={"Authorization": f"Bearer {HF_TOKEN}"},
                      json={"inputs": prompt, "parameters": {"width": w, "height": h, "seed": seed}},
                      timeout=(5, 150))
    if r.status_code != 200 or not r.headers.get("content-type", "").startswith("image"):
        raise RuntimeError(f"HTTP {r.status_code}: {r.text[:120]}")
    return r.content


def _partes_imagen(respuesta):
    for cand in getattr(respuesta, "candidates", None) or []:
        for parte in getattr(getattr(cand, "content", None), "parts", None) or []:
            inline = getattr(parte, "inline_data", None)
            if inline and getattr(inline, "data", None):
                return inline.data
    return None


def _img_gemini(cliente, contenido):
    from google.genai import types
    r = cliente.models.generate_content(model=GEMINI_IMG, contents=contenido,
                                        config=types.GenerateContentConfig(response_modalities=["TEXT", "IMAGE"]))
    datos = _partes_imagen(r)
    if not datos:
        raise RuntimeError("Gemini no devolvió ninguna imagen")
    return datos


def _generar_bytes(prompt, w, h, seed, cliente, primero=""):
    """(bytes, proveedor) probando los proveedores configurados. (None, None) si todos fallan."""
    orden = list(PROVEEDORES_IMAGEN)
    p1 = normalizar(primero)
    if p1 in ("pollinations", "huggingface", "gemini"):
        orden = [p1] + [x for x in orden if x != p1]
    for prov in orden:
        try:
            if prov == "pollinations":
                datos = _img_pollinations(prompt, w, h, seed)
            elif prov == "huggingface":
                if not HF_TOKEN:
                    continue
                datos = _img_huggingface(prompt, w, h, seed)
            elif prov == "gemini":
                if not cliente:
                    continue
                aspecto = "horizontal 16:9" if w > h else "vertical 9:16" if h > w else "cuadrada 1:1"
                datos = _img_gemini(cliente, f"Genera una imagen {aspecto}: {prompt}")
            else:
                continue
            print(f" -> [{prov.upper()}] imagen generada ({len(datos) // 1024} KB).")
            return datos, prov
        except Exception as e:
            print(f"     [X] Fallo en [{prov.upper()}] (imagen): {str(e)[:160]}")
    return None, None


def _guardar_imagen(datos, destino):
    from PIL import Image
    with Image.open(io.BytesIO(datos)) as im:
        im.load()
        if destino.lower().endswith((".jpg", ".jpeg")):
            im.convert("RGB").save(destino, quality=93)
        else:
            im.save(destino)


def _imagen_crear(p, hablar, ctx):
    desc = a_texto(p.get("descripcion"))
    if not desc:
        hablar("¿Qué imagen desea que cree, señor?")
        return False
    cantidad = max(1, min(a_int(p.get("cantidad"), 1), 4))
    w, h = _tamano(p.get("formato"))
    estilo = a_texto(p.get("estilo"))
    nombre = a_texto(p.get("archivo"))
    ext = "jpg" if "jpg" in normalizar(nombre) or "jpeg" in normalizar(nombre) else "png"
    _, err = _destino("imagen", nombre, ext, p, desc)
    if err:
        hablar(err)
        return False
    cliente = ctx.get("gemini_client")
    hablar("Creando la imagen, señor. Puede tardar unos segundos; le aviso al terminar." if cantidad == 1
           else f"Creando {cantidad} imágenes, señor. Le aviso al terminar.")

    def trabajo():
        prompt = _prompt_en_ingles(desc, estilo)
        if ctx.get("mostrar"):
            ctx["mostrar"](f"Prompt de imagen: {prompt}")
        guardadas, prov = [], None
        for i in range(cantidad):
            datos, prov = _generar_bytes(prompt, w, h, random.randint(1, 10 ** 6), cliente, p.get("proveedor"))
            if not datos:
                break
            destino, e = _destino("imagen", nombre, ext, p, desc)
            if e:
                hablar(e)
                return False
            try:
                _guardar_imagen(datos, destino)
            except Exception as ex:
                print(f"[Creativo] La imagen recibida no es válida: {ex}")
                break
            guardadas.append(destino)
        if not guardadas:
            hablar("No logré generar la imagen, señor: ningún proveedor respondió. Revise su conexión; con "
                   "'diagnóstico creativo' le digo qué falta.")
            return False
        if ctx.get("resultado_archivo"):
            for ruta in guardadas:
                ctx["resultado_archivo"](ruta)
            return len(guardadas) == cantidad
        d = guardadas[0]
        if len(guardadas) == 1:
            hablar(f"Lista su imagen, señor. Quedó en {_lugar(d)} como {_voz(os.path.basename(d))}.")
        else:
            hablar(f"Listas {len(guardadas)} imágenes, señor, en {_lugar(d)}.")
        _abrir(d, visor=len(guardadas) == 1)
        if len(guardadas) > 1:
            _abrir(d)

        return len(guardadas) == cantidad and all(os.path.isfile(r) for r in guardadas)

    return _segundo_plano("la creación de la imagen", trabajo, hablar, esperar=ctx.get("en_tarea", False))


# ==========================================
# IMÁGENES: EDITAR
# ==========================================
_CANON_IMG = {"redimensionar", "recortar", "rotar", "voltear", "blanco_negro", "brillo", "contraste", "desenfocar",
              "nitidez", "convertir", "comprimir", "texto", "quitar_fondo", "ia"}
_SIN_IMG = {
    "quitar_fondo": ("quitar fondo", "quita el fondo", "sin fondo", "borra el fondo", "elimina el fondo", "recorta el fondo"),
    "redimensionar": ("redimension", "tamano", "agranda", "reduce", "achica", "escala"),
    "recortar": ("recort", "crop"), "rotar": ("rot", "gira"), "voltear": ("volte", "espej"),
    "blanco_negro": ("blanco y negro", "grises", "gris", "monocrom"),
    "brillo": ("brillo", "oscurec", "aclara"), "contraste": ("contraste",),
    "desenfocar": ("desenfo", "blur", "difumin"), "nitidez": ("nitid", "enfoc"),
    "convertir": ("convert", "formato", "pasa a", "pasar a"), "comprimir": ("comprim", "peso", "liger"),
    "texto": ("texto", "escrib", "leyenda", "titulo"),
    "ia": ("ia", "retoc", "cambia", "transform", "estilo", "modifica", "agrega", "anade", "pon "),
}
_COLORES = {"blanco": "white", "negro": "black", "rojo": "red", "amarillo": "yellow", "azul": "blue", "verde": "green",
            "naranja": "orange", "rosa": "pink", "morado": "purple", "gris": "gray"}


def _editar_pil(accion, origen, destino, p):
    """Aplica una edición local con Pillow. Devuelve la frase hablada."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
    with Image.open(origen) as im:
        im.load()
        img = ImageOps.exif_transpose(im) or im
    ancho, alto = img.size
    valor = _numero(p.get("valor"), None)
    frase = ""
    if accion == "redimensionar":
        pct = _numero(p.get("porcentaje"), None)
        w, h = a_int(p.get("ancho")), a_int(p.get("alto"))
        if pct:
            w, h = int(ancho * pct / 100), int(alto * pct / 100)
        elif w and not h:
            h = int(alto * w / ancho)
        elif h and not w:
            w = int(ancho * h / alto)
        if not w or not h:
            raise ValueError("Dígame el nuevo ancho, alto o porcentaje")
        img = img.resize((max(1, w), max(1, h)), Image.Resampling.LANCZOS)
        frase = f"la dejé en {w} por {h} píxeles"
    elif accion == "recortar":
        m = re.fullmatch(r"\s*(\d+)\s*[:x/]\s*(\d+)\s*", a_texto(p.get("relacion")))
        if not m:
            raise ValueError("Dígame la proporción del recorte, por ejemplo 1:1 o 16:9")
        rw, rh = int(m.group(1)), int(m.group(2))
        nw = min(ancho, int(alto * rw / rh))
        nh = min(alto, int(ancho * rh / rw))
        x, y = (ancho - nw) // 2, (alto - nh) // 2
        img = img.crop((x, y, x + nw, y + nh))
        frase = f"la recorté a proporción {rw} a {rh}"
    elif accion == "rotar":
        ang = _numero(p.get("angulo") or p.get("valor"), 90.0)
        img = img.rotate(-ang, expand=True)
        frase = f"la giré {int(ang)} grados"
    elif accion == "voltear":
        vertical = "vert" in normalizar(a_texto(p.get("direccion")))
        img = ImageOps.flip(img) if vertical else ImageOps.mirror(img)
        frase = "la volteé " + ("verticalmente" if vertical else "horizontalmente")
    elif accion == "blanco_negro":
        img = ImageOps.grayscale(img)
        frase = "la pasé a blanco y negro"
    elif accion in ("brillo", "contraste", "nitidez"):
        f = valor if valor else 1.3
        clase = {"brillo": ImageEnhance.Brightness, "contraste": ImageEnhance.Contrast,
                 "nitidez": ImageEnhance.Sharpness}[accion]
        img = clase(img.convert("RGB")).enhance(max(0.1, min(f, 4.0)))
        frase = f"ajusté el {accion} a {f}"
    elif accion == "desenfocar":
        img = img.filter(ImageFilter.GaussianBlur(valor if valor else 4))
        frase = "la desenfoqué"
    elif accion == "texto":
        texto = a_texto(p.get("texto"))
        if not texto:
            raise ValueError("Dígame qué texto desea escribir sobre la imagen")
        img = img.convert("RGBA")
        dib = ImageDraw.Draw(img)
        tam, ruta_f = max(16, alto // 12), _fuente_ttf()

        def fuente(s):
            try:
                return ImageFont.truetype(ruta_f, s) if ruta_f else ImageFont.load_default(size=s)
            except (OSError, TypeError):
                return ImageFont.load_default()
        fnt = fuente(tam)
        while tam > 12 and dib.textlength(texto, font=fnt) > ancho * 0.9:
            tam -= 2
            fnt = fuente(tam)
        color = _COLORES.get(normalizar(a_texto(p.get("color"))), "white")
        pos = normalizar(a_texto(p.get("posicion")))
        y = (0.12 if "arriba" in pos else 0.5 if "centro" in pos else 0.88) * alto
        dib.text((ancho / 2, y), texto, font=fnt, fill=color, anchor="mm", stroke_width=max(2, tam // 14),
                 stroke_fill="white" if color == "black" else "black")
        frase = "le escribí el texto"
    elif accion == "convertir":
        frase = "la convertí de formato"
    elif accion == "comprimir":
        frase = "la comprimí"
    if destino.lower().endswith((".jpg", ".jpeg")):
        img.convert("RGB").save(destino, quality=a_int(p.get("calidad"), 85) if accion == "comprimir" else 93)
    elif destino.lower().endswith(".webp"):
        img.save(destino, quality=a_int(p.get("calidad"), 85))
    else:
        img.save(destino)
    return frase


def _imagen_editar(p, hablar, ctx):
    accion = _accion(p.get("accion"), _CANON_IMG, _SIN_IMG)
    if not accion:
        hablar("¿Qué desea hacerle a la imagen, señor? Puedo redimensionar, recortar, rotar, voltear, ajustar brillo, "
               "poner texto, quitar el fondo o modificarla con IA.")
        return
    origen, err = _buscar_medio(p.get("archivo"), _EXT_IMAGEN, p.get("ubicacion"))
    if err:
        hablar(err)
        return
    stem = os.path.splitext(os.path.basename(origen))[0]
    ext = os.path.splitext(origen)[1].lstrip(".").lower().replace("jpeg", "jpg") or "png"
    if accion in ("convertir", "comprimir"):
        f = normalizar(a_texto(p.get("formato"))).lstrip(".").replace("jpeg", "jpg")
        ext = f if f in ("png", "jpg", "webp", "bmp") else ("jpg" if accion == "comprimir" else "png")
    if accion in ("quitar_fondo", "ia"):
        ext = "png"
    destino, err = _destino("imagen", p.get("salida"), ext, p, f"{stem}_{accion}", junto_a=origen)
    if err:
        hablar(err)
        return
    nombre = _voz(os.path.basename(origen))

    def listo(frase):
        hablar(f"Listo, señor. A {nombre} {frase}. Quedó como {_voz(os.path.basename(destino))} en {_lugar(destino)}; "
               "el original sigue intacto.")
        _abrir(destino, visor=True)

    if accion == "quitar_fondo":
        if not shutil.which("rembg"):
            hablar("Para quitar fondos necesito rembg, señor. Instálelo con: uv tool install \"rembg[cpu,cli]\". "
                   "La primera vez descarga su modelo.")
            return
        hablar("Quitando el fondo, señor. Le aviso al terminar.")

        def trabajo():
            r = subprocess.run(["rembg", "i", origen, destino], capture_output=True, text=True, timeout=600,
                               env=entorno_limpio(), stdin=subprocess.DEVNULL)
            if r.returncode != 0 or not os.path.isfile(destino):
                print(f"[Creativo] rembg: {(r.stdout + r.stderr)[-500:]}")
                hablar("No pude quitar el fondo, señor. El detalle quedó en la consola.")
                return
            listo("le quité el fondo")
        _segundo_plano("quitar el fondo", trabajo, hablar)
        return

    if accion == "ia":
        cliente = ctx.get("gemini_client")
        instruccion = a_texto(p.get("instruccion") or p.get("texto"))
        if not cliente:
            hablar("Para editar con IA necesito la conexión con Gemini, señor. Revise su GEMINI_API_KEY.")
            return
        if not instruccion:
            hablar("¿Qué cambio desea que le haga a la imagen, señor?")
            return
        hablar("Retocando la imagen con IA, señor. Le aviso al terminar.")

        def trabajo():
            from PIL import Image
            with Image.open(origen) as im:
                im = im.convert("RGB")
                im.thumbnail((1600, 1600))
                try:
                    datos = _img_gemini(cliente, [instruccion, im])
                except Exception as e:
                    print(f"[Creativo] Gemini (edición): {e}")
                    hablar("Gemini no pudo editar la imagen, señor. Puede que su modelo de imagen no esté disponible "
                           "en su cuenta; revise SORA_IMAGEN_GEMINI_MODEL.")
                    return
            _guardar_imagen(datos, destino)
            listo("la retoqué con IA")
        _segundo_plano("la edición con IA", trabajo, hablar)
        return

    try:
        listo(_editar_pil(accion, origen, destino, p))
    except ValueError as e:
        hablar(f"{e}, señor.")
    except Exception as e:
        print(f"[Creativo] Edición de imagen: {e}")
        traceback.print_exc()
        hablar("No pude editar la imagen, señor. El detalle quedó en la consola.")


# ==========================================
# VÍDEO (ffmpeg)
# ==========================================
_FORMATOS_VIDEO = {"mp4", "mkv", "webm", "mov", "avi"}
_FORMATOS_AUDIO = {"mp3", "wav", "flac", "m4a", "ogg", "opus"}
_CANON_VID = {"cortar", "unir", "extraer_audio", "quitar_audio", "mezclar_audio", "convertir", "comprimir",
              "redimensionar", "velocidad", "rotar", "gif", "fotograma", "texto"}
_SIN_VID = {
    "extraer_audio": ("extraer audio", "extrae el audio", "extrae audio", "saca el audio", "sacar audio", "a mp3"),
    "quitar_audio": ("quitar audio", "quita el audio", "sin audio", "silenciar", "mutea"),
    "mezclar_audio": ("mezcl", "musica de fondo", "agrega audio", "anade audio", "pon musica", "poner musica"),
    "cortar": ("cort", "recort", "trim"), "unir": ("unir", "une ", "junta", "concaten", "fusion"),
    "comprimir": ("comprim", "pesa menos", "liger", "reducir peso"),
    "redimensionar": ("redimension", "resolucion", "escala", "720", "1080", "480"),
    "velocidad": ("veloc", "acelera", "ralenti", "camara lenta", "rapido", "lento"),
    "rotar": ("rot", "gira", "volte", "espej"), "gif": ("gif",), "fotograma": ("fotograma", "frame", "captura"),
    "texto": ("texto", "titulo", "leyenda", "escribe"), "convertir": ("convert", "formato", "pasa a", "pasar a"),
}


def _cv(crf=23):
    if NVENC and shutil.which("nvidia-smi"):
        return ["-c:v", "h264_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", str(crf), "-b:v", "0", "-pix_fmt", "yuv420p"]
    return ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf), "-pix_fmt", "yuv420p"]


def _codecs(ext, crf=23):
    if ext == "webm":
        return ["-c:v", "libvpx-vp9", "-crf", str(crf + 8), "-b:v", "0", "-c:a", "libopus", "-b:a", "128k"]
    extra = ["-movflags", "+faststart"] if ext in ("mp4", "mov") else []
    return _cv(crf) + ["-c:a", "aac", "-b:a", "160k"] + extra


def _probe(path):
    base = {"audio": True, "video": True, "w": None, "h": None, "dur": None}
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                            "-of", "json", path], capture_output=True, text=True, timeout=30)
        d = json.loads(r.stdout)
    except (OSError, subprocess.SubprocessError, ValueError):
        return base
    st = d.get("streams") or []
    vs = [s for s in st if s.get("codec_type") == "video"]
    base["audio"] = any(s.get("codec_type") == "audio" for s in st)
    base["video"] = bool(vs)
    if vs:
        base["w"], base["h"] = vs[0].get("width"), vs[0].get("height")
    try:
        base["dur"] = float((d.get("format") or {}).get("duration") or 0) or None
    except ValueError:
        base["dur"] = None
    return base


def _ext_v(p, defecto="mp4"):
    f = normalizar(a_texto(p.get("formato"))).lstrip(".")
    return f if f in _FORMATOS_VIDEO else defecto


def _atempo(f):
    cadena = []
    while f > 2.0:
        cadena.append("atempo=2.0")
        f /= 2.0
    while f < 0.5:
        cadena.append("atempo=0.5")
        f /= 0.5
    cadena.append(f"atempo={round(f, 4)}")
    return ",".join(cadena)


def _plan_video(accion, fuentes, probes, p):
    """-> (argumentos_de_ffmpeg, extension_de_salida, frase, archivos_temporales). ValueError si falta algo."""
    src, pr = fuentes[0], probes[0]
    temporales = []
    if accion == "cortar":
        ini = _a_segundos(p.get("inicio"), 0.0)
        fin, dur = _a_segundos(p.get("fin")), _a_segundos(p.get("duracion"))
        if dur is None and fin is not None:
            dur = fin - ini
        if dur is not None and dur <= 0:
            raise ValueError("El tiempo final debe ser mayor que el inicial")
        if pr["dur"] and ini >= pr["dur"]:
            raise ValueError(f"El video dura solo {int(pr['dur'])} segundos")
        ext = _ext_v(p)
        return (["-ss", _t(ini), "-i", src] + (["-t", _t(dur)] if dur else []) + _codecs(ext), ext,
                f"lo corté desde el segundo {int(ini)}" + (f" durante {int(dur)} segundos" if dur else " hasta el final"),
                temporales)
    if accion == "unir":
        con_audio = all(x["audio"] for x in probes)
        W = (probes[0]["w"] or 1280) // 2 * 2
        H = (probes[0]["h"] or 720) // 2 * 2
        partes, entrada = [], ""
        for i in range(len(fuentes)):
            partes.append(f"[{i}:v]scale={W}:{H}:force_original_aspect_ratio=decrease,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2,"
                          f"setsar=1,fps=30,format=yuv420p[v{i}]")
            if con_audio:
                partes.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=stereo[a{i}]")
            entrada += f"[v{i}]" + (f"[a{i}]" if con_audio else "")
        partes.append(f"{entrada}concat=n={len(fuentes)}:v=1:a={1 if con_audio else 0}[v]" + ("[a]" if con_audio else ""))
        ext = _ext_v(p)
        args = []
        for f in fuentes:
            args += ["-i", f]
        args += ["-filter_complex", ";".join(partes), "-map", "[v]"] + (["-map", "[a]"] if con_audio else [])
        args += _codecs(ext) if con_audio else _cv() + ["-an"]
        return args, ext, f"uní {len(fuentes)} videos" + ("" if con_audio else " (alguno no tenía audio, así que quedó sin sonido)"), temporales
    if accion == "extraer_audio":
        if not pr["audio"]:
            raise ValueError("Ese video no tiene audio")
        f = normalizar(a_texto(p.get("formato"))).lstrip(".")
        f = f if f in _FORMATOS_AUDIO else "mp3"
        c = {"mp3": ["-c:a", "libmp3lame", "-q:a", "2"], "wav": ["-c:a", "pcm_s16le"], "flac": ["-c:a", "flac"],
             "m4a": ["-c:a", "aac", "-b:a", "192k"], "ogg": ["-c:a", "libvorbis", "-q:a", "5"],
             "opus": ["-c:a", "libopus", "-b:a", "128k"]}[f]
        return ["-i", src, "-vn"] + c, f, f"extraje el audio en {f}", temporales
    if accion == "quitar_audio":
        ext = os.path.splitext(src)[1].lstrip(".").lower()
        ext = ext if ext in ("mp4", "mkv", "webm", "mov") else "mp4"
        return ["-i", src, "-c:v", "copy", "-an"], ext, "le quité el audio", temporales
    if accion == "mezclar_audio":
        audio = fuentes[1]
        vol = max(0.0, min(_numero(p.get("volumen"), 0.3) or 0.3, 2.0))
        base = ["-i", src, "-stream_loop", "-1", "-i", audio]
        if pr["audio"]:
            args = base + ["-filter_complex", f"[1:a]volume={vol}[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
                           "-map", "0:v", "-map", "[a]"]
        else:
            args = base + ["-filter_complex", f"[1:a]volume={vol}[a]", "-map", "0:v", "-map", "[a]"]
        return args + ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest"], "mp4", "le agregué la música de fondo", temporales
    if accion == "convertir":
        f = normalizar(a_texto(p.get("formato"))).lstrip(".")
        if f == "gif":
            return _plan_video("gif", fuentes, probes, p)
        if f in _FORMATOS_AUDIO:
            return _plan_video("extraer_audio", fuentes, probes, p)
        if f not in _FORMATOS_VIDEO:
            raise ValueError("Dígame a qué formato lo convierto: mp4, mkv, webm, mov, avi, gif o mp3")
        return ["-i", src] + _codecs(f), f, f"lo convertí a {f}", temporales
    if accion == "comprimir":
        crf = {"baja": 32, "media": 28, "alta": 24}.get(normalizar(a_texto(p.get("calidad"))), 28)
        return ["-i", src] + _codecs("mp4", crf), "mp4", "lo comprimí", temporales
    if accion == "redimensionar":
        r = normalizar(a_texto(p.get("resolucion")))
        m = re.search(r"(\d{3,4})\s*x\s*(\d{3,4})", r)
        if m:
            vf = f"scale={int(m.group(1)) // 2 * 2}:{int(m.group(2)) // 2 * 2}"
        elif re.search(r"(\d{3,4})\s*p", r):
            vf = f"scale=-2:{int(re.search(r'(\d{3,4})\s*p', r).group(1)) // 2 * 2}"
        elif "%" in r or "por ciento" in r:
            vf = f"scale=trunc(iw*{(_numero(r, 50) or 50) / 100}/2)*2:-2"
        else:
            raise ValueError("Dígame la resolución, por ejemplo 720p, 1280x720 o 50 por ciento")
        ext = _ext_v(p)
        return ["-i", src, "-vf", vf] + _codecs(ext), ext, f"lo redimensioné a {r}", temporales
    if accion == "velocidad":
        f = _numero(p.get("velocidad"), None)
        if not f or not (0.25 <= f <= 4):
            raise ValueError("Dígame la velocidad, entre 0.25 y 4; por ejemplo 2 para el doble")
        args = ["-i", src, "-vf", f"setpts=PTS/{f}"]
        if pr["audio"]:
            args += ["-af", _atempo(f)]
        ext = _ext_v(p)
        return args + _codecs(ext), ext, f"cambié su velocidad a {f} veces", temporales
    if accion == "rotar":
        n = normalizar(a_texto(p.get("angulo")) + " " + a_texto(p.get("direccion")))
        if "180" in n:
            vf, d = "transpose=1,transpose=1", "180 grados"
        elif "270" in n or "izq" in n or "-90" in n:
            vf, d = "transpose=2", "90 grados a la izquierda"
        elif "vert" in n:
            vf, d = "vflip", "volteado verticalmente"
        elif "horiz" in n or "espejo" in n:
            vf, d = "hflip", "volteado horizontalmente"
        else:
            vf, d = "transpose=1", "90 grados a la derecha"
        ext = _ext_v(p)
        return ["-i", src, "-vf", vf] + _codecs(ext), ext, f"lo giré {d}", temporales
    if accion == "gif":
        ini = _a_segundos(p.get("inicio"), 0.0)
        dur = max(1.0, min(_a_segundos(p.get("duracion"), 8.0), 20.0))
        vf = "fps=12,scale=480:-1:flags=lanczos,split[s0][s1];[s0]palettegen[p];[s1][p]paletteuse"
        return ["-ss", _t(ini), "-i", src, "-t", _t(dur), "-vf", vf, "-loop", "0"], "gif", "lo convertí en un gif", temporales
    if accion == "fotograma":
        t = _a_segundos(p.get("inicio") or p.get("tiempo"), 1.0)
        return ["-ss", _t(t), "-i", src, "-frames:v", "1"], "png", f"saqué el fotograma del segundo {int(t)}", temporales
    if accion == "texto":
        texto = a_texto(p.get("texto"))
        if not texto:
            raise ValueError("Dígame qué texto desea escribir sobre el video")
        tmp = os.path.join(tempfile.gettempdir(), f"sora_texto_{uuid.uuid4().hex}.txt")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(texto)
        temporales.append(tmp)
        pos = normalizar(a_texto(p.get("posicion")))
        y = "60" if "arriba" in pos else "(h-text_h)/2" if "centro" in pos else "h-text_h-60"
        fuente = _fuente_ttf()
        dt = (f"drawtext=textfile='{tmp}'" + (f":fontfile='{fuente}'" if fuente else "")
              + f":fontsize=h/16:fontcolor=white:box=1:boxcolor=black@0.55:boxborderw=14:x=(w-text_w)/2:y={y}")
        ext = _ext_v(p)
        return ["-i", src, "-vf", dt] + _codecs(ext), ext, "le escribí el texto encima", temporales
    raise ValueError("No sé hacer eso con un video")


def _ffmpeg(args, destino):
    argv = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-nostdin", *args, destino]
    try:
        r = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=7200,
                           env=entorno_limpio(), stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, str(e)
    return r.returncode == 0, (r.stderr or "")[-600:]


def _video_editar(p, hablar, ctx):
    if not shutil.which("ffmpeg"):
        hablar("Señor, necesito ffmpeg instalado. Puedo instalarlo si me lo pide.")
        return False
    accion = _accion(p.get("accion"), _CANON_VID, _SIN_VID)
    if not accion:
        hablar("¿Qué desea hacerle al video, señor? Puedo cortar, unir, extraer audio, convertir, comprimir, "
               "cambiar la velocidad, rotar, hacer un gif y más.")
        return False
    ubic = p.get("ubicacion")
    exts = _EXT_VIDEO + (_EXT_AUDIO if accion == "convertir" else ())
    if accion == "unir":
        lista = p.get("archivos")
        if isinstance(lista, str):
            lista = re.split(r",|\sy\s|\sluego\s|\scon\s", lista)
        lista = [a_texto(x) for x in (lista or []) if a_texto(x)]
        if a_texto(p.get("archivo")) and a_texto(p.get("archivo")) not in lista:
            lista.insert(0, a_texto(p.get("archivo")))
        if len(lista) < 2:
            hablar("Para unir necesito al menos dos videos, señor. Dígame sus nombres en orden.")
            return False
        pedidos = lista[:8]
    else:
        pedidos = [a_texto(p.get("archivo"))]
    fuentes = []
    for nombre in pedidos:
        r, err = _buscar_medio(nombre, exts, ubic)
        if err:
            hablar(err)
            return False
        fuentes.append(r)
    if accion == "mezclar_audio":
        r, err = _buscar_medio(p.get("audio"), _EXT_AUDIO, ubic)
        if err:
            hablar(err)
            return False
        fuentes.append(r)
    probes = [_probe(f) for f in fuentes]
    try:
        args, ext, frase, temporales = _plan_video(accion, fuentes, probes, p)
    except ValueError as e:
        hablar(f"{e}, señor.")
        return False
    stem = os.path.splitext(os.path.basename(fuentes[0]))[0]
    destino, err = _destino("video", p.get("salida"), ext, p, f"{stem}_{accion}", junto_a=fuentes[0])
    if err:
        hablar(err)
        return False
    hablar("Manos a la obra, señor. Procesando en segundo plano; le aviso al terminar.")

    def trabajo():
        ok, detalle = _ffmpeg(args, destino)
        for t in temporales:
            try:
                os.remove(t)
            except OSError:
                pass
        if not ok:
            try:
                os.remove(destino)
            except OSError:
                pass
            print(f"[Creativo] ffmpeg falló:\n{detalle}")
            hablar("ffmpeg no pudo hacerlo, señor. El detalle quedó en la consola.")
            return False
        extra = ""
        if accion == "comprimir":
            extra = f" Pasó de {_mb(fuentes[0]):.0f} a {_mb(destino):.0f} megas."
        hablar(f"Listo, señor. {frase.capitalize()}. Quedó como {_voz(os.path.basename(destino))} en "
               f"{_lugar(destino)}.{extra} El original sigue intacto.")
        if ctx.get("resultado_archivo"):
            ctx["resultado_archivo"](destino)
        else:
            _abrir(destino)
        return os.path.isfile(destino) and os.path.getsize(destino) > 0

    return _segundo_plano("la edición del video", trabajo, hablar, esperar=ctx.get("en_tarea", False))


# ==========================================
# DOCUMENTOS: REDACTAR (IA) -> ESTRUCTURA
# ==========================================
_TIPOS_DOC = {"docx": ("word", "docx", "documento de word"), "pdf": ("pdf",),
              "epub": ("epub", "ebook", "libro electronico", "libro digital"),
              "pptx": ("powerpoint", "pptx", "presentacion", "diapositiva", "slides", "ppt"),
              "xlsx": ("excel", "xlsx", "hoja de calculo", "planilla", "tabla de calculo", "spreadsheet")}
_LIB_DOC = {"docx": ("docx", "python-docx"), "pdf": ("reportlab", "reportlab"), "epub": ("ebooklib", "EbookLib"),
            "pptx": ("pptx", "python-pptx"), "xlsx": ("openpyxl", "openpyxl")}
_ESQ_TEXTO = ('{"titulo": "...", "subtitulo": "", "autor": "", "secciones": [{"titulo": "...", "parrafos": ["..."], '
              '"puntos": ["..."], "tabla": {"columnas": ["..."], "filas": [["..."]]}}]}')
_ESQ_PPTX = ('{"titulo": "...", "subtitulo": "...", "diapositivas": [{"titulo": "...", "puntos": ["..."], '
             '"notas": "...", "imagen": "descripción visual breve (opcional)"}]}')
_ESQ_XLSX = '{"hojas": [{"nombre": "...", "columnas": ["..."], "filas": [["...", 0]]}]}'
_PALETAS = {"oscuro": ("14161F", "FFFFFF", "D8DEE9", "4FC3F7"), "claro": ("FFFFFF", "1F3A5F", "333333", "2E86DE"),
            "azul": ("0B2545", "FFFFFF", "DDE6F0", "F4B942"), "verde": ("12372A", "FFFFFF", "E3EFE8", "7BC96F"),
            "rosa": ("2B1B2E", "FFFFFF", "EBDDEE", "FF7EB6")}


def _tipo_doc(texto):
    t = normalizar(texto)
    for tipo, claves in _TIPOS_DOC.items():
        if t == tipo or any(c in t for c in claves):
            return tipo
    return None


def _sistema_doc(tipo, idioma, estilo, extension, cantidad):
    guia = {"breve": "3 a 4 secciones cortas", "media": "5 a 7 secciones", "larga": "8 a 12 secciones desarrolladas"}[extension]
    base = ("Eres un redactor profesional. Respondes ÚNICAMENTE con un objeto JSON válido (sin markdown ni texto extra) "
            f"con exactamente esta forma:\n__ESQ__\nIdioma del contenido: {idioma}. Tono: {estilo}. "
            "No inventes cifras, citas, fuentes ni datos reales que no conozcas; si faltan datos, redacta de forma general. "
            "Texto plano en los valores: nada de markdown, asteriscos ni emojis.")
    if tipo in ("docx", "pdf", "epub"):
        extra = (f" Extensión: {guia}" + (" (cada sección es un capítulo con varios párrafos)" if tipo == "epub" else "")
                 + ". 'puntos' y 'tabla' son opcionales: omítelos si no aportan. Cada párrafo tiene 3 a 6 oraciones.")
        return base.replace("__ESQ__", _ESQ_TEXTO) + extra
    if tipo == "pptx":
        return (base.replace("__ESQ__", _ESQ_PPTX) + f" Exactamente {cantidad} diapositivas sin contar la portada. "
                "Cada diapositiva: título corto y de 3 a 5 puntos de máximo 12 palabras. 'notas' = lo que diría quien "
                "presenta (2 a 3 oraciones). 'imagen' solo si una ilustración aporta (descripción visual breve).")
    return (base.replace("__ESQ__", _ESQ_XLSX) + " Las filas tienen tantos valores como columnas; los números van como "
            "números JSON (no como texto). Una fórmula va como texto que empieza con '=' y usa nombres de función en "
            "inglés y comas (ej. \"=SUM(B2:B10)\"). Máximo 60 filas por hoja y 4 hojas.")


def _llm_json(sistema, prompt, max_tokens):
    for _ in range(2):
        crudo = modulo_cerebro.consultar(sistema, prompt, ruta=RUTA_LLM_DOCS, json_mode=True, max_tokens=max_tokens,
                                         usar_historial=False, timeout=120)
        if crudo is None:
            return None
        d = _extraer_json(crudo)
        if d:
            return d
        prompt += "\n\nTu respuesta anterior no era JSON válido. Responde SOLO el objeto JSON."
    return None


def _lista_txt(v):
    if isinstance(v, list):
        return [str(x).strip() for x in v if str(x).strip()]
    return [v.strip()] if isinstance(v, str) and v.strip() else []


def _validar_texto(d, titulo):
    secs = []
    for s in d.get("secciones") or []:
        if not isinstance(s, dict):
            continue
        tabla, t = None, s.get("tabla")
        if isinstance(t, dict) and isinstance(t.get("columnas"), list) and t["columnas"]:
            tabla = {"columnas": [str(c) for c in t["columnas"]],
                     "filas": [[str(c) for c in f] for f in (t.get("filas") or []) if isinstance(f, list)]}
        secs.append({"titulo": str(s.get("titulo") or "").strip(), "parrafos": _lista_txt(s.get("parrafos")),
                     "puntos": _lista_txt(s.get("puntos")), "tabla": tabla})
    if not secs:
        return None
    return {"titulo": titulo or str(d.get("titulo") or "Documento").strip(), "subtitulo": str(d.get("subtitulo") or "").strip(),
            "autor": str(d.get("autor") or "").strip(), "secciones": secs}


def _validar_pptx(d, titulo):
    ds = []
    for s in d.get("diapositivas") or []:
        if isinstance(s, dict):
            ds.append({"titulo": str(s.get("titulo") or "").strip(), "puntos": _lista_txt(s.get("puntos"))[:7],
                       "notas": str(s.get("notas") or "").strip(), "imagen": str(s.get("imagen") or "").strip()})
    if not ds:
        return None
    return {"titulo": titulo or str(d.get("titulo") or "Presentación").strip(),
            "subtitulo": str(d.get("subtitulo") or "").strip(), "diapositivas": ds[:25]}


def _validar_xlsx(d):
    hojas = []
    for h in d.get("hojas") or []:
        if isinstance(h, dict) and isinstance(h.get("columnas"), list) and h["columnas"]:
            hojas.append({"nombre": re.sub(r"[\[\]:*?/\\]", "", str(h.get("nombre") or "Hoja"))[:31] or "Hoja",
                          "columnas": [str(c) for c in h["columnas"]],
                          "filas": [f for f in (h.get("filas") or []) if isinstance(f, list)][:300]})
    return {"hojas": hojas[:6]} if hojas else None


# ==========================================
# DOCUMENTOS: CONSTRUCTORES
# ==========================================
def _hacer_docx(spec, destino, p):
    from docx import Document
    from docx.shared import Cm, Pt
    d = Document()
    sec = d.sections[0]
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Cm(2.5)
    d.styles["Normal"].font.name = "Calibri"
    d.styles["Normal"].font.size = Pt(11)
    d.add_heading(spec["titulo"], level=0)
    if spec["subtitulo"]:
        r = d.add_paragraph().add_run(spec["subtitulo"])
        r.italic, r.font.size = True, Pt(13)
    for s in spec["secciones"]:
        if s["titulo"]:
            d.add_heading(s["titulo"], level=1)
        for par in s["parrafos"]:
            d.add_paragraph(par)
        for punto in s["puntos"]:
            d.add_paragraph(punto, style="List Bullet")
        if s["tabla"]:
            cols = s["tabla"]["columnas"]
            t = d.add_table(rows=1, cols=len(cols))
            try:
                t.style = "Light Grid Accent 1"
            except KeyError:
                t.style = "Table Grid"
            for i, c in enumerate(cols):
                t.rows[0].cells[i].text = c
            for fila in s["tabla"]["filas"]:
                celdas = t.add_row().cells
                for i in range(len(cols)):
                    celdas[i].text = fila[i] if i < len(fila) else ""
            d.add_paragraph()
    d.core_properties.title = spec["titulo"]
    if spec["autor"]:
        d.core_properties.author = spec["autor"]
    d.save(destino)


def _hacer_pdf(spec, destino, p):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import ListFlowable, ListItem, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
    fuente, negrita = "Helvetica", "Helvetica-Bold"
    for reg, bold in (("C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"), ("/usr/share/fonts/TTF/DejaVuSans.ttf", "/usr/share/fonts/TTF/DejaVuSans-Bold.ttf"),
                      ("/usr/share/fonts/dejavu/DejaVuSans.ttf", "/usr/share/fonts/dejavu/DejaVuSans-Bold.ttf"),
                      ("/usr/share/fonts/noto/NotoSans-Regular.ttf", "/usr/share/fonts/noto/NotoSans-Bold.ttf")):
        if os.path.isfile(reg) and os.path.isfile(bold):
            pdfmetrics.registerFont(TTFont("SoraSans", reg))
            pdfmetrics.registerFont(TTFont("SoraSans-Bold", bold))
            pdfmetrics.registerFontFamily("SoraSans", normal="SoraSans", bold="SoraSans-Bold",
                                          italic="SoraSans", boldItalic="SoraSans-Bold")
            fuente, negrita = "SoraSans", "SoraSans-Bold"
            break
    azul, gris = colors.HexColor("#1f3a5f"), colors.HexColor("#555555")
    ss = getSampleStyleSheet()
    e_t = ParagraphStyle("T", parent=ss["Title"], fontName=negrita, fontSize=26, leading=32, textColor=azul, spaceAfter=6)
    e_s = ParagraphStyle("S", parent=ss["Normal"], fontName=fuente, fontSize=13, leading=18, textColor=gris, alignment=1, spaceAfter=18)
    e_h = ParagraphStyle("H", parent=ss["Heading1"], fontName=negrita, fontSize=16, leading=20, textColor=azul, spaceBefore=16, spaceAfter=6)
    e_p = ParagraphStyle("P", parent=ss["Normal"], fontName=fuente, fontSize=11, leading=16, spaceAfter=8)
    e_c = ParagraphStyle("C", parent=e_p, fontSize=9.5, leading=12, spaceAfter=0)
    e_ch = ParagraphStyle("CH", parent=e_c, fontName=negrita, textColor=colors.white)
    historia = [Paragraph(escape(spec["titulo"]), e_t)]
    if spec["subtitulo"]:
        historia.append(Paragraph(escape(spec["subtitulo"]), e_s))
    ancho_util = A4[0] - 4 * cm
    for s in spec["secciones"]:
        if s["titulo"]:
            historia.append(Paragraph(escape(s["titulo"]), e_h))
        for par in s["parrafos"]:
            historia.append(Paragraph(escape(par), e_p))
        if s["puntos"]:
            historia.append(ListFlowable([ListItem(Paragraph(escape(x), e_p)) for x in s["puntos"]],
                                         bulletType="bullet", start="•", leftIndent=16))
        if s["tabla"]:
            cols = s["tabla"]["columnas"]
            datos = [[Paragraph(escape(c), e_ch) for c in cols]]
            for f in s["tabla"]["filas"]:
                datos.append([Paragraph(escape(f[i] if i < len(f) else ""), e_c) for i in range(len(cols))])
            t = Table(datos, colWidths=[ancho_util / len(cols)] * len(cols), repeatRows=1, hAlign="LEFT")
            t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), azul), ("VALIGN", (0, 0), (-1, -1), "TOP"),
                                   ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#b8c2cc")),
                                   ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f2f5f9")]),
                                   ("TOPPADDING", (0, 0), (-1, -1), 5), ("BOTTOMPADDING", (0, 0), (-1, -1), 5)]))
            historia += [Spacer(1, 6), t, Spacer(1, 10)]

    def pie(c, doc):
        c.saveState()
        c.setFont(fuente, 9)
        c.setFillColor(colors.grey)
        c.drawCentredString(A4[0] / 2, 1.1 * cm, str(doc.page))
        c.restoreState()
    SimpleDocTemplate(os.fspath(destino), pagesize=A4, leftMargin=2 * cm, rightMargin=2 * cm, topMargin=2 * cm, bottomMargin=2 * cm,
                      title=spec["titulo"], author=spec["autor"] or "Sora").build(historia, onFirstPage=pie, onLaterPages=pie)


def _hacer_epub(spec, destino, p):
    from ebooklib import epub
    lang = (a_texto(p.get("idioma")) or "es")[:2].lower()
    libro = epub.EpubBook()
    libro.set_identifier("sora-" + uuid.uuid4().hex)
    libro.set_title(spec["titulo"])
    libro.set_language(lang)
    libro.add_author(spec["autor"] or "Sora")
    css = epub.EpubItem(uid="estilo", file_name="style/estilo.css", media_type="text/css",
                        content="body{font-family:serif;line-height:1.5;margin:5%}h1{margin-top:1.5em}p{text-align:justify;margin:.6em 0}"
                                "table{border-collapse:collapse}td,th{border:1px solid #888;padding:4px}")
    libro.add_item(css)
    capitulos = []
    portada = epub.EpubHtml(title=spec["titulo"], file_name="titulo.xhtml", lang=lang)
    portada.content = (f"<h1>{html.escape(spec['titulo'])}</h1>"
                       + (f"<p><em>{html.escape(spec['subtitulo'])}</em></p>" if spec["subtitulo"] else "")
                       + (f"<p>{html.escape(spec['autor'])}</p>" if spec["autor"] else ""))
    portada.add_item(css)
    libro.add_item(portada)
    capitulos.append(portada)
    for i, s in enumerate(spec["secciones"], 1):
        c = epub.EpubHtml(title=s["titulo"] or f"Capítulo {i}", file_name=f"cap{i}.xhtml", lang=lang)
        cuerpo = f"<h1>{html.escape(s['titulo'] or f'Capítulo {i}')}</h1>"
        cuerpo += "".join(f"<p>{html.escape(x)}</p>" for x in s["parrafos"])
        if s["puntos"]:
            cuerpo += "<ul>" + "".join(f"<li>{html.escape(x)}</li>" for x in s["puntos"]) + "</ul>"
        if s["tabla"]:
            cuerpo += ("<table><tr>" + "".join(f"<th>{html.escape(x)}</th>" for x in s["tabla"]["columnas"]) + "</tr>"
                       + "".join("<tr>" + "".join(f"<td>{html.escape(x)}</td>" for x in f) + "</tr>"
                                 for f in s["tabla"]["filas"]) + "</table>")
        c.content = cuerpo
        c.add_item(css)
        libro.add_item(c)
        capitulos.append(c)
    if p.get("_portada"):
        libro.set_cover("portada.png", p["_portada"])
    libro.toc = capitulos
    libro.add_item(epub.EpubNcx())
    libro.add_item(epub.EpubNav())
    libro.spine = (["cover"] if p.get("_portada") else []) + ["nav"] + capitulos
    epub.write_epub(destino, libro, {})


def _hacer_pptx(spec, destino, p):
    from pptx import Presentation
    from pptx.dml.color import RGBColor
    from pptx.enum.shapes import MSO_SHAPE
    from pptx.enum.text import PP_ALIGN
    from pptx.util import Inches, Pt
    tema = normalizar(a_texto(p.get("tema_visual")))
    bg, c_tit, c_txt, c_acc = next((v for k, v in _PALETAS.items() if k in tema), _PALETAS["oscuro"])
    rgb = RGBColor.from_string
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)

    def estilo(tf, tam, color, negrita=False, alinear=None):
        for par in tf.paragraphs:
            if alinear is not None:
                par.alignment = alinear
            for r in par.runs:
                r.font.size, r.font.bold, r.font.color.rgb = Pt(tam), negrita, rgb(color)

    def fondo(s):
        s.background.fill.solid()
        s.background.fill.fore_color.rgb = rgb(bg)

    def barra(s, x, y, w, h):
        b = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        b.fill.solid()
        b.fill.fore_color.rgb = rgb(c_acc)
        b.line.fill.background()

    s = prs.slides.add_slide(prs.slide_layouts[0])
    fondo(s)
    barra(s, 1, 2.2, 1.4, 0.12)
    t = s.shapes.title
    t.left, t.top, t.width, t.height = Inches(1), Inches(2.5), Inches(11.3), Inches(1.9)
    t.text_frame.text = spec["titulo"]
    t.text_frame.word_wrap = True
    estilo(t.text_frame, 48, c_tit, True, PP_ALIGN.LEFT)
    sub = s.placeholders[1]
    sub.left, sub.top, sub.width, sub.height = Inches(1), Inches(4.6), Inches(11.3), Inches(1.2)
    sub.text_frame.text = spec["subtitulo"] or ""
    estilo(sub.text_frame, 24, c_txt, False, PP_ALIGN.LEFT)

    for d in spec["diapositivas"]:
        s = prs.slides.add_slide(prs.slide_layouts[1])
        fondo(s)
        barra(s, 0.6, 0.55, 0.12, 0.9)
        t = s.shapes.title
        t.left, t.top, t.width, t.height = Inches(0.95), Inches(0.45), Inches(11.6), Inches(1.1)
        t.text_frame.text = d["titulo"]
        t.text_frame.word_wrap = True
        estilo(t.text_frame, 34, c_tit, True, PP_ALIGN.LEFT)
        cuerpo = s.placeholders[1]
        con_img = bool(d.get("_ruta_imagen"))
        cuerpo.left, cuerpo.top = Inches(0.95), Inches(1.8)
        cuerpo.width, cuerpo.height = Inches(6.7 if con_img else 11.4), Inches(5.1)
        tf = cuerpo.text_frame
        tf.word_wrap = True
        puntos = d["puntos"] or [""]
        tf.text = puntos[0]
        for x in puntos[1:]:
            tf.add_paragraph().text = x
        largo = sum(len(x) for x in puntos)
        estilo(tf, 26 if largo < 260 else 22 if largo < 420 else 18, c_txt)
        if con_img:
            s.shapes.add_picture(d["_ruta_imagen"], Inches(8.1), Inches(1.9), width=Inches(4.6))
        if d["notas"]:
            s.notes_slide.notes_text_frame.text = d["notas"]
    prs.core_properties.title = spec["titulo"]
    prs.save(destino)


def _formula_segura(v):
    if not (isinstance(v, str) and v.startswith("=")):
        return False
    if re.search(r"\||!|\[|HYPERLINK|WEBSERVICE|EXEC|CALL\(|DDE|IMPORT", v, re.I):
        return False
    return bool(re.fullmatch(r"=[A-Za-z0-9_.,:;()+\-*/^<>=&\"' $%]*", v))


def _hacer_xlsx(spec, destino, p):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = Workbook()
    wb.remove(wb.active)
    usados = set()
    for h in spec["hojas"]:
        nombre, n = h["nombre"], 2
        while nombre.lower() in usados:
            nombre = f"{h['nombre'][:28]}_{n}"
            n += 1
        usados.add(nombre.lower())
        ws = wb.create_sheet(nombre)
        ws.append(h["columnas"])
        for celda in ws[1]:
            celda.font = Font(bold=True, color="FFFFFF")
            celda.fill = PatternFill("solid", fgColor="1F3A5F")
            celda.alignment = Alignment(horizontal="center", vertical="center")
        for fila in h["filas"]:
            limpia = []
            for v in fila[:len(h["columnas"])]:
                if isinstance(v, str) and v.startswith("=") and not _formula_segura(v):
                    v = "'" + v
                limpia.append(v)
            ws.append(limpia)
        for i, col in enumerate(h["columnas"], 1):
            mayor = max([len(str(col))] + [len(str(f[i - 1])) for f in h["filas"] if len(f) >= i and not str(f[i - 1]).startswith("=")])
            ws.column_dimensions[get_column_letter(i)].width = min(max(10, mayor + 3), 55)
        ws.freeze_panes = "A2"
        if h["filas"]:
            ws.auto_filter.ref = ws.dimensions
    wb.save(destino)


# ==========================================
# DOCUMENTOS: HABILIDAD
# ==========================================
def _documento_crear(p, hablar, ctx):
    tipo = _tipo_doc(a_texto(p.get("tipo")))
    if not tipo:
        hablar("¿De qué tipo, señor? Puedo hacer documentos Word, PDF, libros epub, presentaciones de PowerPoint u hojas de Excel.")
        return False
    tema = a_texto(p.get("tema"))
    material = a_texto(p.get("contenido"))
    if normalizar(material) in ("portapapeles", "clipboard", "lo copiado", "lo que copie"):
        lineas = modulo_proyectos._leer_portapapeles()
        material = "\n".join(lineas)
        if not material:
            hablar("No veo nada en el portapapeles, señor.")
            return False
    if not tema and not material:
        hablar("¿De qué trata, señor? Dígame el tema o pásame el texto.")
        return False
    es_catalogo = False
    _tn = normalizar(tema)
    if not material and re.search(r"\b(sora|tus|tu|ti)\b", _tn) and re.search(
            r"habilidad|funcion|capacidad|comando|que (puedes|sabes|haces)", _tn):
        try:
            import modulo_inteligencia
            material = modulo_inteligencia.catalogo_para_documento()
            es_catalogo = bool(material)
        except Exception as e:
            print(f"[Creativo] No pude leer el catálogo de habilidades: {e}")
    titulo = a_texto(p.get("titulo"))
    ext_len = normalizar(a_texto(p.get("extension")))
    extension = "breve" if "brev" in ext_len or "cort" in ext_len else "larga" if "larg" in ext_len or "extens" in ext_len else "media"
    if es_catalogo and not ext_len:
        extension = "larga"
    idioma = a_texto(p.get("idioma")) or "español"
    estilo = a_texto(p.get("estilo")) or "claro y profesional"
    cantidad = max(3, min(a_int(p.get("cantidad"), 8), 20))
    sugerencia = titulo or tema or "documento"
    _, err = _destino("documento", p.get("archivo"), tipo, p, sugerencia)
    if err:
        hablar(err)
        return False
    con_imagenes = str(p.get("con_imagenes")).lower() in ("true", "si", "sí", "1")
    con_portada = str(p.get("portada")).lower() in ("true", "si", "sí", "1")
    max_tokens = {"breve": 2000, "media": 3800, "larga": 6500}[extension]
    if tipo == "pptx":
        max_tokens = 1500 + cantidad * 330
    hablar(f"Redactando {'la presentación' if tipo == 'pptx' else 'el documento'}, señor. "
           "Puede tardar un momento; le aviso al terminar.")

    def trabajo():
        lib = _LIB_DOC[tipo]
        if not _importar(lib[0], lib[1], hablar):
            return False
        prompt = ((f"Tema: {tema}\n" if tema else "")
                  + (f"Título deseado: {titulo}\n" if titulo else "")
                  + (f"Instrucciones adicionales: {a_texto(p.get('instrucciones'))}\n" if a_texto(p.get("instrucciones")) else "")
                  + ((f"\nCatálogo REAL de habilidades de Sora (úsalo como ÚNICA fuente; agrúpalas por categorías, explica para qué sirve "
                      f"cada una y da ejemplos de frases para pedirla):\n{material[:16000]}" if es_catalogo else
                      f"\nTexto del señor (organízalo sin cambiar su sentido):\n{material[:12000]}") if material else ""))
        d = _llm_json(_sistema_doc(tipo, idioma, estilo, extension, cantidad), prompt, max_tokens)
        if d is None:
            hablar("No pude redactarlo, señor: ningún modelo respondió con un resultado utilizable. Inténtelo de nuevo en un momento.")
            return False
        spec = _validar_pptx(d, titulo) if tipo == "pptx" else _validar_xlsx(d) if tipo == "xlsx" else _validar_texto(d, titulo)
        if not spec:
            hablar("El modelo devolvió una estructura vacía, señor. Inténtelo de nuevo.")
            return False
        cliente = ctx.get("gemini_client")
        if tipo == "pptx" and con_imagenes:
            hablar("Ilustrando las diapositivas, señor.")
            for dia in spec["diapositivas"][:8]:
                if not dia["imagen"]:
                    continue
                datos, _ = _generar_bytes(_prompt_en_ingles(dia["imagen"], "ilustración limpia, sin texto"), 1024, 1024,
                                          random.randint(1, 10 ** 6), cliente)
                if datos:
                    ruta_i = os.path.join(tempfile.gettempdir(), f"sora_dia_{uuid.uuid4().hex}.png")
                    try:
                        _guardar_imagen(datos, ruta_i)
                        dia["_ruta_imagen"] = ruta_i
                    except Exception as e:
                        print(f"[Creativo] Imagen de diapositiva inválida: {e}")
        pp = dict(p)
        if tipo == "epub" and con_portada:
            datos, _ = _generar_bytes(_prompt_en_ingles(f"portada de libro sobre {spec['titulo']}", "ilustración elegante, sin texto"),
                                      768, 1152, random.randint(1, 10 ** 6), cliente)
            if datos:
                buf = io.BytesIO()
                from PIL import Image
                with Image.open(io.BytesIO(datos)) as im:
                    im.convert("RGB").save(buf, "PNG")
                pp["_portada"] = buf.getvalue()
        destino, e = _destino("documento", p.get("archivo"), tipo, p, spec.get("titulo") or sugerencia)
        if e:
            hablar(e)
            return False
        constructor = {"docx": _hacer_docx, "pdf": _hacer_pdf, "epub": _hacer_epub, "pptx": _hacer_pptx, "xlsx": _hacer_xlsx}[tipo]
        try:
            constructor(spec, destino, pp)
        except Exception as ex:
            print(f"[Creativo] No pude construir el {tipo}: {ex}")
            traceback.print_exc()
            try:
                os.remove(destino)
            except OSError:
                pass
            hablar(f"Tuve un problema al armar el archivo {tipo}, señor. El detalle quedó en la consola.")
            return False
        finally:
            for dia in spec.get("diapositivas", []):
                if dia.get("_ruta_imagen"):
                    try:
                        os.remove(dia["_ruta_imagen"])
                    except OSError:
                        pass
        n = (len(spec["diapositivas"]) if tipo == "pptx" else len(spec["hojas"]) if tipo == "xlsx" else len(spec["secciones"]))
        unidad = {"pptx": "diapositivas", "xlsx": "hojas"}.get(tipo, "secciones")
        hablar(f"Listo, señor. Creé {_voz(os.path.basename(destino))} con {n} {unidad} en {_lugar(destino)}.")
        if ctx.get("resultado_archivo"):
            ctx["resultado_archivo"](destino)
        else:
            _abrir(destino)
        return os.path.isfile(destino) and os.path.getsize(destino) > 0

    return _segundo_plano("la creación del documento", trabajo, hablar, esperar=ctx.get("en_tarea", False))


_LO_SALIDA = {"pdf", "docx", "odt", "xlsx", "ods", "pptx", "odp", "html", "txt", "csv", "rtf"}
_LO_ENTRADA = {"docx", "doc", "odt", "rtf", "txt", "html", "htm", "xlsx", "xls", "ods", "csv", "pptx", "ppt", "odp"}
_PANDOC_ENTRADA = {"md", "markdown", "html", "htm", "docx", "odt", "epub", "txt", "rst"}
_PANDOC_SALIDA = {"docx", "epub", "html", "md", "odt", "txt", "rst"}


def _soffice(src, ext, carpeta):
    exe = shutil.which("soffice") or shutil.which("libreoffice")
    filtro = {"txt": "txt:Text"}.get(ext, ext)
    r = subprocess.run([exe, "--headless", "-env:UserInstallation=" + (Path(carpeta).resolve()/"perfil").as_uri(), "--convert-to", filtro,
                        "--outdir", carpeta, src], capture_output=True, text=True, timeout=300,
                       env=entorno_limpio(), stdin=subprocess.DEVNULL)
    salida = os.path.join(carpeta, os.path.splitext(os.path.basename(src))[0] + "." + ext)
    return (salida if r.returncode == 0 and os.path.isfile(salida) else None), (r.stdout + r.stderr)[-400:]


def _convertir(src, ext_dst, destino):
    """(ok, detalle). Elige LibreOffice o pandoc según el par de formatos."""
    se = os.path.splitext(src)[1].lstrip(".").lower()
    soffice = shutil.which("soffice") or shutil.which("libreoffice")
    pandoc = shutil.which("pandoc")
    tmp = tempfile.mkdtemp(prefix="sora_conv_")
    try:
        if soffice and se in _LO_ENTRADA and ext_dst in _LO_SALIDA:
            salida, det = _soffice(src, ext_dst, tmp)
        elif pandoc and se in _PANDOC_ENTRADA and ext_dst in _PANDOC_SALIDA:
            salida = os.path.join(tmp, "salida." + ext_dst)
            r = subprocess.run([pandoc, src, "-o", salida], capture_output=True, text=True, timeout=300,
                               env=entorno_limpio(), stdin=subprocess.DEVNULL)
            det = r.stderr[-400:]
            salida = salida if r.returncode == 0 and os.path.isfile(salida) else None
        elif pandoc and soffice and se in _PANDOC_ENTRADA and ext_dst == "pdf":
            paso = os.path.join(tmp, "paso.docx")
            r = subprocess.run([pandoc, src, "-o", paso], capture_output=True, text=True, timeout=300,
                               env=entorno_limpio(), stdin=subprocess.DEVNULL)
            salida, det = (_soffice(paso, "pdf", tmp) if r.returncode == 0 else (None, r.stderr[-400:]))
        else:
            if se in _PANDOC_ENTRADA and ext_dst in _PANDOC_SALIDA | {"pdf"}:
                if not pandoc:
                    return False, "Falta Pandoc. Instala pandoc-cli y vuelve a intentar."
                if ext_dst == "pdf" and not soffice:
                    return False, "Para exportar a PDF también necesito LibreOffice."
            return False, f"No sé convertir de {se} a {ext_dst}."
        if not salida:
            return False, det
        shutil.move(salida, destino)
        return True, ""
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _documento_convertir(p, hablar, ctx):
    ext_dst = normalizar(a_texto(p.get("a"))).lstrip(".")
    ext_dst = {"word": "docx", "excel": "xlsx", "powerpoint": "pptx", "markdown": "md", "texto": "txt"}.get(ext_dst, ext_dst)
    if not ext_dst:
        hablar("¿A qué formato lo convierto, señor?")
        return False
    origen, err = _buscar_medio(p.get("archivo"), _EXT_DOC, p.get("ubicacion"))
    if err:
        hablar(err)
        return False
    stem = os.path.splitext(os.path.basename(origen))[0]
    destino, err = _destino("documento", p.get("salida"), ext_dst, p, stem, junto_a=origen)
    if err:
        hablar(err)
        return False
    hablar("Convirtiendo, señor. Le aviso al terminar.")

    def trabajo():
        ok, det = _convertir(origen, ext_dst, destino)
        if not ok:
            print(f"[Creativo] Conversión: {det}")
            hablar(f"No pude convertirlo, señor. {det[:120] if det.startswith('No sé') else 'El detalle quedó en la consola.'}")
            return False
        hablar(f"Listo, señor. Quedó como {_voz(os.path.basename(destino))} en {_lugar(destino)}; el original sigue intacto.")
        if ctx.get("resultado_archivo"):
            ctx["resultado_archivo"](destino)
        else:
            _abrir(destino)
        return os.path.isfile(destino) and os.path.getsize(destino) > 0

    return _segundo_plano("la conversión", trabajo, hablar, esperar=ctx.get("en_tarea", False))


# ==========================================
# DIAGNÓSTICO
# ==========================================
def _creativo_diagnostico(p, hablar, ctx):
    def lib(m):
        try:
            return importlib.util.find_spec(m) is not None
        except (ImportError, ValueError):
            return False
    items = [("ffmpeg (edición de video)", bool(shutil.which("ffmpeg")), "winget install Gyan.FFmpeg"),
             ("LibreOffice (convertir a PDF y más)", bool(shutil.which("soffice") or shutil.which("libreoffice")), "winget install TheDocumentFoundation.LibreOffice"),
             ("pandoc (md, epub, docx)", bool(shutil.which("pandoc")), "winget install JohnMacFarlane.Pandoc"),
             ("rembg (quitar fondos)", bool(shutil.which("rembg")), 'uv tool install "rembg[cpu,cli]"'),
             ("Pillow", lib("PIL"), "pip install pillow"), ("python-docx", lib("docx"), "pip install python-docx"),
             ("reportlab", lib("reportlab"), "pip install reportlab"), ("EbookLib", lib("ebooklib"), "pip install EbookLib"),
             ("python-pptx", lib("pptx"), "pip install python-pptx"), ("openpyxl", lib("openpyxl"), "pip install openpyxl"),
             ("Gemini (imágenes y visión)", bool(ctx.get("gemini_client")), "GEMINI_API_KEY en .env"),
             ("Hugging Face (imágenes)", bool(HF_TOKEN), "HF_TOKEN en .env"),
             ("Pollinations (imágenes, sin clave)", "pollinations" in PROVEEDORES_IMAGEN, "SORA_IMAGEN_PROVEEDORES en .env")]
    faltan = [n for n, ok, _ in items if not ok]
    if ctx.get("mostrar"):
        ctx["mostrar"]("Diagnóstico creativo:\n" + "\n".join(f"{'OK ' if ok else 'FALTA'}  {n}" + ("" if ok else f"  ->  {c}") for n, ok, c in items))
    hablar("Tengo todo lo necesario para crear, señor." if not faltan else
           f"Me faltan {len(faltan)} cosas, señor: " + ", ".join(faltan[:4]) + ". Dejé en el chat cómo conseguir cada una.")


HABILIDADES = {
    "imagen_crear": {
        "desc": ("CREA una imagen nueva con IA a partir de una descripción (ilustración, foto, logo, fondo, arte, personaje...). "
                 "Para 'crea/genera/dibuja una imagen de...', 'hazme un logo...'. Para modificar una imagen que ya existe usa imagen_editar."),
        "params": {"descripcion": "qué debe mostrar la imagen, completo y con todos los detalles que dijo",
                   "estilo": "(opcional) realista, anime, óleo, pixel art, minimalista, 3D, acuarela...",
                   "formato": "(opcional) cuadrada (por defecto) | horizontal | vertical | WxH (ej. 1920x1080)",
                   "cantidad": "(opcional) cuántas variantes, 1 a 4",
                   "archivo": "(opcional) nombre del archivo de salida",
                   "proveedor": "(opcional) pollinations | huggingface | gemini, solo si lo pidió"},
        "fn": _imagen_crear},
    "imagen_editar": {
        "desc": ("EDITA una imagen existente y guarda una copia nueva (el original no se toca): redimensionar, recortar a una "
                 "proporción, rotar, voltear, blanco y negro, brillo, contraste, desenfocar, nitidez, convertir formato, comprimir, "
                 "escribir texto encima, quitar el fondo, o 'ia' para cambios creativos ('ponle un sombrero', 'cámbiale el fondo a una playa')."),
        "params": {"accion": "redimensionar | recortar | rotar | voltear | blanco_negro | brillo | contraste | desenfocar | nitidez | convertir | comprimir | texto | quitar_fondo | ia",
                   "archivo": "nombre de la imagen, o 'reciente'",
                   "ancho": "(redimensionar) píxeles", "alto": "(redimensionar) píxeles",
                   "porcentaje": "(redimensionar) ej. 50",
                   "relacion": "(recortar) proporción: 1:1, 16:9, 4:3...",
                   "angulo": "(rotar) grados, 90 por defecto", "direccion": "(voltear) horizontal | vertical",
                   "valor": "(brillo/contraste/nitidez/desenfocar) factor; 1.3 por defecto (menor a 1 reduce)",
                   "formato": "(convertir/comprimir) png | jpg | webp", "calidad": "(comprimir) 1-95",
                   "texto": "(texto) lo que se escribe", "posicion": "(texto) arriba | centro | abajo",
                   "color": "(texto) blanco, negro, rojo...",
                   "instruccion": "(ia) el cambio que debe hacer la IA, con detalle",
                   "salida": "(opcional) nombre del archivo de salida"},
        "fn": _imagen_editar},
    "video_editar": {
        "desc": ("EDITA un video con ffmpeg y guarda una copia nueva: cortar un fragmento, unir varios videos, extraer el audio, "
                 "quitarle el audio, ponerle música de fondo, convertir de formato, comprimir, cambiar resolución o velocidad, "
                 "rotar/voltear, hacer un gif, sacar un fotograma, escribirle texto encima."),
        "params": {"accion": "cortar | unir | extraer_audio | quitar_audio | mezclar_audio | convertir | comprimir | redimensionar | velocidad | rotar | gif | fotograma | texto",
                   "archivo": "nombre del video, o 'reciente'",
                   "archivos": "(unir) lista de videos en orden",
                   "audio": "(mezclar_audio) archivo de audio a agregar", "volumen": "(mezclar_audio) 0 a 1, por defecto 0.3",
                   "inicio": "(cortar/gif/fotograma) segundo o mm:ss de inicio",
                   "fin": "(cortar) segundo o mm:ss final", "duracion": "(cortar/gif) segundos",
                   "formato": "(convertir/extraer_audio/salida) mp4 | mkv | webm | mov | gif | mp3 | wav | flac...",
                   "calidad": "(comprimir) baja | media | alta",
                   "resolucion": "(redimensionar) 720p | 1080p | 1280x720 | 50%",
                   "velocidad": "(velocidad) factor: 2 = el doble, 0.5 = mitad",
                   "angulo": "(rotar) 90 | 180 | 270", "direccion": "(rotar) horizontal | vertical para voltear",
                   "texto": "(texto) lo que se escribe", "posicion": "(texto) arriba | centro | abajo",
                   "salida": "(opcional) nombre del archivo de salida"},
        "fn": _video_editar},
    "documento_crear": {
        "desc": ("CREA un documento completo redactado por IA: Word (docx), PDF, libro epub, presentación PowerPoint (pptx) u hoja de "
                 "Excel (xlsx). Para 'hazme un informe en word sobre...', 'crea una presentación de 10 diapositivas de...', "
                 "'un excel para controlar mis gastos', 'convierte este texto en un epub'. Con contenido='portapapeles' usa lo copiado."),
        "params": {"tipo": "docx | pdf | epub | pptx | xlsx",
                   "tema": "de qué trata, con todos los detalles que dijo",
                   "contenido": "(opcional) texto ya escrito por el señor para organizarlo, o 'portapapeles'",
                   "titulo": "(opcional) título", "instrucciones": "(opcional) requisitos extra",
                   "extension": "(opcional) breve | media (por defecto) | larga",
                   "cantidad": "(pptx) número de diapositivas, por defecto 8",
                   "tema_visual": "(pptx) oscuro (por defecto) | claro | azul | verde | rosa",
                   "con_imagenes": "(pptx) true para ilustrar las diapositivas con IA",
                   "portada": "(epub) true para generar una portada con IA",
                   "estilo": "(opcional) formal, casual, académico, ejecutivo...",
                   "idioma": "(opcional) por defecto español", "archivo": "(opcional) nombre del archivo de salida"},
        "fn": _documento_crear},
    "documento_convertir": {
        "desc": ("CONVIERTE un documento existente a otro formato (docx/xlsx/pptx/odt/txt/html a pdf, md a epub o docx, etc.) y guarda una "
                 "copia nueva. Para 'pasa este word a pdf', 'convierte el excel a pdf', 'haz un epub de este markdown'."),
        "params": {"archivo": "nombre del documento, o 'reciente'", "a": "formato destino: pdf | docx | epub | xlsx | pptx | odt | txt | html | md",
                   "salida": "(opcional) nombre del archivo de salida"},
        "fn": _documento_convertir},
    "creativo_diagnostico": {
        "desc": "Dice qué herramientas, librerías y claves de API tiene o le faltan a Sora para crear imágenes, videos y documentos.",
        "fn": _creativo_diagnostico},
}


def guardar_copia(destino, datos):
    """Publicar el resultado sin reemplazar archivos ni seguir enlaces existentes."""
    base, ext = os.path.splitext(destino)
    for n in range(1, 1001):
        candidato = destino if n == 1 else f"{base}_{n}{ext}"
        try:
            archivo = open(candidato, "xb", opener=lambda ruta, flags: os.open(ruta, flags, 0o600))
        except FileExistsError:
            continue
        try:
            with archivo:
                archivo.write(datos)
            return candidato
        except OSError:
            os.unlink(candidato)
            raise
    raise FileExistsError("Demasiadas copias")


def _convertir_paginas(p, hablar, ctx):
    from modulo_agente import activo
    if not activo("PDF"):
        hablar("La conversión de páginas está desactivada.")
        return False
    try:
        if p.get("imagenes"):
            from PIL import Image, ImageOps
            from reportlab.pdfgen import canvas
            from reportlab.lib.utils import ImageReader
            nombres = p["imagenes"]
            if not isinstance(nombres, list):
                nombres = [nombres]
            if any(not isinstance(n, str) or not n.strip() for n in nombres):
                raise ValueError("Indica el nombre de cada imagen.")
            if len(nombres) > 50:
                raise ValueError("Puedo combinar hasta 50 imágenes por petición.")
            pdf = io.BytesIO()
            documento = canvas.Canvas(pdf)
            for nombre in nombres:
                ruta_im, error = _buscar_medio(nombre, _EXT_IMAGEN, p.get("ubicacion"))
                if error:
                    raise ValueError(error)
                with Image.open(ruta_im) as imagen:
                    if imagen.width * imagen.height > 32000000:
                        raise ValueError("Una de las imágenes es demasiado grande.")
                    im = ImageOps.exif_transpose(imagen)
                    ancho, alto = im.width * .48, im.height * .48
                    documento.setPageSize((ancho, alto))
                    documento.drawImage(ImageReader(im), 0, 0, ancho, alto, mask="auto")
                    documento.showPage()
            documento.save()
            destino, error = _destino("documento", p.get("salida"), "pdf", p, "imagenes", junto_a=ruta_im)
            if error:
                raise ValueError(error)
            guardados = [guardar_copia(destino, pdf.getvalue())]
        elif p.get("pdf"):
            origen, error = _buscar_medio(p["pdf"], (".pdf",), p.get("ubicacion"))
            if error:
                raise ValueError(error)
            if not shutil.which("pdftoppm") or not shutil.which("pdfinfo"):
                raise ValueError("Faltan las herramientas de Poppler.")
            info = subprocess.check_output(["pdfinfo", os.path.abspath(origen)], env={"PATH": os.defpath, "LC_ALL":"C"},
                                           stderr=subprocess.DEVNULL, timeout=10, text=True)
            paginas = int(re.search(r"^Pages:\s+(\d+)", info, re.M)[1])
            inicio = max(1, a_int(p.get("desde"), 1))
            fin = min(paginas, a_int(p.get("hasta"), paginas))
            if fin < inicio or fin-inicio >= 50:
                raise ValueError("Indica un intervalo válido de hasta 50 páginas.")
            prefijo = os.path.splitext(os.path.basename(origen))[0]
            destino, error = _destino("imagen", p.get("salida"), "png", p, prefijo, junto_a=origen)
            if error:
                raise ValueError(error)
            guardados = []
            with tempfile.TemporaryDirectory() as carpeta:
                subprocess.run(["pdftoppm", "-f", str(inicio), "-l", str(fin), "-png", "-scale-to", "2000",
                                os.path.abspath(origen), os.path.join(carpeta, "pagina")],
                               check=True, stderr=subprocess.DEVNULL, timeout=120)
                paginas_png = sorted(os.listdir(carpeta), key=lambda n: int(n.split("-")[-1].split(".")[0]))
                if len(paginas_png) != fin-inicio+1:
                    raise ValueError("No pude convertir todas las páginas.")
                for i, archivo in enumerate(paginas_png, inicio):
                    with open(os.path.join(carpeta, archivo), "rb") as png:
                        guardados.append(guardar_copia(f"{os.path.splitext(destino)[0]}_{i:03}.png", png.read()))
        else:
            raise ValueError("Indica las imágenes o el PDF de origen.")
        if ctx.get("mostrar"):
            ctx["mostrar"]("\n".join(guardados))
        cantidad = "una copia" if len(guardados) == 1 else f"{len(guardados)} copias"
        hablar(f"Guardé {cantidad} en {os.path.dirname(guardados[0])}.")
        return True
    except (OSError, ImportError, subprocess.SubprocessError, ValueError, TypeError) as error:
        hablar(str(error) if isinstance(error, ValueError) else "No pude terminar la conversión. Conservé los originales.")
        return False


HABILIDADES["convertir_paginas"] = {
    "desc": "Unir imágenes en un PDF o exportar páginas PDF a imágenes PNG, siempre en copias.",
    "params": {"imagenes":"lista ordenada de imágenes", "pdf":"PDF de origen, en vez de imagenes",
               "desde":"primera página", "hasta":"última página", "salida":"nombre de copia", "ubicacion":"carpeta"},
    "fn": _convertir_paginas}
