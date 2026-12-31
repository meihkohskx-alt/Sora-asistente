# Tareas de varios pasos

Reinicia Sora en tu modo habitual. Prueba «Sora, dime la hora y la fecha» y después «¿Cómo va la tarea?». Prueba «Sora, crea una carpeta llamada Prueba Sora y crea un archivo notas.txt dentro». Usa un nombre nuevo si la carpeta ya existe.

| Orden por voz o chat | Efecto |
|---|---|
| «Estado de la tarea» o «¿En qué paso vas?» | Informa del paso y la fase de la tarea actual o de la última de esta sesión. |
| «Cancela la tarea» | Descarta lo que queda por hacer. Si se está ejecutando un paso, espera a que termine. No revierte cambios ni mata procesos. |
| «Autodiagnóstico» | Enumera los proveedores configurados y los programas y librerías que faltan entre los comprobados. No muestra claves ni consulta proveedores. |

Durante la reproducción de una respuesta puedes cancelar por escrito. Para hacerlo por voz espera a que Sora vuelva a escuchar. Con [activación local](voz.md) fuera de conversación, empieza con «Sora».

## Cómo se decide y se comprueba

Se eligen habilidades básicas y grupos relacionados con la petición. Si el modelo indica que falta una habilidad o propone un nombre o parámetro desconocido, se permite una corrección con todas las firmas antes de actuar. Los planes de más de cuatro pasos se rechazan sin ejecutar una parte. Con proveedores desconectados siguen disponibles las reglas locales, que pueden reconocer solo una acción.

Una tarea de dos a cuatro acciones se ejecuta en un hilo propio. Cada petición de confirmación vence a los 60 segundos y solo autoriza ese paso. Consultar el estado conserva la pregunta pendiente. Una negativa cancela el resto. Una consulta de lectura incluida en la lista de reintentos puede repetirse una vez si falla, siempre que no requiera confirmación. El agente no repite escrituras ni comandos.

Las habilidades pueden devolver True al comprobar el resultado y False para detener la cadena. También pueden declarar comprobar(parametros, ctx). Entre los resultados comprobados están la existencia de archivos, el código de salida de un comando y el volumen leído tras cambiarlo. En aplicaciones se comprueba el lanzamiento, sin garantizar que haya terminado de abrir la ventana. Las habilidades antiguas que devuelven None se registran como pasos sin verificación independiente y la cadena continúa. Una tarea en curso se pierde al cerrar Sora.

El diagnóstico previo cubre requisitos conocidos de volumen, brillo, captura, visión, edición de video, tiempo encendido, documentos y proveedores para código. La presencia de una clave no comprueba su validez ni la cuota.

## Cambios de permisos durante una tarea

Al guardar un cambio de permisos en el panel de la sesión activa, Sora invalida las aprobaciones pendientes que dependen de ese permiso. Desactivarlo y volverlo a activar requiere una petición nueva. Guardar el mismo valor o modificar un ajuste ajeno conserva la pregunta. Si falla el guardado, sigue vigente la configuración anterior.

Sora vuelve a comprobar los controles antes de cada paso de los planes registrados, los reintentos y las entregas de archivos. Por ejemplo, si retiras Drive después de generar un documento, el documento local se conserva y se cancela la subida pendiente. En las investigaciones periódicas también se comprueban los permisos antes de consultar nuevas fuentes y guardar el informe.

Esto no revierte operaciones ya iniciadas ni retira datos ya enviados. Los cambios guardados desde otra instancia de Sora se aplican al reiniciar la instancia anterior. Si desactivas Telegram desde la configuración integrada, la sesión del bot deja de admitir órdenes. Para usar una vinculación nueva, reinicia Sora.

## Configuración

En **Configuración → Agentes** puedes activar o desactivar las tareas. También puedes ajustar estas variables en `.env` y reiniciar.

- `SORA_SELECCION_HABILIDADES=0` recupera el catálogo completo en la primera consulta.
- `SORA_TAREAS=0` impide iniciar o continuar planes de varios pasos, también en Telegram. Las órdenes individuales siguen disponibles. Al desactivar las tareas, Sora se detiene antes del siguiente paso o reintento. Las operaciones ya iniciadas pueden terminar y los cambios previos se conservan.
- `SORA_AUTODIAGNOSTICO=0` desactiva las comprobaciones previas añadidas y el diagnóstico por voz.

Pruebas sin API con `.venv/bin/python -m unittest test_sora.Agente -v`. El seguimiento de tareas y la separación entre planificación y comprobación toman como referencia [Atlas](https://github.com/sharith45/atlas-Assistant). Implementación propia adaptada al registro de habilidades de Sora.
