[Manual de Windows 11](manual.md) · [Inicio](../README.md)

# Probar Sora paso a paso

Empieza en el modo 1 con el micrófono en pausa. Guarda el inicio, pulsa **Abrir Sora** y escribe «¿Qué hora es?». Después pide «Pon un temporizador de dos minutos», consulta cuánto falta y cancélalo. Si no aparece la respuesta, revisa Diagnóstico antes de configurar cuentas o descargar modelos.

## Cómo activar una función

1. Busca la petición en [Funciones](funciones.md) u [Órdenes adicionales](ordenes.md). Usa Ctrl+F con una palabra como «alarma», «traducir» o «Drive».
2. En **Descargas** prepara el programa o modelo. Instala las opciones de [Descargas](componentes.md) con WinGet o el descargador de Sora. El micrófono necesita autorización para aplicaciones de escritorio en Windows. La escucha funciona por turnos.
3. En **Módulos** habilita el grupo. En **Habilidades** activa la acción y en **Herramientas**, **Agentes** o **Aportes** revisa los controles adicionales. Si la tabla no indica módulo, empieza por los controles que sí aparecen.
4. Guarda cada sección. Configura la cuenta o empareja el dispositivo solo cuando corresponda. Reinicia. Para probar usa primero una consulta de estado o un documento de prueba. Si pide confirmación, revisa la vista previa y responde en el mismo canal. Si caduca o cambian los permisos, repite la petición.

## Voz y privacidad

- **Reconocer voz**. En Inicio activa el micrófono y en Voz elige Google o Whisper. Google puede enviar audio al servicio. Para Whisper descarga el modelo que vayas a seleccionar y reinicia. Prueba en un cuarto tranquilo.
- **Activación**. Descarga Vosk y Silero. Activa detectar el nombre y di «Sora, ¿qué hora es?» en una frase. Silero ayuda a distinguir voz y ruido. Vosk reconoce el nombre antes de la transcripción en los casos previstos.
- **Perfil**. Registra primero las tres frases del panel, después habilita el filtro de voz. Si deja de escucharte, usa el teclado para desactivarlo y vuelve a registrar el perfil. El filtro puede equivocarse y no demuestra identidad.
- **Respuesta hablada**. Activa leer respuestas al iniciar. Elige Edge o Automático. La síntesis puede enviar el texto al proveedor. Comprueba la salida del sistema, el altavoz del visor y el volumen. Para volver a texto pausa el micrófono y desactiva lectura.
- **Conversación y personalidad**. En Personalidad prueba el trato que prefieres. En Conversación elige intensidad, pausa y silencio. Con `SORA_SILENCIO=23:00-07:00` se limita la iniciativa durante la noche. Usa «Solo responde» para pausarla. Las alarmas pedidas siguen siendo independientes.

## Avatar

El modo 2 usa las imágenes de `assets/`. El modo 3 requiere el [visor VRM](../visor/README.md). Prueba una expresión manual, vuelve a Automática y selecciona un gesto. Para sustituir el modelo elige tu archivo en Avatar y conserva el original. Si falla, vuelve al incluido. OpenANI es opcional. Actívalo cuando el visor normal ya funcione. Si el avatar desaparece durante un juego compatible comprueba **Avatar → Modo juego automático**.

El álbum de Telegram es independiente. Usa la carpeta `Imágenes/Sora` bajo tu directorio personal solo para retratos del personaje que quieras compartir. Revisa el destino y mantén las fotos personales fuera de ella.

## Ventanas, accesibilidad y pantalla

En Windows prueba «Crea un escritorio virtual», «Mueve Firefox al escritorio 2» y «Ve al escritorio 2». Verifica con Win+Tab. La numeración puede variar al eliminar uno. El control de ventanas usa UI Automation. Para escribir elige un campo vacío con el cursor activo. La luz nocturna y Windows Update abren sus paneles.

Prueba primero «Lista las ventanas». En una aplicación de prueba pide «Lista los controles». Si hay varias coincidencias, especifica el nombre. Cambiar de ventana mientras confirmas puede cancelar la acción. «Detén el escritorio» pausa las operaciones de accesibilidad y «Reanuda el escritorio» permite volver a probar. Para detener una sesión de Telegram usa además `/pararpc`.

Capturar una pantalla y describirla con IA son operaciones distintas. Antes de «¿Qué ves en mi pantalla?» verifica que no haya información privada y configura Gemini. Para el registro continuo revisa los permisos independientes de Registro pantalla y Registro ventanas.

## Historial, grabación y archivos

- **ActivityWatch**. Descarga el paquete, habilita Registro ventanas, Ventanas recientes y Tiempo por aplicación. Prueba `conector registro_ventanas iniciar`, cambia de aplicación y usa `conector activitywatch`. Detén con `conector registro_ventanas detener`. Los títulos pueden contener información privada.
- **Screenpipe**. Prepara el componente y habilita Registro pantalla y Buscar en historial pantalla. Prueba `conector registro_pantalla estado`. Si decides registrar, usa `conector registro_pantalla iniciar`, abre un texto ficticio, busca `conector screenpipe prueba` y termina con `conector registro_pantalla detener`. Detener no elimina lo registrado.
- **OBS**. Prepara [WebSocket y la conexión](servicios.md#obs). En Windows usa una única fuente de captura visible, el perfil, la colección y la escena `Sora Pantalla`. La carpeta de grabación es `%USERPROFILE%\.cache\sora\obs`. Consulta [la preparación de OBS](../README.md#funciones-opcionales). Prueba `conector obs estado` antes de iniciar una grabación. Verifica el archivo resultante y detén la captura.
- **OCR, traducción y voz**. Elige Tesseract para español, Manga OCR para japonés, Argos para traducciones instaladas y Whisper para audio. Guarda un archivo de prueba junto a Sora o indica su ruta completa. Prueba `conector tesseract cartel.png`, `conector argos es en Buenos días` y `conector whisper muestra.wav`. Si falla, revisa nombre, idioma, modelo y permisos de lectura.
- **Teléfono**. Sigue [KDE Connect](servicios.md#kde). Prueba la batería antes de enviar un archivo. Para LocalSend abre el programa en ambos equipos y revisa el receptor. Comprueba que llegó el archivo antes de repetir el envío.

## Proyectos, terminal y creación

Empieza con «Inicia un proyecto llamado bitacora», «¿En qué proyecto estoy?» y «Crea una carpeta llamada notas». Trabaja sobre copias. Para generar código habilita Código, configura un proveedor y pide «Crea saludo.py para imprimir Hola». Lee el contenido antes de habilitar Ejecución. La instalación de dependencias y el guardado en Git son pasos independientes. Revisa cada archivo y excluye credenciales.

Para documentos activa Creativo. Prueba «Crea un PDF con tres ideas para estudiar». Comprueba que se puede abrir. Si necesitas conversión instala LibreOffice, Pandoc o Poppler según el formato. Para vídeo prepara FFmpeg. La creación de imágenes puede enviar la descripción a un proveedor. Revisa `SORA_IMAGEN_PROVEEDORES` antes de introducir datos. Para 3D sigue [Blender](servicios.md#blender) con una escena de prueba guardada.

## Agentes, memoria y acompañamiento

1. Para una lista local activa Pendientes y prueba «Agrega tarea estudiar» y «Lista pendientes». Completar una tarea cambia su estado. [Aportes](aportes.md) explica subtareas, exportación y búsquedas.
2. Para recordar preferencias activa Memoria y prueba «Recuerda que prefiero té». Verifica con «¿Qué sabes de mí?» y «Olvida mi preferencia de té». Consulta [Memoria](memoria.md) antes de guardar habilidades personales.
3. Para varias operaciones activa Tareas de varios pasos y las acciones individuales. Prueba «Dime la hora y el estado del equipo». Para delegar activa también Atlas. Para consultar fuentes usa Investigación. [Agentes](agentes.md) explica informes, sesiones y seguimientos diarios.
4. Para ideas y juegos activa Cuaderno o Juegos de palabras y sigue [Acompañante](acompanante.md). Para el resumen del día activa Resumen y su habilidad, configura [Clima](servicios.md#clima) y vincula únicamente las cuentas que quieras consultar.

## Diagnóstico, actualización y datos

| Síntoma | Qué comprobar |
|---|---|
| No arranca | Abre una terminal junto a sora.py y prueba los comandos de [instalación](../README.md). Usa el intérprete de esa edición. Ejecuta `.\.venv\Scripts\python.exe -X utf8 -m pip check`. |
| El chat funciona pero ignora una orden | Prueba una frase de [Aportes](aportes.md) con el grupo activado. Revisa módulo, habilidad, permisos y proveedor para peticiones libres. |
| Falta el modelo o una aplicación | Revisa Descargas, reinicia y consulta Diagnóstico. Si moviste la carpeta, vuelve a preparar los entornos en la ubicación definitiva. |
| El visor vuelve al chat | Reinstala dependencias del visor y comprueba el modelo incluido. Si la ventana queda negra, revisa WebGL y el controlador gráfico. |
| El bot no responde | Comprueba la cuenta, el canal o ID privado, el token y que solo una instancia esté escuchando. |
| Los cambios se pierden | Guarda antes de cambiar de página y revisa la [prioridad de la configuración](entorno.md). |
| Quieres retirar acceso | Desactiva el control, detén la tarea, cierra Sora, quita la cuenta del panel y revisa también las autorizaciones externas. |

Para abrir el panel sin lanzadores usa `.\.venv\Scripts\python.exe -X utf8 sora.py --configurar`. Antes de actualizar, cierra Sora y exporta desde **Datos locales** lo que quieras conservar. Los archivos de configuración están en `~/.config/sora` y parte de los datos en `~/.local/share/sora`, salvo configuración XDG. En Windows `~` representa tu carpeta de usuario. La memoria y las habilidades personales también pueden estar en bases SQLite junto a Sora. Mantén privadas las copias, cookies, credenciales y sesiones. Para borrar usa los controles de Datos locales con la aplicación principal cerrada. Desinstalar una dependencia no revoca una cuenta.
