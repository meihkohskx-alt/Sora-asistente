<div align="center">
  <img src="assets/sora_cerrada.png" width="154" alt="Avatar de Sora">
  <h1>Sora</h1>
  <p><strong>Asistente de escritorio en español con chat, voz y avatar 3D</strong></p>
  <p>0.1.0-alpha.1 · 4 modos de interfaz · 136 habilidades registradas · 17 grupos opcionales</p>
</div>

Pídele a Sora que te avise en diez minutos, busque una idea que guardaste o convierta una carpeta de imágenes en un PDF. Puedes empezar escribiendo sin crear cuentas. Si quieres conversar con una IA, hablar desde el teléfono o trabajar en Blender, conecta cada servicio cuando lo necesites.

[Instalar](#instalacion) · [Primer inicio](#primer-inicio) · [Funciones](#funciones) · [Conectar servicios](#conexiones) · [Seguridad](#seguridad) · [Resolver problemas](#problemas)

> [!IMPORTANT]
> Sora está en **Alpha**. El desarrollo y las pruebas principales se hicieron en **CachyOS con Hyprland, XWayland y Python 3.14**. La instalación automática de paquetes del sistema usa `pacman`. La gestión de ventanas, capturas, sonido y dispositivos depende del escritorio, los programas instalados y el hardware. Consulta las [pruebas y limitaciones](docs/validacion.md).

<a id="instalacion"></a>
## 1. Descargar e instalar

### Antes de empezar

Usa una sesión gráfica, una carpeta tuya con permisos de escritura y conexión a internet. Necesitas **Bash, Git y Python 3.14** con `venv` y `pip`. Para instalar desde ZIP puedes prescindir de Git al principio. Algunas extensiones, como las llamadas de Discord, lo necesitan después.

En un sistema con `pacman` y `sudo`, si te faltan las herramientas básicas, abre una terminal y ejecuta lo siguiente.

```bash
sudo pacman -S --needed git python python-pip
python3 --version
git --version
```

Ejecuta el resto con **tu usuario habitual**. Solo los paquetes del sistema requieren autorización de administrador. Lee el [instalador](instalar.sh) antes de aceptar cambios.

### Opción A · Clonar y abrir la configuración

Copia el bloque completo en una terminal Bash. Git descargará Sora en `~/Sora-app` y el instalador abrirá el panel de configuración.

```bash
git clone https://github.com/meihkohskx-alt/Sora-asistente.git "$HOME/Sora-app" &&
cd "$HOME/Sora-app" &&
bash instalar.sh
```

Si esa carpeta ya contiene archivos, elige otra vacía y adapta las rutas siguientes. Para una instalación existente, consulta [cómo actualizar](#actualizar).

### Opción B · Descargar un ZIP

1. En GitHub, pulsa **Code → Download ZIP** para descargar una copia del repositorio.
2. Extrae el contenido en una ubicación definitiva. Abre la carpeta que contiene `sora.py` e `instalar.sh`. Conserva juntos los archivos y subdirectorios.
3. Abre **Instalar-Sora.desktop**. Si tu escritorio bloquea el lanzador, abre una terminal en esa carpeta y ejecuta `bash instalar.sh`.

### Qué hace el instalador

| Paso | Qué instala o prepara | Dónde queda |
| --- | --- | --- |
| Panel | Tk si falta, para abrir la configuración | Sistema |
| Audio y compilación | PortAudio y `base-devel` si faltan | Sistema |
| Aplicación | Crea el entorno de Python, instala [las dependencias](requirements.txt) y comprueba su compatibilidad con `pip check` | `.venv/` |
| Voz | Intenta descargar y verificar Silero VAD. Si falla, se conserva el filtro de duración | `.venv/share/sora/` |
| Avatar 3D | Solicita npm y PyQt6 WebEngine si faltan. Instala los [paquetes del visor](visor/package-lock.json) con `npm ci --ignore-scripts` | Sistema y `visor/node_modules/` |

Si tu sistema usa otro gestor, prepara los paquetes equivalentes antes de ejecutar el instalador. El visor utiliza el Python del sistema en `/usr/bin/python3`. Si falla el visor, puedes continuar con el chat clásico. Si falla la instalación básica después de preparar Tk, se abrirá un panel limitado para diagnosticar el problema.

<a id="primer-inicio"></a>
## 2. Primera conversación

1. En **Inicio**, selecciona **1 · Chat clásico**, deja el micrófono en pausa y pulsa **Guardar inicio**.
2. Prueba la hora desde el panel o pulsa **Abrir Sora** y escribe **¿Qué hora es?**. Deberías recibir la hora de tu equipo sin configurar una IA.
3. Escribe **Pon un temporizador de dos minutos**. Mantén Sora abierta para recibir el aviso.
4. Vuelve al engranaje y elige **Configurar paso a paso** desde el panel de inicio o abre directamente la sección que quieras. Guarda cada sección antes de cambiar de página. **Continuar luego** conserva lo que ya guardaste.

<details>
<summary>Ver el panel de inicio y los ajustes del avatar</summary>

<p align="center">
  <img src="docs/inicio-sora.png" width="47%" alt="Bienvenida y selección de modo de Sora">
  <img src="docs/ajustes-vrm.png" width="42%" alt="Ajustes desde el visor 3D">
</p>

Las capturas son orientativas. Algunas opciones pueden cambiar de posición entre versiones.

</details>

### Abrir Sora en las siguientes sesiones

Abre **Sora.desktop** para volver al panel. Para ir directamente a la aplicación con el modo guardado, usa este comando desde cualquier terminal.

```bash
cd "$HOME/Sora-app" && .venv/bin/python sora.py
```

No hace falta activar el entorno manualmente. Para elegir otro modo en ese arranque, añade su número al comando. Una variable `SORA_MODO` explícita tiene prioridad.

| Modo | Comando desde la carpeta del proyecto | Qué verás |
| --- | --- | --- |
| 1 | `.venv/bin/python sora.py 1` | Ventana clásica con chat y voz opcional |
| 2 | `.venv/bin/python sora.py 2` | Avatar PNGTuber con las dos imágenes incluidas |
| 3 | `.venv/bin/python sora.py 3` | Vídeo con croma para VTube Studio. Requiere una fuente V4L2 en el índice 0 o 2. Usa voz o terminal |
| 4 | `.venv/bin/python sora.py 4` | [Avatar VRM](visor/README.md) flotante, chat, transparencia, gestos, mirada y sincronización de boca |

Con Sora abierta, pulsa el engranaje del chat en los modos 1 y 2, **Ctrl + ,** en los modos 1 a 3 o **⚙ → Cuentas** en el modo 4. Con Sora cerrada, ejecuta `bash instalar.sh --menu` desde el proyecto. En Hyprland, Sora puede cambiar al espacio de trabajo llamado Sora al arrancar.

## 3. Descargar funciones y elegir permisos

**Descargar un componente y darle permiso para actuar son dos pasos distintos.** Puedes tener los modelos instalados y dejar el micrófono apagado.

1. En **Inicio → Descargar componentes opcionales** o **Descargas**, marca los que quieras. **Básica** desmarca los extras sin desinstalar nada. **Completa** selecciona los 14 componentes. Reserva alrededor de **15 GiB** para los extras y sus cachés, más el espacio de las aplicaciones externas.
2. Revisa los grupos del sistema al pie del panel. Si vas a usar llamadas, prepara primero Git, FFmpeg y Opus. Para Playwright necesitas npm. En sistemas con `pacman` y PolicyKit cada grupo muestra los paquetes antes de solicitar autorización.
3. Pulsa **Instalar selección**, comprueba el espacio libre y confirma. Mantén la ventana abierta. **Parar al terminar el actual** conserva lo terminado. Si algo falla, puedes reintentar los pendientes.
4. Reinicia Sora. En **Módulos** elige **Mínimo**, **Productividad**, **Juego** o una selección propia. En **Habilidades** revisa las acciones concretas. Guarda y comprueba los ajustes específicos de cada servicio.
5. Abre **Diagnóstico** o escribe **Autodiagnóstico** para revisar programas y proveedores. La detección de un componente no comprueba el acceso a una cuenta.

| Si quieres… | Selecciona en Descargas | Completa la preparación |
| --- | --- | --- |
| Hablar sin enviar el audio de reconocimiento a Google | Vosk y Silero, Whisper base o small | Elige Whisper en **Voz** y el modelo instalado |
| Leer japonés o traducir localmente | Manga OCR y Argos | Argos admite español ↔ inglés y japonés → inglés |
| Dar movimiento al avatar | OpenANI | Abre el modo 4 y pulsa **OpenANI**. Vuelve a pulsar para regresar a los gestos normales |
| Analizar ajedrez | Stockfish 19 | Activa las habilidades de ajedrez |
| Consultar actividad o capturas anteriores | ActivityWatch y Screenpipe | Decide por separado si quieres registrar ventanas o pantalla |
| Usar Blender o automatizar páginas | Blender MCP, MCP de hora y Playwright, Chromium | Conecta el complemento de Blender o habilita el perfil correspondiente |
| Conectar dispositivos o hablar en Discord | Discord, notificaciones y domótica, voz en llamadas | Vincula los servicios y revisa sus permisos |

La descarga completa usa dependencias externas, entornos en `.integraciones/`, Python 3.12 para algunos modelos y una caché de navegador. Las aplicaciones del sistema, las cuentas, los complementos y los emparejamientos requieren pasos separados. Consulta la [guía de descargas](docs/descargas.md).

<a id="funciones"></a>
## 4. Qué puedes hacer con Sora

Las órdenes directas en español cubren una parte de las funciones sin IA. Para interpretar peticiones libres o analizar contenido puede hacer falta un proveedor. Si una orden no está disponible, revisa el módulo, la habilidad y sus requisitos en el [catálogo completo de habilidades](docs/habilidades.md) y el [inventario de permisos por acción](docs/permisos.md).

| Área | Funciones | Prueba en el chat |
| --- | --- | --- |
| Tiempo y concentración | Hora, fecha, tiempo encendido, alarmas, temporizadores, Pomodoro, descansos y concentración | «Evita YouTube durante 25 minutos» |
| [Conversación](docs/conversacion.md) | Ajustar trato, humor, iniciativa e intensidad de personalidad de 0 a 100 | «Solo responde» |
| [Memoria](docs/memoria.md) | Recordar, consultar, corregir y olvidar datos, aprender preferencias y recuperar conversaciones | «Recuerda que tomo el café con leche» y «¿Qué recuerdas sobre el café?» |
| [Cuaderno y pendientes](docs/aportes.md) | Guardar ideas y capturas, organizar tareas y subtareas, exportar notas a Obsidian | «Agrega tarea preparar exposición» |
| [Planes y agentes](docs/agentes.md) | Atlas propone pasos, NOVA investiga, Hermes recupera recuerdos. Puedes consultar el avance y programar seguimientos | «Investiga a fondo energía solar» |
| [Escritorio](docs/escritorio.md) | Abrir y cerrar aplicaciones, leer controles accesibles, gestionar ventanas, espacios de trabajo, portapapeles y capturas | «¿Qué ventana está activa?» |
| Sistema | Procesos, RAM, volumen, brillo, teclado, filtro de luz, bloqueo, suspensión, apagado, papelera y paquetes | «¿Cuánta memoria RAM estoy usando?» |
| Proyectos y programación | Crear carpetas y archivos, buscar símbolos, explicar, generar, editar, reparar, deshacer y ejecutar código, guardar versiones y gestionar dependencias | «Busca símbolo iniciar» en un proyecto abierto |
| Terminal | Proponer y ejecutar comandos, mostrar una terminal, consultar historial y trabajos | Revisa siempre el comando completo y su carpeta |
| [Documentos y tablas](docs/integraciones.md) | Crear documentos, leer PDF, convertir páginas, procesar CSV, Excel y JSON, inspeccionar ZIP y localizar duplicados | «Convierte las páginas 2 a 4 de apuntes.pdf a imágenes PNG» |
| Imagen, vídeo y fondos | Crear o editar imágenes, redimensionar, comprimir, editar vídeo, cambiar fondos, automatizar rotación y consultar colores | «Redimensiona foto.png a 640 px» |
| Web e investigación | Buscar y abrir páginas, guardar copias PDF o PNG, consultar ChatGPT en navegador, Wikipedia, clima, noticias, NASA y Hacker News | «Pronóstico en Mérida» |
| Google | Leer y buscar correo, preparar borradores, consultar y gestionar eventos, resumir el día, buscar archivos y crear documentos en Drive | «Busca en Gmail subject:escuela» |
| [Música y vídeo](docs/configuracion.md) | Buscar y controlar reproducción, audio de fondo y vídeos de YouTube | «Detén la música» |
| [Juegos y acompañante](docs/acompanante.md) | Consultar Steam, funciones sociales, ProtonDB, tiempo de juego, recomendaciones, minijuegos y ajedrez | «Juguemos al ahorcado» |
| [Avatar y rendimiento](docs/rendimiento.md) | 40 animaciones VRMA, expresiones, voz, movimiento corporal y modo juego automático | En modo 4, activa [OpenANI](docs/openani.md) y observa el movimiento al hablar |
| [Telegram](docs/integraciones.md#telegram) y [Discord](docs/discord-llamada.md) | Chat remoto, notas de voz, archivos, fotos, menciones, llamadas y administración autorizada | Envía `/ayuda` al bot privado de Telegram |
| [Teléfono y dispositivos](docs/conectores.md) | KDE Connect, LocalSend, notificaciones, iluminación RGB, teclado OMEN y enchufes compatibles | «¿Cuánta batería tiene mi móvil?» |
| Grabación e historial | Controlar OBS, registrar ventanas con ActivityWatch y buscar en el historial de Screenpipe | «Estado de los registros» |
| Voz, idiomas y visión | Transcribir audio, leer texto en imágenes y manga, traducir, describir imágenes o una captura autorizada | `conector argos es en Buenos días` |
| [Blender y MCP](docs/integraciones.md#mcp-y-blender) | Consultar escenas, modelar con dimensiones, editar, duplicar, guardar y exportar | «Crea un cuadrado de 2 metros en Blender» |
| [Utilidades](docs/aportes.md) | QR, unidades, divisas, velocidad de conexión, fechas, Morse, búsquedas de vuelos, repositorios e incidencias de GitHub | «Tiempo de descarga de 1 GB a 8 Mbps» |

### Tres recorridos para probar

- **Preparar una exposición.** Pide «Investiga sobre energía solar», «Muestra el último informe» y «Agrega tarea preparar diapositivas». Revisa las fuentes y pide «Exporta mis pendientes a Obsidian» si quieres conservar la lista.
- **Organizar un proyecto.** Pide «Crea una carpeta llamada Prueba Sora y crea un archivo notas.txt dentro». Consulta «¿En qué paso vas?». Usa «Cancela la tarea» para detener los pasos pendientes. [Cómo funcionan los planes](docs/tareas.md).
- **Recordar una idea.** Escribe «Guarda idea construir un faro» y luego «Busca mis ideas sobre faro». Para guardar una captura, comprueba primero qué tienes visible en pantalla.

<a id="conexiones"></a>
## 5. Configurar cuentas, bots y dispositivos

[IA y voz](#ia) · [Google](#google) · [Telegram](#telegram) · [Discord](#discord) · [Teléfono](#telefono) · [YouTube](#youtube) · [Blender](#blender) · [Otros conectores](#otros)

Puedes omitir cualquier servicio. Para guardar claves y tokens entre sesiones, necesitas `secret-tool` y un servicio de llavero desbloqueado. Si prefieres **Solo esta sesión**, hazlo desde el panel de inicio con Sora cerrada y pulsa **Abrir Sora** antes de salir. Reinicia después de cambiar credenciales persistentes, bots o el micrófono de inicio.

> [!TIP]
> Si una instrucción menciona una variable como `SORA_KDE_ID`, abre el archivo oculto `.env` junto a `sora.py` con un editor de texto. Si todavía no existe, créalo vacío. Añade solo la línea indicada o reemplaza su valor si ya existe. Guarda y reinicia Sora. [env.example](env.example) es una referencia. Conserva tu archivo personal fuera de Git y evita duplicar claves del panel.

<a id="ia"></a>
### Inteligencia artificial, micrófono y voz

1. En **Inteligencia artificial** selecciona Groq, Gemini, OpenRouter, Mistral, OpenAI o DeepSeek. Pulsa **Abrir portal del proveedor**. En tu cuenta crea una clave de API dedicada a Sora y revisa los límites de uso y cobro.
2. Pega la clave en el campo oculto, pulsa **Probar conexión** y guárdala. En **Asistente**, elige el proveedor preferido. La prueba comprueba el acceso básico. Cada modelo puede tener requisitos diferentes.
3. En **Voz → Reconocimiento de voz** selecciona **Google** para procesar el audio en línea o **Whisper** para transcribir en tu equipo. Con Whisper selecciona **Base** o **Small** según lo que descargaste y reinicia.
4. Activa el micrófono en un lugar privado. Di «Sora, ¿qué hora es?». Tras una orden aceptada tienes 45 segundos para continuar sin repetir el nombre. Para escuchar las respuestas, activa **Leer respuestas al iniciar**, guarda y reinicia.
5. En **Personalidad** ajusta el estilo. En **Conversación** configura la iniciativa y el horario de silencio. La [guía de voz](docs/voz.md) explica el filtro de ruido, la interrupción y el perfil de voz opcional.

Whisper procesa la transcripción localmente. El texto resultante puede enviarse a la IA elegida y la síntesis en línea puede enviar la respuesta a Edge o Gemini. Vosk puede filtrar la activación por nombre o similitud de voz. Esos filtros pueden equivocarse.

<a id="google"></a>
### Gmail, Calendario y Drive

1. Abre [Google Cloud](https://console.cloud.google.com/), crea o selecciona un proyecto y habilita **Gmail API**, **Google Calendar API** y **Google Drive API** en la biblioteca de APIs.
2. En **Google Auth Platform** configura la pantalla de consentimiento y el público. Si la aplicación está en pruebas, añade la cuenta que usarás como usuario de prueba.
3. En **Clientes**, crea un [cliente OAuth de aplicación de escritorio](https://developers.google.com/workspace/guides/create-credentials) y descarga su JSON. Selecciona el archivo de cliente, no un token de sesión ni una cuenta de servicio.
4. En **Google → Elegir JSON y autorizar**, abre el archivo y sigue el navegador. Revisa los permisos de Gmail y Calendario. Drive se autoriza por separado. Activa las habilidades que quieras y revisa **Agentes** para búsqueda en Gmail y Drive.
5. Prueba «Revisa mi correo», «Lista archivos de Drive» o «Resumen matutino». El resumen utiliza inicialmente Mérida, Yucatán. Puedes ajustar `SORA_LATITUD` y `SORA_LONGITUD` en tu configuración local.

[Operaciones de Google y transferencias](docs/integraciones.md) · [Ejemplos de búsquedas y documentos](docs/agentes.md)

<a id="telegram"></a>
### Telegram desde el teléfono

> [!WARNING]
> La cuenta vinculada podrá enviar órdenes a tu equipo. De forma predeterminada, **los mensajes nuevos del chat de escritorio también se copian al chat privado**, incluidas las órdenes de voz aceptadas. Para evitar esa copia, establece `SORA_TELEGRAM_SINCRONIZAR=0` en `.env` antes de iniciar el bot.

1. Abre [@BotFather](https://t.me/BotFather) en Telegram. Envía `/newbot`, elige un nombre y un usuario para el bot y guarda el token en privado. Usa un bot exclusivo para Sora. [Guía de Telegram](https://core.telegram.org/bots/tutorial).
2. Cierra otras instancias que utilicen ese bot. En **Telegram**, pega el token y pulsa **Vincular mi cuenta**.
3. Abre una conversación privada con tu bot y envía el comando de vinculación que muestra Sora. El código dura cinco minutos. Confirma en la computadora solo si reconoces tu cuenta.
4. Abre o reinicia Sora y envía `/ayuda` o `/habilidades`. Prueba «¿Qué hora es?». Cuando solicite confirmación, responde en ese mismo chat antes de 60 segundos o usa `/cancelar`.
5. Para desconectar, pulsa **Desactivar Telegram** y reinicia cualquier otra instancia. Si otra persona obtuvo el token, revócalo en BotFather.

Los archivos y las notas de voz pasan por Telegram. Para notas de voz prepara Whisper. La [vista en directo](docs/directo-telegram.md) requiere un canal privado y configuración adicional en la computadora. Todos los miembros de ese canal podrán ver la pantalla. Consulta los [límites y comandos remotos](docs/integraciones.md#telegram).

<a id="discord"></a>
### Discord por texto y voz

**Bot de texto**

1. En el [portal de desarrolladores de Discord](https://discord.com/developers/applications) crea una aplicación. En **Bot**, genera o restablece el token y guárdalo de forma privada. Usa exclusivamente el token del bot.
2. En **Installation**, habilita la instalación en servidor (**Guild Install**) con el alcance `bot`. Dale permiso para ver el canal y enviar mensajes. Usa el enlace de instalación para añadirlo a un servidor que puedas administrar. Evita conceder permiso de administrador. [Guía oficial del bot](https://docs.discord.com/developers/quick-start/getting-started).
3. En Discord activa **Ajustes de usuario → Avanzado → Modo desarrollador**. Haz clic derecho en el canal de texto y copia el **ID del canal**. Es un número, diferente del ID del servidor y del usuario.
4. En Sora abre **Bot de Discord**, pega el token y el ID del canal y pulsa **Guardar bot**. En **Discord** activa **Responder a menciones en Discord**. Deja vacío el ID de administración si solo quieres conversar.
5. Configura una IA, inicia el **modo 4** y menciona al bot en el canal elegido, por ejemplo `@Sora ¿cómo se forma un arcoíris?`. Las respuestas son públicas para quienes puedan leer el canal.

**Llamadas opcionales**

1. Instala Git, FFmpeg y Opus en el sistema. En **Descargas** instala **Discord · voz en llamadas**. La primera conexión puede descargar Whisper base.
2. Crea el canal de texto `sora-llamada` en el mismo servidor. Permite al bot ver y escribir en ambos canales de texto. En la sala de voz elegida concede **Conectar** y **Hablar**.
3. Reinicia Sora, avisa a los participantes y pide su consentimiento. Entra en una sala de voz normal y escribe `@Sora entra` en `#sora-llamada`. Di «Sora» y tu pregunta en una sola frase. Escribe `@Sora sal` al terminar.

Mientras el bot está conectado procesa audio de los participantes para detectar su nombre. Las preguntas activadas pasan al chat y las respuestas pueden verse en el canal de texto. Consulta [llamadas, biblioteca de audio local y administración](docs/discord-llamada.md).

<a id="telefono"></a>
### Vincular el teléfono con KDE Connect

1. En **Descargas → Dispositivos y archivos** instala KDE Connect o ejecuta `sudo pacman -S --needed kdeconnect` si usas ese gestor. Instala [KDE Connect](https://kdeconnect.kde.org/) también en tu teléfono.
2. Conecta los dos equipos a la misma red local de confianza. Abre KDE Connect en ambos, selecciona el otro dispositivo, solicita el emparejamiento y acepta solo si reconoces el equipo. Habilita únicamente los complementos que necesites en ambos lados. [Guía de emparejamiento](https://userbase.kde.org/KDEConnect).
3. Desde una terminal de tu sesión gráfica, ejecuta los comandos siguientes. Identifica tu teléfono por nombre en la primera lista y localiza su ID en la segunda.

```bash
kdeconnect-cli --refresh
kdeconnect-cli --list-available
kdeconnect-cli --list-available --id-only
```

4. En `.env`, escribe una línea como la siguiente, sustituyendo el ejemplo por el identificador exacto de tu teléfono.

```dotenv
SORA_KDE_ID=identificador_de_tu_telefono
```

5. Guarda, reinicia Sora y activa las habilidades del teléfono. En el chat escribe `conector kde listar` y luego `conector kde ping`. Si aparece el aviso en el teléfono, ya puedes probar «¿Cuánta batería tiene mi móvil?» o «Pasa ejemplo.pdf del escritorio a mi teléfono».

Si hay varios dispositivos emparejados, revisa el ID antes de compartir un archivo. Para «Envía esto a mi teléfono» revisa primero el portapapeles. Consulta [transferencias y permisos de KDE Connect](docs/conectores.md#compartir-con-el-teléfono).

<a id="youtube"></a>
### YouTube y reproducción multimedia

1. Instala el grupo **Multimedia y escritorio** para disponer de `mpv`, `yt-dlp`, FFmpeg y controles de reproducción. Activa el módulo de música.
2. En **YouTube** elige **ninguno** para contenido público y pulsa **Guardar selección**. Prueba con un vídeo público que tengas permiso para reproducir.
3. Si necesitas tu sesión, elige un navegador compatible con tu cuenta abierta o importa desde el panel un archivo `.txt` de cookies de YouTube en formato Netscape. La primera línea habitual es `# Netscape HTTP Cookie File`.

El archivo de cookies da acceso a tu sesión. No lo publiques ni lo envíes por chat. Volver a **ninguno** deja de usarlo, pero no revoca la sesión ni borra el original.

<a id="blender"></a>
### Blender y conectores MCP

**Blender es la única aplicación con la que se probó la conexión MCP de esta versión.** Los perfiles de Krita, hora y Playwright son experimentales.

1. Instala Blender desde **Estudio y vídeo** o desde tu gestor. En **Descargas** selecciona **Blender MCP · servidor local** e instala la selección.
2. Sigue la [guía del complemento Blender MCP](https://github.com/ahujasid/mcp-for-blender) para instalarlo en Blender y habilitarlo. Abre una escena de prueba en modo Objeto y conecta el complemento al puerto local `9876`. Mantén Blender abierto.
3. En Sora activa **Herramientas MCP**, **Blender** y la habilidad correspondiente. Revisa los permisos y prueba estas órdenes una por una.

| Orden | Qué comprobar |
| --- | --- |
| «Describe la escena de Blender» | Sora identifica objetos mediante los datos de la escena |
| «Crea un cuadrado de 2 metros en Blender» | Aparece una superficie de 2 × 2 m |
| «Mide el objeto activo en Blender» | Devuelve información del objeto seleccionado |
| «Revisa la vista de Blender» | Pide autorización para enviar una captura a Gemini. Requiere visión configurada |
| «Guarda una copia de Blender» | Genera un archivo `.blend` en una carpeta nueva dentro de `~/Sora/Blender` |
| «Exporta Blender a GLB» | Genera una exportación para comprobar en otro visor |

También admite texto, polígonos por puntos, formas con medidas, extrusión, bisel, color, transformaciones y duplicados. Puedes exportar GLB, glTF, FBX, OBJ, STL, PLY y VRM. Para VRM necesitas [VRM Add-on](https://vrm-addon-for-blender.info/en-us/) y un avatar compatible. Guarda tu trabajo antes de modificar la escena y mantén el servidor en tu equipo.

<a id="otros"></a>
### Otros conectores

Abre **Habilidades** y activa solo las acciones que vayas a probar. Las variables indicadas van en tu `.env` local. Para ejemplos adicionales consulta la [tabla de conectores](docs/conectores.md).

| Servicio | Configuración y prueba |
| --- | --- |
| OBS Studio | Instala **Estudio y vídeo**. Activa el servidor WebSocket de OBS con autenticación y usa el puerto local 4455. Sora puede leer la configuración local o usar `SORA_OBS_PASSWORD` y `SORA_OBS_PORT`. Prueba `conector obs estado` antes de grabar |
| ActivityWatch y Screenpipe | Descarga cada componente, habilita el registro deseado y revisa [qué se almacena](docs/integraciones.md#historial-de-pantalla-y-de-ventanas). Prueba «Inicia ActivityWatch» y «Estado de los registros». Evita registrar contenido de terceros |
| Krita | Instala Krita, copia el contenido de `recursos/krita/pykrita/` a `pykrita/` en los recursos de Krita y habilita Agent Bridge en el gestor de complementos de Python. Reinicia Krita y activa MCP y su perfil en **Herramientas** |
| Hora y Playwright | Instala **MCP · hora y Playwright** y, para navegar, Chromium. Habilita MCP y cada perfil en **Herramientas**. Revisa la [configuración de servidores](docs/conectores.md#servidores-mcp) antes de invocarlos |
| OCR, PDF y traducción | Instala **Documentos y OCR** para LibreOffice, Pandoc, Poppler y Tesseract en español. Prueba `conector tesseract ~/Foto.png`. Para japonés y traducción instala Manga OCR y Argos |
| LocalSend y duplicados | Instala **Dispositivos y archivos**. Con `conector localsend ~/Foto.png` elige el destinatario en la aplicación. `conector czkawka ~/Descargas` busca duplicados sin borrarlos |
| ntfy y Apprise | Instala los extras de notificaciones. Define `SORA_NTFY_URL` con un tema privado o `SORA_APPRISE_URL` con el destino y prueba `conector ntfy Listo` o `conector apprise Listo` |
| Kasa y Tuya | Instala domótica. Para Kasa configura `SORA_KASA_HOST` y, si procede, `SORA_KASA_USER` y `SORA_KASA_PASSWORD`. Para Tuya usa `SORA_TUYA_HOST`, `SORA_TUYA_ID`, `SORA_TUYA_KEY` y `SORA_TUYA_VERSION`. Empieza con `conector kasa estado` o `conector tuya estado` |
| OpenRGB y OMEN | Comprueba la detección con `openrgb --list-devices`. Consulta la [guía del teclado OMEN](configuracion/omen/README.md) antes de cambiar controladores o permisos |
| GitHub y ciencia | En **Aportes** activa las consultas públicas. Para crear incidencias desde **Agentes**, configura `GITHUB_TOKEN` limitado al repositorio y a la escritura de incidencias. Para NASA puedes usar `NASA_API_KEY`. [Ejemplos y límites](docs/agentes.md) |
| Steam y presencia de Discord | Abre el cliente correspondiente. Activa Steam para consultar juegos. Algunas consultas requieren `STEAM_WEB_API_KEY`. Para mostrar actividad de Discord instala los extras de dispositivos, define `SORA_DISCORD_APP` con el ID de la aplicación y prueba `conector presencia Dibujando` |

<a id="seguridad"></a>
## 6. Seguridad y privacidad

> [!CAUTION]
> Sora puede ejecutar programas con los permisos de tu usuario, cambiar archivos, controlar el escritorio, enviar mensajes y acceder a cuentas. **No todas las acciones piden confirmación.** Activa únicamente lo que necesites y revisa el [inventario de permisos](docs/permisos.md) antes de conectar servicios o habilitar automatizaciones.

| Riesgo | Cómo reducirlo |
| --- | --- |
| Código, terminal y paquetes | Lee el comando, el archivo y la carpeta de trabajo. Prueba con copias. Un programa generado puede cambiar datos o usar la red. Instalar dependencias de un proyecto requiere autorización aparte |
| Texto, audio y capturas | Oculta notificaciones y documentos privados antes de compartir pantalla. Revisa qué proveedor recibirá la consulta. La transcripción local no vuelve privada una conversación enviada a un servicio externo |
| Instrucciones procedentes de terceros | Trata páginas, correos, documentos y resultados de herramientas como contenido que podría engañar al asistente. Rechaza acciones inesperadas, sobre todo envíos, borrados y cambios de permisos |
| Bots y acceso remoto | Confirma solo desde el canal de origen. Limita los permisos de cada bot. No expongas servidores MCP o WebSocket a internet. Desconecta los servicios que hayas dejado de usar |
| Historial y copias | La memoria, los registros de actividad, las exportaciones y las capturas pueden contener información privada. Revisa **Datos locales** antes de compartir archivos. El borrado de una categoría no elimina copias anteriores |
| Cuentas y costes | Usa claves dedicadas y límites de consumo. No compartas `.env`, `credentials.json`, `token.json`, `drive.json`, cookies, bases de datos o registros sin revisar. Si se expone un secreto, revócalo en el proveedor y crea uno nuevo |

**Para detener una operación**, responde «no» a la confirmación, pide «Cancela la tarea» para descartar los siguientes pasos o «Detén el escritorio» para interrumpir el control del escritorio. Desde la terminal puedes usar **Ctrl+C**. Cancelar no revierte cambios ya realizados. Una operación iniciada puede terminar. Desactivar un módulo conserva sus paquetes y las autorizaciones externas.

La configuración del usuario se guarda en `$XDG_CONFIG_HOME/sora` o `~/.config/sora`. Parte de los datos se guarda junto al programa. Si quieres compartir Sora, usa una copia limpia del repositorio. Para informar de un fallo que pueda exponer datos, sigue el [procedimiento privado de seguridad](SECURITY.md).

<a id="problemas"></a>
## 7. Si algo falla

Ejecuta los comandos de esta tabla desde la carpeta que contiene `sora.py`. Si usaste el bloque de instalación, entra con `cd "$HOME/Sora-app"`.

| Síntoma | Qué probar |
| --- | --- |
| El lanzador no abre nada | Ejecuta `bash instalar.sh` desde una terminal de la sesión gráfica para ver el error. Comprueba `python3 --version` y `python3 -c "import tkinter"` |
| Solo abre el panel limitado | Abre **Diagnóstico**, comprueba la conexión y el espacio libre y repite `bash instalar.sh`. Para revisar dependencias usa `.venv/bin/python -m pip check` |
| Falta el avatar 3D | Prueba primero el modo 1. Repara el visor con `bash instalar.sh --visor` y revisa la [guía del visor](visor/README.md) |
| Faltan herramientas del escritorio | Revisa los grupos de **Descargas**. En sistemas con pacman, `bash instalar.sh --extras` prepara utilidades multimedia y de escritorio. Los servicios de entrada y los permisos del escritorio se configuran aparte |
| Una función aparece desactivada | Revisa **Módulos**, **Habilidades** y el interruptor del servicio. Tras cambiar permisos, pide de nuevo cualquier acción que esperaba confirmación |
| El chat funciona pero la voz no | Comprueba el dispositivo de entrada, el micrófono en pausa y el modelo seleccionado. Con Google necesitas conexión. Para escuchar respuestas activa la lectura en **Voz** |
| La clave desaparece al cerrar | Comprueba que el llavero esté desbloqueado y que hayas elegido guardarla. Las claves de sesión se descartan al salir |
| El teléfono no aparece | Revisa la red, el emparejamiento, el ID y los complementos de ambos dispositivos. Prueba `kdeconnect-cli --list-available` |
| El bot no responde | Verifica token, canal, permisos y que Sora siga abierta. En Telegram evita dos instancias del bot. En Discord usa una mención directa en modo 4 |
| Blender no responde | Comprueba el complemento, la conexión al puerto local 9876, los controles de MCP y Blender, y que estés en modo Objeto |
| Una descarga quedó pendiente | Revisa espacio, red y disponibilidad del proveedor. Selecciona solo los elementos pendientes y reintenta. Si falla una verificación de integridad, conserva la comprobación y reporta el fallo |

<a id="actualizar"></a>
## 8. Actualizar, probar y colaborar

Antes de actualizar, cierra Sora y guarda una copia privada de los datos importantes. Si clonaste el repositorio, revisa tus cambios locales con `git status --short`. Si tienes modificaciones propias, consérvalas antes de continuar. Desde la carpeta del proyecto, ejecuta lo siguiente.

```bash
git pull --ff-only && bash instalar.sh
```

Si instalaste desde ZIP, extrae la nueva versión en otra carpeta y vuelve a ejecutar el instalador. Los entornos virtuales dependen de su ruta. **Diagnóstico** permite exportar e importar preferencias de voz, avatar y conversación. Las cuentas, los permisos y los datos privados se gestionan por separado.

Para comprobar una copia de desarrollo sin credenciales, prepara el entorno según [CONTRIBUTING.md](CONTRIBUTING.md) y ejecuta `bash verificar.sh`. El verificador comprueba pruebas de Python, dependencias y animaciones del visor. Parte de las integraciones se prueba con simulaciones. Las [pruebas de campo pendientes](docs/validacion.md) requieren equipos, cuentas o dispositivos reales.

- [Historial de cambios](CHANGELOG.md) · [Arquitectura](docs/desarrollo.md) · [Guía de configuración](docs/configuracion.md)
- [Cómo contribuir](CONTRIBUTING.md) · [Código de conducta](CODE_OF_CONDUCT.md) · [Seguridad](SECURITY.md)

## Autoría y licencia

Sora fue creada por **mei-hko** con ayuda de Claude y Codex. Consulta la [procedencia de los aportes](aportes/ORIGEN.md) y los [avisos de terceros](THIRD_PARTY_NOTICES.md).

La [licencia de Sora](LICENSE) permite usar, modificar y compartir gratuitamente el material cubierto, incluidas las versiones modificadas. **Prohíbe vender Sora, cobrar por la descarga o exigir una suscripción para acceder a ella.** Al distribuir una copia, conserva la licencia y los avisos e indica los cambios. La licencia contempla el uso interno en empresas, el soporte opcional de pago y las donaciones voluntarias.

Los componentes externos conservan sus propias licencias. El [avatar 3D](THIRD_PARTY_NOTICES.md#avatar-y-movimiento) tiene condiciones específicas de uso personal no comercial. Revisa esas condiciones antes de distribuir una versión modificada.
