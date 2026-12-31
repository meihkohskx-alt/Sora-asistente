[Manual de Linux](manual.md) · [Inicio](../README.md)

# Ajustes del panel y variables equivalentes

Busca el título en la sección indicada o copia el nombre de la variable a tu [archivo de configuración](entorno.md). Los valores base proceden del formulario sin preferencias guardadas. El perfil privado del primer inicio y la plantilla pueden desactivar más funciones. Usa `1` para activar y `0` para desactivar interruptores. En el panel guarda cada sección antes de salir. Si editas el archivo, reinicia siempre.

[Conversación](#Conversación) · [Voz](#Voz) · [Avatar](#Avatar) · [Asistente](#Asistente) · [Herramientas](#Herramientas) · [Agentes](#Agentes) · [Aportes](#Aportes) · [Discord](#Discord) · [Correo](#Correo) · [Módulos](#Módulos) · [Habilidades](#Habilidades)

<a id="Conversación"></a>
## Conversación

| Control | Variable | Valores admitidos | Base | Reiniciar desde el panel | Uso |
|---|---|---|---|---|---|
| Comentarios espontáneos | `SORA_INICIATIVA` | 0 o 1 | 1 | — | — |
| Pausa inicial en segundos | `SORA_PAUSA` | 20 a 3600 | 40 | — | — |
| Horario de silencio | `SORA_SILENCIO` | HH:MM-HH:MM | 23:00-07:00 | — | HH:MM-HH:MM · Solo para la iniciativa |
| Avisos por hora | `SORA_AVISOS_HORA` | 0 a 60 | 4 | — | — |
| Comentarios seguidos | `SORA_MAX_SEGUIDAS` | 1 a 30 | 4 | — | — |
| Respuestas largas de ChatGPT | `SORA_LECTURA_WEB` | `preguntar`, `resumen`, `completa` | preguntar | — | — |
| Intensidad de la personalidad | `SORA_INTENSIDAD` | 0 a 100 | 100 | — | 0 neutra, 50 moderada, 100 teatral. Se respetan tus preferencias de trato y humor. |

<a id="Voz"></a>
## Voz

| Control | Variable | Valores admitidos | Base | Reiniciar desde el panel | Uso |
|---|---|---|---|---|---|
| Reconocimiento de voz | `SORA_STT` | `google`, `whisper` | google | Sí | Para usar Whisper instala el modelo elegido desde Descargas. |
| Modelo de Whisper | `SORA_WHISPER_MODELO` | `base`, `small` | base | Sí | — |
| Leer respuestas al iniciar | `SORA_VOZ_INICIO` | 0 o 1 | 1 | Sí | Envía el texto a Gemini o Edge para generar audio. Desactívalo para iniciar por texto. |
| Detectar el nombre con Vosk | `SORA_ACTIVACION_LOCAL` | 0 o 1 | 0 | Sí | Instala Vosk en Descargas. Fuera de conversación exige oír el nombre antes de transcribir. |
| Filtrar por mi perfil de voz | `SORA_RECONOCER_VOZ` | 0 o 1 | 0 | Sí | Primero registra el perfil en el panel de inicio. Sin perfil o modelos no se aceptará el audio. |
| Motor de voz | `SORA_VOZ_MOTOR` | `auto`, `edge` | auto | Sí | — |
| Detectar actividad de voz | `SORA_VAD` | 0 o 1 | 1 | — | — |
| Permitir interrupciones de voz | `SORA_INTERRUMPIR` | 0 o 1 | 1 | — | — |
| Generar audio por frases | `SORA_POR_FRASES` | 0 o 1 | 1 | — | — |
| Reutilizar audio durante la sesión | `SORA_CACHE_VOZ` | 0 o 1 | 1 | — | — |

<a id="Avatar"></a>
## Avatar

| Control | Variable | Valores admitidos | Base | Reiniciar desde el panel | Uso |
|---|---|---|---|---|---|
| Movimiento al iniciar | `SORA_OPENANI` | `opcional`, `1`, `0` | opcional | Sí | Opcional muestra el botón OpenANI y empieza con el movimiento normal. |
| Modo juego automático | `SORA_MODO_JUEGO` | 0 o 1 | 1 | Sí | Solo voz mientras esté abierto Wuthering Waves, Punishing Gray Raven o Honkai Star Rail. Al cerrar el último vuelve el avatar. |
| Clics a través del fondo | `SORA_CLICS_AVATAR` | 0 o 1 | 1 | Sí | Con el fondo transparente. |
| Registrar tiempo de juego | `SORA_TIEMPO_JUEGOS` | 0 o 1 | 1 | Sí | — |

<a id="Asistente"></a>
## Asistente

| Control | Variable | Valores admitidos | Base | Reiniciar desde el panel | Uso |
|---|---|---|---|---|---|
| IA preferida | `SORA_PROVEEDOR` | `auto`, `gemini`, `groq`, `openrouter`, `ollama`, `openai`, `deepseek`, `mistral` | auto | — | Para conversaciones y órdenes. Si falla, se usa el siguiente proveedor disponible. |
| Saludar al iniciar | `SORA_SALUDO` | 0 o 1 | 1 | Sí | — |
| Sugerir descansos a las 3 y 5 horas | `SORA_AVISOS_DESCANSO` | 0 o 1 | 1 | — | Las alarmas y los avisos de apagado se mantienen. |
| Resumen al iniciar | `SORA_RESUMEN_INICIO` | 0 o 1 | 0 | Sí | Requiere el resumen del día. |
| Resumen del día | `SORA_RESUMEN` | 0 o 1 | 1 | — | — |
| Memoria local | `SORA_MEMORIA` | 0 o 1 | 1 | — | — |
| Aprender de correcciones | `SORA_RETROALIMENTACION` | 0 o 1 | 1 | — | — |
| Habilidades aprendidas | `SORA_HABILIDADES_APRENDIDAS` | 0 o 1 | 1 | — | — |
| Filtrar habilidades por tema | `SORA_SELECCION_HABILIDADES` | 0 o 1 | 1 | — | — |
| Autodiagnóstico | `SORA_AUTODIAGNOSTICO` | 0 o 1 | 1 | — | — |
| Tiempos de respuesta en consola | `SORA_METRICAS` | 0 o 1 | 1 | — | — |

<a id="Herramientas"></a>
## Herramientas

| Control | Variable | Valores admitidos | Base | Reiniciar desde el panel | Uso |
|---|---|---|---|---|---|
| Herramientas MCP | `SORA_MCP` | 0 o 1 | 1 | — | — |
| Blender | `SORA_BLENDER` | 0 o 1 | 1 | — | — |
| Control del escritorio | `SORA_ESCRITORIO` | 0 o 1 | 1 | — | — |
| Lectura de PDF | `SORA_PDF` | 0 o 1 | 1 | — | — |
| Copias de páginas web | `SORA_COPIAS_WEB` | 0 o 1 | 1 | — | — |
| Cuaderno | `SORA_CUADERNO` | 0 o 1 | 1 | — | — |
| Concentración | `SORA_CONCENTRACION` | 0 o 1 | 1 | — | — |
| Recomendaciones | `SORA_RECOMENDACIONES` | 0 o 1 | 1 | — | — |
| Juegos de palabras | `SORA_PALABRAS` | 0 o 1 | 1 | — | — |
| ProtonDB | `SORA_PROTONDB` | 0 o 1 | 1 | — | — |
| Divisas | `SORA_MONEDAS` | 0 o 1 | 1 | — | — |
| Unidades | `SORA_UNIDADES` | 0 o 1 | 1 | — | — |
| Códigos QR | `SORA_QR` | 0 o 1 | 1 | — | — |
| Velocidad de conexión | `SORA_VELOCIDAD` | 0 o 1 | 1 | — | — |
| MCP · Krita | `SORA_MCP_KRITA` | 0 o 1 | 0 | — | Requiere MCP. Conector experimental pendiente de pruebas de campo. |
| MCP · Navegación Playwright | `SORA_MCP_PLAYWRIGHT` | 0 o 1 | 0 | — | Requiere MCP. Conector experimental pendiente de pruebas de campo. |
| MCP · Hora | `SORA_MCP_TIEMPO` | 0 o 1 | 0 | — | Requiere MCP. Conector experimental pendiente de pruebas de campo. |

<a id="Agentes"></a>
## Agentes

| Control | Variable | Valores admitidos | Base | Reiniciar desde el panel | Uso |
|---|---|---|---|---|---|
| Tareas de varios pasos | `SORA_TAREAS` | 0 o 1 | 1 | — | — |
| Agente Atlas | `SORA_AGENTE_ATLAS` | 0 o 1 | 1 | — | Agente Atlas compara baterías de litio y sodio · Delega a Atlas revisar el estado del equipo y la hora |
| Investigación de NOVA | `SORA_INVESTIGACION` | 0 o 1 | 1 | — | Investiga a fondo energía solar · Investigación rápida sobre Marte · Muestra el último informe |
| Memoria avanzada de Hermes | `SORA_MEMORIA_HERMES` | 0 o 1 | 1 | — | Guarda recuerdos: prefiero té. estudio música · Guarda notas: revisar la libreta · Muestra mi perfil de memoria |
| Conversaciones guardadas | `SORA_SESIONES` | 0 o 1 | 1 | — | Guarda esta conversación como Viaje · Busca en conversaciones viaje · Retoma conversación 1 |
| Investigaciones diarias | `SORA_SEGUIMIENTOS` | 0 o 1 | 1 | — | Investiga cada día a las 09:00 sobre robótica · Lista seguimientos · Lee seguimiento 1 |
| Búsqueda de correo en Gmail | `SORA_GMAIL_BUSCAR` | 0 o 1 | 1 | — | Busca en Gmail subject:escuela · Muestra correo 1 de la búsqueda |
| Google Drive | `SORA_DRIVE` | 0 o 1 | 1 | — | Lista archivos de Drive · Busca en Drive apuntes · Lee el archivo 1 de Drive · Crea documento en Drive Título con texto Hola |
| Crear incidencias en GitHub | `SORA_GITHUB_ISSUES` | 0 o 1 | 1 | — | Crea issue en usuario/proyecto con título Revisar documentación |
| NASA y Hacker News | `SORA_CIENCIA_JARVIS` | 0 o 1 | 1 | — | Asteroides de hoy · Portada de Hacker News |
| Tablas CSV y Excel | `SORA_TABLAS` | 0 o 1 | 1 | — | Estadísticas de datos.csv · Convierte tabla datos.xlsx a JSON |
| Predicciones de Lucy | `SORA_PREDICCIONES_LUCY` | 0 o 1 | 1 | — | Predice mis notas de series · Predice mis notas de películas |

<a id="Aportes"></a>
## Aportes

| Control | Variable | Valores admitidos | Base | Reiniciar desde el panel | Uso |
|---|---|---|---|---|---|
| Lista de funciones nuevas | `SORA_AYUDA_APORTES` | 0 o 1 | 1 | — | — |
| Tareas y subtareas | `SORA_PENDIENTES` | 0 o 1 | 1 | — | Agrega tarea estudiar · Agrega subtarea a 1 repasar · Lista pendientes · Completa tarea 2 |
| Exportar a Obsidian | `SORA_OBSIDIAN` | 0 o 1 | 1 | — | Exporta mis ideas a Obsidian · Exporta pendientes a Obsidian |
| Buscar código y archivos | `SORA_BUSQUEDA_CODIGO` | 0 o 1 | 1 | — | Busca símbolo iniciar · Busca archivo main.py |
| Imágenes, JSON y ZIP | `SORA_ARCHIVOS_LOCALES` | 0 o 1 | 1 | — | Comprime imagen foto.png · Valida JSON datos.json · Lista ZIP fotos.zip |
| Repositorios públicos | `SORA_GITHUB_PUBLICO` | 0 o 1 | 1 | — | Info de GitHub python/cpython · Issues de python/cpython |
| Noticias por tema | `SORA_NOTICIAS_TEMA` | 0 o 1 | 1 | — | Noticias sobre exploración espacial |
| Clima, hora y Wikipedia | `SORA_CONSULTAS_PUBLICAS` | 0 o 1 | 1 | — | Hora en Tokio · Clima en Mérida · Wikipedia Linux |
| Búsqueda de vuelos | `SORA_VUELOS` | 0 o 1 | 1 | — | Vuelos de Mérida a Lima el 2027-04-02 |
| Filtros de recomendaciones | `SORA_FILTROS_LUCY` | 0 o 1 | 1 | — | Recomiéndame series de anime sin comedia |
| Utilidades de Jarvis | `SORA_UTILIDADES_JARVIS` | 0 o 1 | 1 | — | Color #785aff · Morse Sora · Fase lunar · Tiempo de descarga de 2 GB a 50 Mbps |
| Minijuegos de Jarvis | `SORA_JUEGOS_JARVIS` | 0 o 1 | 1 | — | Juguemos al gato · Adivina el número |

<a id="Discord"></a>
## Discord

| Control | Variable | Valores admitidos | Base | Reiniciar desde el panel | Uso |
|---|---|---|---|---|---|
| Responder a menciones en Discord | `SORA_DISCORD_CHAT` | 0 o 1 | 1 | — | Modo 3. Solo en el canal configurado. Las preguntas se procesan con la IA y la respuesta es pública. Sin control de dispositivos. |
| ID de usuario autorizado para administrar | `SORA_DISCORD_ADMIN_ID` | ID de 17 a 20 dígitos | vacío | — | Solo una cuenta. Copia el ID numérico desde Discord. Deja el campo vacío para quitar el acceso. La administración desde PC y Telegram sigue disponible. |

<a id="Correo"></a>
## Correo

| Control | Variable | Valores admitidos | Base | Reiniciar desde el panel | Uso |
|---|---|---|---|---|---|
| Habilitar correo | `SORA_CORREO` | 0 o 1 | 1 | — | — |
| Conversar como Sora por Gmail | `SORA_CORREO_AUTOMATICO` | 0 o 1 | 0 | — | Solo en modo 3 y con Correo activo. La pregunta se procesa con la IA configurada. Solo responde con texto. |
| Consultar ChatGPT para preguntas complejas | `SORA_CORREO_CHATGPT` | 0 o 1 | 1 | — | Sora resume con su propia voz. Usa una sesión separada y solo si ChatGPT permite consultas automáticas. |
| Remitentes autorizados | `SORA_CORREO_PERMITIDOS` | Correos separados por comas | vacío | — | Una dirección por línea o separadas por comas. Sin direcciones, nadie recibe respuestas. Empieza el asunto o el mensaje con Sora. Puedes continuar en el mismo hilo. |

<a id="Módulos"></a>
## Módulos

| Control | Variable | Valores admitidos | Base | Reiniciar desde el panel | Uso |
|---|---|---|---|---|---|
| Aplicaciones y ventanas | `SORA_MODULO_APPS` | 0 o 1 | 1 | — | Abre y cierra programas, organiza ventanas y consulta procesos. Siempre puedes salir de Sora. |
| Controles del equipo | `SORA_MODULO_SISTEMA` | 0 o 1 | 1 | — | Cambia el volumen, brillo y espacios de trabajo. Incluye apagar y reiniciar el equipo. |
| Navegación web | `SORA_MODULO_WEB` | 0 o 1 | 1 | — | Busca en internet y abre páginas desde el chat. |
| Capturas y visión | `SORA_MODULO_VISION` | 0 o 1 | 1 | — | Captura o describe la pantalla. La descripción puede enviar la imagen a Gemini. |
| Música y video | `SORA_MODULO_MUSICA` | 0 o 1 | 1 | — | Reproduce música de fondo y contenido de YouTube. Puedes detener la reproducción ya iniciada. |
| Juegos del chat | `SORA_MODULO_JUEGOS` | 0 o 1 | 1 | — | Permite jugar a piedra, papel o tijera, ahorcado y cinco letras. |
| Steam | `SORA_MODULO_STEAM` | 0 o 1 | 1 | — | Consulta la biblioteca, los juegos y los amigos. Controla los avisos de Steam. |
| Álbum de Sora | `SORA_MODULO_FOTOS_SORA` | 0 o 1 | 1 | — | Busca y muestra fotos del álbum de Sora. |
| Fondos de pantalla | `SORA_MODULO_FONDOS` | 0 o 1 | 1 | — | Cambia el fondo y programa rotaciones. Las ya iniciadas se pueden detener. |
| Calendario y fechas | `SORA_MODULO_CALENDARIO` | 0 o 1 | 1 | — | Consulta, crea o borra eventos y calcula días hasta una fecha. Las alarmas siguen disponibles. |
| Correo y portapapeles | `SORA_MODULO_PRODUCTIVIDAD` | 0 o 1 | 1 | — | Lee el portapapeles, consulta correos y crea borradores locales. Las integraciones de Gmail se gestionan aparte. |
| ChatGPT en el navegador | `SORA_MODULO_IA_WEB` | 0 o 1 | 1 | — | Envía consultas desde el chat, relee resultados y guarda copias de páginas. |
| Archivos y proyectos | `SORA_MODULO_PROYECTOS` | 0 o 1 | 1 | — | Abre carpetas, cambia de proyecto y crea archivos. No elimina tus proyectos. |
| Documentos y multimedia | `SORA_MODULO_CREATIVO` | 0 o 1 | 1 | — | Crea y convierte documentos, edita imágenes y videos y genera archivos PDF. |
| Asistencia de programación | `SORA_MODULO_CODIGO` | 0 o 1 | 1 | — | Escribe, explica y corrige código. La ejecución tiene su propio interruptor. |
| Ejecución de proyectos | `SORA_MODULO_EJECUCION` | 0 o 1 | 1 | — | Ejecuta código, instala dependencias y guarda versiones del proyecto. |
| Terminal y paquetes | `SORA_MODULO_TERMINAL` | 0 o 1 | 1 | — | Ejecuta comandos, consulta trabajos e instala o quita paquetes del sistema. |

<a id="Habilidades"></a>
## Habilidades

| Control | Variable | Valores admitidos | Base | Reiniciar desde el panel | Uso |
|---|---|---|---|---|---|
| Abrir app | `SORA_ACCION_ABRIR_APP` | 0 o 1 | 1 | — | Inicia o termina procesos. Datos · programas. Requiere sesión local. |
| Abrir pagina web | `SORA_ACCION_ABRIR_PAGINA_WEB` | 0 o 1 | 1 | — | Abre sitio externo. Datos · consulta o URL. Requiere navegador. |
| Actividad discord | `SORA_ACCION_ACTIVIDAD_DISCORD` | 0 o 1 | 1 | — | Publica información. Datos · mensaje o presencia. Requiere servicio configurado. |
| Ajedrez jugadas legales | `SORA_ACCION_AJEDREZ_JUGADAS_LEGALES` | 0 o 1 | 1 | — | Analiza jugadas. Datos · posición. Requiere chess o Stockfish. |
| Ajedrez mejor jugada | `SORA_ACCION_AJEDREZ_MEJOR_JUGADA` | 0 o 1 | 1 | — | Analiza jugadas. Datos · posición. Requiere chess o Stockfish. |
| Apagar equipo | `SORA_ACCION_APAGAR_EQUIPO` | 0 o 1 | 1 | — | Interrumpe la sesión. Datos · sesión. Requiere sesión local. |
| Apps instaladas | `SORA_ACCION_APPS_INSTALADAS` | 0 o 1 | 1 | — | Consulta. Datos · equipo, aplicaciones o procesos. Requiere sistema local. |
| Aprendida activar | `SORA_ACCION_APRENDIDA_ACTIVAR` | 0 o 1 | 1 | — | Elimina o cambia estado. Datos · habilidades guardadas. Requiere base local. |
| Aprendida proponer | `SORA_ACCION_APRENDIDA_PROPONER` | 0 o 1 | 1 | — | Propone, prueba o ejecuta. Datos · entrada y código. Requiere intérprete. |
| Aprendida usar | `SORA_ACCION_APRENDIDA_USAR` | 0 o 1 | 1 | — | Propone, prueba o ejecuta. Datos · entrada y código. Requiere intérprete. |
| Archivo discord | `SORA_ACCION_ARCHIVO_DISCORD` | 0 o 1 | 1 | — | Envía a otro dispositivo o canal. Datos · archivo. Requiere LocalSend, Telegram o Discord. |
| Blender | `SORA_ACCION_BLENDER` | 0 o 1 | 1 | — | Consulta, modifica, guarda, exporta o envía vista a gemini. Datos · escena, vista o archivo. Requiere Blender y MCP. |
| Bloquear pantalla | `SORA_ACCION_BLOQUEAR_PANTALLA` | 0 o 1 | 1 | — | Interrumpe la sesión. Datos · sesión. Requiere sesión local. |
| Brillo | `SORA_ACCION_BRILLO` | 0 o 1 | 1 | — | Cambia ajustes. Datos · estado del dispositivo. Requiere controladores del sistema. |
| Buscar duplicados | `SORA_ACCION_BUSCAR_DUPLICADOS` | 0 o 1 | 1 | — | Analiza archivos. Datos · carpetas. Requiere Czkawka. |
| Buscar en historial pantalla | `SORA_ACCION_BUSCAR_EN_HISTORIAL_PANTALLA` | 0 o 1 | 1 | — | Consulta. Datos · historial de actividad. Requiere Screenpipe o ActivityWatch. |
| Buscar en web | `SORA_ACCION_BUSCAR_EN_WEB` | 0 o 1 | 1 | — | Abre sitio externo. Datos · consulta o URL. Requiere navegador. |
| Buscar servidores mcp | `SORA_ACCION_BUSCAR_SERVIDORES_MCP` | 0 o 1 | 1 | — | Busca servidores. Datos · consulta. Requiere catálogo MCP. |
| Calendario borrar | `SORA_ACCION_CALENDARIO_BORRAR` | 0 o 1 | 1 | — | Crea o elimina eventos. Datos · eventos. Requiere Google Calendar. |
| Calendario consultar | `SORA_ACCION_CALENDARIO_CONSULTAR` | 0 o 1 | 1 | — | Consulta. Datos · agenda. Requiere Google Calendar. |
| Calendario crear | `SORA_ACCION_CALENDARIO_CREAR` | 0 o 1 | 1 | — | Crea o elimina eventos. Datos · eventos. Requiere Google Calendar. |
| Captura pantalla | `SORA_ACCION_CAPTURA_PANTALLA` | 0 o 1 | 1 | — | Guarda captura o la envía por telegram. Datos · pantalla. Requiere sesión gráfica. |
| Carpeta abrir | `SORA_ACCION_CARPETA_ABRIR` | 0 o 1 | 1 | — | Cambia proyecto o abre carpeta. Datos · rutas. Requiere sistema de archivos. |
| Cerrar app | `SORA_ACCION_CERRAR_APP` | 0 o 1 | 1 | — | Inicia o termina procesos. Datos · programas. Requiere sesión local. |
| Cerrar todo | `SORA_ACCION_CERRAR_TODO` | 0 o 1 | 1 | — | Inicia o termina procesos. Datos · programas. Requiere sesión local. |
| Chatgpt releer | `SORA_ACCION_CHATGPT_RELEER` | 0 o 1 | 1 | — | Interactúa con proveedor externo. Datos · preguntas y respuestas. Requiere navegador y sesión. |
| Chatgpt sesion | `SORA_ACCION_CHATGPT_SESION` | 0 o 1 | 1 | — | Interactúa con proveedor externo. Datos · preguntas y respuestas. Requiere navegador y sesión. |
| Codigo arreglar | `SORA_ACCION_CODIGO_ARREGLAR` | 0 o 1 | 1 | — | Consulta ia y modifica archivos. Datos · código o imagen. Requiere proveedor de IA. |
| Codigo arreglar visual | `SORA_ACCION_CODIGO_ARREGLAR_VISUAL` | 0 o 1 | 1 | — | Consulta ia y modifica archivos. Datos · código o imagen. Requiere proveedor de IA. |
| Codigo deshacer | `SORA_ACCION_CODIGO_DESHACER` | 0 o 1 | 1 | — | Crea o restaura contenido. Datos · archivos. Requiere almacenamiento. |
| Codigo ejecutar | `SORA_ACCION_CODIGO_EJECUTAR` | 0 o 1 | 1 | — | Ejecuta código sin instalar paquetes. Datos · proyecto y argumentos. Requiere intérprete. |
| Codigo escribir | `SORA_ACCION_CODIGO_ESCRIBIR` | 0 o 1 | 1 | — | Consulta ia y modifica archivos. Datos · código o imagen. Requiere proveedor de IA. |
| Codigo explicar | `SORA_ACCION_CODIGO_EXPLICAR` | 0 o 1 | 1 | — | Muestra o analiza. Datos · archivo. Requiere visor o proveedor de IA. |
| Codigo modificar | `SORA_ACCION_CODIGO_MODIFICAR` | 0 o 1 | 1 | — | Consulta ia y modifica archivos. Datos · código o imagen. Requiere proveedor de IA. |
| Color rgb | `SORA_ACCION_COLOR_RGB` | 0 o 1 | 1 | — | Consulta o controla hardware. Datos · estado del equipo. Requiere dispositivo configurado. |
| Compartir archivo local | `SORA_ACCION_COMPARTIR_ARCHIVO_LOCAL` | 0 o 1 | 1 | — | Envía a otro dispositivo o canal. Datos · archivo. Requiere LocalSend, Telegram o Discord. |
| Consultar chatgpt | `SORA_ACCION_CONSULTAR_CHATGPT` | 0 o 1 | 1 | — | Interactúa con proveedor externo. Datos · preguntas y respuestas. Requiere navegador y sesión. |
| Convertir paginas | `SORA_ACCION_CONVERTIR_PAGINAS` | 0 o 1 | 1 | — | Crea archivos y puede consultar ia. Datos · archivos o petición. Requiere motor según formato. |
| Corregir recuerdo | `SORA_ACCION_CORREGIR_RECUERDO` | 0 o 1 | 1 | — | Escribe o elimina memoria. Datos · recuerdos. Requiere almacenamiento local. |
| Correo abrir | `SORA_ACCION_CORREO_ABRIR` | 0 o 1 | 1 | — | Abre sitio externo. Datos · consulta o URL. Requiere navegador. |
| Correo borrador | `SORA_ACCION_CORREO_BORRADOR` | 0 o 1 | 1 | — | Crea borrador local. Datos · destinatario y texto. Requiere almacenamiento. |
| Correo leer | `SORA_ACCION_CORREO_LEER` | 0 o 1 | 1 | — | Consulta o resume. Datos · mensajes. Requiere correo configurado. |
| Correo resumen | `SORA_ACCION_CORREO_RESUMEN` | 0 o 1 | 1 | — | Consulta o resume. Datos · mensajes. Requiere correo configurado. |
| Crear archivo | `SORA_ACCION_CREAR_ARCHIVO` | 0 o 1 | 1 | — | Crea o restaura contenido. Datos · archivos. Requiere almacenamiento. |
| Crear carpeta | `SORA_ACCION_CREAR_CARPETA` | 0 o 1 | 1 | — | Crea o restaura contenido. Datos · archivos. Requiere almacenamiento. |
| Creativo diagnostico | `SORA_ACCION_CREATIVO_DIAGNOSTICO` | 0 o 1 | 1 | — | Consulta. Datos · equipo, aplicaciones o procesos. Requiere sistema local. |
| Dependencia instalar | `SORA_ACCION_DEPENDENCIA_INSTALAR` | 0 o 1 | 1 | — | Modifica software. Datos · paquetes y entorno. Requiere gestor de paquetes. |
| Describir pantalla | `SORA_ACCION_DESCRIBIR_PANTALLA` | 0 o 1 | 1 | — | Envía imagen al proveedor. Datos · pantalla. Requiere Gemini. |
| Dias hasta | `SORA_ACCION_DIAS_HASTA` | 0 o 1 | 1 | — | Consulta. Datos · fecha y hora. Requiere reloj local. |
| Documento convertir | `SORA_ACCION_DOCUMENTO_CONVERTIR` | 0 o 1 | 1 | — | Crea archivos y puede consultar ia. Datos · archivos o petición. Requiere motor según formato. |
| Documento crear | `SORA_ACCION_DOCUMENTO_CREAR` | 0 o 1 | 1 | — | Crea archivos y puede consultar ia. Datos · archivos o petición. Requiere motor según formato. |
| Enchufe kasa | `SORA_ACCION_ENCHUFE_KASA` | 0 o 1 | 1 | — | Consulta o controla hardware. Datos · estado del equipo. Requiere dispositivo configurado. |
| Enchufe tuya | `SORA_ACCION_ENCHUFE_TUYA` | 0 o 1 | 1 | — | Consulta o controla hardware. Datos · estado del equipo. Requiere dispositivo configurado. |
| Entorno crear | `SORA_ACCION_ENTORNO_CREAR` | 0 o 1 | 1 | — | Reorganiza el escritorio. Datos · ventanas. Requiere Hyprland. |
| Entorno eliminar | `SORA_ACCION_ENTORNO_ELIMINAR` | 0 o 1 | 1 | — | Reorganiza el escritorio. Datos · ventanas. Requiere Hyprland. |
| Entorno info | `SORA_ACCION_ENTORNO_INFO` | 0 o 1 | 1 | — | Consulta. Datos · equipo, aplicaciones o procesos. Requiere sistema local. |
| Entorno ir | `SORA_ACCION_ENTORNO_IR` | 0 o 1 | 1 | — | Reorganiza el escritorio. Datos · ventanas. Requiere Hyprland. |
| Enviar al telefono | `SORA_ACCION_ENVIAR_AL_TELEFONO` | 0 o 1 | 1 | — | Consulta, controla o transfiere. Datos · dispositivo o archivos. Requiere KDE Connect. |
| Enviar discord | `SORA_ACCION_ENVIAR_DISCORD` | 0 o 1 | 1 | — | Publica información. Datos · mensaje o presencia. Requiere servicio configurado. |
| Escritorio | `SORA_ACCION_ESCRITORIO` | 0 o 1 | 1 | — | Lee, enfoca, escribe o pulsa. Datos · ventanas y controles. Requiere accesibilidad. |
| Estado equipo | `SORA_ACCION_ESTADO_EQUIPO` | 0 o 1 | 1 | — | Consulta. Datos · equipo, aplicaciones o procesos. Requiere sistema local. |
| Estado historial | `SORA_ACCION_ESTADO_HISTORIAL` | 0 o 1 | 1 | — | Consulta. Datos · historial de actividad. Requiere Screenpipe o ActivityWatch. |
| Extraer texto imagen | `SORA_ACCION_EXTRAER_TEXTO_IMAGEN` | 0 o 1 | 1 | — | Procesa contenido. Datos · archivo o texto. Requiere motor de voz, OCR o traducción. |
| Filtro luz azul | `SORA_ACCION_FILTRO_LUZ_AZUL` | 0 o 1 | 1 | — | Cambia ajustes. Datos · estado del dispositivo. Requiere controladores del sistema. |
| Fondo cambiar | `SORA_ACCION_FONDO_CAMBIAR` | 0 o 1 | 1 | — | Modifica fondo o rotación. Datos · fondos y preferencias. Requiere escritorio. |
| Fondo colores | `SORA_ACCION_FONDO_COLORES` | 0 o 1 | 1 | — | Modifica fondo o rotación. Datos · fondos y preferencias. Requiere escritorio. |
| Fondo info | `SORA_ACCION_FONDO_INFO` | 0 o 1 | 1 | — | Consulta. Datos · fondo actual. Requiere escritorio. |
| Fondo marcar | `SORA_ACCION_FONDO_MARCAR` | 0 o 1 | 1 | — | Modifica fondo o rotación. Datos · fondos y preferencias. Requiere escritorio. |
| Fondo reiniciar | `SORA_ACCION_FONDO_REINICIAR` | 0 o 1 | 1 | — | Modifica fondo o rotación. Datos · fondos y preferencias. Requiere escritorio. |
| Fondo video | `SORA_ACCION_FONDO_VIDEO` | 0 o 1 | 1 | — | Modifica fondo o rotación. Datos · fondos y preferencias. Requiere escritorio. |
| Foto sora | `SORA_ACCION_FOTO_SORA` | 0 o 1 | 1 | — | Muestra o comparte. Datos · fotografías. Requiere álbum. |
| Grabacion obs | `SORA_ACCION_GRABACION_OBS` | 0 o 1 | 1 | — | Consulta o controla grabación. Datos · pantalla o ventanas. Requiere Screenpipe, ActivityWatch u OBS. |
| Imagen crear | `SORA_ACCION_IMAGEN_CREAR` | 0 o 1 | 1 | — | Crea archivos y puede consultar ia. Datos · archivos o petición. Requiere motor según formato. |
| Imagen editar | `SORA_ACCION_IMAGEN_EDITAR` | 0 o 1 | 1 | — | Crea archivos y puede consultar ia. Datos · archivos o petición. Requiere motor según formato. |
| Imagen ver | `SORA_ACCION_IMAGEN_VER` | 0 o 1 | 1 | — | Muestra o analiza. Datos · archivo. Requiere visor o proveedor de IA. |
| Jugar piedra papel tijera | `SORA_ACCION_JUGAR_PIEDRA_PAPEL_TIJERA` | 0 o 1 | 1 | — | Actualiza partida. Datos · jugadas. Requiere sesión. |
| Leer manga | `SORA_ACCION_LEER_MANGA` | 0 o 1 | 1 | — | Procesa contenido. Datos · archivo o texto. Requiere motor de voz, OCR o traducción. |
| Leer portapapeles | `SORA_ACCION_LEER_PORTAPAPELES` | 0 o 1 | 1 | — | Lectura. Datos · texto copiado. Requiere portapapeles del sistema. |
| Mcp | `SORA_ACCION_MCP` | 0 o 1 | 1 | — | Lista o invoca herramientas externas. Datos · argumentos y recursos del servidor. Requiere servidor MCP configurado. |
| Minimizar todo | `SORA_ACCION_MINIMIZAR_TODO` | 0 o 1 | 1 | — | Reorganiza el escritorio. Datos · ventanas. Requiere Hyprland. |
| Mover app a entorno | `SORA_ACCION_MOVER_APP_A_ENTORNO` | 0 o 1 | 1 | — | Reorganiza el escritorio. Datos · ventanas. Requiere Hyprland. |
| Musica fondo | `SORA_ACCION_MUSICA_FONDO` | 0 o 1 | 1 | — | Busca o controla reproducción. Datos · consulta y reproducción. Requiere reproductor y servicio multimedia. |
| Musica youtube | `SORA_ACCION_MUSICA_YOUTUBE` | 0 o 1 | 1 | — | Busca o controla reproducción. Datos · consulta y reproducción. Requiere reproductor y servicio multimedia. |
| Notificar apprise | `SORA_ACCION_NOTIFICAR_APPRISE` | 0 o 1 | 1 | — | Publica información. Datos · mensaje o presencia. Requiere servicio configurado. |
| Notificar ntfy | `SORA_ACCION_NOTIFICAR_NTFY` | 0 o 1 | 1 | — | Publica información. Datos · mensaje o presencia. Requiere servicio configurado. |
| Olvidar | `SORA_ACCION_OLVIDAR` | 0 o 1 | 1 | — | Escribe o elimina memoria. Datos · recuerdos. Requiere almacenamiento local. |
| Palabras | `SORA_ACCION_PALABRAS` | 0 o 1 | 1 | — | Actualiza partida. Datos · jugadas. Requiere sesión. |
| Paquete buscar | `SORA_ACCION_PAQUETE_BUSCAR` | 0 o 1 | 1 | — | Busca paquetes. Datos · consulta. Requiere gestor de paquetes. |
| Paquete desinstalar | `SORA_ACCION_PAQUETE_DESINSTALAR` | 0 o 1 | 1 | — | Modifica software. Datos · paquetes y entorno. Requiere gestor de paquetes. |
| Paquete instalar | `SORA_ACCION_PAQUETE_INSTALAR` | 0 o 1 | 1 | — | Modifica software. Datos · paquetes y entorno. Requiere gestor de paquetes. |
| Pomodoro | `SORA_ACCION_POMODORO` | 0 o 1 | 1 | — | Programa o cancela avisos o apagado. Datos · horarios y etiquetas. Requiere reloj local. |
| Procesos top | `SORA_ACCION_PROCESOS_TOP` | 0 o 1 | 1 | — | Consulta. Datos · equipo, aplicaciones o procesos. Requiere sistema local. |
| Proyecto entrar | `SORA_ACCION_PROYECTO_ENTRAR` | 0 o 1 | 1 | — | Cambia proyecto o abre carpeta. Datos · rutas. Requiere sistema de archivos. |
| Proyecto estado | `SORA_ACCION_PROYECTO_ESTADO` | 0 o 1 | 1 | — | Consulta. Datos · ruta activa. Requiere sistema de archivos. |
| Proyecto guardar version | `SORA_ACCION_PROYECTO_GUARDAR_VERSION` | 0 o 1 | 1 | — | Crea o restaura contenido. Datos · archivos. Requiere almacenamiento. |
| Proyecto iniciar | `SORA_ACCION_PROYECTO_INICIAR` | 0 o 1 | 1 | — | Cambia proyecto o abre carpeta. Datos · rutas. Requiere sistema de archivos. |
| Proyecto salir | `SORA_ACCION_PROYECTO_SALIR` | 0 o 1 | 1 | — | Cambia proyecto o abre carpeta. Datos · rutas. Requiere sistema de archivos. |
| Proyecto subir | `SORA_ACCION_PROYECTO_SUBIR` | 0 o 1 | 1 | — | Cambia proyecto o abre carpeta. Datos · rutas. Requiere sistema de archivos. |
| Que sabes de mi | `SORA_ACCION_QUE_SABES_DE_MI` | 0 o 1 | 1 | — | Lectura. Datos · perfil. Requiere almacenamiento local. |
| Recordar | `SORA_ACCION_RECORDAR` | 0 o 1 | 1 | — | Escribe o elimina memoria. Datos · recuerdos. Requiere almacenamiento local. |
| Registro pantalla | `SORA_ACCION_REGISTRO_PANTALLA` | 0 o 1 | 1 | — | Consulta o controla grabación. Datos · pantalla o ventanas. Requiere Screenpipe, ActivityWatch u OBS. |
| Registro ventanas | `SORA_ACCION_REGISTRO_VENTANAS` | 0 o 1 | 1 | — | Consulta o controla grabación. Datos · pantalla o ventanas. Requiere Screenpipe, ActivityWatch u OBS. |
| Reiniciar equipo | `SORA_ACCION_REINICIAR_EQUIPO` | 0 o 1 | 1 | — | Interrumpe la sesión. Datos · sesión. Requiere sesión local. |
| Restaurar ventanas | `SORA_ACCION_RESTAURAR_VENTANAS` | 0 o 1 | 1 | — | Reorganiza el escritorio. Datos · ventanas. Requiere Hyprland. |
| Resumen matutino | `SORA_ACCION_RESUMEN_MATUTINO` | 0 o 1 | 1 | — | Consulta y presenta información. Datos · agenda y resumen. Requiere fuentes configuradas. |
| Silenciar | `SORA_ACCION_SILENCIAR` | 0 o 1 | 1 | — | Cambia ajustes. Datos · estado del dispositivo. Requiere controladores del sistema. |
| Sistema actualizar | `SORA_ACCION_SISTEMA_ACTUALIZAR` | 0 o 1 | 1 | — | Modifica software. Datos · paquetes y entorno. Requiere gestor de paquetes. |
| Steam consulta | `SORA_ACCION_STEAM_CONSULTA` | 0 o 1 | 1 | — | Consulta o cambia avisos. Datos · biblioteca, perfil y amigos. Requiere Steam. |
| Steam desinstalar | `SORA_ACCION_STEAM_DESINSTALAR` | 0 o 1 | 1 | — | Solicita desinstalación. Datos · juego elegido. Requiere Steam. |
| Steam social | `SORA_ACCION_STEAM_SOCIAL` | 0 o 1 | 1 | — | Consulta o cambia avisos. Datos · biblioteca, perfil y amigos. Requiere Steam. |
| Suspender equipo | `SORA_ACCION_SUSPENDER_EQUIPO` | 0 o 1 | 1 | — | Interrumpe la sesión. Datos · sesión. Requiere sesión local. |
| Teclado idioma | `SORA_ACCION_TECLADO_IDIOMA` | 0 o 1 | 1 | — | Cambia ajustes. Datos · estado del dispositivo. Requiere controladores del sistema. |
| Teclado omen | `SORA_ACCION_TECLADO_OMEN` | 0 o 1 | 1 | — | Consulta o controla hardware. Datos · estado del equipo. Requiere dispositivo configurado. |
| Telefono vinculado | `SORA_ACCION_TELEFONO_VINCULADO` | 0 o 1 | 1 | — | Consulta, controla o transfiere. Datos · dispositivo o archivos. Requiere KDE Connect. |
| Terminal ejecutar | `SORA_ACCION_TERMINAL_EJECUTAR` | 0 o 1 | 1 | — | Ejecuta instrucciones. Datos · comandos y entorno. Requiere terminal. |
| Terminal historial | `SORA_ACCION_TERMINAL_HISTORIAL` | 0 o 1 | 1 | — | Lectura. Datos · historial y trabajos. Requiere terminal. |
| Terminal teclear | `SORA_ACCION_TERMINAL_TECLEAR` | 0 o 1 | 1 | — | Ejecuta instrucciones. Datos · comandos y entorno. Requiere terminal. |
| Terminal trabajos | `SORA_ACCION_TERMINAL_TRABAJOS` | 0 o 1 | 1 | — | Lectura. Datos · historial y trabajos. Requiere terminal. |
| Terminal visible | `SORA_ACCION_TERMINAL_VISIBLE` | 0 o 1 | 1 | — | Ejecuta instrucciones. Datos · comandos y entorno. Requiere terminal. |
| Tiempo por aplicacion | `SORA_ACCION_TIEMPO_POR_APLICACION` | 0 o 1 | 1 | — | Consulta. Datos · historial de actividad. Requiere Screenpipe o ActivityWatch. |
| Traducir local | `SORA_ACCION_TRADUCIR_LOCAL` | 0 o 1 | 1 | — | Procesa contenido. Datos · archivo o texto. Requiere motor de voz, OCR o traducción. |
| Transcribir audio | `SORA_ACCION_TRANSCRIBIR_AUDIO` | 0 o 1 | 1 | — | Procesa contenido. Datos · archivo o texto. Requiere motor de voz, OCR o traducción. |
| Vaciar papelera | `SORA_ACCION_VACIAR_PAPELERA` | 0 o 1 | 1 | — | Borra definitivamente. Datos · archivos eliminados. Requiere papelera local. |
| Ventanas recientes | `SORA_ACCION_VENTANAS_RECIENTES` | 0 o 1 | 1 | — | Consulta. Datos · historial de actividad. Requiere Screenpipe o ActivityWatch. |
| Video editar | `SORA_ACCION_VIDEO_EDITAR` | 0 o 1 | 1 | — | Crea archivos y puede consultar ia. Datos · archivos o petición. Requiere motor según formato. |
| Video youtube | `SORA_ACCION_VIDEO_YOUTUBE` | 0 o 1 | 1 | — | Busca o controla reproducción. Datos · consulta y reproducción. Requiere reproductor y servicio multimedia. |
| Volumen | `SORA_ACCION_VOLUMEN` | 0 o 1 | 1 | — | Cambia ajustes. Datos · estado del dispositivo. Requiere controladores del sistema. |
| Volumen telefono | `SORA_ACCION_VOLUMEN_TELEFONO` | 0 o 1 | 1 | — | Consulta, controla o transfiere. Datos · dispositivo o archivos. Requiere KDE Connect. |
| Web copia | `SORA_ACCION_WEB_COPIA` | 0 o 1 | 1 | — | Descarga copia local. Datos · URL y página. Requiere navegador. |
