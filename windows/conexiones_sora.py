"""Configuración y pruebas explícitas de conectores opcionales. Solo biblioteca estándar al abrir."""
import ipaddress
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import urlsplit

from sora_comun import entorno_limpio

# Título, guía, página de ayuda, campos. El panel solo permite estas variables.
SERVICIOS = {
    "kde": ("Teléfono · KDE Connect",
        "1. En Descargas → Dispositivos y archivos instala KDE Connect y abre la app también en el teléfono.\n"
        "2. Usa la misma red de confianza, solicita vinculación y acepta en el otro dispositivo. Activa los complementos necesarios.\n"
        "3. Busca equipos, elige el tuyo y guarda. Activa Teléfono vinculado en Habilidades. Prueba «¿Cuánta batería tiene mi móvil?».",
        "https://kdeconnect.kde.org/", {"SORA_KDE_ID":"ID del teléfono vinculado"}),
    "obs": ("OBS Studio",
        "1. Instala Estudio y vídeo en Descargas y abre OBS.\n2. En Herramientas → Ajustes del servidor WebSocket activa el servidor y la autenticación. "
        "Mantén la conexión local.\n3. Deja los campos vacíos para usar la configuración local de OBS. La prueba solo consulta si estás grabando.",
        "https://obsproject.com/", {"SORA_OBS_PORT":"Puerto local · habitual 4455", "SORA_OBS_PASSWORD":"Contraseña de WebSocket"}),
    "ntfy": ("Avisos · ntfy",
        "1. Abre ntfy y suscríbete a un tema privado en tu dispositivo.\n2. Copia la dirección completa del tema, por ejemplo https://avisos.ejemplo.org/mi-tema. "
        "Trátala como una contraseña. La prueba envía un aviso al tema.",
        "https://docs.ntfy.sh/", {"SORA_NTFY_URL":"URL del tema"}),
    "apprise": ("Avisos · Apprise",
        "1. Instala los extras de notificaciones desde Descargas.\n2. Busca el servicio de destino en la guía y crea su URL de Apprise, por ejemplo tgram://TOKEN/CHAT. "
        "Usa solo destinos de confianza. La prueba envía un aviso.",
        "https://github.com/caronc/apprise/wiki", {"SORA_APPRISE_URL":"URL de notificación"}),
    "kasa": ("Enchufe · Kasa",
        "1. Instala domótica desde Descargas y vincula el enchufe en la app Kasa.\n2. Busca su IP en tu router, por ejemplo 192.168.1.25. "
        "Usa solo tu red de confianza.\n3. Si requiere autenticación, introduce el correo y contraseña de la cuenta. La prueba consulta el estado sin cambiarlo.",
        "https://python-kasa.readthedocs.io/", {"SORA_KASA_HOST":"IP local del dispositivo","SORA_KASA_USER":"Correo de Kasa · opcional","SORA_KASA_PASSWORD":"Contraseña de Kasa · opcional"}),
    "tuya": ("Enchufe · Tuya",
        "1. Instala domótica desde Descargas. Vincula tu dispositivo en la app y tu cuenta en el proyecto de Tuya.\n"
        "2. Consulta la IP en tu router. En la información del dispositivo de tu proyecto busca Device ID y Local Key. Usa la versión de protocolo de tu equipo.\n"
        "3. Compatible con el interruptor DPS 1. La prueba solo lee el estado.",
        "https://platform.tuya.com/", {"SORA_TUYA_HOST":"IP local · por ejemplo 192.168.1.30","SORA_TUYA_ID":"Device ID","SORA_TUYA_KEY":"Local Key","SORA_TUYA_VERSION":"Versión del protocolo"}),
    "clima": ("Clima · resumen del día",
        "1. Consulta la latitud y longitud aproximadas de tu ciudad. No hace falta indicar tu domicilio.\n"
        "2. Usa decimales con punto. Mérida, por ejemplo, está en 20.97 y -89.62. La prueba y el resumen envían las coordenadas a Open-Meteo.",
        "https://open-meteo.com/", {"SORA_LATITUD":"Latitud · entre -90 y 90","SORA_LONGITUD":"Longitud · entre -180 y 180"}),
    "ollama": ("IA local · Ollama",
        "1. Instala Ollama desde su portal y arranca el servicio local. Descarga un modelo, por ejemplo con ollama pull llama3.2.\n"
        "2. Introduce el nombre exacto y prueba la conexión al puerto local 11434.\n3. Guarda, reinicia y elige Ollama en Asistente. Otros proveedores configurados pueden actuar como respaldo.",
        "https://ollama.com/download", {"SORA_OLLAMA_MODEL":"Modelo · por ejemplo llama3.2"}),
    "github": ("GitHub · incidencias",
        "1. Crea un token de acceso detallado para el repositorio que administras. Limita el permiso de escritura a Issues.\n"
        "2. Activa Crear incidencias en Agentes cuando quieras publicar. La prueba comprueba la cuenta sin publicar ni validar permisos del repositorio.",
        "https://github.com/settings/personal-access-tokens", {"GITHUB_TOKEN":"Token de GitHub"}),
    "steam": ("Steam",
        "1. Abre tu cliente de Steam. Para consultar la biblioteca cuando se necesite, solicita tu clave de Steam Web API en el portal.\n"
        "2. Activa Steam en Módulos. La prueba consulta la lista de métodos disponibles.",
        "https://steamcommunity.com/dev/apikey", {"STEAM_WEB_API_KEY":"Clave web de Steam"}),
    "nasa": ("NASA",
        "1. Solicita una clave en el portal de NASA y consulta tu correo.\n2. Guarda la clave para sustituir la de demostración. Prueba «Asteroides de hoy».",
        "https://api.nasa.gov/", {"NASA_API_KEY":"Clave de NASA"}),
    "discord": ("Discord · presencia y llamadas",
        "1. Configura primero Bot de Discord. Para presencia instala los extras de dispositivos y copia el ID de aplicación del portal.\n"
        "2. Para voz instala Discord · voz en llamadas. Crea el canal sora-llamada y permite al bot conectar y hablar. El ID de ese canal es opcional. "
        "Avisa a los participantes antes de usar @Sora entra. La prueba comprueba los componentes locales.",
        "https://discord.com/developers/applications", {"SORA_DISCORD_APP":"ID de aplicación para presencia","SORA_DISCORD_CANAL_LLAMADA":"ID del canal sora-llamada · opcional","SORA_DISCORD_MUSICA":"Carpeta de audio autorizado · opcional"}),
    "blender": ("Blender MCP",
        "1. Instala Blender y Blender MCP en Descargas. En Blender instala el complemento de la página del proyecto y actívalo.\n"
        "2. Conecta el complemento al puerto local 9876. Activa Herramientas MCP y Blender en Herramientas y revisa Habilidades.\n"
        "3. La prueba comprueba el servidor instalado y el puerto sin leer tu escena. En una escena de prueba pide «Describe la escena de Blender».",
        "https://github.com/ahujasid/mcp-for-blender", {}),
    "krita": ("Krita MCP · experimental",
        "1. Instala Krita desde Estudio y vídeo. Abre los recursos de Krita y copia allí el contenido de la carpeta pykrita incluida en Sora dentro de pykrita.\n"
        "2. Habilita Agent Bridge en el gestor de complementos de Python y reinicia Krita. Activa MCP y Krita en Herramientas. La prueba solo revisa la instalación.",
        "https://github.com/lennertvhoy/krita-mcp", {}),
    "playwright": ("Hora y Playwright · experimental",
        "1. En Descargas instala MCP · hora y Playwright y el navegador Chromium.\n2. En Herramientas habilita MCP y el perfil que necesites. "
        "Revisa las acciones permitidas antes de navegar. La prueba solo revisa los ejecutables locales.",
        "https://github.com/microsoft/playwright-mcp", {}),
}
PRIVADOS = {"SORA_OBS_PASSWORD","SORA_NTFY_URL","SORA_APPRISE_URL","SORA_KASA_PASSWORD",
            "SORA_TUYA_KEY","STEAM_WEB_API_KEY","GITHUB_TOKEN","NASA_API_KEY"}
OPCIONES = {"SORA_TUYA_VERSION":("3.3","3.1","3.2","3.4","3.5"),
            "SORA_CHATGPT_NAVEGADOR":("", "chromium","google-chrome-stable","google-chrome","brave","brave-browser"),
            "SORA_CHATGPT_MODO":("headless","visible")}
PUBLICOS = {k for _,_,_,campos in SERVICIOS.values() for k in campos} - PRIVADOS
BANDERAS={"SORA_CHATGPT_TEMPORAL",
                 "SORA_CONFIRMAR_CHATGPT","SORA_YT_HISTORIAL","SORA_TELEGRAM_SINCRONIZAR"}
PUBLICOS.update(BANDERAS | OPCIONES.keys())


class CampoInvalido(ValueError):
    """Mensaje local apto para mostrar en el panel."""


def validar(k, valor):
    if not isinstance(valor,str) or len(valor)>2048 or not valor.isprintable():
        raise CampoInvalido("Revisa el formato del campo.")
    if not valor:
        return ""
    if k in OPCIONES and valor not in OPCIONES[k]:
        raise CampoInvalido("Elige un valor de la lista.")
    if k in ("SORA_LATITUD","SORA_LONGITUD"):
        limite=90 if k=="SORA_LATITUD" else 180
        if not re.fullmatch(r"-?[0-9]{1,3}(?:\.[0-9]+)?",valor) or abs(float(valor))>limite:
            raise CampoInvalido("Revisa las coordenadas y usa punto decimal.")
    if k.endswith("_HOST"):
        try:
            ip = ipaddress.IPv4Address(valor)
        except ValueError:
            raise CampoInvalido("Usa la dirección IPv4 local del dispositivo.") from None
        if not any(ip in ipaddress.ip_network(red) for red in ("192.168.0.0/16","10.0.0.0/8","172.16.0.0/12")):
            raise CampoInvalido("Usa una IP de tu red local privada.")
    if k=="SORA_OBS_PORT" and not (re.fullmatch("[0-9]{1,5}",valor) and 1<=int(valor)<=65535):
        raise CampoInvalido("El puerto debe estar entre 1 y 65535.")
    if k=="SORA_NTFY_URL":
        try:
            url=urlsplit(valor)
            valido=url.scheme=="https" and url.hostname and not url.username and re.fullmatch(r"/[\w-]+",url.path) and not (url.query or url.fragment)
        except ValueError:
            valido=False
        if not valido:
            raise CampoInvalido("Usa una dirección HTTPS con un único tema de ntfy.")
    if k=="SORA_APPRISE_URL" and not re.fullmatch(r"[\w+-]+://\S+",valor):
        raise CampoInvalido("Revisa la URL de Apprise.")
    if k in ("SORA_KDE_ID","SORA_TUYA_ID") and not re.fullmatch("[a-zA-Z0-9_-]{1,128}",valor):
        raise CampoInvalido("Revisa el identificador del dispositivo.")
    if k in ("SORA_DISCORD_APP","SORA_DISCORD_CANAL_LLAMADA") and not re.fullmatch("[1-9][0-9]{16,19}",valor):
        raise CampoInvalido("Usa el ID numérico de Discord.")
    if k=="SORA_DISCORD_MUSICA" and not (Path(valor).is_absolute() and Path(valor).is_dir()):
        raise CampoInvalido("Selecciona una carpeta de audio existente.")
    if k in BANDERAS and valor not in ("0","1"):
        raise CampoInvalido("Elige activar o desactivar.")
    return valor


def aplicar(datos):
    ajustes=datos.get("conexiones",{})
    if isinstance(ajustes,dict):
        for k in PUBLICOS.intersection(ajustes):
            try:
                os.environ[k]=validar(k,ajustes[k])
            except ValueError:
                continue


def revisar(servicio, valores):
    campos=SERVICIOS[servicio][3]
    for k,nombre in campos.items():
        if not validar(k,valores.get(k,"")) and servicio not in ("obs","discord") and k not in ("SORA_KASA_USER","SORA_KASA_PASSWORD"):
            raise CampoInvalido("Falta completar "+nombre+".")
    if servicio=="kasa" and bool(valores.get("SORA_KASA_USER"))!=bool(valores.get("SORA_KASA_PASSWORD")):
        raise CampoInvalido("Introduce tanto el correo como la contraseña de Kasa o deja ambos vacíos.")


def prueba(servicio, valores):
    """Comprueba el destino seleccionado sin cambiar los ajustes del proceso principal."""
    revisar(servicio,valores)
    if servicio in ("kde","obs","kasa","tuya","ntfy","apprise"):
        # Ninguna credencial en los argumentos, registros ni respuestas del subproceso.
        resultado=subprocess.run([sys.executable, __file__, servicio], env=entorno_limpio(),
            input=json.dumps(valores), text=True, capture_output=True, timeout=35)
        if resultado.returncode==2:
            return "Pendiente · instala las dependencias desde Descargas."
        if resultado.returncode:
            return "Sin verificar · revisa la conexión, los permisos y las credenciales."
        if servicio in ("ntfy","apprise"):
            return "El servicio aceptó el aviso de prueba."
        return "Conexión comprobada · "+resultado.stdout.strip().splitlines()[-1]
    if servicio=="blender":
        import socket
        if not ((Path(__file__).parent/".integraciones/blender/Scripts/blender-mcp.exe").is_file() or shutil.which("blender-mcp")):
            return "Pendiente · instala Blender MCP desde Descargas."
        with socket.create_connection(("127.0.0.1",9876),timeout=3):
            return "Puerto local accesible. Comprueba la escena desde el chat."
    if servicio in ("playwright","krita","discord"):
        import importlib.util
        import descargas_sora as d
        if servicio=="playwright":
            ok=d.detectado("mcp") and (d.detectado("navegador") or shutil.which("chromium"))
        elif servicio=="krita":
            ok=shutil.which("krita") and (d.BASE/"recursos/krita/krita-mcp").is_file()
        else:
            ok=importlib.util.find_spec("pypresence") and d.detectado("llamadas")
        return "Componentes locales detectados. Falta comprobar la conexión en la aplicación." if ok else "Faltan componentes. Revisa Descargas."
    import requests
    url,opciones={
        "clima":("https://api.open-meteo.com/v1/forecast",{"params":{"latitude":valores.get("SORA_LATITUD"),"longitude":valores.get("SORA_LONGITUD"),"current":"temperature_2m"}}),
        "ollama":("http://127.0.0.1:11434/api/tags",{}),
        "github":("https://api.github.com/user",{"headers":{"Authorization":"Bearer "+valores.get("GITHUB_TOKEN","")}}),
        "steam":("https://api.steampowered.com/ISteamWebAPIUtil/GetSupportedAPIList/v1/",{"params":{"key":valores.get("STEAM_WEB_API_KEY")}}),
        "nasa":("https://api.nasa.gov/planetary/apod",{"params":{"api_key":valores.get("NASA_API_KEY")}}),
    }[servicio]
    with requests.get(url,**opciones,timeout=10,allow_redirects=False) as r:
        if r.status_code!=200:
            return f"Sin verificar · respuesta HTTP {r.status_code}."
        if servicio=="clima":
            return "Conexión comprobada · "+str(r.json()["current"]["temperature_2m"])+" °C"
        if servicio=="ollama":
            modelos={m["name"] for m in r.json()["models"]}
            modelo=valores["SORA_OLLAMA_MODEL"]
            if modelo not in modelos and modelo+":latest" not in modelos:
                return "Ollama responde, pero no encuentra ese modelo."
        if servicio=="steam":
            return "Steam responde. La biblioteca y los permisos de la clave se comprueban al usarla."
        return "Conexión comprobada."


if __name__=="__main__":
    servicio=sys.argv[1]
    if servicio not in ("kde","obs","kasa","tuya","ntfy","apprise"):
        raise SystemExit(1)
    try:
        valores=json.load(sys.stdin)
        revisar(servicio,valores)
        os.environ.update({k:valores.get(k,"") for k in SERVICIOS[servicio][3]})
        import modulo_conectores
        aviso=servicio in ("ntfy","apprise")
        respuesta=modulo_conectores.procesar(servicio, "Prueba de conexión de Sora" if aviso else "estado")
        print("OK" if aviso else respuesta)
    except ImportError:
        raise SystemExit(2)
    except Exception:
        raise SystemExit(1)


def youtube(origen,archivo):
    if origen=="ninguno":
        import requests
        with requests.get("https://music.youtube.com/",timeout=10,allow_redirects=False,stream=True) as r:
            return "YouTube accesible en modo público." if r.ok else "YouTube no disponible."
    exe=shutil.which("yt-dlp") or str(Path(sys.executable).parent/"yt-dlp")
    from tempfile import TemporaryDirectory
    with TemporaryDirectory() as tmp:
        if origen=="archivo":
            # yt-dlp puede actualizar su archivo. Solo se le entrega una copia temporal.
            if not archivo.is_file() or archivo.is_symlink():
                return "Importa de nuevo el archivo de YouTube."
            copia=Path(tmp)/"youtube.txt"
            shutil.copyfile(archivo,copia)
            args=["--cookies",str(copia)]
        elif origen in ("brave","chrome","chromium","firefox"):
            args=["--cookies-from-browser",origen]
        else:
            return "Elige un navegador compatible."
        r=subprocess.run([exe,"--ignore-config",*args,"--flat-playlist","--playlist-end","1",
            "--simulate","--print","%(id)s","https://music.youtube.com/playlist?list=LM"],
            capture_output=True,timeout=50,env=entorno_limpio(),stdin=subprocess.DEVNULL)
        if r.returncode==0 and r.stdout.strip():
            return "Acceso a Me gusta comprobado. No se reprodujo contenido."
        return "Sin verificar. Revisa la sesión, las cookies y que Me gusta tenga al menos una canción."
