# Configuración e integraciones

[Volver al inicio](../README.md)

## Panel de primer inicio

[Ver la bienvenida](inicio-sora.png) · [Ver las preferencias](panel-sora.png)

Con Sora abierta, pulsa el engranaje junto al chat o **Ctrl + ,** en los modos 1 y 2. En el modo 3 entra en **⚙ → Cuentas** o busca el servicio, por ejemplo «Drive». Guarda primero los cambios pendientes. El formulario se abre en una ventana local y las claves permanecen fuera del visor. **Volver a Sora** cierra el panel sin terminar la sesión.

Las preferencias que admiten cambios en vivo comparten el estado del menú normal. Los cambios de claves, bots, modo inicial y micrófono de inicio se aplican al reiniciar. Para guardar claves durante la ejecución necesitas el llavero. Si solo quieres usarlas temporalmente, elige **Solo esta sesión** antes de abrir Sora.

Con Sora cerrada, abre **Sora.desktop** o ejecuta `bash instalar.sh --menu`. Funciona sin el visor. **Inicio** ofrece una prueba local de la hora. **Diagnóstico** comprueba componentes instalados y permite importar o exportar preferencias de voz, avatar y conversación sin cuentas, permisos ni registro del tiempo de juego. Puedes volver a cualquier categoría de la izquierda. Las preferencias de las nueve categorías usan la misma validación que el menú del avatar.

- **Inteligencia artificial**. Elige Groq, Gemini, OpenRouter, Mistral, OpenAI o DeepSeek. Abre el portal, crea una clave y pégala en el campo oculto. **Probar conexión** hace una consulta de lectura al proveedor elegido. Guarda la clave y elige la IA preferida en **Asistente**. La prueba no garantiza que cada modelo esté disponible.
- **Google**. Usa el selector de JSON de cliente OAuth de escritorio. Revisa en el navegador los permisos de Gmail y Calendario y después los de Drive. Se usan `credentials.json` y `token.json` en el proyecto y `drive.json` en la configuración local. No selecciones un archivo de sesión como cliente.
- **Telegram**. Crea un bot dedicado, pega su token y envía el código privado al bot desde tu teléfono. Confirma la cuenta en el panel. **Desactivar Telegram** detiene el acceso del bot en la sesión actual y en el próximo arranque. Si tienes otra instancia abierta, reiníciala para aplicar el cambio allí. Revoca el token con BotFather si lo compartiste.
- **YouTube**. Para uso público elige **ninguno**. Puedes seleccionar el navegador o importar un archivo de cookies Netscape. La copia privada `youtube.txt` conserva solo registros de YouTube. Cambiar de opción deja de usar la copia, pero no borra el archivo original ni revoca la sesión.
- **Bot de Discord**. Introduce el token del bot y el ID del canal. Revisa los permisos y el interruptor de menciones en **Discord**. Las respuestas son públicas y requieren modo 3.

Las preferencias se guardan dentro de `$XDG_CONFIG_HOME/sora` o `~/.config/sora`. El archivo `inicio.json` contiene opciones y referencias al llavero. Las claves y tokens temporales se pierden al cerrar el panel sin abrir Sora o al terminar el proceso. Con llavero, quitar una clave del panel no revoca las copias que ya existan en el proveedor o en `.env`. Si no hay llavero disponible, selecciona **Solo esta sesión**.

## Módulos

En una instalación nueva sin configuración anterior, el micrófono empieza en pausa. Los 17 módulos opcionales, la memoria, las sesiones, los conectores, las herramientas, los agentes y los aportes empiezan desactivados. Para activar Google, revisa además Calendario en Módulos, Gmail y Drive en Agentes, y la sección Correo. Para habilitar OBS o dispositivos, usa Habilidades. Se respetan las opciones explícitas del entorno. Esta selección no garantiza aislamiento de red. Los servicios externos pueden recibir consultas y archivos al usarlos.

En el panel local puedes elegir **Mínimo**, **Productividad** o **Juego**. **Personalizado** recupera la selección guardada al abrir la sección. Puedes revisar los interruptores y guardar. En **Habilidades** puedes buscar una acción concreta y desactivarla. Para volver a usarla, activa también su módulo y sus permisos. Las funciones esenciales siguen disponibles. Consulta el [inventario](permisos.md).

El control de intensidad ajusta el estilo de las respuestas. Puedes mantener tus preferencias de trato y humor. Para ejecutar código de un proyecto, revisa el archivo y la carpeta. Si cambia el archivo antes de aceptar, repite la petición. Instalar dependencias de ese proyecto requiere otra autorización. Los programas se ejecutan con los permisos de tu usuario.

Abre **Configuración → Módulos** en la ventana local o en el engranaje del avatar. Cada interruptor explica qué órdenes controla. Para empezar con pocas funciones pulsa **Desmarcar opcionales**, activa las que quieras y guarda. La selección se conserva al reiniciar. Para recuperar una función, vuelve a activar su interruptor.

El chat, la ayuda, los ajustes, las confirmaciones, la parada, la salida y el reloj están protegidos. Si desactivas Aplicaciones, todavía puedes cerrar Sora. Si apagas Música o Fondos, puedes decir «detén la música» o «deja de cambiar el fondo» para detener lo que ya se había iniciado.

Los 17 grupos afectan a las habilidades registradas de Sora. Se comprueba la selección antes de ejecutar órdenes y al confirmar pasos pendientes. Los cambios de permisos en esta sesión invalidan las [confirmaciones afectadas](tareas.md#cambios-de-permisos-durante-una-tarea), incluso si vuelves a activar la opción. Las operaciones ya iniciadas pueden terminar. Las funciones con ajustes independientes, como el correo automático, los conectores, la vista remota y los aportes, conservan sus propios controles. Desactivar un módulo no desinstala paquetes, borra archivos ni revoca el acceso de una cuenta.

## Conexiones desde el panel

Usa **ChatGPT** para gestionar la sesión del navegador y **Conexiones** para teléfonos, avisos, domótica, OBS, Ollama, clima, Discord, Steam, GitHub, NASA y los perfiles MCP incluidos. Las [instrucciones por servicio](../README.md#conexiones) describen cómo habilitarlos. Solo se guardan en el llavero los campos secretos de los formularios de conectores. La opción temporal conserva esos datos en memoria hasta que termina el proceso. Las cookies importadas, el perfil del navegador y las sesiones de Google tienen sus propios archivos locales.

Para cambiar de dispositivo o cuenta introduce otra vez su contraseña. Para quitar la configuración, usa el botón de retirada y reinicia Sora. Las credenciales de un entorno anterior pueden seguir disponibles si se definieron fuera del panel. Revoca en el proveedor todo acceso que desees invalidar.

## Referencia avanzada para desarrolladores

### Configuración manual opcional

Sora lee `.env` junto a `sora.py`. Escribe una asignación por línea y reinicia el programa después de editarla. [env.example](../env.example) contiene la configuración inicial. Los valores siguientes corresponden al código salvo donde se indique.

## Ajustes del modo 3

Pulsa el engranaje junto a OpenANI. Si desactivaste OpenANI, el engranaje queda al lado del botón del fondo. [Ver captura del menú](ajustes-vrm.png).

- **Conversación** controla la iniciativa, las pausas, el horario de silencio y la lectura de respuestas largas de ChatGPT.
- **Voz** permite escoger el motor y ajustar la detección de voz, las interrupciones, la división en frases y la caché.
- **Avatar** configura el movimiento al iniciar, el modo juego, la transparencia de los clics y el registro de horas de juego. El botón OpenANI sigue cambiando el movimiento para la sesión actual.
- **Asistente** permite elegir entre los proveedores configurados y ajustar el saludo, los avisos de descanso, la memoria, el resumen y el diagnóstico. La IA preferida se intenta primero en conversaciones y órdenes compatibles. Si falla se conserva el orden de respaldo.
- **Discord** permite activar o desactivar las respuestas de texto a menciones directas en el canal de servidor configurado. Usa «@Sora ¿qué puedes hacer?» seleccionando el bot en el menú de menciones. Sus respuestas son públicas. Solo recibe solicitudes del canal indicado en `SORA_DISCORD_CANAL` y usa `SORA_DISCORD_TOKEN`. Ignora mensajes privados, otros canales, bots y webhooks. El bot debe poder ver el canal y enviar mensajes.
- **Correo** permite activar las respuestas automáticas de Gmail solo en el modo 3. Mantén habilitado el correo, activa el interruptor de respuestas, escribe una dirección completa por línea en **Remitentes autorizados** y pulsa **Guardar**. Elimina una dirección y guarda para revocar su acceso. La lista vacía y el interruptor apagado impiden todo envío automático.
- **Agentes** reúne [investigación, delegación, memoria, integraciones y seguimientos diarios](agentes.md).
- **Herramientas** y **Aportes** permiten activar o desactivar grupos de funciones. Sus dependencias y permisos se siguen comprobando por separado.

**Guardar** aplica las preferencias en los modos compatibles. Los controles marcados «Al reiniciar Sora» esperan al próximo inicio. **Cancelar**, Escape y la cruz descartan lo que aún no guardaste. **Restablecer** prepara los valores del entorno de inicio, incluido el archivo `.env`. Pulsa **Guardar** para confirmar.

Se guardan solo las diferencias en `$XDG_CONFIG_HOME/sora/ajustes.json` o, por defecto, `~/.config/sora/ajustes.json`. Las preferencias guardadas tienen prioridad sobre `.env`. Los campos secretos se editan en la ventana local de cuentas. Las confirmaciones de seguridad se mantienen por separado.

Di «Sora, lista las funciones nuevas» y después «lee el resultado». Sora conserva en memoria el último resultado legible de Aportes o ChatGPT durante la sesión. Lee hasta 1600 caracteres de ese resultado. En modo de solo voz lee la lista directamente. «¿Qué clima hay hoy?» usa Open-Meteo con `SORA_LATITUD` y `SORA_LONGITUD` (Mérida por defecto). Para otra ubicación di «clima en Tokio».

## Voz e interfaz

```dotenv
SORA_MODO=1
SORA_VOZ=es-MX-DaliaNeural
SORA_VOZ_VELOCIDAD=+0%
SORA_VOZ_TONO=+0Hz
```

Omite `SORA_MODO` si quieres ver el menú. El reconocimiento escucha en español de México. La velocidad se expresa en porcentaje y el tono en Hz. Si falla el servicio de voz, Sora puede recurrir a espeak-ng.

## Conversación e investigación

Configura al menos un proveedor para interpretar peticiones libres. Si uno falla, el módulo de conversación puede probar otro. Las reglas locales cubren órdenes básicas.

Proveedor | Clave | Selección de modelo
--- | --- | ---
Groq | `GROQ_API_KEY` | `GROQ_MODEL`
Mistral | `MISTRAL_API_KEY` | `MISTRAL_MODEL`
OpenRouter | `OPENROUTER_API_KEY` | `OPENROUTER_MODEL`
Gemini | `GEMINI_API_KEY` | `GEMINI_MODEL`

Los modelos predeterminados se definen en [modulo_cerebro.py](../modulo_cerebro.py). Para describir la pantalla necesitas Gemini y el ejecutable `grim`.

### ChatGPT en navegador

Playwright usa un perfil independiente. Para comprobar la sesión, selecciona `visible` y abre una consulta. Si el navegador solicita iniciar sesión, hazlo en esa ventana. Conserva el mismo perfil entre ejecuciones.

Variable | Efecto
--- | ---
`SORA_CHATGPT_ACTIVO` | Con 0, la investigación usa la ruta de Gemini con búsqueda |
`SORA_CHATGPT_MODO` | `headless` por defecto o `visible` para ver la ventana |
`SORA_CHATGPT_NAVEGADOR` | Ejecutable preferido. La detección contempla Chromium, Chrome y Brave |
`SORA_CHATGPT_PERFIL` | Directorio del perfil, por defecto `~/.config/sora/chatgpt_perfil` |
`SORA_CHATGPT_TEMPORAL` | 1 solicita conversaciones temporales, 0 por defecto |
`SORA_CONFIRMAR_CHATGPT` | 1 solicita confirmación. La plantilla usa 1 y el módulo usa 0 si se omite |
`SORA_ESPERA_MAX` | Tiempo máximo de espera en segundos, 240 por defecto |

### Gmail, Google Calendar y Google Drive

1. En [Google Cloud](https://console.cloud.google.com/) selecciona el proyecto de Sora. En la [biblioteca de APIs](https://console.cloud.google.com/apis/library) habilita Gmail API, Google Calendar API y Google Drive API.
2. Configura [Google Auth Platform](https://console.cloud.google.com/auth/overview). Para una cuenta personal selecciona público externo y añade tu correo en Usuarios de prueba. Consulta la [guía de consentimiento de Google](https://developers.google.com/workspace/guides/configure-oauth-consent).
3. En [Clientes](https://console.cloud.google.com/auth/clients) crea un ID de cliente OAuth de tipo Aplicación de escritorio y descarga el JSON en Descargas. Mantén el archivo privado.
4. Desde la carpeta de Sora ejecuta `.venv/bin/python configurar_google.py`. También puedes indicar la ruta del JSON como argumento. El asistente abre el navegador para Gmail y Calendario y luego para Drive. Gmail permite leer, gestionar borradores, enviar y mover mensajes a la papelera. Calendario permite gestionar eventos. Drive solicita acceso completo a los archivos que tu cuenta puede gestionar. Si ya vinculaste una versión anterior, ejecuta `.venv/bin/python configurar_google.py --ampliar`. La sesión de Drive se guarda por separado en `~/.config/sora/drive.json`.
5. El asistente comprueba las tres API sin mostrar contenido y permite activar el resumen al abrir Sora por la mañana. Si tienes sincronización con Telegram, el resumen puede aparecer también en tu chat privado. Para limitarlo al escritorio desactiva la sincronización con `SORA_TELEGRAM_SINCRONIZAR=0` y reinicia Sora.

#### Configuración manual

Coloca las credenciales OAuth de escritorio en `credentials.json` junto a `sora.py`. La primera consulta inicia la autorización en el navegador. El módulo compartido guarda la sesión en `token.json`. Si los eventos aparecen desplazados, revisa la zona horaria del sistema y la variable `TZ`.

## Música y fondos

La reproducción usa mpv y yt-dlp. `SORA_YTM_AUTH` indica el archivo de autenticación de YouTube Music. `SORA_YT_COOKIES` indica el archivo de cookies y `SORA_YT_NAVEGADOR` selecciona el navegador (Brave por defecto). `SORA_YT_HISTORIAL` controla el registro de reproducciones (1 por defecto). `SORA_YT_JS` elige el motor JavaScript y detecta Node si está disponible.

Los fondos animados requieren `mpvpaper` por separado. `SORA_FONDOS_DIR` apunta inicialmente a `~/Videos/Wallpapers` y `SORA_FONDOS_SOCKET` a `/tmp/mpvpaper.sock`. Usa una ruta absoluta al personalizar la carpeta.

## Proyectos, código y sistema

- `SORA_ABRIR_GESTOR=0` evita abrir automáticamente el gestor de archivos.
- `CODESTRAL_API_KEY`, `CODESTRAL_URL` y `CODESTRAL_MODEL` configuran el proveedor de programación. `SORA_CODIGO_RESPALDO=0` impide recurrir a otros proveedores si falla.
- `SORA_APAGADO_AUTOMATICO` vale 0 por defecto. Con 1 se activa la función de apagado tras cinco horas de encendido del equipo.
- El módulo de terminal admite `SORA_SUDO_PASSWORD`. Es una contraseña en texto plano. No es necesaria para iniciar Sora.

## Imágenes, video y documentos

`SORA_IMAGEN_PROVEEDORES` define el orden de consulta, inicialmente `pollinations,huggingface,gemini`. Los servicios admiten `POLLINATIONS_TOKEN`, `HF_TOKEN` y la clave de Gemini. Para personalizar los servicios existen `SORA_POLLINATIONS_URL`, `SORA_HF_IMAGEN_URL` y `SORA_IMAGEN_GEMINI_MODEL`.

La edición de video usa FFmpeg. `SORA_VIDEO_NVENC=1` solicita aceleración NVIDIA compatible. Las bibliotecas para DOCX, PDF, EPUB, PPTX y XLSX se instalan con las dependencias de Python. Algunas conversiones necesitan herramientas externas según el formato. Consulta [el módulo creativo](../modulo_creativo.py).


## Respuestas automáticas de Sora por Gmail

En **Correo** activa **Conversar como Sora por Gmail**. El modo 3 comprueba los mensajes nuevos aproximadamente cada cuatro segundos mientras está libre. Al iniciar o cambiar la lista parte de ese momento. La entrega de Gmail y las consultas a modelos externos pueden tardar más.

Pon «Sora» en el asunto o empieza el mensaje con su nombre. Por ejemplo, «Sora. ¿Qué hora es?» usa el reloj del equipo. Puedes contestar en el mismo hilo sin repetir su nombre. Sora conserva en memoria los últimos seis intercambios por remitente e hilo durante 30 minutos de inactividad. Al reiniciar se pierde el contexto.

**Consultar ChatGPT para preguntas complejas** pide una síntesis en una sesión temporal separada, si ChatGPT está habilitado y permite consultas automáticas. Si requiere verificación o falla, Sora utiliza sus otros modelos. La respuesta se redacta con su personalidad. Los servicios de IA pueden recibir el texto de la pregunta y el contexto de ese hilo.

Solo se admiten direcciones autorizadas con comprobación DMARC de Gmail. Sora descarta mensajes colectivos, automáticos, con destino de respuesta distinto, de más de 500 KB o preguntas de más de 4000 caracteres. El chat no dispone del ejecutor de órdenes ni de los archivos, adjuntos, historial personal o controles del escritorio. Solo puede responder al remitente en ese hilo.

El límite es de 10 intentos por minuto por remitente y 120 en total por hora durante la sesión. No se reintenta el envío de mensajes cuyo resultado sea incierto.

### Consultas de información por correo

Sora puede contestar sobre el tiempo actual y el pronóstico de los próximos siete días mediante Open-Meteo. «¿Cómo está el clima?» usa la zona del resumen matutino. Para otra localidad, escribe «¿Qué temperatura hace en Tokio?» y después «¿Y mañana?». Si hay varias ciudades con el mismo nombre, comprueba el país que aparece en la respuesta. El reloj de la PC sirve para la hora y la fecha locales. Para noticias y otros datos recientes, Sora intenta verificar la información antes de responder. La disponibilidad de las fuentes externas depende de la conexión y de sus cuotas.

Las preguntas explicativas sobre aplicaciones, cuentas o equipos se tratan como conversación. El chat de correo sigue separado de la ejecución de habilidades.

### Conversaciones en Discord

En modo 3 el bot responde a menciones directas. Cada persona tiene su propio contexto de seis intercambios durante 30 minutos de inactividad. El texto de la pregunta y su contexto pueden procesarse mediante los proveedores de IA configurados. No publiques información privada. El bot consulta el clima cuando indicas una ciudad y usa UTC como hora de referencia. El chat normal no ejecuta órdenes, no modifica el servidor ni comparte el historial de Gmail, de la PC o de Telegram.


### Administración de Discord

La aplicación usa su bot actual. El servidor queda determinado por el canal de SORA_DISCORD_CANAL. En el modo 3 abre Configuración → Discord y escribe el ID numérico de una sola cuenta en **ID de usuario autorizado para administrar**. En Discord activa el modo desarrollador y usa Copiar ID de usuario en el perfil. Guarda sin reiniciar. Deja el campo vacío para revocar el control desde Discord.

Selecciona a Sora y al miembro desde la lista que aparece al escribir @. La cuenta autorizada tiene una cola independiente y se atiende en orden, sin los límites internos del chat público. Se mantienen las confirmaciones y los límites de los servicios externos.

En la PC y Telegram puedes decir «Estado de Discord», «Lista los canales de Discord», «Crea un canal de Discord llamado avisos» o «Crea un rol llamado Artistas en Discord». La cuenta autorizada puede mencionar al bot en el canal configurado, por ejemplo «@Sora crea un canal llamado avisos». Para aprobar en Discord, responde «@Sora sí» en menos de 60 segundos. Las órdenes y vistas previas allí son públicas. Usa la PC o el chat privado de Telegram para datos de moderación sensibles.

Se admite una operación por confirmación. Para miembros usa mención o ID. Para roles y canales usa ID o nombre exacto. Las operaciones requieren permisos del bot y están sujetas a la jerarquía de Discord. El permiso Administrador también permite ver canales privados. No hace falta concederlo si el bot ya tiene los permisos específicos necesarios. Cambiar permisos de un rol puede afectar a todas las personas que lo tengan.

### Combinar habilidades desde la PC y Telegram

Activa **Agentes → Tareas de varios pasos**. Puedes pedir «Hazme un PDF breve sobre la Luna y mándamelo por Telegram» o «Crea una nota lista.txt con tres ideas para cenar, súbela a Drive y pásamela por Telegram». En Telegram, «mándamelo» usa por defecto el chat vinculado. Confirma en el mismo canal en 60 segundos. Revisa los destinos y el contenido antes de aceptar.

La planificación general admite cuatro acciones. Los planes de archivos admiten hasta ocho pasos, con referencias a archivos creados en el mismo plan. Pueden generar texto corto, imágenes y documentos, convertir documentos compatibles y entregar el resultado por Telegram, Gmail, Discord, Drive o KDE Connect. Se conserva el archivo local. Para Gmail incluye una dirección, para Discord se usa el canal configurado y para Drive se usa Mi unidad.

La comprobación del archivo cubre su existencia, tamaño, cambios entre pasos y la estructura de los formatos compatibles. Revisa tú el contenido generado. Los recibos de envío indican aceptación por el servicio. KDE Connect solo informa del inicio de la transferencia. Un fallo detiene los pasos restantes y mantiene los ya ejecutados. Antes de repetir un envío sin comprobante, revisa el destino para evitar duplicados.

## Datos locales

En **Datos locales** elige recuerdos y notas, preferencias aprendidas, sesiones guardadas o habilidades aprendidas. Puedes consultar o exportar cada categoría a un archivo JSON nuevo. Protégelo como una conversación privada. Para borrar una categoría, cierra las instancias abiertas y ejecuta `.venv/bin/python sora.py --configurar`. Revisa la selección antes de confirmar. Los datos permanecen hasta que los elimines.

El borrado afecta a la base local. Revisa por separado los respaldos de migración, las exportaciones, los registros y los servicios conectados. El estilo de conversación se restablece con «Vuelve a tu estilo normal». Consulta [preferencias e hilo](conversacion.md).

## Revisar problemas

En **Diagnóstico**, revisa la versión de Python y las herramientas detectadas antes de exportar el informe. El archivo incluye nombres de paquetes pendientes y disponibilidad de programas. Omite conversaciones, rutas, cuentas y valores de configuración.

Al abrir esta sección se muestran los últimos 30 cambios de módulos y habilidades realizados en el proceso actual. Se descartan al salir. Con Sora abierta, **Cancelar tarea local** solicita detener los pasos pendientes. Silenciar la voz no cancela una tarea. Una operación ya iniciada puede finalizar.
