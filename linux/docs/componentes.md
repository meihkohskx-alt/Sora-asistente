[Manual de Linux](manual.md) · [Inicio](../README.md)

# Qué descargar para cada función

Abre **Configuración → Descargas**. Marca una opción, revisa el espacio libre, pulsa **Instalar selección** y confirma la lista. Mantén Sora abierta. **Básica** desmarca los extras. **Parar al terminar el actual** conserva lo instalado. Si falla algo, revisa Diagnóstico, conexión y espacio, y reintenta los pendientes. Reinicia antes de probar.

**Completa** marca los 14 componentes. Los programas del sistema se eligen aparte. Consulta [la instalación en Linux](descargas.md) para paquetes del escritorio y otros gestores.

Los MiB son estimaciones del panel. Los entornos compartidos, las cachés y los modelos que se obtienen al primer uso cambian el tamaño final.

| Componente | MiB | Cómo usarlo después de instalar |
|---|---|---|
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
