# Preparar Sora en otra computadora

En Linux x86-64, clona el repositorio en su ubicación definitiva siguiendo la [guía de instalación](../README.md#instalacion). Abre `Instalar-Sora.desktop` o ejecuta `bash instalar.sh`. El instalador prepara el entorno básico. Necesitas conexión y los requisitos del sistema indicados por el instalador.

1. En **Configuración → Descargas** pulsa **Completa** y luego **Instalar selección**. Revisa la estimación de espacio antes de confirmar. Reserva unos 15 GiB para los componentes y sus cachés, además del espacio de las aplicaciones del sistema. **Básica** desmarca los extras y conserva lo ya instalado.
2. Los 14 componentes cubren Vosk y Silero, Whisper base y small, Manga OCR, traducción Argos, movimiento OpenANI, Stockfish, ActivityWatch, Screenpipe, servidores MCP de Blender, hora y Playwright, dispositivos y notificaciones, llamadas de Discord y Chromium. Para las llamadas instala Git primero. Para funciones que abren el navegador del escritorio instala también Chromium del sistema o usa un navegador compatible. Puedes detener el proceso entre componentes y reintentar los pendientes. Un corte de red puede obligar a repetir una descarga.
3. En CachyOS o Arch revisa los grupos de aplicaciones del sistema al pie de la página. Cada grupo muestra sus paquetes y solicita autorización mediante PolicyKit. En otros sistemas instala los equivalentes por separado. Usa la [guía de conectores](conectores.md) para emparejar dispositivos.
4. Reinicia Sora. Para reconocer voz localmente, en **Voz** elige **Whisper** y **Base**. Para el avatar elige el modo 3 y pulsa **OpenANI**. Elige los módulos y permisos que quieras. Los registros de actividad y pantalla requieren activación independiente.
5. Configura tus propias claves, Telegram, Google y cookies desde el panel. El proyecto no contiene cuentas, autorizaciones, conversaciones, muestras de voz ni datos del equipo de origen.

Las descargas usan entornos locales en `.venv` y `.integraciones`, además de la caché de Playwright. Si cambias la ubicación de Sora, vuelve a preparar los entornos. El modelo de voz de las llamadas puede requerir conexión en su primer uso.

## Aplicaciones externas

Para [Blender](integraciones.md) instala y conecta el complemento Blender MCP. Para exportar VRM necesitas también VRM Add-on y un avatar compatible. Para Krita copia el contenido de `recursos/krita/pykrita` a la carpeta `pykrita` de recursos de Krita y habilita Agent Bridge en el gestor de complementos de Python. Revisa sus permisos antes de usarlo. **Solo se probó la conexión MCP con Blender**. Instalar otros servidores no verifica su funcionamiento en tu equipo.
