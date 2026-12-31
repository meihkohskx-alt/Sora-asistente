# -*- coding: utf-8 -*-
"""Navegador interno de ChatGPT para Sora (proceso aparte).

QUÉ HACE
  Abre un Chromium/Chrome/Brave SIN VENTANA (headless) con un perfil propio de Sora, entra a chatgpt.com
  con la sesión guardada en ese perfil, escribe la pregunta, espera a que ChatGPT termine y devuelve el
  texto completo de la respuesta. Sin API, sin ydotool, sin tocar el teclado ni el ratón del señor.

POR QUÉ ES UN PROCESO APARTE
  Playwright no es seguro entre hilos y Sora ya tiene Tk, PortAudio y SDL en el mismo proceso. Aquí un fallo
  del navegador no puede tumbar a Sora. modulo_ia_web.py lo lanza, le manda UNA línea de JSON por stdin y lee
  líneas JSON por stdout:
      {"ev": "estado", "fase": "...", ...}        <- avisos de progreso
      {"ev": "fin", "ok": true|false, ...}        <- resultado final (siempre es la última línea)

CONFIG (JSON por stdin)
    accion     "consulta" (por defecto) | "estado" (solo comprueba si hay sesión)
    pregunta   texto a enviar
    modo       "headless" (por defecto) | "visible" (ventana normal; sirve para pasar una verificación)
    perfil     carpeta del perfil del navegador (guarda la sesión)
    navegador  ruta del ejecutable (chromium, chrome o brave)
    url        (opcional) conversación a continuar, p. ej. https://chatgpt.com/c/...
    temporal   true = chat temporal (no queda en el historial)
    espera     segundos máximos esperando la respuesta

PRUEBA A MANO (desde la carpeta de Sora, con el Python del .venv):
    python chatgpt_navegador.py --probar "dime un dato curioso"            # headless
    python chatgpt_navegador.py --probar "hola" --visible                  # con ventana, para depurar

Si algo falla se guarda una captura en ~/.cache/sora_chatgpt_error.png y el detalle en ~/.cache/sora_chatgpt.log.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

URL_BASE = "https://chatgpt.com/"
CAJA = ("#prompt-textarea, textarea[name='prompt-textarea'], [data-testid='prompt-textarea'], "
        "div.ProseMirror[contenteditable='true']")
ASISTENTE = "[data-message-author-role='assistant'], [data-turn='assistant'], .markdown"
USUARIO = "[data-message-author-role='user'], [data-turn='user']"
STOP = ("button[data-testid='stop-button'], button[aria-label*='Stop' i], "
        "button[aria-label*='Detener' i]")
COPIAR = "[data-testid='copy-turn-action-button']"
ENVIAR = "button[data-testid='send-button']"
PERFIL_CUENTA = "[data-testid='accounts-profile-button']"
CAPTURA = os.path.expanduser("~/.cache/sora_chatgpt_error.png")

_AVISOS = re.compile(
    r"^(stay logged out|permanecer sin sesi[oó]n|continuar sin iniciar sesi[oó]n|accept all|aceptar todo|"
    r"reject non-essential|rechazar no esenciales|okay,? let.?s go|vale,? vamos|got it|entendido)$", re.I)
_CONTINUAR = re.compile(r"continue generating|continuar generando", re.I)
_LIMITE = re.compile(r"(reached (your|the) (usage |message )?limit|alcanzado (el|tu) l[ií]mite|l[ií]mite de (uso|mensajes)|"
                     r"too many requests|demasiadas solicitudes)", re.I)
_ERROR = re.compile(r"(something went wrong|algo sali[oó] mal|ocurri[oó] un error|network error|error de red)", re.I)


def emitir(**datos):
    print(json.dumps(datos, ensure_ascii=False), flush=True)


def log(texto):
    print(texto, file=sys.stderr, flush=True)


# ==========================================
# NAVEGADOR
# ==========================================
def buscar_navegador():
    pref = os.getenv("SORA_CHATGPT_NAVEGADOR", "").strip()
    for c in ([pref] if pref else []) + ["chromium", "google-chrome-stable", "google-chrome", "brave", "brave-browser"]:
        ruta = c if os.path.isabs(c) and os.access(c, os.X_OK) else shutil.which(c)
        if ruta:
            return ruta
    return None


def _version_mayor(exe):
    try:
        salida = subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=10).stdout
        m = re.search(r"(\d+)\.\d+\.\d+\.\d+", salida) or re.search(r"(\d+)\.\d+", salida)
        return m.group(1) if m else "130"
    except (OSError, subprocess.SubprocessError):
        return "130"


def _disfrazar_headless(ctx, page, mayor):
    """En headless el navegador se anuncia como 'HeadlessChrome'; se presenta como un Chrome normal (UA y client hints)."""
    ua = f"Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{mayor}.0.0.0 Safari/537.36"
    marcas = [{"brand": "Chromium", "version": mayor}, {"brand": "Google Chrome", "version": mayor},
              {"brand": "Not_A Brand", "version": "24"}]
    completas = [{"brand": b["brand"], "version": b["version"] + ".0.0.0"} for b in marcas]
    try:
        cdp = ctx.new_cdp_session(page)
        cdp.send("Emulation.setUserAgentOverride", {
            "userAgent": ua, "acceptLanguage": "es-MX,es;q=0.9,en;q=0.8",
            "userAgentMetadata": {"brands": marcas, "fullVersionList": completas, "platform": "Linux",
                                  "platformVersion": "6.0.0", "architecture": "x86", "model": "",
                                  "mobile": False, "bitness": "64"}})
    except Exception as e:
        log(f"[worker] No pude ajustar el user agent: {e}")


# ==========================================
# PÁGINA
# ==========================================
def _visible(page, selector):
    try:
        return page.locator(selector).first.is_visible()
    except Exception:
        return False


def _cerrar_avisos(page):
    """Cierra los avisos que tapan la caja: 'Stay logged out', cookies, 'Okay, let's go'..."""
    for rol in ("button", "link"):
        try:
            loc = page.get_by_role(rol, name=_AVISOS)
            if loc.count() and loc.first.is_visible():
                loc.first.click(timeout=1500)
                time.sleep(0.4)
        except Exception:
            pass


def hay_desafio(page):
    """¿Está la página en una verificación anti-bot (Cloudflare)?"""
    try:
        titulo = (page.title() or "").lower()
    except Exception:
        titulo = ""
    if any(x in titulo for x in ("just a moment", "un momento", "attention required", "verify you are human")):
        return True
    try:
        return (page.locator("iframe[src*='challenges.cloudflare.com']").count() > 0
                and not _visible(page, CAJA))
    except Exception:
        return False

def diagnostico(page):
    """Qué está mostrando la página (para saber por qué no aparece la caja)."""
    try:
        titulo = page.title()
    except Exception:
        titulo = "?"
    try:
        texto = page.locator("body").inner_text(timeout=3000)[:300].replace("\n", " | ")
    except Exception:
        texto = ""
    return f"url={page.url} titulo={titulo!r} texto={texto!r}"

def esperar_caja(page, visible, limite):
    """'ok' cuando la caja de mensaje está lista; 'desafio' (solo headless) o 'tiempo'."""
    fin = time.time() + limite
    avisado = False
    while time.time() < fin:
        _cerrar_avisos(page)
        if _visible(page, CAJA):
            return "ok"
        if hay_desafio(page):
            if not visible:
                return "desafio"
            if not avisado:
                emitir(ev="estado", fase="desafio_visible")
                avisado = True
        time.sleep(0.7)
    return "desafio" if hay_desafio(page) else "tiempo"


def con_sesion(ctx, page):
    try:
        if page.locator(PERFIL_CUENTA).count() > 0:
            return True
        return any("session-token" in c.get("name", "") for c in ctx.cookies("https://chatgpt.com"))
    except Exception:
        return False



def _texto_ultimo(page, n0, pregunta=""):
    """Texto de la respuesta nueva. Primero por selectores; si no hay, lee todo <main> y toma lo que
    viene DESPUÉS de la pregunta enviada (no depende del marcado de ChatGPT)."""
    msgs = page.locator(ASISTENTE)
    try:
        n = msgs.count()
    except Exception:
        n = 0
    for i in range(n - 1, n0 - 1, -1):
        try:
            m = msgs.nth(i)
            md = m.locator(".markdown")
            t = md.last.inner_text(timeout=2000) if md.count() else m.inner_text(timeout=2000)
        except Exception:
            continue
        if t.strip():
            return t.strip()

    if not pregunta:
        return ""
    try:
        t = page.locator("main").first.inner_text(timeout=3000)
    except Exception:
        return ""
    cola = pregunta.strip()[-40:]
    i = t.rfind(cola)
    if i < 0:
        return ""
    lineas = [l.rstrip() for l in t[i + len(cola):].splitlines()
              if l.strip() and not _RUIDO_UI.match(l.strip())]
    return "\n".join(lineas).strip()

_RUIDO_UI = re.compile(r"^(chatgpt puede cometer errores|preguntar a chatgpt|pensar|gratis|aprovechar oferta|"
                       r"verifica la informaci[oó]n importante)\b", re.I)

def _pulsar_continuar(page):
    try:
        b = page.get_by_role("button", name=_CONTINUAR)
        if b.count() and b.first.is_visible():
            b.first.click(timeout=1500)
    except Exception:
        pass

def _caja_vacia(page):
    try:
        return not page.locator(CAJA).first.inner_text(timeout=1000).strip()
    except Exception:
        return False

def enviar(page, pregunta, n0, u0=None):
    url0 = page.url
    if u0 is None:
        u0 = page.locator(USUARIO).count()
    caja = page.locator(CAJA).first
    caja.click(timeout=5000)
    try:
        caja.fill(pregunta, timeout=8000)
    except Exception:
        page.keyboard.insert_text(pregunta)
    time.sleep(0.4)
    page.keyboard.press("Enter")
    inicio = time.time()
    intento_boton = False
    while time.time() - inicio < 25:
        transcurrido = time.time() - inicio
        if (_visible(page, STOP)
                or page.locator(ASISTENTE).count() > n0
                or page.locator(USUARIO).count() > u0
                or (page.url != url0 and "/c/" in page.url)
                or (transcurrido > 1.5 and _caja_vacia(page))):
            return True
        if not intento_boton and transcurrido > 6 and _visible(page, ENVIAR):
            intento_boton = True
            try:
                page.locator(ENVIAR).first.click(timeout=2000)
            except Exception:
                pass
        time.sleep(0.5)
    return False


def esperar_respuesta(page, n0, c0, limite, pregunta=""):
    """(texto, incompleto). Termina cuando el texto lleva varios segundos sin cambiar y no se está generando."""
    inicio, ultimo, estable, ult_aviso = time.time(), "", 0, 0
    while time.time() - inicio < limite:
        generando = _visible(page, STOP)
        copiar = page.locator(COPIAR).count() > c0
        texto = _texto_ultimo(page, n0, pregunta)
        _pulsar_continuar(page)
        estable = estable + 1 if (texto and texto == ultimo) else 0
        ultimo = texto
        if texto and ((not generando and (copiar or estable >= 4)) or (copiar and estable >= 8)
                      or estable >= 10):
            return texto, False
        seg = int(time.time() - inicio)
        if seg - ult_aviso >= 5:
            ult_aviso = seg
            emitir(ev="estado", fase="generando", seg=seg, chars=len(texto))
        time.sleep(1.0)
    return ultimo, True


def _captura(page):
    try:
        if page is not None:
            os.makedirs(os.path.dirname(CAPTURA), exist_ok=True)
            page.screenshot(path=CAPTURA, timeout=5000)
    except Exception:
        pass


# ==========================================
# FLUJO PRINCIPAL
# ==========================================
def _flujo(ctx, page, cfg, visible):
    accion = cfg.get("accion") or "consulta"
    destino = cfg.get("url") or (URL_BASE + ("?temporary-chat=true" if cfg.get("temporal") else ""))
    emitir(ev="estado", fase="abriendo")
    page.goto(destino, wait_until="domcontentloaded", timeout=60000)
    estado = esperar_caja(page, visible, 240 if visible else 60)
    if estado != "ok" and cfg.get("url"):                    # la conversación ya no existe: se empieza una nueva
        page.goto(URL_BASE, wait_until="domcontentloaded", timeout=60000)
        estado = esperar_caja(page, visible, 240 if visible else 60)
    if estado != "ok":
        _captura(None if cfg.get("correo") else page)
        diag = diagnostico(page)
        log(f"[worker] Sin caja de mensaje ({estado}): {diag}")
        return {"ok": False, "codigo": "sin_caja" if estado == "tiempo" else estado, "detalle": diag}

    sesion = con_sesion(ctx, page)
    if accion == "estado":
        return {"ok": True, "con_sesion": sesion}

    pregunta = (cfg.get("pregunta") or "").strip()
    if not pregunta:
        return {"ok": False, "codigo": "sin_pregunta"}

    time.sleep(1.5)                                          # que termine de pintarse el historial si es una conversación previa
    n0 = page.locator(ASISTENTE).count()
    c0 = page.locator(COPIAR).count()
    if not enviar(page, pregunta, n0):
        _captura(None if cfg.get("correo") else page)
        return {"ok": False, "codigo": "no_envio", "con_sesion": sesion}
    emitir(ev="estado", fase="enviada")

    texto, incompleto = esperar_respuesta(page, n0, c0, int(cfg.get("espera") or 240), pregunta)
    base = {"con_sesion": sesion, "url": page.url, "texto": texto}
    if not texto:
        _captura(None if cfg.get("correo") else page)
        return {"ok": False, "codigo": "tiempo" if incompleto else "error", **base}
    if len(texto) < 700 and _LIMITE.search(texto):
        return {"ok": False, "codigo": "limite", **base}
    if len(texto) < 300 and _ERROR.search(texto):
        _captura(None if cfg.get("correo") else page)
        return {"ok": False, "codigo": "error_chatgpt", **base}
    if incompleto:
        return {"ok": False, "codigo": "tiempo", **base}
    return {"ok": True, **base}


def ejecutar(cfg):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        return {"ok": False, "codigo": "sin_playwright"}
    if cfg.get("correo"):
        # Contexto efímero de consulta sin perfil personal ni capturas de diagnóstico.
        with sync_playwright() as p:
            navegador = p.chromium.launch(headless=True, executable_path=cfg.get("navegador") or buscar_navegador())
            try:
                ctx = navegador.new_context(locale="es-MX", accept_downloads=False)
                return _flujo(ctx, ctx.new_page(), cfg, False)
            finally:
                navegador.close()
    exe = cfg.get("navegador") or buscar_navegador()
    if not exe:
        return {"ok": False, "codigo": "sin_navegador"}
    visible = cfg.get("modo") == "visible"
    perfil = os.path.expanduser(cfg.get("perfil") or "~/.config/sora/chatgpt_perfil")
    os.makedirs(perfil, exist_ok=True)
    args = ["--disable-blink-features=AutomationControlled", "--no-first-run", "--no-default-browser-check",
            "--password-store=basic", "--lang=es-MX"]
    opciones = {"headless": not visible, "args": args, "ignore_default_args": ["--enable-automation"],
                "locale": "es-MX"}
    if visible:
        opciones["no_viewport"] = True
    else:
        opciones["viewport"] = {"width": 1280, "height": 900}

    with sync_playwright() as p:
        ctx, page = None, None
        try:
            ctx = p.chromium.launch_persistent_context(perfil, executable_path=exe, **opciones)
            ctx.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined});")
            page = ctx.pages[0] if ctx.pages else ctx.new_page()
            if not visible:
                _disfrazar_headless(ctx, page, _version_mayor(exe))
            return _flujo(ctx, page, cfg, visible)
        except Exception as e:
            texto = str(e)
            log(f"[worker] Error: {texto}")
            _captura(page)
            codigo = "perfil_en_uso" if re.search(r"ProcessSingleton|profile.{0,40}in use|SingletonLock", texto, re.I) else "error"
            return {"ok": False, "codigo": codigo, "detalle": texto[:400]}
        finally:
            try:
                if ctx:
                    ctx.close()
            except Exception:
                pass


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if len(sys.argv) > 1 and sys.argv[1] == "--probar":
        cfg = {"accion": "consulta", "pregunta": sys.argv[2] if len(sys.argv) > 2 else "Hola, ¿me escuchas?",
               "modo": "visible" if "--visible" in sys.argv else "headless", "espera": 240}
    else:
        cfg = json.loads(sys.stdin.readline() or "{}")
    try:
        resultado = ejecutar(cfg)
    except Exception as e:
        log(f"[worker] Error inesperado: {e}")
        resultado = {"ok": False, "codigo": "error", "detalle": str(e)[:400]}
    emitir(ev="fin", **resultado)


if __name__ == "__main__":
    main()
