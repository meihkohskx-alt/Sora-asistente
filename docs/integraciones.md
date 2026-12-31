# Integraciones de Sora

Reinicia Sora después de cambiar .env. Las opciones y sus valores iniciales aparecen en env.example.

## Documentos y páginas

| Petición | Resultado |
|---|---|
| «Combina portada.png y foto.jpg en un PDF llamado álbum» | Una página por imagen en el orden indicado. |
| «Convierte las páginas 2 a 4 de apuntes.pdf a imágenes PNG» | Una copia numerada por página. |
| «Guarda https://example.org como PDF» | Copia de una página pública. También admite PNG y TXT. |

Las nuevas conversiones admiten hasta 50 imágenes o páginas por petición. El PDF se exporta con pdfinfo y pdftoppm de Poppler. La salida se guarda en el proyecto activo o junto al original, según el contexto. Si existe el nombre, se genera otro. Las copias web usan Playwright y Chromium con un perfil temporal sin sesiones ni JavaScript. Pueden faltar contenidos dinámicos. El lector de ChatGPT existente conserva su perfil independiente. Para desactivar estas funciones usa `SORA_PDF=0` y `SORA_COPIAS_WEB=0`.

## Resumen matutino y Google

Di «Resumen matutino». Consulta [Open-Meteo](https://open-meteo.com/en/docs) y los [titulares de Google Noticias México](https://news.google.com/rss?hl=es-419&gl=MX&ceid=MX:es-419). Se usó Mérida, Yucatán, como ubicación inicial. Puedes ajustar SORA_LATITUD y SORA_LONGITUD. Con `SORA_RESUMEN_INICIO=1` también se ejecuta al abrir Sora de 06:00 a 11:59, una vez por día. La opción inicial es manual. Para apagarlo usa `SORA_RESUMEN=0`.

Con Google vinculado, Sora añade la agenda del día y hasta tres correos no leídos. El resumen omite la autorización interactiva. Para iniciar la vinculación se necesitan las credenciales OAuth de escritorio en credentials.json junto a sora.py y pedir «Revisa mi correo». Consulta [Configuración](configuracion.md). No compartas ese archivo ni token.json.

En la PC o el chat privado de Telegram, pide «mis últimos cinco correos», «lee el segundo completo» y «respóndele que llegaré a las cuatro». También puedes buscar por remitente, descargar adjuntos, reenviar, archivar, destacar, marcar como leído o consultar la papelera. Las listas de Gmail muestran hasta 20 elementos y duran 15 minutos.

«Redacta un correo para prueba@example.org con asunto Reunión y dile que llegaré a las cuatro» prepara un borrador de Gmail. Revisa la vista previa y confirma en el mismo chat antes de 60 segundos. Para enviarlo pide «envíalo» y confirma el envío. «Mis borradores» permite elegir uno anterior. Borrar un borrador es definitivo. El correo normal va a la papelera. El borrador local en formato .eml sigue disponible por separado.

Para Drive prueba «busca en Drive apuntes», «renombra el segundo a Notas.pdf», «mueve el primero a la carpeta Escuela», «comparte el primero con prueba@example.org como lector», «papelera de Drive» y «restaura el primero». Para eliminar definitivamente un archivo individual debe estar en la papelera y debes pedirlo de forma explícita.

La interpretación de órdenes libres puede usar servicios externos. Las vistas previas y mensajes completos se muestran en el chat y pueden replicarse al dispositivo vinculado cuando la sincronización está activa. Puedes desactivar la integración con `SORA_CORREO=0` o `SORA_DRIVE=0`.

## Cierre automático de OBS

Mientras Sora esté en ejecución, vigila la instancia que ella misma abrió para grabar. Tras 10 minutos sin actividad solicita un cierre normal si la ventana sigue oculta, el perfil y la colección siguen siendo los de Sora y las salidas están inactivas. Si no logra verificar el estado, pospone el cierre. En `.env` cambia `SORA_OBS_CIERRE_MINUTOS=10` y reinicia Sora para ajustar el plazo. Usa 0 para desactivarlo. Las copias temporales tienen un plazo independiente.

## MCP y Blender

El [cliente MCP de Python](https://github.com/modelcontextprotocol/python-sdk) usa el transporte local stdio. «Lista los servidores MCP» muestra la lista permitida. Para otros servidores crea el archivo personal ~/.config/sora/servidores_mcp.json. Usa rutas absolutas a programas de confianza. El archivo debe ser tuyo y no admitir escritura de otros usuarios.

```json
{
  "ejemplo": {
    "comando": ["/ruta/absoluta/al/servidor", "--stdio"],
    "herramientas": ["consultar", "actualizar"]
  }
}
```

Ejemplo de estructura, sin servidores extra instalados por defecto. Sora puede listar herramientas autorizadas y pide confirmación antes de invocar una herramienta genérica. No incluyas claves en argumentos. Los resultados se muestran como datos. Para apagar el cliente usa `SORA_MCP=0`.

Solo se ha probado MCP con Blender. Prepara el servidor desde [Descargas](descargas.md). Para trabajar en una escena, abre Blender y conecta el complemento de [Blender MCP](https://github.com/ahujasid/mcp-for-blender) en el puerto local 9876. No se instala ni se activa el complemento automáticamente.

- «Describe la escena de Blender» consulta la escena.
- «Crea un cuadrado de 2 metros en Blender» añade una figura con medidas reales. También admite polígonos por puntos, texto, extrusión, bisel, color, rotación y duplicados.
- «Guarda una copia de Blender» crea un .blend. «Exporta la escena de Blender a GLB» genera un archivo en una carpeta nueva dentro de `~/Sora/Blender`. También admite glTF, FBX, OBJ, STL, PLY y VRM. Para VRM instala VRM Add-on y prepara un avatar compatible.
- «Revisa la vista de Blender» pide permiso para enviar una captura a Gemini. Requiere visión configurada.

El adaptador usa operaciones predefinidas. No admite código arbitrario del modelo. Para apagarlo usa `SORA_BLENDER=0`.

## Telegram

Crea un bot dedicado con `/newbot` en [@BotFather](https://t.me/BotFather). Desde la carpeta de Sora ejecuta `.venv/bin/python configurar_telegram.py` e introduce el token en la terminal. Abre el enlace privado antes de cinco minutos, pulsa Iniciar y confirma tu cuenta en la terminal. El asistente guarda el token y el ID en `.env`. Reinicia Sora y envía `/estado` al bot. Mantén una sola instancia abierta.

Usa `/ayuda` o `/habilidades`. Puedes pedir «abre Krita» o «baja el volumen al 30 %». Para cambios y envíos, confirma el plan con «sí» en el mismo chat antes de 60 segundos o usa `/cancelar`. Las confirmaciones del escritorio son independientes. La terminal y los scripts quedan fuera del catálogo remoto.

`/captura` comparte el monitor activo y `/archivo Servicio.zip` busca un archivo del escritorio, descargas o documentos de hasta 49 MB. Los mensajes, archivos y notas de voz pasan por [Telegram](https://core.telegram.org/bots/api). La transcripción es local y acepta notas de hasta 30 segundos y 2 MB. El texto puede enviarse a los proveedores de IA configurados en Sora. Consulta [Voz](voz.md).

Para desconectar Telegram ejecuta `.venv/bin/python configurar_telegram.py --desactivar` y reinicia Sora.

Los mensajes nuevos del chat de escritorio se copian al chat privado con el prefijo «Tú (PC)» o «Sora (PC)». Esto incluye las respuestas automáticas y el texto de las órdenes de voz aceptadas. Los mensajes de Telegram y las transcripciones de sus notas aparecen en la ventana, sin ejecutar dos veces la orden. Confirma en el canal de origen. La sincronización copia el texto de la conversación. Los adjuntos se guardan localmente y el historial anterior queda fuera de la sincronización. El filtro de datos privados del escritorio omite posibles secretos, pero evita tratar información confidencial con la sincronización activa. Puedes desactivarla con `SORA_TELEGRAM_SINCRONIZAR=0` y reiniciar Sora.

Al conectarse por primera vez en cada arranque, Sora avisa al chat privado vinculado. Usa `SORA_TELEGRAM_AVISO=0` en `.env` para silenciar ese aviso. El bot funciona mientras Sora esté abierta. Si ya hay una instancia de Sora en esta carpeta, el segundo arranque se cierra.


## Transferencias con Drive, Telegram y KDE Connect

- Envía una foto o un documento en el chat privado de Telegram. Puedes escribir «Súbela a Drive» como pie o en un segundo mensaje. La referencia al último adjunto dura 30 minutos. Para conservar la calidad original de una foto envíala como archivo. La copia local queda en `~/Descargas/Sora/Telegram`.
- Si ya enviaste una foto por KDE Connect, pide «Sube a Drive la última foto que te mandé por KDE». Sora muestra candidatas de la última hora en Descargas. Esa carpeta también puede recibir archivos de otras aplicaciones. Revisa el nombre y tamaño antes de confirmar. Si elegiste otro directorio en KDE Connect, usa `SORA_KDE_DESCARGAS` en `.env`.
- Di «Busca en Drive algo sobre álgebra y mándamelo por KDE». El intérprete extrae palabras del tema sin recibir los archivos. Sora muestra hasta diez resultados por nombre o texto indexado. También puedes usar `/buscar álgebra` o `/drive`. Responde «el segundo», «el 3 por Telegram» o «descarga el primero en la PC». La última lista se conserva 15 minutos y se comparte entre ambos chats al tener activada la sincronización.
- Confirma la transferencia en el canal donde apareció la pregunta original. Una transferencia de KDE iniciada todavía puede fallar en el teléfono. Las descargas quedan en `~/Descargas/Sora/Drive`, incluso si falla el envío. Los documentos y presentaciones de Google se exportan a PDF y las hojas de cálculo a XLSX. Se conservan los demás archivos ordinarios en su formato original.
- Sora admite hasta 20 MB al recibir por Telegram, 49 MB al enviar por Telegram y 200 MB para la operación local con Drive. Pueden aplicarse límites adicionales de Google. Las copias locales se conservan después de que expire la selección.

## Grabar la pantalla con OBS

Sora usa el perfil y la colección «Sora Pantalla» de este equipo. Incluyen una sola fuente de pantalla PipeWire, sin cámara. Si OBS está cerrado, Sora lo abre al confirmar. Si ya tiene otro perfil o colección en uso, selecciona «Sora Pantalla» en ambos menús para grabar desde Sora. Si Hyprland solicita elegir un monitor, hazlo en la PC.

| Petición | Resultado |
|---|---|
| «Graba mi pantalla cinco segundos y mándamelo» | Desde Telegram recibes el MP4 en el chat privado. Desde la PC se usa KDE Connect. |
| «Graba durante un minuto con sonido y guárdalo» | Vídeo con audio del escritorio, sin micrófono, en ~/Vídeos/Sora. |
| «Graba diez segundos con mi micrófono y súbelo a Drive» | Pantalla y micrófono. Pregunta si quieres una copia local. |
| «Graba con sonido y micrófono» | Ambas entradas activas hasta detener la grabación o alcanzar el límite. |
| «Pausa la grabación», «reanuda la grabación», «detén la grabación» | Controlan una grabación iniciada por Sora. |

La pregunta previa muestra las fuentes y el destino. Por defecto el MP4 se entrega sin pista de audio. No se inicia una transmisión. La duración máxima de una grabación es una hora. Telegram admite vídeos de hasta 49 MB en esta integración.

Sora usa temporalmente `~/.cache/sora/obs`. Cuando pregunta si quieres guardar, «sí» conserva la copia en `~/Vídeos/Sora` y «no» descarta la copia local. Si cambiaste de tema, responde «guarda la grabación» o «descarta la grabación» en el chat donde la pediste. Si no respondes en diez minutos, Sora descarta el vídeo temporal mientras siga abierta. Si Sora se cierra antes, pueden quedar temporales. Eliminar la copia local no retira un envío previo. Con KDE Connect, si pides no guardar desde el comienzo, se espera diez minutos para que el teléfono pueda recibir el archivo.

## Fotos de Sora por Telegram

Pide «Mándame una foto tuya», «Quiero dos fotos de Sora sonriendo» o «Una foto tuya con vestido rojo». También funciona `/foto` en Telegram. Confirma en el chat de origen. Durante cinco minutos puedes pedir «otra» u «otra de cuerpo completo». El álbum admite hasta cinco imágenes por petición y evita repetir las ya enviadas durante la sesión mientras haya alternativas.

El álbum usa los PNG con etiquetas `sora_oc` y `solo` de `~/Escritorio/sora ia/Sora/10_entrenamiento/10_sora`. Puedes añadir otras fotos del personaje en `~/Imágenes/Sora` en formato PNG o JPEG. Solo guarda en esa carpeta imágenes que quieras incluir en los envíos. La selección por pose, expresión y ropa usa las etiquetas del álbum. Si no hay álbum disponible, una petición sin filtros puede usar las imágenes del avatar incluidas en el proyecto.

## Historial de pantalla y de ventanas

Con `SORA_ACTIVITYWATCH_INICIO=1` en `.env`, Sora inicia ActivityWatch al abrirse. Usa `0` para volver al inicio manual. Screenpipe se activa bajo petición. Sora pide confirmación para los inicios manuales y el visor VRM muestra un indicador mientras los procesos están activos. Consulta el estado con «Estado del historial» o `/historial`.

- «Inicia ActivityWatch» registra la aplicación en primer plano y los títulos de las ventanas. Prueba «¿Qué aplicaciones estaba usando?», «¿Cuánto tiempo usé Krita ayer?» o `/actividad`. Las consultas de tiempo no requieren confirmación. Los tiempos pueden incluir inactividad. El tiempo de Python es una estimación basada en la ventana activa, por ejemplo PyCharm o un editor con un título que contenga .py. Un proceso en segundo plano no suma tiempo por sí solo. «Detén ActivityWatch» finaliza el registro hasta el siguiente inicio de Sora.
- «Inicia Screenpipe» registra capturas locales sin audio, sin captura directa de teclado, clics ni portapapeles. Si Hyprland pide compartir un monitor, elige el que quieras registrar. «Busca en mi historial de pantalla factura» consulta texto indexado y, si hace falta, usa OCR sobre las cinco capturas más recientes. «Detén Screenpipe» finaliza el registro.

Los servicios deben estar activos para consultar sus API. Las consultas no inician registros automáticamente. Los datos guardados permanecen en la PC al detener el registro o cerrar Sora. Evita registrar información confidencial. Con la sincronización activa, los resultados solicitados pueden aparecer también en Telegram. El filtro de texto no garantiza detectar todos los datos privados.

### Videos de Telegram por Gmail

En el chat privado de Sora, envía un video con el texto «Sora, mándale este video a persona@example.org, el asunto será Respuesta de Sora». También puedes enviar el video y después escribir «Mándalo a persona@example.org con asunto Viaje». Sora recuerda el último adjunto durante 30 minutos. Revisa el destinatario, el asunto y el nombre del archivo antes de confirmar con «sí» en el mismo chat en 60 segundos. El mensaje puede llevar solo el adjunto. La descarga se guarda en Descargas/Sora/Telegram. Sora acepta hasta 20 MB para recibir y 18 MB para adjuntar al correo.
