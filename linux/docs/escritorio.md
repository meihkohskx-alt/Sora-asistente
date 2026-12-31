# Control de ventanas en Hyprland

La habilidad se ejecuta bajo demanda. Requiere `hyprctl` y, para controles, que el Python del sistema en `/usr/bin/python3` pueda importar PyGObject con Atspi 2.0 y acceder al bus de accesibilidad de la sesión. No instala nada. Para desactivarla configura `SORA_ESCRITORIO=0` en `.env` y reinicia Sora.

## Probar sin modificar documentos

1. Abre una nota vacía en una aplicación compatible con AT-SPI. Deja el cursor en el campo y usa la voz para mantener el foco.
2. Di «Sora, ¿qué ventana está activa?» y «Sora, lee los controles». También puedes pedir «lista las ventanas» o «enfoca Calculadora». Para enfocar se exige una única coincidencia.
3. Di «Sora, escribe en el campo activo Hola Mérida». Revisa la aplicación, el identificador de ventana, el campo y el texto antes de responder «sí». Se inserta una línea de hasta 300 caracteres sin pulsar Enter. Si hay texto seleccionado, cancela.
4. En una ventana de prueba con una casilla llamada «Marcar prueba», di «Sora, pulsa la casilla Marcar prueba». Verifica el nombre y confirma. También admite «pulsa el botón» seguido del nombre exacto.
5. Para probar la protección, cambia de ventana antes de responder «sí». Se cancela la acción. Cada permiso caduca a los 60 segundos y sirve una vez.

**Detén el escritorio** interrumpe el proceso de accesibilidad e invalida los permisos pendientes. Por escrito tiene prioridad aunque Sora esté hablando. Por voz se aplica al reconocer la frase, lo cual depende de que el micrófono esté escuchando. No revierte eventos ya enviados. Para volver a usar la habilidad di «reanuda el escritorio» y repite la orden.

## Límites

- Hyprland proporciona la ventana activa. AT-SPI debe identificar por proceso y título un único marco activo. Cambiar de ventana, título, control, posición del cursor o longitud mientras se confirma puede cancelar la operación. Las aplicaciones sin accesibilidad y muchos juegos no ofrecen destinos verificables.
- Sora depende de que la aplicación identifique correctamente sus controles. Rechaza campos de contraseña, etiquetas privadas y terminales. El antiguo tecleo directo en terminales abiertas queda bloqueado porque un emulador puede ocultar una solicitud de contraseña. Las habilidades independientes de ejecución de comandos conservan sus confirmaciones.
- Los nombres de controles, el texto y las confirmaciones pueden aparecer en el chat o pasar por los servicios de voz configurados. Evita datos privados. Sora no guarda estas acciones en el historial de tareas del modelo.
- Por defecto se usa la interfaz del propio control. Para escribir se comprueban la longitud y el fragmento insertado. Para pulsar se busca un cambio de estado, visibilidad o nombre. Esto no certifica efectos externos. Si no puede verificar, Sora informa del problema y no reintenta automáticamente.
- Las opciones experimentales `SORA_USAR_WTYPE=1` y `SORA_USAR_YDOTOOL=1` permiten [wtype](https://github.com/atx/wtype) por entrada estándar y [ydotool](https://github.com/ReimuNotMoe/ydotool) para clic izquierdo. Requieren la misma comprobación AT-SPI y autorización. El clic requiere además el foco y el puntero sobre el control, y el servicio de ydotool disponible. Wayland no vincula estos eventos globales a un destino fijo. Si cambia el foco o el puntero justo al emitirlos podrían llegar a otro destino. Déjalas apagadas para mantener la acción dirigida al control. No se usan como alternativa automática ante errores.
