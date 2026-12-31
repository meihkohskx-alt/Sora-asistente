"""Planificación de Atlas y consultas de NOVA. Los resultados web nunca generan acciones."""
import html
import json
import re
import threading
from urllib.parse import quote

import requests

import modulo_agente as agente
from modulo_permisos import Vigencia
import modulo_cerebro
from modulo_memoria import sensible
from sora_comun import normalizar

TIPOS = ("enciclopedia", "estudios", "noticias", "software")
NIVELES = {"rapida":"quick", "breve":"quick", "profunda":"deep", "a fondo":"deep",
           "en profundidad":"deep", "":"standard"}


def orden(cmd):
    m = re.fullmatch(r"(?:investiga(?:ci[oó]n)?(?: (a fondo|en profundidad|profunda|r[aá]pida|breve))?"
                     r"|(?:inicia |activa )?(?:el )?agente (atlas|aut[oó]nomo))"
                     r"[ :]+(?:sobre )?(.+)", cmd.strip(" ¿?¡!."), re.I)
    if m and (m[1] or m[2] or not normalizar(cmd).startswith(
            ("investiga cada dia", "investiga diariamente", "investiga en chatgpt"))):
        return m[3], "deep" if m[2] else NIVELES[normalizar(m[1])], bool(m[2])


def _json(url, **params):
    r = requests.get(url, params=params, timeout=(3, 7), allow_redirects=False,
                     headers={"User-Agent":"SoraLocal/1.0 (personal research)"})
    r.raise_for_status()
    return r.json()


def fuentes(tipo, tema):
    if tipo == "noticias":
        from aportes.nova import _fetch_google_news_rss
        for n in _fetch_google_news_rss(tema):
            yield n["title"], n["summary"], n.get("link", "")
    elif tipo == "enciclopedia":
        datos = _json("https://es.wikipedia.org/w/api.php", action="query", list="search",
                      srsearch=tema, srlimit=3, format="json")
        for r in datos["query"]["search"]:
            yield r["title"], r["snippet"], "https://es.wikipedia.org/?curid=" + str(int(r["pageid"]))
    elif tipo == "estudios":
        datos = _json("https://api.crossref.org/works", **{"query.bibliographic":tema,"rows":3,
                      "select":"title,DOI,abstract,published,container-title"})
        for r in datos["message"]["items"]:
            if r.get("title") and r.get("DOI"):
                revista = ", ".join(r.get("container-title", []))
                yield r["title"][0], revista + " " + r.get("abstract",""), "https://doi.org/"+quote(r["DOI"])
    elif tipo == "software":
        for r in _json("https://api.github.com/search/repositories", q=tema, per_page=3)["items"]:
            yield r["full_name"], r.get("description") or "", r["html_url"]


def _plan(tema, nivel, autonomo):
    from aportes.atlas import extraer_plan
    limite = {"quick":1, "standard":2, "deep":4}[nivel]
    pasos = []
    if autonomo:
        try:
            resp = modulo_cerebro.consultar(
                'Planifica la investigación pública. Responde JSON {"plan_maestro": '
                '[{"tipo":"estudios","descripcion":"términos de búsqueda"}]}. '
                'Divide el objetivo en hasta cuatro consultas concretas, sin órdenes ni datos personales. '
                'Tipos permitidos: enciclopedia, noticias, estudios, software.',
                tema, json_mode=True, usar_historial=False, modo_historial="conversacion", max_tokens=380)
            raw = json.loads(resp or "{}").get("plan_maestro")
            if isinstance(raw, list):
                for p in raw[:limite]:
                    if not isinstance(p, dict) or p.get("tipo") not in TIPOS:
                        continue
                    desc = p.get("descripcion")
                    if isinstance(desc, str) and 2 <= len(desc.strip()) <= 160 and not sensible(desc):
                        pasos.append((p["tipo"], desc.strip()))
        except (ValueError, TypeError, AttributeError, OSError):
            pass
    if not pasos:
        orden = list(TIPOS[:3])
        if re.search(r"\b(github|software|python|linux|repositorios?)\b", normalizar(tema)):
            orden.insert(0, "software")
        pasos = [(k,tema) for k in orden[:limite]]
    pasos = list(dict.fromkeys(pasos))
    plan = extraer_plan([{"descripcion":f"{k} · {t}"} for k,t in pasos]+[{"descripcion":"Preparar informe"}])
    return pasos, plan


def _texto(valor):
    return " ".join(html.unescape(re.sub("<[^>]*>", " ", str(valor))).split())


def _recoger(tipo, tema, registros):
    for titulo, cuerpo, enlace in fuentes(tipo, tema):
        if not re.fullmatch(r"https://[^\s<>]+", enlace) or enlace in registros:
            continue
        registros[enlace] = dict(n=len(registros)+1, titulo=_texto(titulo)[:175],
                                 extracto=_texto(cuerpo)[:450], origen=tipo)


def _informe(tema, nivel, registros):
    from aportes.nova import research
    try:
        resumen = research(tema, list(registros.values()), modulo_cerebro.consultar, nivel)
    except (ValueError, OSError, TimeoutError):
        resumen = None
    if resumen:
        resumen = re.sub(r"https?://\S+", "", resumen)[:4400]
        resumen = re.sub(r"\[(\d{1,9})\]", lambda m: m[0] if 1 <= int(m[1]) <= len(registros)
                         else "[sin verificar]", resumen)
    else:
        resumen = "Sin síntesis de IA. Extractos recuperados\n" + "\n".join(
            f"[{r['n']}] {r['extracto'][:180]}" for r in registros.values())
    refs = "\n".join(f"[{r['n']}] {r['titulo']}\n{url}" for url,r in registros.items())
    return resumen, f"{tema}\n\n{resumen}\n\nFuentes\n{refs}"


def permisos_investigacion(pedido, ctx):
    requisitos = ["TAREAS", "INVESTIGACION"]
    if pedido[2] or ctx.get("al_informar"):
        requisitos.append("AGENTE_ATLAS")
    if ctx.get("al_informar"):
        requisitos.append("SEGUIMIENTOS")
    return Vigencia(requisitos)


def iniciar(pedido, hablar, ctx):
    tarea = agente.Tarea([{"habilidad":"planificar investigación"}])
    threading.Thread(target=_trabajar, args=(tarea, pedido, hablar, ctx, permisos_investigacion(pedido, ctx)),
                     name="atlas-nova", daemon=True).start()
    return tarea


def _trabajar(tarea, pedido, hablar, ctx, vigencia):
    tema, nivel, autonomo = pedido
    mostrar = ctx.get("mostrar", hablar)
    from aportes.atlas import get_master_plan_visual

    def detener():
        if tarea.cancelada.is_set() or not vigencia.permite():
            tarea.terminar("Cancelada")
            return True
        return False

    try:
        if detener():
            return
        pasos, plan = _plan(tema, nivel, autonomo)
        if detener():
            return
        tarea.nombres = [p["descripcion"] for p in plan]
        mostrar(get_master_plan_visual(plan))
        ctx.pop("ultimo_resultado", None)
        registros = {}
        fallos = []
        for i, (tipo, consulta) in enumerate(pasos):
            if detener():
                return
            tarea.avanzar(i, "Consultando")
            antes = len(registros)
            try:
                _recoger(tipo, consulta, registros)
            except (requests.RequestException, OSError, ValueError, KeyError, TypeError, IndexError):
                pass
            if len(registros) == antes:
                fallos.append(tipo)
        if detener():
            return
        if not registros:
            tarea.avanzar(len(pasos)-1, "Buscando alternativas")
            for tipo in TIPOS[:3]:
                if detener():
                    return
                if (tipo,tema) in pasos:
                    continue
                try:
                    _recoger(tipo, tema, registros)
                except (requests.RequestException, OSError, ValueError, KeyError, TypeError, IndexError):
                    continue
                if registros:
                    break
        if detener():
            return
        if not registros:
            tarea.terminar("Sin fuentes")
            hablar("No encontré fuentes accesibles para ese tema. Prueba con otros términos.")
            return
        tarea.avanzar(len(pasos), "Redactando")
        resumen, informe = _informe(tema, nivel, registros)
        if detener():
            return
        if fallos:
            informe += "\nSin resultados nuevos en " + ", ".join(dict.fromkeys(fallos)) + "."
        if ctx.get("al_informar"):
            ctx["al_informar"](informe)
        ctx["ultimo_informe"] = informe
        ctx["ultimo_resultado"] = ("INVESTIGACION", resumen)
        mostrar(informe)
        tarea.terminar("Informe listo")
        if ctx.get("mostrar"):
            hablar(resumen[:800] if ctx.get("solo_voz", lambda:False)() or nivel == "quick"
                   else f"Terminé la investigación. Dejé el informe y {len(registros)} fuentes en el chat.")
    except Exception as error:
        print("[Investigación]", type(error).__name__)
        if not detener():
            tarea.terminar("Error de investigación")
            hablar("No pude completar la investigación.")


# Herramientas de la delegación general. Las consultas privadas y las órdenes de
# terminal, escritura de código y ejecución mantienen sus entradas específicas.
DELEGABLES = agente.CONSULTAS | {
    "abrir_app", "volumen", "brillo", "silenciar", "minimizar_todo", "restaurar_ventanas",
    "dias_hasta", "alarma_crear", "temporizador_crear", "pomodoro", "calendario_consultar",
    "calendario_crear", "resumen_matutino", "documento_crear", "documento_convertir",
    "crear_carpeta", "proyecto_iniciar", "apps_instaladas", "fondo_info", "creativo_diagnostico",
}


def delegar(objetivo, habilidades):
    """Adapta el esquema de MasterPlanner a las firmas locales. Valida el plan entero."""
    from aportes.atlas import extraer_plan, get_master_plan_visual
    catalogo = {k:dict(descripcion=v.get("desc","")[:140], parametros=v.get("params") or {})
                for k,v in habilidades.items() if k in DELEGABLES}
    try:
        texto = modulo_cerebro.consultar(
            'Planifica únicamente lo solicitado con estas herramientas de Sora. '
            'Devuelve JSON {"plan_maestro":[{"habilidad":"nombre","parametros":{}}]}. '
            'Hasta cuatro pasos. Si faltan datos o capacidades, devuelve un plan vacío. '
            'Nunca inventes rutas, autorizaciones ni resultados. '
            + json.dumps(catalogo,ensure_ascii=False,default=str),
            objetivo, json_mode=True, usar_historial=False, modo_historial="conversacion", max_tokens=700)
        plan = json.loads(texto or "{}").get("plan_maestro")
        if not isinstance(plan,list) or not 1 <= len(plan) <= agente.MAX_PASOS:
            raise ValueError
        acciones, pasos = [], []
        for paso in plan:
            nombre = paso["habilidad"]
            params = paso.get("parametros", {})
            if (nombre not in catalogo or not isinstance(params,dict)
                    or not params.keys() <= set(catalogo[nombre]["parametros"])
                    or any(type(v) not in (bool,int,float,str) for v in params.values())):
                raise ValueError
            detalle = nombre.replace("_"," ")+" "+json.dumps(params,ensure_ascii=False,allow_nan=False)
            if len(detalle)>180 or sensible(detalle):
                raise ValueError
            acciones.append(dict(habilidad=nombre,parametros=params))
            pasos.append({"descripcion":detalle})
        return acciones, get_master_plan_visual(extraer_plan(pasos)).replace("⏳ EN PROGRESO", "⬜ PENDIENTE")
    except (ValueError,KeyError,AttributeError,TypeError):
        return [], "No pude validar el plan completo. Indica los pasos y los datos que faltan."
