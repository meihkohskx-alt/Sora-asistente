# Conectores opcionales

Consulta [Descargas](descargas.md) para preparar los programas y modelos. Configura cada cuenta y empareja tus dispositivos en tu equipo. Nunca pongas contraseñas o tokens en el chat.

## Hablar con Sora

Con un proveedor de IA configurado puedes pedir las cosas a tu manera por voz o chat. El módulo de inteligencia recibe las habilidades incluso si omites el nombre de la aplicación. Por ejemplo:

- «Quiero guardar en vídeo lo que estoy haciendo en pantalla» para comenzar una grabación de OBS.
- «¿Qué programas estaba usando hace un momento?» para consultar ActivityWatch.
- «Pon las luces de mis periféricos en morado» para aplicar un color con OpenRGB.
- «¿Qué me conviene jugar después de e4 e5?» para consultar Stockfish.
- «¿Qué capas tiene el dibujo que tengo abierto en Krita?» para consultar el documento activo.

Sora puede pedir datos que falten y solicita confirmación antes de ejecutar estas integraciones. Si eliges un archivo, indica su ruta. Cada servicio requiere la preparación indicada abajo.

## Compartir con el teléfono

Sora usa el dispositivo elegido en **Conexiones → Teléfono**. Comprueba la conexión y pide a KDE Connect que vuelva a buscarlo antes de enviar. Si sigue ausente, abre la aplicación en el móvil y comprueba que ambos equipos estén en la misma red. Una solicitud aceptada por KDE Connect no garantiza que haya terminado la transferencia.

- «Envía esto a mi teléfono» comparte el portapapeles al confirmar. Primero copia un archivo, una imagen PNG, un enlace o texto. La imagen copiada queda guardada en el escritorio.
- «Toma una captura de pantalla y mándala a mi celular» guarda una imagen del monitor activo en el escritorio y la comparte. «Pásame la última captura» puede reutilizar la más reciente de Sora.
- «Pasa Servicio.zip del escritorio a mi teléfono» busca el archivo respetando la ruta indicada. Si solo das un nombre, busca en Escritorio, Descargas y Documentos. Si hay varias coincidencias, indica la ruta completa.
- «¿Cuánta batería tiene mi móvil?», «Haz sonar mi teléfono» o «Revisa las notificaciones del celular» requieren los complementos correspondientes en KDE Connect.
- «Envía Servicio.zip por Discord» adjunta el archivo en el canal configurado. El bot necesita permiso para adjuntar archivos.

## Atajos opcionales sin IA

Los nombres de variables de la tabla son referencias técnicas. Para el uso habitual entra en **Configuración → Conexiones**.

En el chat escribe `conector` para consultar la lista. Prueba `conector activitywatch` y responde «sí» para ejecutar. Estas órdenes directas funcionan sin un modelo de lenguaje. Para nombres de archivos respeta mayúsculas y espacios, sin comillas. Usa el chat para rutas, JSON o jugadas. Los resultados largos aparecen en el chat (hasta 12 000 caracteres).

Copia a tu .env solo las variables necesarias de env.example y reinicia Sora. Instala únicamente las bibliotecas que uses, por ejemplo:

```bash
.venv/bin/python -m pip install chess obsws-python
.venv/bin/python -m pip check
```

[Lista de paquetes opcionales](../requirements-conectores.txt). La disponibilidad de ruedas para Python 3.14 depende del paquete, especialmente para los modelos de IA. El instalador base no modifica controladores, instala servidores ni descarga modelos.

| Orden de ejemplo | Preparación y alcance |
| --- | --- |
| `conector screenpipe reunión` | Consulta el índice de Screenpipe. Si está vacío para esa búsqueda, usa Tesseract en hasta cinco imágenes recientes del historial local. La consulta no inicia capturas. |
| `conector activitywatch` | Muestra las últimas cinco ventanas registradas por aw-watcher-window y aw-server. |
| `conector whisper ~/Audio.wav` | Instala faster-whisper. Para usar también el micrófono con reconocimiento local configura SORA_STT=whisper. Los modelos de la instalación aislada se cargan sin conexión. Si falla, no se envía el audio a Google. |
| `conector manga ~/Pagina.png` | manga-ocr para texto japonés. Descarga pesos al primer uso. |
| `conector tesseract ~/Foto.png` | En Arch instala tesseract y tesseract-data-spa. Comprueba los idiomas con `tesseract --list-langs`. |
| `conector argos es en Buenos días` | Instala argostranslate y el paquete español a inglés mediante Argos Translate. |
| `conector kde listar` | Instala KDE Connect y empareja el teléfono. Elige el dispositivo en **Conexiones → Teléfono** para `conector kde ping`. |
| `conector localsend ~/Foto.png` | Requiere el ejecutable localsend en PATH. Abre la aplicación con el archivo. Selecciona destino y confirma allí. |
| `conector czkawka ~/Descargas` | Busca duplicados con czkawka_cli sin borrarlos. Límite de 90 segundos. |
| `conector obs estado` | obsws-python y WebSocket activo en OBS. Usa la configuración local de OBS o SORA_OBS_PASSWORD. También admite iniciar y detener grabación. |
| `conector ntfy Listo` | SORA_NTFY_URL contiene la URL completa del tema. Usa un tema privado. |
| `conector apprise Listo` | apprise y SORA_APPRISE_URL para el destino. |
| `conector discord Hola` | discord.py con SORA_DISCORD_TOKEN de un bot y SORA_DISCORD_CANAL numérico donde pueda publicar. |
| `conector presencia Dibujando` | pypresence, Discord de escritorio y SORA_DISCORD_APP con el ID de aplicación. Usa quitar para limpiar. |
| `conector kasa estado` | python-kasa y SORA_KASA_HOST. Si requiere cuenta añade SORA_KASA_USER y SORA_KASA_PASSWORD. Admite encender y apagar. |
| `conector tuya estado` | tinytuya para un enchufe con interruptor DPS 1. Define SORA_TUYA_HOST, SORA_TUYA_ID, SORA_TUYA_KEY y SORA_TUYA_VERSION. Admite encender y apagar. |
| `conector omen estado` | [Controlador OMEN](https://github.com/OmenLinux/omen-rgb-keyboard) ya cargado con acceso a animation_mode. Usa encender, apagar o rainbow. El interruptor y el brillo se controlan por separado. |
| `conector openrgb FF0088` | En una HP OMEN se selecciona el teclado integrado. En otros equipos se consulta la lista de OpenRGB antes de enviar el color. |
| `conector ajedrez e4 e5 Nf3` | python-chess (paquete chess). Muestra FEN y jugadas legales desde la posición inicial. Usa SAN inglesa sin números. |
| `conector stockfish e4 e5` | Añade el motor Stockfish en PATH o indica su ruta en SORA_STOCKFISH. Sugiere una jugada. |
| `conector catalogo krita` | Busca en la copia local o en línea en [Awesome MCP Servers](https://github.com/punkpeye/awesome-mcp-servers). No instala entradas del directorio. |

## Servidores MCP

Con SORA_MCP=1 activa cada perfil deseado en .env. Se detectan los ejecutables de PATH y del entorno virtual. Las entradas propias en ~/.config/sora/servidores_mcp.json tienen prioridad. Escribe `mcp krita` para listar herramientas autorizadas. Cada llamada abre una sesión nueva.

- SORA_MCP_KRITA=1 requiere [krita-mcp](https://github.com/lennertvhoy/krita-mcp) y Agent Bridge activo en Krita 6. Comprueba con `krita-mcp --check`. Prueba `mcp krita krita_layers`. También permite consultar estado, crear documento o capa, dibujar formas y texto y deshacer.
- SORA_MCP_PLAYWRIGHT=1 usa la instalación local de @playwright/mcp y Chromium. Prueba `mcp playwright browser_navigate {"url":"https://example.org"}`. Devuelve el texto de navegación en una sesión aislada sin conservar pestañas.
- SORA_MCP_TIEMPO=1 requiere mcp-server-time, del catálogo de [servidores de referencia](https://github.com/modelcontextprotocol/servers). Prueba `mcp tiempo get_current_time {"timezone":"America/Merida"}`. También admite convert_time.

Los textos de pantalla, títulos de ventanas y mensajes pueden contener información privada. Revisa el destino configurado antes de autorizar avisos. Mantén claves y tokens fuera del chat.

## Diagnóstico de iluminación

Para el teclado integrado de una OMEN, Sora comprueba la interfaz de [cuatro zonas](https://github.com/OmenLinux/omen-rgb-keyboard/blob/main/USAGE.md) en `/sys/devices/platform/omen-rgb-keyboard/rgb_zones/`. Se puede pedir «mitad rojo y mitad azul». Sora asigna el primer color a las zonas 00 y 01 y el segundo a 02 y 03. La distribución física depende del modelo. La lectura confirma el estado informado por el controlador.

Para periféricos especifica «luces externas». Se requiere que `openrgb --list-devices` muestre dispositivos. El color se envía a todos los dispositivos enumerados por OpenRGB. La salida vacía no confirma detección aunque el proceso termine correctamente.

Sora no instala módulos del kernel. Revisa las advertencias del proyecto OMEN sobre compatibilidad con hp_wmi antes de considerar cambios al sistema.
