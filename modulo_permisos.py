"""Inventario de operaciones. Describir una ruta nunca concede permiso para usarla."""
from collections import deque
from dataclasses import dataclass
from threading import Lock

import modulo_agente as agente


# Misma duración que las confirmaciones en memoria. Nunca almacena valores ni credenciales.
_revision = {}
_cambios = deque(maxlen=30)
_lock = Lock()
REVOCADA = "Cambió un permiso necesario. Cancelé la autorización. Vuelve a pedir la acción."


def revocar(clave):
    with _lock:
        _revision[clave] = _revision.get(clave, 0) + 1


def registrar_cambios(anteriores, nuevos):
    with _lock:
        for clave, valor in nuevos.items():
            if anteriores.get(clave) != valor:
                _revision[clave] = _revision.get(clave, 0) + 1
                if clave.startswith(("MODULO_", "ACCION_")) and valor in ("0", "1"):
                    _cambios.append((clave, valor == "1"))


def historial_controles():
    with _lock:
        return list(reversed(_cambios))


class Vigencia:
    """Detecta incluso una desactivación seguida de reactivación en esta sesión."""
    def __init__(self, claves):
        with _lock:
            self.revisiones = {k: _revision.get(k, 0) for k in claves}

    def vigente(self):
        with _lock:
            return all(_revision.get(k, 0) == v for k,v in self.revisiones.items())

    def permite(self):
        return self.vigente() and all(agente.activo(k) for k in self.revisiones)


# A los interruptores del módulo se suman los de la herramienta concreta.
CONTROLES = {
    "codigo_arreglar": ("MODULO_EJECUCION",), "codigo_arreglar_visual": ("MODULO_VISION",),
    "mcp": ("MCP",), "blender": ("MCP", "BLENDER"), "escritorio": ("ESCRITORIO",),
    "resumen_matutino": ("RESUMEN",), "web_copia": ("COPIAS_WEB",), "palabras": ("PALABRAS",),
    **dict.fromkeys("recordar olvidar corregir_recuerdo que_sabes_de_mi".split(), ("MEMORIA",)),
}


def controles(nombre, grupo):
    claves = ("MODULO_" + grupo.upper(),) if grupo in agente.MODULOS else ()
    if nombre in OPCIONALES:
        claves += ("ACCION_" + nombre.upper(),)
    if nombre.startswith(("aprendida_", "aprendidas_")):
        return claves + ("HABILIDADES_APRENDIDAS",)
    return claves + CONTROLES.get(nombre, ())


def habilitada(nombre, grupo):
    return all(agente.activo(k) for k in controles(nombre, grupo))


@dataclass(frozen=True)
class Ficha:
    categoria: str
    requisitos: str
    datos: str
    efectos: str
    canales: str
    controles: str
    confirmacion: str


# Las filas describen el máximo alcance de cada familia, sin abrir archivos del usuario.
FAMILIAS = [
    ("hora_actual fecha_actual dias_hasta", "reloj local", "fecha y hora", "consulta"),
    ("tiempo_encendido estado_equipo entorno_info apps_instaladas procesos_top creativo_diagnostico",
     "sistema local", "equipo, aplicaciones o procesos", "consulta"),
    ("temporizador_estado alarma_estado", "reloj local", "avisos", "consulta"),
    ("temporizador_crear temporizador_cancelar alarma_crear alarma_cancelar pomodoro cancelar_apagado",
     "reloj local", "horarios y etiquetas", "programa o cancela avisos o apagado"),
    ("volumen silenciar brillo teclado_idioma filtro_luz_azul", "controladores del sistema", "estado del dispositivo", "cambia ajustes"),
    ("entorno_crear entorno_ir entorno_eliminar mover_app_a_entorno minimizar_todo restaurar_ventanas",
     "Hyprland", "ventanas", "reorganiza el escritorio"),
    ("bloquear_pantalla apagar_equipo reiniciar_equipo suspender_equipo", "sesión local", "sesión", "interrumpe la sesión"),
    ("vaciar_papelera", "papelera local", "archivos eliminados", "borra definitivamente"),
    ("abrir_app cerrar_app cerrar_todo salir_de_sora", "sesión local", "programas", "inicia o termina procesos"),
    ("buscar_en_web abrir_pagina_web correo_abrir", "navegador", "consulta o URL", "abre sitio externo"),
    ("captura_pantalla", "sesión gráfica", "pantalla", "guarda captura o la envía por Telegram"),
    ("describir_pantalla", "Gemini", "pantalla", "envía imagen al proveedor"),
    ("musica_fondo musica_youtube video_youtube musica_control", "reproductor y servicio multimedia", "consulta y reproducción", "busca o controla reproducción"),
    ("correo_leer correo_resumen", "correo configurado", "mensajes", "consulta o resume"),
    ("leer_portapapeles", "portapapeles del sistema", "texto copiado", "lectura"),
    ("correo_borrador", "almacenamiento", "destinatario y texto", "crea borrador local"),
    ("calendario_crear calendario_borrar", "Google Calendar", "eventos", "crea o elimina eventos"),
    ("calendario_consultar", "Google Calendar", "agenda", "consulta"),
    ("consultar_chatgpt chatgpt_releer chatgpt_sesion", "navegador y sesión", "preguntas y respuestas", "interactúa con proveedor externo"),
    ("web_copia", "navegador", "URL y página", "descarga copia local"),
    ("recordar olvidar corregir_recuerdo", "almacenamiento local", "recuerdos", "escribe o elimina memoria"),
    ("que_sabes_de_mi", "almacenamiento local", "perfil", "lectura"),
    ("terminal_ejecutar terminal_visible terminal_teclear", "terminal", "comandos y entorno", "ejecuta instrucciones"),
    ("terminal_historial terminal_trabajos", "terminal", "historial y trabajos", "lectura"),
    ("paquete_buscar", "gestor de paquetes", "consulta", "busca paquetes"),
    ("paquete_instalar paquete_desinstalar sistema_actualizar dependencia_instalar", "gestor de paquetes", "paquetes y entorno", "modifica software"),
    ("steam_consulta steam_social", "Steam", "biblioteca, perfil y amigos", "consulta o cambia avisos"),
    ("steam_desinstalar", "Steam", "juego elegido", "solicita desinstalación"),
    ("proyecto_iniciar proyecto_salir carpeta_abrir proyecto_entrar proyecto_subir", "sistema de archivos", "rutas", "cambia proyecto o abre carpeta"),
    ("proyecto_estado", "sistema de archivos", "ruta activa", "consulta"),
    ("crear_carpeta crear_archivo proyecto_guardar_version codigo_deshacer", "almacenamiento", "archivos", "crea o restaura contenido"),
    ("codigo_escribir codigo_modificar codigo_arreglar codigo_arreglar_visual", "proveedor de IA", "código o imagen", "consulta IA y modifica archivos"),
    ("imagen_ver codigo_explicar", "visor o proveedor de IA", "archivo", "muestra o analiza"),
    ("codigo_ejecutar", "intérprete", "proyecto y argumentos", "ejecuta código sin instalar paquetes"),
    ("imagen_crear imagen_editar video_editar documento_crear documento_convertir convertir_paginas", "motor según formato", "archivos o petición", "crea archivos y puede consultar IA"),
    ("foto_sora", "álbum", "fotografías", "muestra o comparte"),
    ("fondo_info", "escritorio", "fondo actual", "consulta"),
    ("fondo_cambiar fondo_automatico fondo_marcar fondo_video fondo_colores fondo_reiniciar", "escritorio", "fondos y preferencias", "modifica fondo o rotación"),
    ("jugar_piedra_papel_tijera palabras", "sesión", "jugadas", "actualiza partida"),
    ("mcp", "servidor MCP configurado", "argumentos y recursos del servidor", "lista o invoca herramientas externas"),
    ("blender", "Blender y MCP", "escena, vista o archivo", "consulta, modifica, guarda, exporta o envía vista a Gemini"),
    ("estado_historial tiempo_por_aplicacion buscar_en_historial_pantalla ventanas_recientes", "Screenpipe o ActivityWatch", "historial de actividad", "consulta"),
    ("registro_pantalla registro_ventanas grabacion_obs", "Screenpipe, ActivityWatch u OBS", "pantalla o ventanas", "consulta o controla grabación"),
    ("transcribir_audio leer_manga extraer_texto_imagen traducir_local", "motor de voz, OCR o traducción", "archivo o texto", "procesa contenido"),
    ("telefono_vinculado volumen_telefono enviar_al_telefono", "KDE Connect", "dispositivo o archivos", "consulta, controla o transfiere"),
    ("compartir_archivo_local archivo_discord", "LocalSend, Telegram o Discord", "archivo", "envía a otro dispositivo o canal"),
    ("buscar_duplicados", "Czkawka", "carpetas", "analiza archivos"),
    ("notificar_ntfy notificar_apprise enviar_discord actividad_discord", "servicio configurado", "mensaje o presencia", "publica información"),
    ("enchufe_kasa enchufe_tuya teclado_omen color_rgb", "dispositivo configurado", "estado del equipo", "consulta o controla hardware"),
    ("ajedrez_jugadas_legales ajedrez_mejor_jugada", "chess o Stockfish", "posición", "analiza jugadas"),
    ("buscar_servidores_mcp", "catálogo MCP", "consulta", "busca servidores"),
    ("resumen_matutino", "fuentes configuradas", "agenda y resumen", "consulta y presenta información"),
    ("escritorio", "accesibilidad", "ventanas y controles", "lee, enfoca, escribe o pulsa"),
    ("aprendidas_listar", "base local", "habilidades guardadas", "consulta"),
    ("aprendida_proponer aprendida_usar", "intérprete", "entrada y código", "propone, prueba o ejecuta"),
    ("aprendida_borrar aprendida_activar aprendida_desactivar", "base local", "habilidades guardadas", "elimina o cambia estado"),
    ("aporte", "según operación", "consulta, cuenta o proyecto", "ver operaciones de aportes"),
    ("acompanante", "almacenamiento local", "cuaderno, pantalla y actividad", "consulta, captura o guarda"),
    ("utilidad", "según operación", "consulta o texto", "cálculo, QR o consulta de red"),
    ("conector", "según servicio", "argumentos del conector", "ver servicios vinculados"),
]


# Las acciones básicas y las de parada o recuperación quedan accesibles.
PROTEGIDAS = set("""hora_actual fecha_actual tiempo_encendido temporizador_crear temporizador_cancelar
temporizador_estado alarma_crear alarma_cancelar alarma_estado cancelar_apagado salir_de_sora
musica_control fondo_automatico
aprendidas_listar aprendida_desactivar aprendida_borrar aporte conector acompanante utilidad""".split())
OPCIONALES = {n:(req, datos, efecto) for nombres, req, datos, efecto in FAMILIAS
              for n in nombres.split() if n not in PROTEGIDAS}


def inventario(ia):
    """Lee el registro real sin ejecutar herramientas ni resolver confirmaciones."""
    import modulo_telegram as tg
    import modulo_composicion as comp
    import modulo_cuenta as cuenta
    import modulo_admin_discord as discord
    alcance = {}
    for nombres, requisito, datos, efecto in FAMILIAS:
        for nombre in nombres.split():
            if nombre in alcance:
                raise ValueError(f"ID duplicado: {nombre}")
            alcance[nombre] = requisito, datos, efecto
    fichas = {}
    for nombre, spec in (ia.HABILIDADES | ia._EXPRESAS | ia.modulo_aprendizaje.LOCALES).items():
        requisito, datos, efecto = alcance[nombre]
        grupo = ia.grupo_opcional(nombre)
        categoria = ia._grupos.get(nombre) or grupo or ("aprendizaje" if nombre in ia.modulo_aprendizaje.LOCALES else nombre)
        canales = ["PC"]
        if nombre in ia.HABILIDADES and nombre in tg.PERMITIDAS:
            canales.append("Telegram")
        if nombre in ia.HABILIDADES and nombre in ia.modulo_misiones.DELEGABLES:
            canales.append("Atlas")
        claves = controles(nombre, grupo)
        confirmar = spec.get("confirmar")
        aviso = "según parámetros" if callable(confirmar) else "sí" if confirmar else "sin pregunta general"
        if "Telegram" in canales:
            estados = {tg.requiere_confirmacion(nombre, spec, {"accion": a}) for a in ("estado", "iniciar", "detener")}
            aviso += " · Telegram " + ("según operación" if len(estados) > 1 else "sí" if True in estados else "no")
        requisitos = [requisito, agente.PROGRAMAS.get(nombre), agente.LIBRERIAS.get(nombre)]
        fichas[nombre] = Ficha(categoria, ", ".join(filter(None, requisitos)), datos, efecto,
                               ", ".join(canales), ", ".join(claves) or "sin interruptor general", aviso)
    for nombre, (servicio, _, _) in ia.modulo_conectores.FUNCIONES.items():
        if servicio in ia.modulo_conectores.SERVICIOS:
            origen = fichas[nombre]
            fichas["conector."+servicio] = Ficha("conectores", origen.requisitos, origen.datos,
                origen.efectos, "PC", origen.controles, "según parámetros")
    adicionales = {"AYUDA_APORTES": ["leer"], "CONSULTAS_PUBLICAS": ["hoy"]}
    for grupo, reglas in ia.modulo_aportes.REGLAS.items():
        for op in [*reglas, *adicionales.get(grupo, ())]:
            requisito, datos, efecto = APORTES[grupo]
            aviso = "según parámetros" if op in PREGUNTAS or op.startswith(("drive_", "gmail_")) else "sin pregunta general"
            fichas[f"aporte.{grupo.lower()}.{op}"] = Ficha("aportes", requisito, datos,
                efecto, "PC", grupo, aviso)
    for op, clave, datos, efecto in (
            ("qr", "QR", "texto", "crea imagen local"),
            ("velocidad", "VELOCIDAD", "conexión", "descarga de prueba"),
            ("proton", "PROTONDB", "juego", "consulta ProtonDB"),
            ("convertir", "UNIDADES o MONEDAS", "cantidad y unidades", "convierte o consulta divisas")):
        fichas["utilidad."+op] = Ficha("utilidades", clave, datos, efecto, "PC", clave, "sí" if op=="velocidad" else "sin pregunta general")
    for op in ("idea", "captura", "buscar", "calificar", "recomendar", "tiempo", "foco", "fin"):
        fichas["acompanante."+op] = Ficha("acompañante", "sesión local", "cuaderno o actividad",
            op, "PC", ia.modulo_acompanante.opcion(op), "sí" if op=="captura" else "sin pregunta general")
    for destino, efecto in comp.DESTINOS.items():
        fichas["entrega."+destino] = Ficha("planes", destino, "archivo del paso previo", efecto,
            "PC, Telegram", ", ".join(["TAREAS", *comp.controles_destinos({destino})]), "plan completo")
    for op in cuenta.ACCIONES:
        lectura = op in {"mensajes", "borradores", "leer"}
        fichas["gmail."+op] = Ficha("Gmail", "Google OAuth", "mensajes y adjuntos",
            op.replace("_", " "), "PC, Telegram", "CORREO", "no" if lectura else "sí")
    consultas = {"carpetas", "papelera_drive", "abrir_carpeta", "enlace", "contenido"}
    for op in consultas | {"carpeta", "documento", "subir", "descargar", "buscar"} | cuenta.CAMBIOS_DRIVE.keys():
        efecto = cuenta.CAMBIOS_DRIVE.get(op, op.replace("_"," "))
        if op in {"carpeta", "documento"}:
            efecto = "crear " + op
        aviso = "PC sí, Telegram no" if op == "buscar" else "no" if op in consultas else "sí"
        fichas["drive."+op] = Ficha("Drive", "Google OAuth", "documentos y metadatos", efecto,
            "PC, Telegram", "DRIVE", aviso)
    for op, efecto in discord.ACCIONES.items():
        fichas["discord."+op] = Ficha("administración", "bot de Discord", "miembros, mensajes o canales",
            efecto, "PC, Telegram, Discord", "permisos del bot y administrador autorizado en Discord",
            "no" if op in discord.LECTURAS else "sí")
    return fichas | RUTAS


PREGUNTAS = {"programar", "borrar_seguimiento", "borrar_sesion", "retomar_sesion", "issue",
             "exportar", "guardar_informe", "parche"}

APORTES = {
    "AYUDA_APORTES": ("sesión", "catálogo o respuesta", "muestra o lee el resultado"),
    "JUEGOS_JARVIS": ("sesión", "jugadas", "actualiza partida"),
    "CONSULTAS_PUBLICAS": ("internet", "consulta o ciudad", "consulta servicio público"),
    "OBSIDIAN": ("carpeta local", "ideas o pendientes", "exporta texto"),
    "FILTROS_LUCY": ("recomendaciones", "preferencias", "filtra sugerencias"),
    "PENDIENTES": ("base local", "lista de tareas", "consulta o edita tareas"),
    "BUSQUEDA_CODIGO": ("proyecto", "archivos de código", "busca símbolos"),
    "NOTICIAS_TEMA": ("internet", "tema", "consulta noticias"),
    "GITHUB_PUBLICO": ("GitHub", "usuario o repositorio", "consulta datos públicos"),
    "VUELOS": ("sesión", "itinerario", "genera enlace de búsqueda"),
    "ARCHIVOS_LOCALES": ("proyecto", "imagen, texto, JSON o ZIP", "analiza o crea copias"),
    "UTILIDADES_JARVIS": ("sesión", "valores o texto", "calcula o transforma"),
    "INVESTIGACION": ("informe previo", "último informe", "muestra o guarda copia"),
    "MEMORIA_HERMES": ("memoria local", "perfil", "consulta o actualiza recuerdos"),
    "SESIONES": ("base local", "conversaciones", "guarda, recupera o borra sesiones"),
    "SEGUIMIENTOS": ("programador", "temas e informes", "consulta o cambia tareas periódicas"),
    "GMAIL_BUSCAR": ("Google OAuth", "mensajes", "busca o lee correo"),
    "DRIVE": ("Google OAuth", "documentos", "consulta o crea documentos"),
    "GITHUB_ISSUES": ("GitHub", "repositorio y contenido", "publica incidencia"),
    "CIENCIA_JARVIS": ("internet", "consulta", "consulta fuentes externas"),
    "TABLAS": ("proyecto", "CSV o Excel", "analiza datos"),
    "PREDICCIONES_LUCY": ("recomendaciones", "valoraciones", "estima preferencias"),
}


RUTAS = {
    "agente.atlas": Ficha("agentes", "IA", "objetivo", "propone pasos", "PC", "TAREAS, AGENTE_ATLAS", "plan y cada paso"),
    "agente.investigar": Ficha("agentes", "IA y web", "tema", "consulta y genera informe", "PC", "TAREAS, INVESTIGACION", "según modalidad"),
    "auto.seguimiento": Ficha("automatización", "IA y web", "tema guardado", "consulta y guarda informe", "programador", "SEGUIMIENTOS, AGENTE_ATLAS, INVESTIGACION, TAREAS", "al programar"),
    "auto.resumen": Ficha("automatización", "fuentes configuradas", "agenda", "presenta resumen", "inicio", "RESUMEN, RESUMEN_INICIO", "preferencia"),
    "auto.correo": Ficha("automatización", "Gmail", "mensajes", "procesa correo autorizado", "correo", "CORREO, CORREO_AUTOMATICO, CORREO_PERMITIDOS", "según remitente"),
    "directa.cuenta": Ficha("cuentas", "Google", "mensajes y archivos", "consulta, modifica o comparte", "PC, Telegram", "acceso OAuth", "según operación"),
    "directa.obs": Ficha("grabación", "OBS", "pantalla", "consulta o graba", "PC, Telegram", "conexión OBS", "según operación"),
    "directa.discord": Ficha("administración", "Discord", "canales y usuarios", "administra servidor", "PC, Telegram, Discord", "permisos del bot y usuario", "según operación"),
    "directa.vista": Ficha("escritorio", "Telegram", "pantalla y controles", "transmite o interactúa", "Telegram", "sesión vinculada, ESCRITORIO, MODULO_VISION", "según operación"),
    "directa.estilo": Ficha("identidad", "perfil", "preferencias", "cambia trato o estilo", "PC", "orden local", "sin pregunta general"),
}


def documento(ia):
    filas = [
        "# Inventario de permisos de Sora",
        "",
        "Cada ID representa una acción o una vía de entrada. PC incluye texto y voz locales. Las reglas locales y el modelo usan el mismo ID cuando llaman a la misma acción. Atlas solo puede proponer el subconjunto delegable.",
        "",
        "Los requisitos indican qué se necesita. Los interruptores indican la elección del usuario. La autorización se comprueba al ejecutar y puede depender de parámetros, identidad, cuenta y destino. Esta tabla describe el alcance posible. No acredita que una integración esté configurada ni autoriza operaciones.",
        "",
        "Las acciones de un plan pueden pedir confirmaciones adicionales. La columna de confirmación recoge la pregunta general del registro y la política de Telegram. Algunos módulos tienen comprobaciones internas. La lista de herramientas MCP y las habilidades creadas por el usuario se resuelven localmente. El inventario público no contiene sus nombres, rutas ni argumentos.",
        "",
        "Si cambias un permiso mientras una acción espera confirmación, tendrás que pedirla de nuevo aunque hayas vuelto a activar ese permiso. Esto se aplica a los controles comprobados en la sesión actual. Las operaciones que ya comenzaron pueden terminar. Consulta [tareas y límites](tareas.md).",
        "",
        "ID | Categoría | Requisitos | Datos | Efectos posibles | Canales | Controles | Confirmación",
        "--- | --- | --- | --- | --- | --- | --- | ---",
    ]
    for nombre, ficha in sorted(inventario(ia).items()):
        filas.append(" | ".join([f"`{nombre}`", ficha.categoria, ficha.requisitos, ficha.datos,
                                 ficha.efectos, ficha.canales, ficha.controles, ficha.confirmacion]))
    return "\n".join(filas) + "\n"
