# -*- coding: utf-8 -*-
"""Código: Sora escribe, prueba, repara y revisa programas con un modelo DEDICADO a programar.

POR QUÉ UN MODELO APARTE
  El cerebro de Sora (Groq, Gemini, Mistral, OpenRouter) ya está justo de cuota: Groq se cae con 429 a los pocos
  mensajes. Un programa de 150 líneas gasta muchos más tokens que una charla, así que el código sale por su propia
  puerta y no le quita turnos al cerebro que entiende las órdenes.

CONFIGURACIÓN (.env junto a sora.py)
    CODESTRAL_API_KEY=...            <- clave del plan gratuito "Codestral" de Mistral (es DISTINTA de MISTRAL_API_KEY)
    CODESTRAL_URL=...                <- (opcional) por defecto https://codestral.mistral.ai/v1/chat/completions
    CODESTRAL_MODEL=codestral-latest <- (opcional)
    SORA_CODIGO_RESPALDO=0           <- (opcional) con 0, si Codestral falla NO se usan los otros cerebros

  Sin CODESTRAL_API_KEY (o si Codestral falla) se usa de respaldo Gemini -> OpenRouter -> Mistral -> Groq
  (Groq al final por ser el más limitado), salvo que SORA_CODIGO_RESPALDO=0.

HABILIDADES
  codigo_escribir        escribe un archivo nuevo y prepara sus librerías
  codigo_modificar       cambia un archivo existente
  codigo_arreglar        EJECUTA el programa, lee el error y lo corrige (hasta N intentos)
  codigo_arreglar_visual mira una imagen (o la captura de un HTML) y corrige lo que se ve mal
  imagen_ver             describe o responde sobre una imagen de la carpeta
  codigo_deshacer        vuelve a la versión anterior de un archivo
  codigo_explicar        explica qué hace un archivo

SEGURIDAD
  * Con un proyecto activo es imposible escribir fuera de él (modulo_proyectos.preparar_archivo).
  * Antes de sobrescribir o modificar se guarda una copia en respaldos/ (las últimas 20 por archivo).
  * Un cambio que deja el archivo truncado o con error de sintaxis (Python) NO se guarda.
  * El código solo se ejecuta si no tiene operaciones delicadas, o si el señor lo confirma.
"""
import datetime
import hashlib
import os
import re
import shutil
import tempfile
import time

import requests

from sora_comun import a_texto, a_int, normalizar, ruta
import modulo_cerebro
import modulo_proyectos
import modulo_ejecucion as EJ
import modulo_entorno

try:
    from dotenv import load_dotenv
    load_dotenv(dotenv_path=ruta(".env"))
except ImportError:
    pass

CODESTRAL_KEY = os.getenv("CODESTRAL_API_KEY", "")
CODESTRAL_URL = os.getenv("CODESTRAL_URL", "https://codestral.mistral.ai/v1/chat/completions")
CODESTRAL_MODEL = os.getenv("CODESTRAL_MODEL", "codestral-latest")
USAR_RESPALDO = os.getenv("SORA_CODIGO_RESPALDO", "1") != "0"
RUTA_RESPALDO = ["gemini", "openrouter", "mistral", "groq"]

MAX_TOKENS = 3500
MAX_LECTURA = 40000            # caracteres de un archivo que se envían al modificarlo
CARPETA_RESPALDOS = ruta("respaldos")
MAX_RESPALDOS = 20
EXT_IMAGEN = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp")

_codestral_bloqueado_hasta = 0.0

if not CODESTRAL_KEY:
    print("[Aviso] No hay CODESTRAL_API_KEY en .env: el código se escribirá con los cerebros de respaldo.")

_LENGUAJES = {".py": "Python", ".js": "JavaScript", ".ts": "TypeScript", ".html": "HTML", ".css": "CSS",
              ".sh": "Bash", ".fish": "fish", ".c": "C", ".cpp": "C++", ".h": "C", ".java": "Java", ".rs": "Rust",
              ".go": "Go", ".lua": "Lua", ".json": "JSON", ".md": "Markdown", ".kt": "Kotlin", ".cs": "C#",
              ".php": "PHP", ".rb": "Ruby", ".sql": "SQL", ".yml": "YAML", ".yaml": "YAML", ".toml": "TOML"}
_EXTENSIONES = {"python": ".py", "javascript": ".js", "js": ".js", "typescript": ".ts", "html": ".html",
                "css": ".css", "bash": ".sh", "shell": ".sh", "fish": ".fish", "c": ".c", "c++": ".cpp",
                "cpp": ".cpp", "java": ".java", "rust": ".rs", "go": ".go", "lua": ".lua", "kotlin": ".kt",
                "c#": ".cs", "php": ".php", "ruby": ".rb", "sql": ".sql"}

_FORMATO = ("Respondes ÚNICAMENTE con el archivo COMPLETO dentro de UN solo bloque de código, sin explicaciones "
            "antes ni después, sin marcadores tipo \"...\" ni \"resto del código\".")

SISTEMA_ESCRIBIR = ("Eres un programador experto escribiendo código para el señor.\n" + _FORMATO + "\n"
                    "Lenguaje: __LENGUAJE__. El código debe funcionar tal cual al ejecutarlo; comentarios y docstrings en español, "
                    "breves; incluye los imports necesarios; nombres claros; maneja los errores previsibles; no inventes librerías; "
                    "si usa otros archivos del proyecto, respeta los nombres que ya existen. En Python, usa "
                    "if __name__ == \"__main__\": para el punto de entrada.\n\n__ENTORNO__")

SISTEMA_MODIFICAR = ("Eres un programador experto modificando código del señor. Recibes un archivo COMPLETO y un cambio a hacer.\n"
                     + _FORMATO + "\nConserva todo lo que no tenga que cambiar (estilo, comentarios, orden); el resultado debe "
                     "funcionar; comentarios en español.\n\n__ENTORNO__")

SISTEMA_ARREGLAR = ("Eres un programador experto depurando. Recibes un archivo COMPLETO y la salida de error que dio al "
                    "ejecutarlo. Corrige la CAUSA del error con el cambio mínimo necesario, sin reescribir lo que funciona.\n"
                    + _FORMATO + "\nSi el error indica que falta una librería, no cambies el código para evitarla: usa la librería "
                    "correcta y real.\n\n__ENTORNO__")

SISTEMA_CORREGIR = ("Eres un programador experto. Recibes un archivo con un error de sintaxis y debes devolverlo corregido.\n"
                    + _FORMATO)

SISTEMA_EXPLICAR = ("Explica en español, con tono claro y cercano, qué hace el código que te paso y cómo está organizado. "
                    "Máximo 6 oraciones, sin markdown, sin listas, sin emojis, para leerse en voz alta.")


# ==========================================
# LLAMADAS AL MODELO DE CÓDIGO
# ==========================================
def _texto_de_respuesta(datos):
    contenido = datos["choices"][0]["message"].get("content")
    return modulo_cerebro._texto_de_contenido(contenido)


def _llamar_codestral(sistema, prompt):
    global _codestral_bloqueado_hasta
    if not CODESTRAL_KEY or time.time() < _codestral_bloqueado_hasta:
        return None
    inicio = time.time()
    try:
        r = requests.post(CODESTRAL_URL,
                          headers={"Authorization": f"Bearer {CODESTRAL_KEY}", "Content-Type": "application/json"},
                          json={"model": CODESTRAL_MODEL, "temperature": 0.2, "max_tokens": MAX_TOKENS,
                                "messages": [{"role": "system", "content": sistema},
                                             {"role": "user", "content": prompt}]},
                          timeout=(5, 120))
        if r.status_code == 200:
            texto = _texto_de_respuesta(r.json()).strip()
            if texto:
                print(f" -> [CODESTRAL] respondió en {round(time.time() - inicio, 2)}s.")
                return texto
            print("     [X] Fallo en [CODESTRAL]: respuesta vacía")
            return None
        print(f"     [X] Fallo en [CODESTRAL]: HTTP {r.status_code}: {r.text[:160]}")
        if r.status_code in (401, 402, 403):
            _codestral_bloqueado_hasta = float("inf")
            print("     [!] La clave de [CODESTRAL] fue rechazada. La desactivo hasta que reinicie Sora; "
                  "revise CODESTRAL_API_KEY (y CODESTRAL_URL) en su .env.")
        elif r.status_code == 429:
            _codestral_bloqueado_hasta = time.time() + 30
            print("     [!] [CODESTRAL] llegó a su límite de uso; lo salto durante 30 s.")
    except (requests.RequestException, ValueError, KeyError, IndexError) as e:
        print(f"     [X] Fallo en [CODESTRAL]: {str(e)[:160]}")
    return None


def generar(sistema, prompt):
    """Devuelve el texto del modelo de código, o None si no hubo respuesta."""
    sistema = sistema.replace("__ENTORNO__", modulo_entorno.texto_codigo())
    texto = _llamar_codestral(sistema, prompt)
    if texto:
        return texto
    if not USAR_RESPALDO:
        return None
    return modulo_cerebro.consultar(sistema, prompt, ruta=RUTA_RESPALDO, max_tokens=MAX_TOKENS,
                                    usar_historial=False, timeout=90)


_RE_BLOQUE = re.compile(r"```[\w+#.-]*[ \t]*\n(.*?)```", re.S)


def extraer_codigo(texto):
    """Saca el código del bloque ``` ```; tolera respuestas sin cerco o cortadas a media respuesta."""
    bloques = _RE_BLOQUE.findall(texto or "")
    if bloques:
        return max(bloques, key=len).rstrip() + "\n"
    t = (texto or "").strip()
    t = re.sub(r"^```[\w+#.-]*[ \t]*\n", "", t)
    t = re.sub(r"\n```\s*$", "", t)
    return t.rstrip() + "\n"


def _error_python(codigo, nombre):
    """Texto del error de sintaxis si es Python y no compila; None si está bien (o no es Python)."""
    if not nombre.endswith(".py"):
        return None
    try:
        compile(codigo, nombre, "exec")
    except SyntaxError as e:
        return f"{e.msg} (línea {e.lineno})"
    except (ValueError, OverflowError) as e:
        return str(e)
    return None


def _corregir_si_hace_falta(codigo, nombre):
    """Si es Python con error de sintaxis, pide UNA corrección. Devuelve (codigo, error_restante)."""
    error = _error_python(codigo, nombre)
    if not error:
        return codigo, None
    print(f"[Código] {nombre} tiene un error de sintaxis ({error}); pido una corrección.")
    texto = generar(SISTEMA_CORREGIR, f"Archivo {nombre}. Error de Python: {error}\n\n```\n{codigo}\n```")
    if texto:
        arreglado = extraer_codigo(texto)
        return arreglado, _error_python(arreglado, nombre)
    return codigo, error


# ==========================================
# ARCHIVOS, RESPALDOS
# ==========================================
def _huella(destino):
    return hashlib.sha1(os.path.realpath(destino).encode("utf-8")).hexdigest()[:6]


def _respaldos_de(destino):
    """Respaldos de ese archivo (el más viejo primero)."""
    prefijo = f"{os.path.basename(destino)}.{_huella(destino)}."
    try:
        return sorted(os.path.join(CARPETA_RESPALDOS, n) for n in os.listdir(CARPETA_RESPALDOS)
                      if n.startswith(prefijo) and n.endswith(".bak"))
    except OSError:
        return []


def _respaldar(destino):
    """Copia el archivo actual a respaldos/ antes de tocarlo. Devuelve la ruta del respaldo o None."""
    try:
        os.makedirs(CARPETA_RESPALDOS, exist_ok=True)
        sello = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        copia = os.path.join(CARPETA_RESPALDOS, f"{os.path.basename(destino)}.{_huella(destino)}.{sello}.bak")
        shutil.copy2(destino, copia)
        for viejo in _respaldos_de(destino)[:-MAX_RESPALDOS]:
            try:
                os.remove(viejo)
            except OSError:
                pass
        return copia
    except OSError as e:
        print(f"[Código] No pude hacer el respaldo: {e}")
        return None


def _escribir(destino, codigo):
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    tmp = destino + ".sora_tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(codigo)
    os.replace(tmp, destino)
    if codigo.startswith("#!"):
        os.chmod(destino, 0o755)          # un script con shebang queda ejecutable


def _leer(destino):
    try:
        with open(destino, "r", encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def _lenguaje(p, nombre):
    explicito = normalizar(a_texto(p.get("lenguaje")))
    if explicito:
        return explicito
    return _LENGUAJES.get(os.path.splitext(nombre)[1].lower(), "Python")


def _nombre_predeterminado(p):
    return "main" + _EXTENSIONES.get(normalizar(a_texto(p.get("lenguaje"))), ".py")


def _destino_escribir(p):
    nombre = a_texto(p.get("archivo")) or _nombre_predeterminado(p)
    return modulo_proyectos.preparar_archivo(nombre, p.get("carpeta"), p.get("ubicacion"))


def _mostrar(ctx, titulo, codigo):
    if ctx.get("mostrar") and len(codigo) <= 8000:
        ctx["mostrar"](f"{titulo}:\n{codigo}")


def _voz(t):
    return str(t).replace("_", " ")


# ==========================================
# ESCRIBIR
# ==========================================
def _confirmar_escribir(p):
    destino, err = _destino_escribir(p)
    if destino and os.path.isfile(destino):
        return (f"Señor, el archivo {_voz(os.path.basename(destino))} ya existe. ¿Lo reescribo? "
                "Guardaré una copia del actual antes.")
    return f"¿Creo el archivo de código {destino}?" if destino else None


def _codigo_escribir(p, hablar, ctx):
    descripcion = a_texto(p.get("descripcion"))
    if not descripcion:
        hablar("¿Qué código desea que escriba, señor?")
        return False
    destino, err = _destino_escribir(p)
    if err:
        hablar(err)
        return False
    nombre = os.path.basename(destino)
    lenguaje = _lenguaje(p, nombre)
    arbol = modulo_proyectos.resumen_arbol()

    hablar("Escribiendo el código, señor. Un momento.")
    prompt = (f"Archivo a crear: {nombre}\n"
              + (f"Archivos que ya tiene el proyecto:\n{arbol}\n" if arbol else "")
              + f"\nQué debe hacer:\n{descripcion}")
    texto = generar(SISTEMA_ESCRIBIR.replace("__LENGUAJE__", lenguaje), prompt)
    if not texto:
        hablar("No pude conseguir el código, señor: ningún modelo respondió. Revise su conexión o la CODESTRAL_API_KEY.")
        return False
    codigo = extraer_codigo(texto)
    if len(codigo.strip()) < 3:
        hablar("El modelo devolvió algo vacío, señor. Inténtelo de nuevo.")
        return False
    codigo, error = _corregir_si_hace_falta(codigo, nombre)

    existia = os.path.exists(destino)
    if existia:
        _respaldar(destino)
    try:
        _escribir(destino, codigo)
    except OSError as e:
        print(f"[Código] {e}")
        hablar("No pude guardar el archivo, señor. Revise los permisos de esa carpeta.")
        return False

    lineas = codigo.count("\n")
    donde = modulo_proyectos._lugar(os.path.dirname(destino))
    mensaje = f"Listo, señor. Escribí {lineas} líneas en {_voz(nombre)}, en {donde}."
    if error:
        mensaje += f" Ojo: Python marca un error de sintaxis, {error}. Pídame que lo repare."
    hablar(mensaje)
    _mostrar(ctx, nombre, codigo)
    if not existia:
        modulo_proyectos.abrir_en_gestor(destino)

    return not error and os.path.isfile(destino)


# ==========================================
# MODIFICAR
# ==========================================
def _aplicar_cambio(destino, cambio, hablar, ctx, sistema=SISTEMA_MODIFICAR, etiqueta_cambio="Cambio a realizar",
                    silencioso=False):
    """Pide al modelo el archivo completo modificado y lo guarda si pasa las comprobaciones.
    Devuelve True si el archivo quedó modificado."""
    original = _leer(destino)
    if original is None:
        hablar("No pude leer ese archivo como texto, señor.")
        return False
    if len(original) > MAX_LECTURA:
        hablar("Ese archivo es demasiado grande para modificarlo de una sola vez, señor. Dígame qué función concreta tocar.")
        return False
    nombre = os.path.basename(destino)
    texto = generar(sistema, f"Archivo: {nombre}\n\n{etiqueta_cambio}:\n{cambio}\n\nContenido actual:\n```\n{original}\n```")
    if not texto:
        hablar("No pude conseguir el cambio, señor: ningún modelo respondió. No toqué el archivo.")
        return False
    nuevo = extraer_codigo(texto)
    if len(original) > 800 and len(nuevo) < 0.5 * len(original):
        hablar("El resultado parece incompleto, señor, así que no lo guardé. Su archivo sigue como estaba.")
        _mostrar(ctx, nombre + " (propuesta descartada)", nuevo)
        return False
    nuevo, error = _corregir_si_hace_falta(nuevo, nombre)
    if error:
        hablar(f"El cambio dejó un error de sintaxis, {error}. No lo guardé, señor; su archivo sigue intacto. "
               "Dejé la propuesta en el chat.")
        _mostrar(ctx, nombre + " (propuesta con error)", nuevo)
        return False
    if nuevo.strip() == original.strip():
        hablar("El modelo no encontró nada que cambiar, señor.")
        return False
    _respaldar(destino)
    try:
        _escribir(destino, nuevo)
    except OSError as e:
        print(f"[Código] {e}")
        hablar("No pude guardar el cambio, señor. Revise los permisos.")
        return False
    if not silencioso:
        hablar(f"Hecho, señor. Modifiqué {_voz(nombre)} y guardé una copia del anterior.")
        _mostrar(ctx, nombre, nuevo)
    return True


def _codigo_modificar(p, hablar, ctx):
    archivo = a_texto(p.get("archivo"))
    cambio = a_texto(p.get("cambio"))
    if not archivo or not cambio:
        hablar("Dígame qué archivo y qué cambio quiere, señor.")
        return
    destino, err = EJ.resolver_archivo(archivo, p.get("carpeta"), p.get("ubicacion"))
    if err:
        hablar(err)
        return
    hablar(f"Modificando {_voz(os.path.basename(destino))}, señor. Un momento.")
    return _aplicar_cambio(destino, cambio, hablar, ctx)


def _confirmar_arreglar(p):
    pregunta = EJ._confirmar_ejecutar(p)
    if pregunta:
        return pregunta + " También se enviará el error al proveedor de código y se propondrán cambios en el proyecto."


def _corregir_por_error(destino, salida, hablar, ctx):
    return _aplicar_cambio(destino, f"Salida de error al ejecutarlo:\n{salida[-3500:]}", hablar, ctx,
                           sistema=SISTEMA_ARREGLAR, etiqueta_cambio="Error", silencioso=True)


def _codigo_arreglar(p, hablar, ctx):
    destino, err = EJ.resolver_archivo(p.get("archivo"), p.get("carpeta"))
    if err:
        hablar(err)
        return
    if destino.endswith((".html", ".htm", ".css")):
        hablar("Ese archivo no da errores al ejecutarse, señor. Si algo se ve mal, pásame una imagen y dígame: repara lo visual.")
        return
    if not destino.endswith((".py", ".sh", ".js", ".fish")):
        hablar("No sé ejecutar ese tipo de archivo para probarlo, señor.")
        return
    intentos = max(1, min(a_int(p.get("intentos"), 3), 5))
    segundos = max(2, min(a_int(p.get("segundos"), EJ.SEGUNDOS_POR_DEFECTO), 120))
    nombre = os.path.basename(destino)
    hablar(f"Voy a ejecutar {_voz(nombre)} y reparar lo que falle, señor. Hasta {intentos} intentos.")

    vistos = set()
    ultimo = None
    from modulo_permisos import Vigencia
    from modulo_inteligencia import interpretar_confirmacion
    vigencia = Vigencia(("MODULO_CODIGO", "MODULO_EJECUCION", "ACCION_CODIGO_ARREGLAR"))
    for n in range(1, intentos + 1):
        if n > 1:
            preguntar = ctx.get("preguntar")
            revision = EJ.revision_archivo(destino)
            if not preguntar or interpretar_confirmacion(preguntar(f"¿Pruebo la versión modificada de {destino}?") or "") is not True:
                hablar("Reparación en pausa. Puedes revisar el archivo y pedir otra ejecución.")
                return False
            if revision != EJ.revision_archivo(destino):
                hablar("Cambió el archivo. Vuelve a pedir la ejecución.")
                return False
        if not vigencia.permite():
            hablar("La ejecución está desactivada.")
            return False
        res = EJ.ejecutar_archivo(destino, segundos)
        tipo, detalle = EJ.clasificar(res)
        ultimo = (res, detalle)
        if tipo == "ok":
            if res["vivo"]:
                hablar(f"Listo, señor. {_voz(nombre)} arranca y se mantiene funcionando sin errores"
                       + (f" después de {n - 1} {'reparación' if n - 1 == 1 else 'reparaciones'}." if n > 1 else "."))
            else:
                hablar(f"Listo, señor. {_voz(nombre)} se ejecuta sin errores"
                       + (f" después de {n - 1} {'reparación' if n - 1 == 1 else 'reparaciones'}." if n > 1 else "."))
            if res["salida"] and ctx.get("mostrar"):
                ctx["mostrar"](f"Salida de {nombre}:\n{res['salida']}")
            return
        if tipo == "entrada":
            hablar("El programa pide datos por teclado, así que no puedo probarlo solo, señor. No encontré otros errores.")
            return
        if tipo == "no_ejecuta":
            hablar(f"No pude ejecutarlo, señor: {detalle}")
            return
        if tipo == "modulo":
            hablar(f"Falta {detalle}. Solicita la instalación por separado.")
            return False
        # error en el código
        if detalle in vistos:
            hablar("El mismo error se repite, señor; me detengo para no dar vueltas. El detalle quedó en el chat.")
            break
        vistos.add(detalle)
        culpable = EJ.archivo_culpable(res["salida"], destino)
        if culpable != destino:
            hablar(f"Intento {n}: {detalle}. El fallo está en {_voz(os.path.basename(culpable))}; lo corrijo.")
        else:
            hablar(f"Intento {n}: {detalle}. Corrigiendo.")
        if not vigencia.permite() or os.path.realpath(culpable) != os.path.realpath(destino):
            hablar("No modificaré otro archivo sin una petición nueva.")
            return False
        if not _corregir_por_error(culpable, res["salida"], hablar, ctx):
            break
    else:
        hablar(f"Tras {intentos} intentos {_voz(nombre)} sigue fallando, señor.")
    if ultimo and ctx.get("mostrar") and ultimo[0]["salida"]:
        ctx["mostrar"](f"Última salida de {nombre}:\n{ultimo[0]['salida']}")


# ==========================================
# IMÁGENES Y ARREGLO VISUAL
# ==========================================
_RECIENTE = {"", "reciente", "la reciente", "ultima", "la ultima", "mas reciente", "la mas reciente", "la imagen",
             "imagen", "la captura", "captura", "la foto", "foto", "la ultima imagen", "la imagen mas reciente"}


def _imagenes_en(directorio, recursivo):
    salida = []
    if recursivo:
        for dirpath, dirs, files in os.walk(directorio):
            dirs[:] = [d for d in dirs if d not in modulo_proyectos._IGNORAR]
            salida += [os.path.join(dirpath, n) for n in files if n.lower().endswith(EXT_IMAGEN)]
    else:
        try:
            salida = [os.path.join(directorio, n) for n in os.listdir(directorio) if n.lower().endswith(EXT_IMAGEN)]
        except OSError:
            pass
    return salida


def _elegir_imagen(nombre, referencia):
    """Ruta de la imagen pedida (por nombre) o la más reciente; busca en el proyecto o junto a `referencia`."""
    raiz = modulo_proyectos.raiz_proyecto()
    zona = raiz or (os.path.dirname(referencia) if referencia else modulo_proyectos.HOME)
    candidatas = _imagenes_en(zona, recursivo=bool(raiz))
    n = normalizar(nombre)
    if n in _RECIENTE:
        return max(candidatas, key=os.path.getmtime) if candidatas else None
    if os.path.isabs(nombre) and os.path.isfile(nombre) and nombre.lower().endswith(EXT_IMAGEN):
        return nombre if (not raiz or modulo_proyectos._dentro(nombre, raiz)) else None
    base = n.replace("_", " ")
    for c in candidatas:
        archivo = normalizar(os.path.basename(c)).replace("_", " ")
        if archivo == base or os.path.splitext(archivo)[0] == os.path.splitext(base)[0]:
            return c
    for c in candidatas:                      # coincidencia parcial: 'pegado' -> 'archivo pegado.png'
        if base and base in normalizar(os.path.basename(c)).replace("_", " "):
            return c
    return None


def _ver_imagen(cliente, imagen, instruccion):
    """Pregunta a Gemini (visión) sobre una imagen. Devuelve texto o None."""
    try:
        from PIL import Image
        with Image.open(imagen) as im:
            im = im.convert("RGB")
            im.thumbnail((1600, 1600))
            respuesta = cliente.models.generate_content(model=modulo_cerebro.GEMINI_MODEL, contents=[instruccion, im])
        return (respuesta.text or "").strip() or None
    except Exception as e:
        print(f"[Código] Error de visión: {e}")
        return None


_NAVEGADORES_CHROMIUM = ["brave", "brave-browser", "chromium", "google-chrome-stable", "google-chrome", "chrome"]


def capturar_html(archivo, ancho=1280, alto=800):
    """Captura de cómo se ve un .html con un navegador sin ventana. Devuelve la ruta del PNG o None."""
    salida = os.path.join(tempfile.gettempdir(), f"sora_html_{int(time.time())}.png")
    url = "file://" + os.path.abspath(archivo)
    perfil = tempfile.mkdtemp(prefix="sora_perfil_")
    try:
        for exe in _NAVEGADORES_CHROMIUM:
            ruta_exe = shutil.which(exe)
            if not ruta_exe:
                continue
            argv = [ruta_exe, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={perfil}",
                    f"--screenshot={salida}", f"--window-size={ancho},{alto}", "--virtual-time-budget=3000", url]
            EJ._correr_simple(argv, 45)
            if os.path.isfile(salida) and os.path.getsize(salida) > 0:
                return salida
        firefox = shutil.which("firefox")
        if firefox:
            EJ._correr_simple([firefox, "--headless", "--no-remote", "-profile", perfil,
                               "--screenshot", salida, f"--window-size={ancho},{alto}", url], 60)
            if os.path.isfile(salida) and os.path.getsize(salida) > 0:
                return salida
    finally:
        shutil.rmtree(perfil, ignore_errors=True)
    return None


def _imagen_ver(p, hablar, ctx):
    cliente = ctx.get("gemini_client")
    if not cliente:
        hablar("Señor, mi conexión visual con Gemini está interrumpida. Revise su GEMINI_API_KEY.")
        return
    referencia = None
    if modulo_proyectos.activo():
        referencia = modulo_proyectos.directorio_actual()
    imagen = _elegir_imagen(a_texto(p.get("imagen")), referencia and os.path.join(referencia, "x"))
    if not imagen:
        hablar("No encontré esa imagen en la carpeta del proyecto, señor." if modulo_proyectos.activo()
               else "No encontré esa imagen, señor. Dígame su nombre completo o actívame un proyecto donde esté.")
        return
    pregunta = a_texto(p.get("pregunta"))
    hablar(f"Mirando {_voz(os.path.basename(imagen))}, un segundo...")
    instruccion = ("Eres Sora, asistente personal por voz. Respondes en español, breve (máximo 4 oraciones), sin markdown "
                   "ni listas, para ser leído en voz alta. "
                   + (f"Mira esta imagen y responde: {pregunta}" if pregunta else "Describe de forma breve y útil lo que ves."))
    texto = _ver_imagen(cliente, imagen, instruccion)
    hablar(texto or "No logré distinguir nada claro en la imagen, señor.")


_INSTRUCCION_VISUAL = ("Eres un revisor visual de interfaces. La imagen muestra cómo se ve AHORA el programa del archivo {nombre}.\n"
                       "{problema}\nCódigo actual del archivo:\n```\n{codigo}\n```\n"
                       "Lista de forma concreta y técnica (máximo 10 puntos) los defectos visuales que ves (elementos duplicados, "
                       "mal ubicados, cortados o desalineados, colores ilegibles, texto que no cabe, tamaños raros...) y qué debe "
                       "cambiarse EN EL CÓDIGO para corregirlos. Si no ves ningún defecto responde exactamente: SIN_DEFECTOS. "
                       "No reescribas el archivo completo.")


def _codigo_arreglar_visual(p, hablar, ctx):
    cliente = ctx.get("gemini_client")
    if not cliente:
        hablar("Señor, mi conexión visual con Gemini está interrumpida. Revise su GEMINI_API_KEY.")
        return
    destino, err = EJ.resolver_archivo(p.get("archivo"), p.get("carpeta"))
    if err:
        hablar(err)
        return
    codigo = _leer(destino)
    if codigo is None or len(codigo) > MAX_LECTURA:
        hablar("No pude leer ese archivo o es demasiado grande, señor.")
        return
    nombre = os.path.basename(destino)
    problema = a_texto(p.get("problema"))
    imagen_pedida = a_texto(p.get("imagen"))
    es_html = destino.lower().endswith((".html", ".htm"))
    pasadas = 2 if es_html else 1
    descripcion_problema = f"El señor dice: {problema}" if problema else "El señor pidió reparar lo que se vea mal."

    hecho = False
    sin_verificar = False
    for pasada in range(1, pasadas + 1):
        capturada = False
        if pasada == 1 and imagen_pedida:
            imagen = _elegir_imagen(imagen_pedida, destino)
            if not imagen:
                hablar("No encontré esa imagen en el proyecto, señor.")
                return
        elif es_html:
            hablar("Abriendo la página para ver cómo se ve, señor." if pasada == 1 else "Comprobando cómo quedó.")
            imagen = capturar_html(destino)
            capturada = True
            if not imagen:
                if pasada == 1:
                    imagen = _elegir_imagen("", destino)       # sin navegador sin ventana: la imagen más reciente
                if not imagen and pasada > 1:
                    sin_verificar = True                       # el arreglo ya se hizo; solo falta comprobarlo
                    break
                if not imagen:
                    hablar("No pude capturar la página ni encontré una imagen de referencia, señor. "
                           "Ponga una captura en la carpeta del proyecto y dígame: repara lo visual con esa imagen.")
                    return
        else:
            imagen = _elegir_imagen("", destino)
            if not imagen:
                hablar("No encontré ninguna imagen en la carpeta del proyecto, señor. Ponga una captura ahí y repítamelo.")
                return
        if pasada == 1:
            hablar(f"Analizando {'la captura' if capturada else _voz(os.path.basename(imagen))}, señor.")
        analisis = _ver_imagen(cliente, imagen, _INSTRUCCION_VISUAL.format(
            nombre=nombre, problema=descripcion_problema, codigo=codigo))
        if not analisis:
            hablar("No pude analizar la imagen, señor.")
            return
        if analisis.strip().upper().startswith("SIN_DEFECTOS"):
            hablar("Ya no veo defectos visuales, señor." if hecho else "No veo defectos visuales en la imagen, señor.")
            return
        if ctx.get("mostrar"):
            ctx["mostrar"](f"Defectos que veo en {nombre}:\n{analisis}")
        cambio = (f"{descripcion_problema}\nAnálisis visual de la captura (hecho por un modelo de visión):\n{analisis}\n"
                  "Corrige solo lo necesario para resolver esos defectos visuales; conserva el funcionamiento.")
        hablar("Corrigiendo lo visual, señor." if pasada == 1 else "Aún queda algo; lo ajusto.")
        if not _aplicar_cambio(destino, cambio, hablar, ctx, etiqueta_cambio="Corrección visual", silencioso=True):
            return
        hecho = True
        codigo = _leer(destino) or codigo
    if hecho:
        hablar(f"Listo, señor. Corregí lo visual de {_voz(nombre)} y guardé una copia del anterior. "
               + ("No pude volver a capturar la página para comprobar el resultado; échele un vistazo. " if sin_verificar else "")
               + "Si algo sigue mal, dígame qué y lo ajusto.")


# ==========================================
# DESHACER Y EXPLICAR
# ==========================================
def _codigo_deshacer(p, hablar, ctx):
    destino, err = EJ.resolver_archivo(p.get("archivo"), p.get("carpeta"))
    if err:
        hablar(err)
        return
    copias = _respaldos_de(destino)
    nombre = os.path.basename(destino)
    if not copias:
        hablar(f"No tengo ninguna versión anterior de {_voz(nombre)}, señor.")
        return
    ultima = copias[-1]
    try:
        os.makedirs(CARPETA_RESPALDOS, exist_ok=True)
        sello = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        shutil.copy2(destino, os.path.join(CARPETA_RESPALDOS, f"{nombre}.{_huella(destino)}.{sello}.deshecho"))
        shutil.copy2(ultima, destino)
        os.remove(ultima)
    except OSError as e:
        print(f"[Código] {e}")
        hablar("No pude restaurar la versión anterior, señor.")
        return
    quedan = len(copias) - 1
    hablar(f"Listo, señor. Volví {_voz(nombre)} a su versión anterior."
           + (f" Aún puedo retroceder {quedan} {'versión' if quedan == 1 else 'versiones'} más." if quedan else ""))


def _codigo_explicar(p, hablar, ctx):
    destino, err = EJ.resolver_archivo(p.get("archivo"), p.get("carpeta"))
    if err:
        hablar(err)
        return
    codigo = _leer(destino)
    if codigo is None:
        hablar("No pude leer ese archivo como texto, señor.")
        return
    pregunta = a_texto(p.get("pregunta"))
    hablar("Lo reviso, un momento.")
    texto = generar(SISTEMA_EXPLICAR, (f"Pregunta concreta: {pregunta}\n\n" if pregunta else "")
                    + f"Archivo {os.path.basename(destino)}:\n```\n{codigo[:MAX_LECTURA]}\n```")
    if not texto:
        hablar("No pude consultar al modelo, señor.")
        return
    texto = re.sub(r"```.*?```", "", texto, flags=re.S).strip()
    if ctx.get("mostrar"):
        ctx["mostrar"](f"Explicación de {os.path.basename(destino)}:\n{texto}")
    hablar(texto)


HABILIDADES = {
    "codigo_escribir": {
        "desc": ("ESCRIBE código (script, programa, función, página web...) con un modelo dedicado a programar y lo guarda en un "
                 "archivo del proyecto activo (o de la carpeta personal sin proyecto). La instalación se solicita por separado. Para "
                 "'escribe un script que...', 'hazme un programa en python que...', 'crea calculadora.py y escríbele código'. "
                 "SIEMPRE esta y no crear_archivo cuando haya que redactar código."),
        "params": {"descripcion": "qué debe hacer el código, completo y autosuficiente (con todos los detalles que dijo)",
                   "archivo": "(opcional) nombre con extensión, ej. 'calculadora.py'; si falta, 'main' + extensión",
                   "carpeta": "(opcional) subcarpeta donde guardarlo (relativa; se crea si no existe)",
                   "lenguaje": "(opcional) python, javascript, bash, html... por defecto python"},
        "confirmar": _confirmar_escribir, "fn": _codigo_escribir},
    "codigo_modificar": {
        "desc": ("MODIFICA un archivo de código que ya existe (agregar una función, cambiar algo). Guarda copia. Para "
                 "'agrégale X a main.py', 'cambia el color en calculadora.html'. Si falla al ejecutarse, usa codigo_arreglar."),
        "params": {"archivo": "nombre del archivo a modificar (con extensión)",
                   "cambio": "qué hay que cambiar o agregar, con detalle"},
        "confirmar": "¿Autorizas modificar el código y guardar una copia previa?", "fn": _codigo_modificar},
    "codigo_arreglar": {
        "desc": ("REPARA un programa: lo EJECUTA, lee el error de la terminal, propone una corrección y pide permiso antes de volver a "
                 "probar. La instalación de dependencias requiere una solicitud separada. Para 'repara los errores', 'no funciona', 'sale un error', 'arréglalo', 'hazlo "
                 "funcionar'. Sin nombre usa main.py o el .py más reciente."),
        "params": {"archivo": "(opcional) archivo con el problema",
                   "intentos": "(opcional) máximo de reparaciones, por defecto 3",
                   "carpeta": "(opcional) carpeta dentro del proyecto"},
        "confirmar": _confirmar_arreglar, "revision": EJ.revision_ejecucion, "fn": _codigo_arreglar},
    "codigo_arreglar_visual": {
        "desc": ("Repara lo que se ve MAL de un HTML o una interfaz: mira una imagen de la carpeta (o captura la página HTML por sí "
                 "sola), detecta los defectos visuales y corrige el código. Para 'repara lo visual', 'usa la imagen como "
                 "referencia', 'los botones están mal puestos'."),
        "params": {"archivo": "archivo a corregir (ej. calculadora.html)",
                   "problema": "(opcional) lo que el señor dice que está mal",
                   "imagen": "(opcional) nombre de la imagen de referencia, o 'reciente'; si falta y es HTML, se captura sola"},
        "confirmar": "¿Autorizas analizar la imagen con IA y modificar el archivo?", "fn": _codigo_arreglar_visual},
    "imagen_ver": {
        "desc": ("Mira una IMAGEN guardada en la carpeta del proyecto (no la pantalla) y la describe o responde sobre ella. Para "
                 "'mira la imagen del proyecto', 'qué hay en la foto X.png'. Para la pantalla usa describir_pantalla."),
        "params": {"imagen": "(opcional) nombre de la imagen o 'reciente'", "pregunta": "(opcional) qué quiere saber"},
        "fn": _imagen_ver},
    "codigo_deshacer": {
        "desc": "Devuelve un archivo de código a su versión anterior (la que Sora respaldó antes de cambiarlo). 'deshaz el último cambio'.",
        "params": {"archivo": "(opcional) archivo; sin nombre, main.py o el .py más reciente"}, "fn": _codigo_deshacer},
    "codigo_explicar": {
        "desc": "Explica por voz qué hace un archivo de código ('explícame calculadora.py', 'qué hace main.py').",
        "params": {"archivo": "(opcional) archivo a explicar", "pregunta": "(opcional) duda concreta"},
        "fn": _codigo_explicar},
}
