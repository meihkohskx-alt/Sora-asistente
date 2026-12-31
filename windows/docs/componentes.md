[Manual de Windows 11](manual.md) · [Inicio](../README.md)

# Qué descargar para cada función

Abre **Configuración → Descargas**. Marca una opción, revisa el espacio libre, pulsa **Instalar selección** y confirma la lista. Mantén Sora abierta. **Básica** desmarca los extras. **Parar al terminar el actual** conserva lo instalado. Si falla algo, revisa Diagnóstico, conexión y espacio, y reintenta los pendientes. Reinicia antes de probar.

**Completa** elige lo pendiente. WinGet puede solicitar permisos del sistema. Si falta, usa el botón de Instalador de aplicación. El panel añade requisitos, por ejemplo Node.js para el visor y Git y FFmpeg para llamadas.

Los MiB son estimaciones del panel. Los entornos compartidos, las cachés y los modelos que se obtienen al primer uso cambian el tamaño final.

| Componente | MiB | Cómo usarlo después de instalar |
|---|---|---|
| Node.js LTS y npm · visor y MCP | 130 | Después selecciona Visor VRM o MCP. Comprueba node --version y npm.cmd --version en una terminal nueva. |
| Git · proyectos y llamadas de Discord | 350 | Abre una terminal nueva y comprueba git --version. Para versionar el proyecto revisa los archivos antes de guardar. |
| FFmpeg · voz, labios y vídeo | 400 | Comprueba ffmpeg -version. Prueba un recorte sobre una copia de un vídeo. |
| eSpeak NG · voz de respaldo | 40 | Comprueba espeak-ng --version. Sirve de respaldo cuando falla la síntesis principal. |
| mpv · reproducción de música | 150 | Activa Música y prueba una reproducción y una pausa. |
| LibreOffice · conversión de documentos | 1500 | Abre una copia DOCX y prueba la conversión a PDF. El ejecutable es soffice. |
| Pandoc · documentos y libros | 240 | Convierte un documento de prueba y revisa títulos y acentos. |
| Poppler · páginas PDF | 180 | Comprueba pdfinfo -v y convierte una página de un PDF corto. |
| Tesseract · OCR en español | 160 | Habilita Extraer texto imagen y prueba conector tesseract cartel.png. El paquete español se descarga aparte durante este paso. |
| KDE Connect · teléfono | 350 | Vincula ambos equipos en Conexiones → Teléfono y prueba conector kde listar. |
| LocalSend · envío en red local | 100 | Abre la aplicación en los dos dispositivos y elige el receptor del archivo. |
| Czkawka CLI · archivos duplicados | 75 | Prueba conector czkawka notas sobre una carpeta pequeña. Revisa coincidencias. |
| OpenRGB · luces de dispositivos | 180 | Abre OpenRGB, comprueba qué dispositivos detecta y revisa el destino antes de cambiar el color. |
| OBS Studio · grabación | 600 | Prepara el perfil y WebSocket según la guía de cuentas. Prueba conector obs estado. |
| Blender · aplicación 3D | 2000 | Abre Blender. Para controlarlo desde Sora añade el servidor MCP y su complemento. |
| Krita · editor de imágenes | 750 | Comprueba que abre. La conexión MCP requiere un puente compatible. |
| Visor VRM y gestos · modo 3 | 150 | Guarda el modo 3 y reinicia. Prueba Gestos → Saludar. |
| rembg · eliminar fondos de imágenes | 850 | Prueba quitar el fondo a una copia PNG. El primer uso puede descargar pesos. |
| Vosk y Silero · detección local de voz | 220 | Activa detección local en Voz. El perfil de hablante requiere registrar las frases por separado. |
| Whisper base · transcripción local | 900 | Selecciona Whisper y Base en Voz. Reinicia y prueba una frase breve. |
| Whisper small · transcripción más precisa | 1100 | Selecciona Whisper y Small en Voz. Usa este modelo si prefieres más precisión y tienes suficiente memoria. |
| Manga OCR · lectura de japonés | 2400 | Habilita Leer manga y prueba conector manga pagina.png con texto japonés. |
| Argos · español ↔ inglés y japonés → inglés | 2600 | Habilita Traducir local y prueba conector argos es en Buenos días. |
| OpenANI · movimiento del avatar | 2000 | En Avatar selecciona opcional, abre el modo 3 y pulsa OpenANI. Vuelve a pulsar para regresar a los gestos. |
| Stockfish 19 · análisis de ajedrez | 220 | Habilita Ajedrez mejor jugada. Prueba conector stockfish e4 e5. |
| ActivityWatch · historial de ventanas | 750 | Activa Registro ventanas. Inícialo con permiso, cambia de ventana, consulta conector activitywatch y detén el registro. |
| Screenpipe · historial de pantalla | 200 | Activa Registro pantalla solo para una sesión de prueba sin datos privados. Consulta conector registro_pantalla estado. |
| Blender MCP · servidor local | 450 | Activa Herramientas MCP y Blender. Conecta el complemento en Blender y pide una descripción de la escena. |
| MCP · hora y Playwright | 480 | Activa Herramientas MCP y el perfil Hora. Escribe mcp tiempo. Para automatizar páginas instala Chromium. |
| Discord, notificaciones y domótica | 200 | Configura solo los servicios que uses en Conexiones. Prueba primero el estado de tu dispositivo. |
| Discord · voz en llamadas | 800 | Configura el bot, los permisos de voz y el canal de texto sora-llamada. Prueba con participantes informados. |
| Chromium para automatización de páginas | 900 | Prepara Chromium para Playwright. El acceso a ChatGPT puede requerir además un navegador instalado en el equipo. |

Los programas y complementos externos pueden necesitar instalación adicional. Sigue [las guías por servicio](servicios.md) antes de activar una cuenta. Para volver al modo básico desactiva los módulos. Los archivos descargados permanecen en disco.
