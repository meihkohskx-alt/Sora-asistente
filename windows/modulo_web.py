# -*- coding: utf-8 -*-
"""Web: abrir páginas conocidas o cualquier dirección, y buscar en el navegador.

Las URL se abren con subprocess (lista de argumentos), no con os.system y una cadena:
antes, algo como `abre x.com"; comando` se ejecutaba en el shell.
"""
import re
import urllib.parse

from sora_comun import a_texto, normalizar, abrir_url

SITIOS = {
    "youtube": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "facebook": "https://www.facebook.com",
    "twitter": "https://twitter.com",
    "x": "https://x.com",
    "instagram": "https://www.instagram.com",
    "github": "https://github.com",
    "reddit": "https://www.reddit.com",
    "twitch": "https://www.twitch.tv",
    "whatsapp": "https://web.whatsapp.com",
    "chatgpt": "https://chatgpt.com",
    "chat gpt": "https://chatgpt.com",
    "netflix": "https://www.netflix.com",
    "spotify": "https://open.spotify.com",
    "telegram": "https://web.telegram.org",
    "linkedin": "https://www.linkedin.com",
    "wikipedia": "https://es.wikipedia.org",
    "maps": "https://www.google.com/maps",
    "mapas": "https://www.google.com/maps",
    "drive": "https://drive.google.com",
    "traductor": "https://translate.google.com",
    "amazon": "https://www.amazon.com.mx",
    "mercado libre": "https://www.mercadolibre.com.mx",
}

MOTORES = {
    "google": "https://www.google.com/search?q={q}",
    "youtube": "https://www.youtube.com/results?search_query={q}",
    "imagenes": "https://www.google.com/search?tbm=isch&q={q}",
    "maps": "https://www.google.com/maps/search/{q}",
    "wikipedia": "https://es.wikipedia.org/w/index.php?search={q}",
    "duckduckgo": "https://duckduckgo.com/?q={q}",
}


def _buscar(p, hablar, ctx):
    consulta = a_texto(p.get("consulta"))
    if not consulta:
        hablar("¿Qué desea que busque, señor?")
        return
    motor = normalizar(a_texto(p.get("motor")) or "google")
    motor = {"mapas": "maps", "fotos": "imagenes", "imagen": "imagenes", "ddg": "duckduckgo"}.get(motor, motor)
    plantilla = MOTORES.get(motor, MOTORES["google"])
    nombre_motor = motor if motor in MOTORES else "Google"
    hablar(f"Buscando {consulta} en {nombre_motor}, señor.")
    abrir_url(plantilla.format(q=urllib.parse.quote_plus(consulta)))


def _abrir_pagina(p, hablar, ctx):
    destino = a_texto(p.get("destino") or p.get("url"))
    if not destino:
        hablar("¿Qué página desea abrir, señor?")
        return
    n = normalizar(destino)
    n = re.sub(r"^(la pagina de|la web de|el sitio de|la pagina|el sitio)\s+", "", n)

    for nombre, url in SITIOS.items():
        if n == nombre or n.replace(" ", "") == nombre.replace(" ", ""):
            hablar(f"Abriendo {nombre.capitalize()}, señor.")
            abrir_url(url)
            return

    if re.match(r"^https?://\S+$", destino.strip()):
        hablar("Abriendo la dirección, señor.")
        abrir_url(destino.strip())
        return
    if "." in n and " " not in n and re.match(r"^[\w.-]+\.[a-z]{2,}(/\S*)?$", n):
        hablar(f"Abriendo {n}, señor.")
        abrir_url("https://" + destino.strip().lower())
        return

    # No es una dirección ni un sitio conocido: lo más útil es buscarlo.
    hablar(f"No conozco esa página, señor. La busco en Google.")
    abrir_url(MOTORES["google"].format(q=urllib.parse.quote_plus(destino)))


HABILIDADES = {
    "buscar_en_web": {
        "desc": ("Abre en el navegador los RESULTADOS de una búsqueda (Google, YouTube, imágenes, mapas, Wikipedia). "
                 "Para cuando quiere VER resultados ('busca en google...', 'búscame fotos de...'). "
                 "Si quiere una respuesta hablada, usa consultar_chatgpt o charla."),
        "params": {"consulta": "qué buscar",
                   "motor": "(opcional) google (por defecto) | youtube | imagenes | maps | wikipedia | duckduckgo"},
        "fn": _buscar},
    "abrir_pagina_web": {
        "desc": "Abre una página web (YouTube, Gmail, GitHub, Reddit, WhatsApp Web, cualquier dominio) en el navegador.",
        "params": {"destino": "nombre del sitio o dirección (ej. 'github', 'archlinux.org')"},
        "fn": _abrir_pagina},
}
