# Sora VRM · Fase 5

El modo 4 reúne el avatar, el chat y la entrada de texto en una ventana flotante. El fondo es sólido de inicio. El círculo dividido activa la transparencia y el botón de las cuatro esquinas cambia entre retrato y cuerpo completo. Arrastra la cabecera para mover el panel.

El indicador cambia con la actividad de Sora. El verde agua indica escucha, el ámbar indica procesamiento o preparación de voz y el violeta acompaña el habla. La cabeza, los ojos y las cejas cambian suavemente entre estados.

El selector de la esquina superior izquierda permite fijar una expresión o volver a **Automática**. En automático, el modelo puede elegir la emoción y el gesto al responder. La elección usa el contexto de la conversación y se valida localmente. Si el modelo omite los campos, se aplican reglas de respaldo. Seleccionar una expresión manual fija la cara, sin desactivar el movimiento del cuerpo. La vista previa permite probar las expresiones manuales.

Sora parpadea y respira en reposo. Mueve el puntero dentro de la ventana para que lo siga con los ojos y la cabeza. Al salir, recupera la mirada al frente con pequeños movimientos espontáneos. Funciona en ambos encuadres sin usar cámara.

La boca sigue el audio de Edge TTS y de la voz de respaldo eSpeak. FFmpeg y NumPy estiman la apertura y la forma de los labios a partir del sonido. Solo se envían al visor los pesos de las expresiones. Si falla el análisis, la voz se reproduce sin movimiento labial. La vista previa sin asistente permanece en silencio.

El altavoz controla las próximas respuestas de voz. El micrófono pausa o reanuda la escucha. Pulsa Enter o la flecha para enviar. El chat muestra hasta 200 mensajes de la sesión. Cerrar la ventana termina Sora.

Para ver solo el diseño sin activar el asistente, ejecuta desde la raíz del proyecto el siguiente comando. Los controles de conversación estarán deshabilitados.

```bash
.venv/bin/python modulo_vrm.py
```

Para usar el asistente completo, ejecuta `SORA_MODO=4 .venv/bin/python sora.py`. La variable solo afecta a esa ejecución. Mueve la ventana con el atajo para arrastrar ventanas flotantes de Hyprland. Su clase es `sora-vrm`. Cierra el visor con el atajo habitual de Hyprland o termina el programa con Ctrl+C.

## Gestos y animaciones

Usa **Gestos** en la esquina superior derecha para saludar, asentir, negar, hacer una reverencia, reír, mostrar curiosidad, sorprenderte o explicar. Puedes probarlos incluso en la vista previa. Cada gesto se reproduce una vez. Elige **Detener** para volver a la postura inicial.

Los gestos automáticos se activan al comenzar algunas respuestas de Sora. Por ejemplo, «Hola» inicia un saludo, «Perfecto» un asentimiento, «No pude» una negación y «Muchas gracias» una reverencia. Puedes desactivarlos desde el menú durante la sesión. Los gestos manuales siguen disponibles.

El visor busca archivos `.vrma` al iniciarse en el proyecto y sus subcarpetas, salvo dependencias, cachés e integraciones. Puedes añadir archivos en `visor/gestos/` y reiniciar el visor. Las descargas aparecen al final de **Gestos**, agrupadas por reacciones, posturas y movimiento, bailes u otros archivos. Si un paquete incluye varios formatos, se usa su versión VRMA.

Para probar un archivo sin reiniciar, usa **Abrir .vrma…**. **Repetir** conserva el último archivo abierto durante la sesión. El visor reproduce el primer clip corporal, incluida la altura de la cadera, y limita el desplazamiento lateral y en profundidad. Para los bailes, saltos, caminatas y posturas sentadas del catálogo, la cámara pasa a cuerpo completo y vuelve al encuadre anterior al terminar. Puedes cambiar el encuadre durante el movimiento. La mirada, la mandíbula y las expresiones las sigue controlando Sora.

La distribución incluye Sora Atlas, ocho gestos originales y 32 movimientos nuevos, entre ellos ocho bailes. Consulta [créditos y permisos](../THIRD_PARTY_NOTICES.md#avatar-y-movimiento). Puedes añadir archivos en `visor/gestos/` y seleccionar otro modelo mediante `SORA_VRM`. Si actualizas una instalación anterior, ejecuta `npm ci --ignore-scripts --prefix visor` desde la raíz para instalar también el lector de animaciones.

## En una instalación nueva

El instalador prepara el visor. Para reintentar ejecuta `bash instalar.sh --visor`. En **Configuración → Avatar** puedes elegir un VRM local o restaurar Sora Atlas. La variable `SORA_VRM` prevalece sobre esa selección.

Además de las dependencias del proyecto se necesitan npm y PyQt6 WebEngine en el Python del sistema. En CachyOS puedes usar los paquetes `npm` y `python-pyqt6-webengine`. Desde la raíz ejecuta `npm ci --ignore-scripts --prefix visor`. Comprueba que exista `assets/Sora.vrm` o define `SORA_VRM` con la ruta absoluta de otro archivo.

El proceso de Python sirve los módulos JavaScript en 127.0.0.1 con un puerto temporal. La ventana Qt obtiene el modelo por WebSocket local. El visor funciona sin conexión una vez instaladas sus dependencias. La consola indica `[VRM] Pose lista` cuando termina el primer renderizado. Si falla WebGL, comprueba la aceleración gráfica de Qt WebEngine.

### Expresiones ARKit

El visor detecta las 52 formas de Sora.vrm y las anima localmente, sin cámara.
Prueba Alegría, Enojo o Sorpresa en el selector de expresión. En Automática,
la cara acompaña el ánimo, la conversación y los gestos corporales. En Gestos
también puedes elegir Guiñar un ojo o Sacar la lengua. Las vocales tienen
prioridad sobre los movimientos de la boca mientras habla.

Los modelos sin el conjunto completo conservan los controles VRM anteriores.
Para comprobar las formas del modelo y la mezcla facial desde la raíz del
proyecto, ejecuta `node visor/prueba-arkit.mjs` con las dependencias del visor instaladas.

### Baile con música

En modo 4, Sora consulta cada segundo su propio mpv y los reproductores MPRIS del escritorio mediante `playerctl`. Solo envía al visor si hay música. No graba audio ni calcula el tempo. En navegadores depende de los datos que publique la página, por lo que puede omitir canciones o interpretar algún vídeo como música.

Mientras suena música, Sora alterna los bailes del catálogo. Un gesto manual tiene prioridad y el baile vuelve al terminar. **Gestos → Detener** suspende el baile hasta que se detecte una pausa y se reanude la música. **Gestos → Desactivar baile con música** lo desactiva durante la sesión sin afectar a las demás reacciones. Desactivar todos los gestos automáticos también suspende el baile.

El lanzador local `sora-vrm.desktop` busca el proyecto desde su propia ubicación. Déjalo dentro de `visor/`. Si tu escritorio no admite lanzadores locales, usa el comando de modo 4 desde la raíz del proyecto.
