"""Preferencias locales compartidas por los modos de Sora. Solo expone campos declarados."""
import json
import os
import re
from pathlib import Path
import tempfile

from modulo_iniciativa import horario
from modulo_agente import MODULOS
from modulo_permisos import registrar_cambios, OPCIONALES

CAMPOS = {}
ESENCIALES = {
    "Conversación y chat": "Recibe tus mensajes y coordina las respuestas de Sora.",
    "Ajustes y ayuda": "Permite consultar funciones y volver a activar módulos.",
    "Confirmación, parada y salida": "Mantiene las comprobaciones de seguridad y te permite cancelar tareas o cerrar Sora.",
    "Reloj y avisos": "Conserva la hora, las alarmas y los temporizadores activos.",
}


def campo(grupo, clave, titulo, base="1", opciones=None, limites=None, reiniciar=False, nota=""):
    CAMPOS[clave] = dict(grupo=grupo, titulo=titulo, base=base, opciones=opciones,
                         limites=limites, reiniciar=reiniciar, nota=nota)


campo("Conversación", "INICIATIVA", "Comentarios espontáneos")
campo("Conversación", "PAUSA", "Pausa inicial en segundos", "40", limites=(20, 3600))
campo("Conversación", "SILENCIO", "Horario de silencio", "23:00-07:00", nota="HH:MM-HH:MM · Solo para la iniciativa")
campo("Conversación", "AVISOS_HORA", "Avisos por hora", "4", limites=(0, 60))
campo("Conversación", "MAX_SEGUIDAS", "Comentarios seguidos", "4", limites=(1, 30))
campo("Conversación", "LECTURA_WEB", "Respuestas largas de ChatGPT", "preguntar",
      {"preguntar":"Preguntar", "resumen":"Resumen", "completa":"Completa"})
campo("Voz", "STT", "Reconocimiento de voz", "google", {"google":"Google · envía audio", "whisper":"Whisper · local"},
      reiniciar=True, nota="Para usar Whisper instala el modelo elegido desde Descargas.")
campo("Voz", "WHISPER_MODELO", "Modelo de Whisper", "base", {"base":"Base · ligero", "small":"Small · más preciso"}, reiniciar=True)
campo("Voz", "VOZ_INICIO", "Leer respuestas al iniciar", reiniciar=True,
      nota="Envía el texto a Gemini o Edge para generar audio. Desactívalo para iniciar por texto.")
campo("Voz","ACTIVACION_LOCAL","Detectar el nombre con Vosk","0",reiniciar=True,
      nota="Instala Vosk en Descargas. Fuera de conversación exige oír el nombre antes de transcribir.")
campo("Voz","RECONOCER_VOZ","Filtrar por mi perfil de voz","1" if os.getenv("SORA_RECONOCER_MEI")=="1" else "0",reiniciar=True,
      nota="Primero registra el perfil en el panel de inicio. Sin perfil o modelos no se aceptará el audio.")
campo("Voz", "VOZ_MOTOR", "Motor de voz", "auto", {"auto":"Gemini y Edge", "edge":"Solo Edge"}, reiniciar=True)
campo("Avatar", "OPENANI", "Movimiento al iniciar", "opcional",
      {"opcional":"Opcional", "1":"OpenANI", "0":"Normal"}, reiniciar=True,
      nota="Opcional muestra el botón OpenANI y empieza con el movimiento normal.")
campo("Avatar", "MODO_JUEGO", "Modo juego automático", reiniciar=True,
      nota="Solo voz mientras esté abierto Wuthering Waves, Punishing Gray Raven o Honkai Star Rail. Al cerrar el último vuelve el avatar.")
campo("Avatar", "CLICS_AVATAR", "Clics a través del fondo", reiniciar=True, nota="Con el fondo transparente.")
campo("Avatar", "TIEMPO_JUEGOS", "Registrar tiempo de juego", reiniciar=True)
campo("Conversación", "INTENSIDAD", "Intensidad de la personalidad", "100", limites=(0,100),
      nota="0 neutra, 50 moderada, 100 teatral. Se respetan tus preferencias de trato y humor.")
campo("Asistente", "PROVEEDOR", "IA preferida", "auto",
      {"auto":"Automática", "gemini":"Gemini", "groq":"Groq", "openrouter":"OpenRouter",
       "ollama":"Ollama", "openai":"OpenAI", "deepseek":"DeepSeek", "mistral":"Mistral"},
      nota="Para conversaciones y órdenes. Si falla, se usa el siguiente proveedor disponible.")
campo("Asistente", "SALUDO", "Saludar al iniciar", reiniciar=True)
campo("Asistente", "AVISOS_DESCANSO", "Sugerir descansos a las 3 y 5 horas",
      nota="Las alarmas y los avisos de apagado se mantienen.")
campo("Asistente", "RESUMEN_INICIO", "Resumen al iniciar", "0", reiniciar=True, nota="Requiere el resumen del día.")
for grupo, campos in {
    "Voz": {"VAD":"Detectar actividad de voz", "INTERRUMPIR":"Permitir interrupciones de voz",
            "POR_FRASES":"Generar audio por frases", "CACHE_VOZ":"Reutilizar audio durante la sesión"},
    "Asistente": {"RESUMEN":"Resumen del día", "MEMORIA":"Memoria local", "RETROALIMENTACION":"Aprender de correcciones",
                  "HABILIDADES_APRENDIDAS":"Habilidades aprendidas", "SELECCION_HABILIDADES":"Filtrar habilidades por tema",
                  "AUTODIAGNOSTICO":"Autodiagnóstico", "METRICAS":"Tiempos de respuesta en consola"},
    "Herramientas": {"MCP":"Herramientas MCP", "BLENDER":"Blender", "ESCRITORIO":"Control del escritorio",
                     "PDF":"Lectura de PDF", "COPIAS_WEB":"Copias de páginas web",
                     "CUADERNO":"Cuaderno", "CONCENTRACION":"Concentración", "RECOMENDACIONES":"Recomendaciones",
                     "PALABRAS":"Juegos de palabras", "PROTONDB":"ProtonDB", "MONEDAS":"Divisas",
                     "UNIDADES":"Unidades", "QR":"Códigos QR", "VELOCIDAD":"Velocidad de conexión"},
    "Agentes": {"TAREAS":"Tareas de varios pasos", "AGENTE_ATLAS":"Agente Atlas",
                "INVESTIGACION":"Investigación de NOVA", "MEMORIA_HERMES":"Memoria avanzada de Hermes",
                "SESIONES":"Conversaciones guardadas", "SEGUIMIENTOS":"Investigaciones diarias",
                "GMAIL_BUSCAR":"Búsqueda de correo en Gmail", "DRIVE":"Google Drive", "GITHUB_ISSUES":"Crear incidencias en GitHub",
                "CIENCIA_JARVIS":"NASA y Hacker News", "TABLAS":"Tablas CSV y Excel",
                "PREDICCIONES_LUCY":"Predicciones de Lucy"},
    "Aportes": {"AYUDA_APORTES":"Lista de funciones nuevas", "PENDIENTES":"Tareas y subtareas",
                "OBSIDIAN":"Exportar a Obsidian", "BUSQUEDA_CODIGO":"Buscar código y archivos",
                "ARCHIVOS_LOCALES":"Imágenes, JSON y ZIP", "GITHUB_PUBLICO":"Repositorios públicos",
                "NOTICIAS_TEMA":"Noticias por tema", "CONSULTAS_PUBLICAS":"Clima, hora y Wikipedia",
                "VUELOS":"Búsqueda de vuelos", "FILTROS_LUCY":"Filtros de recomendaciones",
                "UTILIDADES_JARVIS":"Utilidades de Jarvis", "JUEGOS_JARVIS":"Minijuegos de Jarvis"},
}.items():
    for clave, titulo in campos.items():
        campo(grupo, clave, titulo)


for servicio, etiqueta in (("KRITA","Krita"), ("PLAYWRIGHT","Navegación Playwright"), ("TIEMPO","Hora")):
    campo("Herramientas","MCP_"+servicio,"MCP · "+etiqueta,"0",nota="Requiere MCP. Conector experimental pendiente de pruebas de campo.")

campo("Discord", "DISCORD_CHAT", "Responder a menciones en Discord",
      nota="Modo 3. Solo en el canal configurado. Las preguntas se procesan con la IA y la respuesta es pública. Sin control de dispositivos.")
campo("Discord", "DISCORD_ADMIN_ID", "ID de usuario autorizado para administrar", "",
      nota="Solo una cuenta. Copia el ID numérico desde Discord. Deja el campo vacío para quitar el acceso. La administración desde PC y Telegram sigue disponible.")
campo("Correo", "CORREO", "Habilitar correo")
campo("Correo", "CORREO_AUTOMATICO", "Conversar como Sora por Gmail", "0",
      nota="Solo en modo 3 y con Correo activo. La pregunta se procesa con la IA configurada. Solo responde con texto.")
campo("Correo", "CORREO_CHATGPT", "Consultar ChatGPT para preguntas complejas",
      "0" if os.getenv("SORA_CHATGPT_ACTIVO") == "0" else "1",
      nota="Sora resume con su propia voz. Usa una sesión separada y solo si ChatGPT permite consultas automáticas.")
campo("Correo", "CORREO_PERMITIDOS", "Remitentes autorizados", "",
      nota="Una dirección por línea o separadas por comas. Sin direcciones, nadie recibe respuestas. Empieza el asunto o el mensaje con Sora. Puedes continuar en el mismo hilo.")


for modulo, (titulo, descripcion) in MODULOS.items():
    campo("Módulos", "MODULO_" + modulo.upper(), titulo, nota=descripcion)


for nombre, (requisito, datos, efecto) in sorted(OPCIONALES.items()):
    campo("Habilidades", "ACCION_" + nombre.upper(), nombre.replace("_"," ").capitalize(),
          nota=f"{efecto.capitalize()}. Datos · {datos}. Requiere {requisito}.")


def direcciones(valor):
    if len(valor) > 4096:
        raise ValueError
    cuentas = dict.fromkeys(x.strip().lower() for x in re.split(r"[,;\n]", valor) if x.strip())
    for cuenta in cuentas:
        if (len(cuenta) > 254 or ".." in cuenta or not re.fullmatch(
                r"[a-z0-9_+%-][a-z0-9._+%-]{0,63}(?<!\.)@(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}", cuenta)):
            raise ValueError
    return "\n".join(cuentas)


def validar(clave, valor):
    if clave == "DISCORD_ADMIN_ID" and isinstance(valor, str):
        if not valor.strip() or re.fullmatch(r"[1-9][0-9]{16,19}", valor.strip()):
            return valor.strip()
        raise ValueError
    if clave == "CORREO_PERMITIDOS" and isinstance(valor, str):
        return direcciones(valor)
    if clave not in CAMPOS or not isinstance(valor, str) or len(valor) > 32:
        raise ValueError
    spec = CAMPOS[clave]
    if clave == "SILENCIO":
        horario(valor)
    elif spec["limites"]:
        minimo, maximo = spec["limites"]
        if not valor.isdecimal() or not minimo <= int(valor) <= maximo:
            raise ValueError
        return str(int(valor))
    elif valor not in (spec["opciones"] or ("0", "1")):
        raise ValueError
    return valor


def inicial(clave, spec):
    valor = os.getenv("SORA_" + clave, spec["base"]).strip().lower()
    if not spec["opciones"] or clave == "OPENANI":
        if valor in ("true", "on", "si", "sí"):
            valor = "1"
        elif valor in ("false", "off", "no"):
            valor = "0"
    try:
        return validar(clave, valor)
    except ValueError:
        return spec["base"]


class Ajustes:
    def __init__(self, ruta=None, proveedores=None):
        self.ruta = ruta or Path(os.getenv("XDG_CONFIG_HOME") or Path.home()/".config")/"sora"/"ajustes.json"
        from modulo_extensiones import EJEMPLOS
        self.campos = {k:dict(v, nota=EJEMPLOS[k]) if k in EJEMPLOS else v for k,v in CAMPOS.items()}
        if proveedores is not None:
            opciones = {k: v for k, v in CAMPOS["PROVEEDOR"]["opciones"].items()
                        if k == "auto" or k in proveedores}
            self.campos["PROVEEDOR"] = dict(CAMPOS["PROVEEDOR"], opciones=opciones)
        self.base = {k: inicial(k, v) for k, v in CAMPOS.items()}
        self.valores = self.base.copy()
        self.version = 0
        self.iniciativa = None
        self.aviso = ""
        try:
            datos = json.loads(self.ruta.read_text(encoding="utf8"))
            if not isinstance(datos, dict):
                raise ValueError
            cambios = {k: validar(k, v) for k, v in datos.items() if k in CAMPOS}
            self.valores.update(cambios)
            os.environ.update({"SORA_"+k: v for k, v in cambios.items() if k != "CORREO_PERMITIDOS"})
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            self.aviso = "No se pudo cargar la configuración. Se usan los valores de inicio."
        for valores in (self.base, self.valores):
            if valores["PROVEEDOR"] not in self.campos["PROVEEDOR"]["opciones"]:
                valores["PROVEEDOR"] = "auto"
        self.inicio = self.valores.copy()

    def datos(self):
        return dict(campos=self.campos, esenciales=ESENCIALES, valores=self.valores, base=self.base, version=self.version,
                    aviso=self.aviso, pendiente=any(spec["reiniciar"] and self.inicio[k] != self.valores[k]
                                                  for k, spec in CAMPOS.items()))

    def guardar(self, cambios):
        self.version += 1
        try:
            if not isinstance(cambios, dict):
                raise ValueError
            nuevos = self.valores | {k: validar(k, v) for k, v in cambios.items()}
            if nuevos["PROVEEDOR"] not in self.campos["PROVEEDOR"]["opciones"]:
                raise ValueError
            guardar = {k: v for k, v in nuevos.items() if v != self.base[k]}
            self.ruta.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=self.ruta.parent, mode="w", encoding="utf8", delete=False) as f:
                try:
                    json.dump(guardar, f, indent=2)
                    f.close()
                    os.replace(f.name, self.ruta)
                finally:
                    Path(f.name).unlink(missing_ok=True)
        except ValueError:
            self.aviso = "Revisa los valores y el horario. No se guardaron los cambios."
            return self.datos()
        except OSError:
            self.aviso = "No se pudo guardar. Revisa los permisos de la carpeta de configuración."
            return self.datos()
        registrar_cambios(self.valores, nuevos)
        self.valores = nuevos
        for k in cambios:
            if k != "CORREO_PERMITIDOS" and not CAMPOS[k]["reiniciar"]:
                os.environ["SORA_"+k] = nuevos[k]
        ini = self.iniciativa
        if ini:
            with ini.lock:
                for clave, atributo, convertir in (
                    ("INICIATIVA", "activa", lambda x: x == "1"), ("PAUSA", "pausa", int),
                    ("SILENCIO", "silencio", horario), ("AVISOS_HORA", "max_hora", int),
                    ("MAX_SEGUIDAS", "max_seguidas", int)):
                    if clave in cambios:
                        setattr(ini, atributo, convertir(nuevos[clave]))
                if "MAX_SEGUIDAS" in cambios or "AVISOS_HORA" in cambios:
                    ini.max_seguidas = min(ini.max_hora, int(nuevos["MAX_SEGUIDAS"]))
            if "INICIATIVA" in cambios:
                ini.entrada()
        self.aviso = ""
        return self.datos()
