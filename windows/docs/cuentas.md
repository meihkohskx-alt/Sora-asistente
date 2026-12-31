[Manual de Windows 11](manual.md) · [Inicio](../README.md)

# Cuentas, inteligencia artificial y mensajería

Puedes usar el reloj, los temporizadores y las órdenes locales compatibles sin conectar ninguna cuenta. Decide qué servicios recibirán datos. Crea una credencial separada para Sora cuando el servicio lo permita. Usa el llavero del panel o **Solo esta sesión** si aparece. Una clave en `.env` se guarda como texto legible. Los campos vacíos de los ejemplos deben completarse en tu equipo. No pegues las claves en el chat.

[IA](#ia) · [ChatGPT](#chatgpt) · [Google](#google) · [Telegram](#telegram) · [Discord](#discord) · [YouTube](#youtube) · [15 conexiones](servicios.md)

<a id="ia"></a>
## Elegir una IA

1. En **Inteligencia artificial** elige un proveedor. Abre el portal desde el panel, crea una clave de API y pégala en el campo privado. Usa la prueba de conexión antes de guardar. No se necesita configurar todos los proveedores.
2. En **Asistente → IA preferida** elige ese proveedor o Automática. Reinicia y pregunta «Explica la lluvia en dos frases». Preguntar la hora solo prueba el reloj.
3. Si falla, revisa la clave y el modelo seleccionado en el archivo. Comprueba la disponibilidad y cuota en tu cuenta. El acceso a una aplicación de chat y una clave de API se configuran por separado.

| Servicio | Clave o modelo | Interruptor adicional en .env | Preferencia |
|---|---|---|---|
| [Groq](https://console.groq.com/keys) | `GROQ_API_KEY` | — | `groq` |
| [Gemini](https://aistudio.google.com/apikey) | `GEMINI_API_KEY` | — | `gemini` |
| [OpenRouter](https://openrouter.ai/settings/keys) | `OPENROUTER_API_KEY` | — | `openrouter` |
| [Mistral](https://console.mistral.ai) | `MISTRAL_API_KEY` | `SORA_MISTRAL=1` | `mistral` |
| [OpenAI](https://platform.openai.com/api-keys) | `OPENAI_API_KEY` | `SORA_OPENAI=1` | `openai` |
| [DeepSeek](https://platform.deepseek.com/api_keys) | `DEEPSEEK_API_KEY` | `SORA_DEEPSEEK=1` | `deepseek` |
| [Ollama](servicios.md#ollama) | `SORA_OLLAMA_MODEL` | Servicio local activo | `ollama` |

Ejemplo para una API. Completa la primera línea y sustituye las asignaciones correspondientes de la plantilla.

```dotenv
OPENAI_API_KEY=
SORA_OPENAI=1
SORA_PROVEEDOR=openai
```

Alternativa con un modelo local que ya hayas descargado en Ollama.

```dotenv
SORA_OLLAMA_MODEL=llama3.2
SORA_PROVEEDOR=ollama
```

La preferencia permite respaldos. Si quieres limitar el envío de información, retira las claves de proveedores que no uses y desactiva voz remota, búsquedas, integraciones y sincronización. Elegir Ollama por sí solo no deja toda Sora sin conexión.

<a id="chatgpt"></a>
## ChatGPT en el navegador

Abre **ChatGPT**. Prepara un navegador compatible y Playwright, abre el perfil reservado para Sora e inicia sesión allí. Cierra esa ventana y comprueba la sesión desde el panel. Guarda. Activa el módulo de IA web y **Consultar ChatGPT**. Prueba «Consulta ChatGPT sobre astronomía». Las consultas pueden quedar en tu cuenta. Si el sitio pide una comprobación, usa la ventana visible.

```dotenv
SORA_MODULO_IA_WEB=1
SORA_ACCION_CONSULTAR_CHATGPT=1
SORA_CONFIRMAR_CHATGPT=1
SORA_CHATGPT_MODO=visible
SORA_CHATGPT_TEMPORAL=1
SORA_LECTURA_WEB=preguntar
```

<a id="google"></a>
## Google, Gmail, Calendar y Drive

1. En tu proyecto de Google Cloud habilita Gmail API, Google Calendar API y Google Drive API. Configura el público OAuth y añade tu cuenta de prueba si corresponde. Crea un cliente de escritorio y descarga su JSON.
2. En **Google** selecciona el JSON del cliente. Revisa los accesos en el navegador y autoriza Drive por separado. La aplicación usa `credentials.json`, `token.json` y `drive.json` en la configuración de usuario. Un archivo de sesión usado no sustituye al JSON del cliente.
3. En **Módulos** activa Calendario o Productividad y en **Habilidades** habilita solo la operación elegida. Revisa **Correo** y **Agentes** para las funciones siguientes.

```dotenv
SORA_MODULO_CALENDARIO=1
SORA_ACCION_CALENDARIO_CONSULTAR=1
SORA_MODULO_PRODUCTIVIDAD=1
SORA_ACCION_CORREO_RESUMEN=1
SORA_CORREO=1
SORA_GMAIL_BUSCAR=1
SORA_DRIVE=1
SORA_CORREO_AUTOMATICO=0
```

Prueba «¿Qué tengo mañana?», «Busca en Gmail subject:escuela» y «Lista archivos de Drive». Lee la lista antes de usar un número. Prueba primero con borradores y archivos de ejemplo. Para responder automáticamente necesitas modo 3, Correo activo, remitentes concretos en **Correo** y activar la respuesta automática. Prueba desde una dirección autorizada con «Sora, ¿qué hora es?». El mensaje puede procesarse con IA. Desactiva la respuesta al finalizar.

**Desvincular Google** quita las copias de este equipo. Para retirar el acceso remoto revisa también las autorizaciones de tu cuenta. Los comandos de Gmail y Drive se explican [uno por uno](ordenes.md#gmail).

<a id="telegram"></a>
## Telegram

1. En **Telegram** abre BotFather y crea un bot exclusivo con `/newbot`. Selecciona su nombre y usuario. Detén otras copias del mismo bot. Pega el token en el campo privado de Sora.
2. Usa **Probar token sin enviar mensajes** y **Vincular mi cuenta**. Envía al bot por privado el código que muestre el panel dentro de cinco minutos. Revisa la identidad en la computadora antes de aceptar.
3. Revisa la sincronización del escritorio. Desmárcala si no quieres copiar las conversaciones locales al teléfono. Reinicia y pide `/ayuda`, `/estado` y `/habilidades`. Para notas de voz usa un clip corto y configura el reconocimiento en Voz.
4. Si ya conoces tu ID personal numérico y utilizas el archivo manualmente, completa los dos campos vacíos de este bloque. No uses el nombre de usuario ni el ID del bot.

```dotenv
SORA_TELEGRAM=1
SORA_TELEGRAM_TOKEN=
SORA_TELEGRAM_ID=
SORA_TELEGRAM_AVISO=1
SORA_TELEGRAM_SINCRONIZAR=0
```

Para el control asistido, revisa **Control del escritorio** y **Capturas y visión**. Cierra ventanas privadas. Para ver la pantalla de Windows, envía `/verpc` y responde en el chat y en la computadora. El bot actualiza una imagen de la pantalla principal cada pocos segundos si hay cambios. Usa `/pc ventanas`, `/pc enfoca Firefox` o `/pc controles`. Prueba la escritura solo en un campo vacío enfocado. El plazo máximo es de diez minutos. Detén con `/pararpc` o el botón local. Se intenta retirar la última imagen, pero puede quedar en el chat. Consulta [los límites del control asistido](../README.md#telegram).

### Referencia del chat privado

| Orden | Qué esperar |
|---|---|
| `/ayuda` y `/habilidades` | Ayuda y operaciones habilitadas para esa sesión |
| `/hora`, `/alarmas`, `/temporizadores` | Reloj y avisos del equipo |
| `/estado` | Información de la computadora |
| `/historial` y `/actividad` | Estado de los registros y tiempo por aplicación si están preparados |
| `/captura` | Una imagen de la pantalla en el chat tras revisar la solicitud |
| `/foto` | Un retrato del álbum de Sora |
| `/archivo ejemplo.txt` | Busca el archivo local para compartirlo. Revisa la ruta antes de aceptar |
| `/bateria` | Batería del teléfono vinculado con KDE Connect |
| `/buscar apuntes` | Busca en Drive. Tras revisar el listado puedes pedir «el 1 aquí» |
| `/controlpc` y `/configurarpc` | Instrucciones específicas de esta edición |
| `/verpc` y `/pararpc` | Solicitan la vista del equipo y detienen la sesión |
| `/pc ventana activa`, `/pc enfoca Firefox` | Consultan o cambian el foco durante la sesión |
| `/pc controles`, `/pc pulsa Aceptar`, `/pc escribe aquí Hola` | Consultan controles o solicitan una acción sobre un destino verificable |
| `/apagar` | Solicita apagar la computadora. Guarda tu trabajo y cancela si solo estás probando |
| `/si`, `/no` y `/cancelar` | Confirman o rechazan la solicitud pendiente. La confirmación caduca en 60 segundos |

Puedes adjuntar una foto o documento de prueba y añadir «súbelo a Drive». El bot indica límites de 20 MB para la descarga y 18 MB para adjuntarlo a Gmail. Comprueba el resultado en el destino antes de repetir un envío.

Para desconectar abre **Telegram → Desactivar Telegram** y quita el token y la cuenta si procede. Retira también las variables manuales. Si el token se compartió, sustitúyelo en BotFather. Nunca uses el mismo bot a la vez en las dos ediciones.

<a id="discord"></a>
## Discord

Crea una aplicación y un bot en el [portal de Discord](https://discord.com/developers/applications). Invítalo a un servidor en el que puedas autorizarlo. Para empezar permite ver y enviar mensajes en un canal de prueba. Copia el ID numérico del canal de texto con el modo desarrollador. En **Bot de Discord** guarda ese ID y el token del bot. En **Discord** activa las menciones y usa el modo 3.

```dotenv
SORA_DISCORD_TOKEN=
SORA_DISCORD_CANAL=
SORA_DISCORD_CHAT=1
SORA_DISCORD_ADMIN_ID=
```

Escribe `@Sora ¿cómo se forma un arcoíris?`. La respuesta es pública. Para administrar desde Discord, configura el ID de **una cuenta de usuario autorizada** y concede al bot solo los permisos necesarios. Deja el ID vacío si no necesitas administración desde Discord. Para probar pide el estado antes de modificar canales o roles. Confirma en el mismo canal con `@Sora sí` en menos de 60 segundos.

La presencia usa el ID de la aplicación. Las llamadas requieren otro canal de **texto** llamado `sora-llamada` y una sala de voz. Consulta [Conexiones](servicios.md#discord), [Llamadas](discord-llamada.md) y [Administración por operación](ordenes.md#discord).

<a id="youtube"></a>
## YouTube y reproducción

Instala mpv, FFmpeg y Node.js. Activa Música y las acciones de reproducción que quieras usar. La pausa y la reanudación dependen del módulo Música. Prueba «Pon sonidos de lluvia» y «Pausa la música». Para listas privadas abre **YouTube**, elige el navegador en el que iniciaste sesión y comprueba acceso. Si usas un archivo de cookies, selecciona solo tus entradas de YouTube en formato Netscape. La copia puede permitir acceso a tu cuenta. Evita incluirla en el proyecto y revócala cuando ya no la uses.

```dotenv
SORA_MODULO_MUSICA=1
SORA_ACCION_MUSICA_FONDO=1
SORA_YT_HISTORIAL=0
SORA_YT_JS=node
```

Si falla una lista privada, prueba primero una reproducción pública. Si funciona, vuelve a comprobar la sesión y el origen elegidos. Cambiar la cuenta en un navegador distinto puede no modificar el perfil guardado.
