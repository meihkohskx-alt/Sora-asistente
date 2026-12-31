[Manual de Linux](manual.md) · [Inicio](../README.md)

# Las 15 conexiones del panel

Entra en **Conexiones**, selecciona el servicio, rellena los campos y revisa el alcance de la prueba antes de usarla. Guarda los cambios y reinicia. El archivo `.env` admite los identificadores que aparecen debajo de cada servicio. Las direcciones de notificación y las claves son privadas. Los bloques de ejemplo son independientes. Edita solo el del servicio elegido en tu [plantilla](../env.example). Sustituye los datos de ejemplo, completa los campos privados que correspondan y evita duplicar las líneas. Los valores vacíos por sí solos no vinculan una cuenta. Para el bot de chat, Google y YouTube consulta [Cuentas](cuentas.md).

[Teléfono · KDE Connect](#kde) · [OBS Studio](#obs) · [Avisos · ntfy](#ntfy) · [Avisos · Apprise](#apprise) · [Enchufe · Kasa](#kasa) · [Enchufe · Tuya](#tuya) · [Clima · resumen del día](#clima) · [IA local · Ollama](#ollama) · [GitHub · incidencias](#github) · [Steam](#steam) · [NASA](#nasa) · [Discord · presencia y llamadas](#discord) · [Blender MCP](#blender) · [Krita MCP · experimental](#krita) · [Hora y Playwright · experimental](#playwright)

<a id="kde"></a>
## Teléfono · KDE Connect

1. En Descargas → Dispositivos y archivos instala KDE Connect y abre la app también en el teléfono.
2. Usa la misma red de confianza, solicita vinculación y acepta en el otro dispositivo. Activa los complementos necesarios.
3. Busca equipos, elige el tuyo y guarda. Activa Teléfono vinculado en Habilidades. Prueba «¿Cuánta batería tiene mi móvil?».

[Página del servicio](https://kdeconnect.kde.org/)

- `SORA_KDE_ID` · ID del teléfono vinculado

```dotenv
SORA_KDE_ID=
SORA_ACCION_TELEFONO_VINCULADO=1
```

Empieza con `conector kde listar`. Si el equipo no aparece, comprueba el emparejamiento en ambos lados. Para transferencias habilita también `SORA_ACCION_ENVIAR_AL_TELEFONO`.

<a id="obs"></a>
## OBS Studio

1. Instala Estudio y vídeo en Descargas y abre OBS.
2. En Herramientas → Ajustes del servidor WebSocket activa el servidor y la autenticación. Mantén la conexión local.
3. Deja los campos vacíos para usar la configuración local de OBS. La prueba solo consulta si estás grabando.

[Página del servicio](https://obsproject.com/)

- `SORA_OBS_PORT` · Puerto local · habitual 4455
- `SORA_OBS_PASSWORD` · Contraseña de WebSocket

```dotenv
SORA_OBS_PORT=4455
SORA_OBS_PASSWORD=
SORA_OBS_CIERRE_MINUTOS=10
SORA_ACCION_GRABACION_OBS=1
```

Prueba `conector obs estado`. Si el puerto configurado en OBS es distinto, usa ese número. Para grabar revisa [los ajustes de captura](recetas.md#historial-grabación-y-archivos).

<a id="ntfy"></a>
## Avisos · ntfy

1. Abre ntfy y suscríbete a un tema privado en tu dispositivo.
2. Copia la dirección completa del tema, por ejemplo https://avisos.ejemplo.org/mi-tema. Trátala como una contraseña. La prueba envía un aviso al tema.

[Página del servicio](https://docs.ntfy.sh/)

- `SORA_NTFY_URL` · URL del tema

```dotenv
SORA_NTFY_URL=
SORA_ACCION_NOTIFICAR_NTFY=1
```

Usa HTTPS y un único nombre de tema. Envía `conector ntfy Prueba` cuando tengas abierto el receptor. Si Sora indica que el servidor aceptó el mensaje, comprueba también la notificación en el dispositivo.

<a id="apprise"></a>
## Avisos · Apprise

1. Instala los extras de notificaciones desde Descargas.
2. Busca el servicio de destino en la guía y crea su URL de Apprise, por ejemplo tgram://TOKEN/CHAT. Usa solo destinos de confianza. La prueba envía un aviso.

[Página del servicio](https://github.com/caronc/apprise/wiki)

- `SORA_APPRISE_URL` · URL de notificación

```dotenv
SORA_APPRISE_URL=
SORA_ACCION_NOTIFICAR_APPRISE=1
```

La URL depende de tu proveedor. Revisa el destino y prueba `conector apprise Prueba` con un canal propio.

<a id="kasa"></a>
## Enchufe · Kasa

1. Instala domótica desde Descargas y vincula el enchufe en la app Kasa.
2. Busca su IP en tu router, por ejemplo 192.168.1.25. Usa solo tu red de confianza.
3. Si requiere autenticación, introduce el correo y contraseña de la cuenta. La prueba consulta el estado sin cambiarlo.

[Página del servicio](https://python-kasa.readthedocs.io/)

- `SORA_KASA_HOST` · IP local del dispositivo
- `SORA_KASA_USER` · Correo de Kasa · opcional
- `SORA_KASA_PASSWORD` · Contraseña de Kasa · opcional

```dotenv
SORA_KASA_HOST=192.168.1.25
SORA_KASA_USER=
SORA_KASA_PASSWORD=
SORA_ACCION_ENCHUFE_KASA=1
```

Sustituye la IPv4 por la de tu enchufe. Prueba `conector kasa estado` antes de cualquier cambio.

<a id="tuya"></a>
## Enchufe · Tuya

1. Instala domótica desde Descargas. Vincula tu dispositivo en la app y tu cuenta en el proyecto de Tuya.
2. Consulta la IP en tu router. En la información del dispositivo de tu proyecto busca Device ID y Local Key. Usa la versión de protocolo de tu equipo.
3. Compatible con el interruptor DPS 1. La prueba solo lee el estado.

[Página del servicio](https://platform.tuya.com/)

- `SORA_TUYA_HOST` · IP local · por ejemplo 192.168.1.30
- `SORA_TUYA_ID` · Device ID
- `SORA_TUYA_KEY` · Local Key
- `SORA_TUYA_VERSION` · Versión del protocolo

```dotenv
SORA_TUYA_HOST=192.168.1.30
SORA_TUYA_ID=
SORA_TUYA_KEY=
SORA_TUYA_VERSION=3.3
SORA_ACCION_ENCHUFE_TUYA=1
```

Prueba `conector tuya estado`. Si falla revisa la IP, la clave local y el protocolo que usa tu dispositivo.

<a id="clima"></a>
## Clima · resumen del día

1. Consulta la latitud y longitud aproximadas de tu ciudad. No hace falta indicar tu domicilio.
2. Usa decimales con punto. Mérida, por ejemplo, está en 20.97 y -89.62. La prueba y el resumen envían las coordenadas a Open-Meteo.

[Página del servicio](https://open-meteo.com/)

- `SORA_LATITUD` · Latitud · entre -90 y 90
- `SORA_LONGITUD` · Longitud · entre -180 y 180

```dotenv
SORA_LATITUD=20.97
SORA_LONGITUD=-89.62
SORA_RESUMEN=1
SORA_ACCION_RESUMEN_MATUTINO=1
SORA_RESUMEN_INICIO=0
```

El ejemplo usa Mérida. Para probar sin avisos automáticos pregunta «Dame el resumen de hoy». Revisa la ubicación y el signo de la longitud si el clima es de otra ciudad.

<a id="ollama"></a>
## IA local · Ollama

1. Instala Ollama desde su portal y arranca el servicio local. Descarga un modelo, por ejemplo con ollama pull llama3.2.
2. Introduce el nombre exacto y prueba la conexión al puerto local 11434.
3. Guarda, reinicia y elige Ollama en Asistente. Otros proveedores configurados pueden actuar como respaldo.

[Página del servicio](https://ollama.com/download)

- `SORA_OLLAMA_MODEL` · Modelo · por ejemplo llama3.2

```dotenv
SORA_OLLAMA_MODEL=llama3.2
SORA_PROVEEDOR=ollama
```

El nombre debe coincidir con el modelo disponible en tu equipo. Si la prueba no lo encuentra, comprueba la lista local con `ollama list`.

<a id="github"></a>
## GitHub · incidencias

1. Crea un token de acceso detallado para el repositorio que administras. Limita el permiso de escritura a Issues.
2. Activa Crear incidencias en Agentes cuando quieras publicar. La prueba comprueba la cuenta sin publicar ni validar permisos del repositorio.

[Página del servicio](https://github.com/settings/personal-access-tokens)

- `GITHUB_TOKEN` · Token de GitHub

```dotenv
GITHUB_TOKEN=
SORA_GITHUB_PUBLICO=1
SORA_GITHUB_ISSUES=0
```

«Info de GitHub python/cpython» sirve para comprobar las consultas públicas. Las incidencias usan otro permiso. Para crearlas activa `SORA_GITHUB_ISSUES=1` y revisa repositorio y texto antes de confirmar.

<a id="steam"></a>
## Steam

1. Abre tu cliente de Steam. Para consultar la biblioteca cuando se necesite, solicita tu clave de Steam Web API en el portal.
2. Activa Steam en Módulos. La prueba consulta la lista de métodos disponibles.

[Página del servicio](https://steamcommunity.com/dev/apikey)

- `STEAM_WEB_API_KEY` · Clave web de Steam

```dotenv
STEAM_WEB_API_KEY=
SORA_MODULO_STEAM=1
SORA_ACCION_STEAM_CONSULTA=1
```

Prueba «¿Qué juegos tengo en Steam?». Revisa qué cuenta está abierta y la visibilidad de la biblioteca si el resultado está incompleto.

<a id="nasa"></a>
## NASA

1. Solicita una clave en el portal de NASA y consulta tu correo.
2. Guarda la clave para sustituir la de demostración. Prueba «Asteroides de hoy».

[Página del servicio](https://api.nasa.gov/)

- `NASA_API_KEY` · Clave de NASA

```dotenv
NASA_API_KEY=
SORA_CIENCIA_JARVIS=1
```

Prueba «Asteroides de hoy». Si falla la consulta revisa tu clave y la disponibilidad del servicio.

<a id="discord"></a>
## Discord · presencia y llamadas

1. Configura primero Bot de Discord. Para presencia instala los extras de dispositivos y copia el ID de aplicación del portal.
2. Para voz instala Discord · voz en llamadas. Crea el canal sora-llamada y permite al bot conectar y hablar. El ID de ese canal es opcional. Avisa a los participantes antes de usar @Sora entra. La prueba comprueba los componentes locales.

[Página del servicio](https://discord.com/developers/applications)

- `SORA_DISCORD_APP` · ID de aplicación para presencia
- `SORA_DISCORD_CANAL_LLAMADA` · ID del canal sora-llamada · opcional
- `SORA_DISCORD_MUSICA` · Carpeta de audio autorizado · opcional

```dotenv
SORA_DISCORD_APP=
SORA_DISCORD_CANAL_LLAMADA=
SORA_DISCORD_MUSICA=
SORA_ACCION_ACTIVIDAD_DISCORD=1
```

Deja la carpeta vacía para usar `musica_discord` desde el directorio de inicio, o introduce la ruta absoluta de una carpeta existente. El canal de llamada debe ser de texto. Sigue la [guía de llamadas](discord-llamada.md).

<a id="blender"></a>
## Blender MCP

1. Instala Blender y Blender MCP en Descargas. En Blender instala el complemento de la página del proyecto y actívalo.
2. Conecta el complemento al puerto local 9876. Activa Herramientas MCP y Blender en Herramientas y revisa Habilidades.
3. La prueba comprueba el servidor instalado y el puerto sin leer tu escena. En una escena de prueba pide «Describe la escena de Blender».

[Página del servicio](https://github.com/ahujasid/mcp-for-blender)

```dotenv
SORA_MCP=1
SORA_BLENDER=1
SORA_ACCION_BLENDER=1
```

Si la prueba de puerto falla, abre Blender y comprueba el estado del complemento. Guarda una copia de la escena antes de modificarla.

<a id="krita"></a>
## Krita MCP · experimental

1. Instala Krita desde Estudio y vídeo. Abre los recursos de Krita y copia allí el contenido de la carpeta pykrita incluida en Sora dentro de pykrita.
2. Habilita Agent Bridge en el gestor de complementos de Python y reinicia Krita. Activa MCP y Krita en Herramientas. La prueba solo revisa la instalación.

[Página del servicio](https://github.com/lennertvhoy/krita-mcp)

```dotenv
SORA_MCP=1
SORA_MCP_KRITA=1
SORA_ACCION_MCP=1
```

Escribe `mcp krita` y comprueba que lista las herramientas permitidas antes de trabajar con una copia de tu dibujo.

<a id="playwright"></a>
## Hora y Playwright · experimental

1. En Descargas instala MCP · hora y Playwright y el navegador Chromium.
2. En Herramientas habilita MCP y el perfil que necesites. Revisa las acciones permitidas antes de navegar. La prueba solo revisa los ejecutables locales.

[Página del servicio](https://github.com/microsoft/playwright-mcp)

```dotenv
SORA_MCP=1
SORA_ACCION_MCP=1
SORA_MCP_TIEMPO=1
SORA_MCP_PLAYWRIGHT=1
```

Prueba `mcp tiempo` y `mcp playwright` por separado. Si solo necesitas la hora, desactiva Playwright. La detección del programa no comprueba la navegación real.
