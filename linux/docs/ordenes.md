[Manual de Linux](manual.md) · [Inicio](../README.md)

# Órdenes adicionales, cuentas y automatizaciones

Estas rutas incluyen atajos para algunas habilidades del catálogo. La columna de activación indica los controles o permisos de la ruta. En [Cuentas](cuentas.md) se explica cómo vincular los servicios. Para ejemplos de agentes consulta [Agentes](agentes.md).

Los ejemplos de Aportes se reconocen por su forma escrita. En Gmail y Drive lista primero los resultados y sustituye los números por los que ves en tu sesión. En Discord sustituye ID por un identificador y selecciona menciones reales. Las operaciones administrativas requieren permisos específicos. Una vista previa pública se ve en el canal.

Los ejemplos describen peticiones o eventos de inicio. La disponibilidad de órdenes libres depende de la IA. Una acción sin pregunta general puede tener controles adicionales en su propio módulo.

[Especiales](#especiales) · [Conector](#conector) · [Aporte](#aporte) · [Utilidad](#utilidad) · [Acompañante](#acompanante) · [Entrega](#entrega) · [Gmail](#gmail) · [Drive](#drive) · [Discord](#discord) · [Agente](#agente) · [Auto](#auto) · [Directa](#directa)

<a id="especiales"></a>
## Especiales

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `steam_social` | ¿Qué amigos de Steam están conectados? | Steam | `SORA_MODULO_STEAM` · `SORA_ACCION_STEAM_SOCIAL` | PC · sin pregunta general |
| `steam_desinstalar` | Desinstala el juego de prueba de Steam | Steam | `SORA_MODULO_STEAM` · `SORA_ACCION_STEAM_DESINSTALAR` | PC · según parámetros |
| `aporte` | Lista las funciones nuevas | según operación | sin interruptor general | PC · según parámetros |
| `acompanante` | Guarda una idea para un dibujo | almacenamiento local | sin interruptor general | PC · según parámetros |
| `utilidad` | Convierte 5 kilómetros a metros | según operación | sin interruptor general | PC · según parámetros |
| `palabras` | Juguemos al ahorcado | sesión | `SORA_MODULO_JUEGOS` · `SORA_ACCION_PALABRAS` · `SORA_PALABRAS` | PC · sin pregunta general |
| `conector` | Conector activitywatch | según servicio | sin interruptor general | PC · según parámetros |
| `aprendidas_listar` | Lista mis habilidades | base local | `SORA_HABILIDADES_APRENDIDAS` | PC · sin pregunta general |
| `aprendida_proponer` | Aprende la habilidad grito para convertir texto a mayúsculas | intérprete | `SORA_ACCION_APRENDIDA_PROPONER` · `SORA_HABILIDADES_APRENDIDAS` | PC · sin pregunta general |
| `aprendida_usar` | Usa la habilidad grito con buenos días | intérprete | `SORA_ACCION_APRENDIDA_USAR` · `SORA_HABILIDADES_APRENDIDAS` | PC · según parámetros |
| `aprendida_borrar` | Borra la habilidad grito | base local | `SORA_HABILIDADES_APRENDIDAS` | PC · según parámetros |
| `aprendida_activar` | Activa la habilidad grito | base local | `SORA_ACCION_APRENDIDA_ACTIVAR` · `SORA_HABILIDADES_APRENDIDAS` | PC · según parámetros |
| `aprendida_desactivar` | Desactiva la habilidad grito | base local | `SORA_HABILIDADES_APRENDIDAS` | PC · sin pregunta general |

<a id="conector"></a>
## Conector

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `conector.estado_historial` | conector estado_historial | Screenpipe o ActivityWatch | `SORA_ACCION_ESTADO_HISTORIAL` | PC · según parámetros |
| `conector.tiempo_actividad` | conector tiempo_actividad hoy | Screenpipe o ActivityWatch | `SORA_ACCION_TIEMPO_POR_APLICACION` | PC · según parámetros |
| `conector.registro_pantalla` | conector registro_pantalla estado | Screenpipe, ActivityWatch u OBS | `SORA_ACCION_REGISTRO_PANTALLA` | PC · según parámetros |
| `conector.registro_ventanas` | conector registro_ventanas estado | Screenpipe, ActivityWatch u OBS | `SORA_ACCION_REGISTRO_VENTANAS` | PC · según parámetros |
| `conector.screenpipe` | conector screenpipe reunión | Screenpipe o ActivityWatch | `SORA_ACCION_BUSCAR_EN_HISTORIAL_PANTALLA` | PC · según parámetros |
| `conector.activitywatch` | conector activitywatch | Screenpipe o ActivityWatch | `SORA_ACCION_VENTANAS_RECIENTES` | PC · según parámetros |
| `conector.whisper` | conector whisper muestra.wav | motor de voz, OCR o traducción | `SORA_ACCION_TRANSCRIBIR_AUDIO` | PC · según parámetros |
| `conector.manga` | conector manga pagina.png | motor de voz, OCR o traducción | `SORA_ACCION_LEER_MANGA` | PC · según parámetros |
| `conector.tesseract` | conector tesseract cartel.png | motor de voz, OCR o traducción | `SORA_ACCION_EXTRAER_TEXTO_IMAGEN` | PC · según parámetros |
| `conector.argos` | conector argos es en Buenos días | motor de voz, OCR o traducción | `SORA_ACCION_TRADUCIR_LOCAL` | PC · según parámetros |
| `conector.kde` | conector kde listar | KDE Connect | `SORA_ACCION_TELEFONO_VINCULADO` | PC · según parámetros |
| `conector.localsend` | conector localsend ejemplo.txt | LocalSend, Telegram o Discord | `SORA_ACCION_COMPARTIR_ARCHIVO_LOCAL` | PC · según parámetros |
| `conector.czkawka` | conector czkawka notas | Czkawka | `SORA_ACCION_BUSCAR_DUPLICADOS` | PC · según parámetros |
| `conector.obs` | conector obs estado | Screenpipe, ActivityWatch u OBS | `SORA_ACCION_GRABACION_OBS` | PC · según parámetros |
| `conector.ntfy` | conector ntfy Prueba | servicio configurado | `SORA_ACCION_NOTIFICAR_NTFY` | PC · según parámetros |
| `conector.apprise` | conector apprise Prueba | servicio configurado | `SORA_ACCION_NOTIFICAR_APPRISE` | PC · según parámetros |
| `conector.discord_archivo` | conector discord_archivo ejemplo.txt | LocalSend, Telegram o Discord | `SORA_ACCION_ARCHIVO_DISCORD` | PC · según parámetros |
| `conector.discord` | conector discord Prueba | servicio configurado | `SORA_ACCION_ENVIAR_DISCORD` | PC · según parámetros |
| `conector.presencia` | conector presencia Dibujando | servicio configurado | `SORA_ACCION_ACTIVIDAD_DISCORD` | PC · según parámetros |
| `conector.kasa` | conector kasa estado | dispositivo configurado | `SORA_ACCION_ENCHUFE_KASA` | PC · según parámetros |
| `conector.tuya` | conector tuya estado | dispositivo configurado | `SORA_ACCION_ENCHUFE_TUYA` | PC · según parámetros |
| `conector.omen` | conector omen estado | dispositivo configurado | `SORA_ACCION_TECLADO_OMEN` | PC · según parámetros |
| `conector.openrgb` | conector openrgb FF0088 | dispositivo configurado | `SORA_ACCION_COLOR_RGB` | PC · según parámetros |
| `conector.ajedrez` | conector ajedrez e4 e5 Nf3 | chess o Stockfish | `SORA_ACCION_AJEDREZ_JUGADAS_LEGALES` | PC · según parámetros |
| `conector.stockfish` | conector stockfish e4 e5 | chess o Stockfish | `SORA_ACCION_AJEDREZ_MEJOR_JUGADA` | PC · según parámetros |
| `conector.catalogo` | conector catalogo calendario | catálogo MCP | `SORA_ACCION_BUSCAR_SERVIDORES_MCP` | PC · según parámetros |

<a id="aporte"></a>
## Aporte

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `aporte.ayuda_aportes.ayuda` | Lista las funciones nuevas | sesión | `SORA_AYUDA_APORTES` | PC · sin pregunta general |
| `aporte.ayuda_aportes.leer` | Lee el último resultado | sesión | `SORA_AYUDA_APORTES` | PC · sin pregunta general |
| `aporte.juegos_jarvis.gato` | Juguemos al gato | sesión | `SORA_JUEGOS_JARVIS` | PC · sin pregunta general |
| `aporte.juegos_jarvis.numero` | Adivina el número | sesión | `SORA_JUEGOS_JARVIS` | PC · sin pregunta general |
| `aporte.juegos_jarvis.casilla` | Casilla 5 | sesión | `SORA_JUEGOS_JARVIS` | PC · sin pregunta general |
| `aporte.juegos_jarvis.intento` | Mi número es 50 | sesión | `SORA_JUEGOS_JARVIS` | PC · sin pregunta general |
| `aporte.juegos_jarvis.terminar` | Termina el gato | sesión | `SORA_JUEGOS_JARVIS` | PC · sin pregunta general |
| `aporte.consultas_publicas.wiki` | Wikipedia Linux | internet | `SORA_CONSULTAS_PUBLICAS` | PC · sin pregunta general |
| `aporte.consultas_publicas.hora` | Hora en Tokio | internet | `SORA_CONSULTAS_PUBLICAS` | PC · sin pregunta general |
| `aporte.consultas_publicas.clima` | Clima en Mérida | internet | `SORA_CONSULTAS_PUBLICAS` | PC · sin pregunta general |
| `aporte.consultas_publicas.hoy` | Clima de hoy | internet | `SORA_CONSULTAS_PUBLICAS` | PC · sin pregunta general |
| `aporte.obsidian.exportar` | Exporta pendientes a Obsidian | carpeta local | `SORA_OBSIDIAN` | PC · según parámetros |
| `aporte.filtros_lucy.filtrar` | Recomiéndame series de anime sin comedia | recomendaciones | `SORA_FILTROS_LUCY` | PC · sin pregunta general |
| `aporte.pendientes.nueva` | Agrega tarea estudiar | base local | `SORA_PENDIENTES` | PC · sin pregunta general |
| `aporte.pendientes.sub` | Agrega subtarea a 1 repasar | base local | `SORA_PENDIENTES` | PC · sin pregunta general |
| `aporte.pendientes.lista` | Lista pendientes | base local | `SORA_PENDIENTES` | PC · sin pregunta general |
| `aporte.pendientes.estado` | Completa tarea 2 | base local | `SORA_PENDIENTES` | PC · sin pregunta general |
| `aporte.pendientes.editar` | Edita tarea 1 como preparar notas | base local | `SORA_PENDIENTES` | PC · sin pregunta general |
| `aporte.pendientes.arbol` | Muestra el árbol de tareas | base local | `SORA_PENDIENTES` | PC · sin pregunta general |
| `aporte.pendientes.priorizar` | Prioriza la tarea 1 | base local | `SORA_PENDIENTES` | PC · sin pregunta general |
| `aporte.busqueda_codigo.simbolo` | Busca símbolo iniciar | proyecto | `SORA_BUSQUEDA_CODIGO` | PC · sin pregunta general |
| `aporte.noticias_tema.noticias` | Noticias sobre exploración espacial | internet | `SORA_NOTICIAS_TEMA` | PC · sin pregunta general |
| `aporte.github_publico.repos` | Repositorios de GitHub de python | GitHub | `SORA_GITHUB_PUBLICO` | PC · sin pregunta general |
| `aporte.github_publico.repo` | Info de GitHub python/cpython | GitHub | `SORA_GITHUB_PUBLICO` | PC · sin pregunta general |
| `aporte.github_publico.issues` | Issues de python/cpython | GitHub | `SORA_GITHUB_PUBLICO` | PC · sin pregunta general |
| `aporte.github_publico.prs` | PRs de python/cpython | GitHub | `SORA_GITHUB_PUBLICO` | PC · sin pregunta general |
| `aporte.github_publico.commits` | Commits de python/cpython | GitHub | `SORA_GITHUB_PUBLICO` | PC · sin pregunta general |
| `aporte.vuelos.vuelo` | Vuelos de Mérida a Lima el 2027-04-02 | sesión | `SORA_VUELOS` | PC · sin pregunta general |
| `aporte.archivos_locales.resize` | Redimensiona foto.png a 640 px | proyecto | `SORA_ARCHIVOS_LOCALES` | PC · sin pregunta general |
| `aporte.archivos_locales.compress` | Comprime imagen foto.png calidad 80 | proyecto | `SORA_ARCHIVOS_LOCALES` | PC · sin pregunta general |
| `aporte.archivos_locales.convert` | Convierte imagen foto.png a webp | proyecto | `SORA_ARCHIVOS_LOCALES` | PC · sin pregunta general |
| `aporte.archivos_locales.info` | Info de imagen foto.png | proyecto | `SORA_ARCHIVOS_LOCALES` | PC · sin pregunta general |
| `aporte.archivos_locales.zip` | Lista ZIP fotos.zip | proyecto | `SORA_ARCHIVOS_LOCALES` | PC · sin pregunta general |
| `aporte.archivos_locales.count` | Cuenta palabras de informe.md | proyecto | `SORA_ARCHIVOS_LOCALES` | PC · sin pregunta general |
| `aporte.archivos_locales.validate` | Valida JSON datos.json | proyecto | `SORA_ARCHIVOS_LOCALES` | PC · sin pregunta general |
| `aporte.archivos_locales.format` | Formatea JSON datos.json | proyecto | `SORA_ARCHIVOS_LOCALES` | PC · sin pregunta general |
| `aporte.utilidades_jarvis.morse` | Morse Sora | sesión | `SORA_UTILIDADES_JARVIS` | PC · sin pregunta general |
| `aporte.utilidades_jarvis.decodificar` | Lee Morse ... --- ... | sesión | `SORA_UTILIDADES_JARVIS` | PC · sin pregunta general |
| `aporte.utilidades_jarvis.otan` | Deletrea en OTAN Sora | sesión | `SORA_UTILIDADES_JARVIS` | PC · sin pregunta general |
| `aporte.utilidades_jarvis.invertir` | Texto al revés Hola | sesión | `SORA_UTILIDADES_JARVIS` | PC · sin pregunta general |
| `aporte.utilidades_jarvis.color` | Color #785aff | sesión | `SORA_UTILIDADES_JARVIS` | PC · sin pregunta general |
| `aporte.utilidades_jarvis.luna` | Fase lunar | sesión | `SORA_UTILIDADES_JARVIS` | PC · sin pregunta general |
| `aporte.utilidades_jarvis.descarga` | Tiempo de descarga de 2 GB a 50 Mbps | sesión | `SORA_UTILIDADES_JARVIS` | PC · sin pregunta general |
| `aporte.utilidades_jarvis.base` | 255 en hexadecimal | sesión | `SORA_UTILIDADES_JARVIS` | PC · sin pregunta general |
| `aporte.utilidades_jarvis.fecha` | Qué día fue el 12/05/2025 | sesión | `SORA_UTILIDADES_JARVIS` | PC · sin pregunta general |
| `aporte.utilidades_jarvis.bisiesto` | 2028 es bisiesto | sesión | `SORA_UTILIDADES_JARVIS` | PC · sin pregunta general |
| `aporte.investigacion.informe` | Muestra el último informe | informe previo | `SORA_INVESTIGACION` | PC · sin pregunta general |
| `aporte.investigacion.guardar_informe` | Guarda el informe en Obsidian | informe previo | `SORA_INVESTIGACION` | PC · según parámetros |
| `aporte.memoria_hermes.perfil` | Muestra mi perfil de memoria | memoria local | `SORA_MEMORIA_HERMES` | PC · sin pregunta general |
| `aporte.memoria_hermes.lote` | Guarda notas: revisar la libreta | memoria local | `SORA_MEMORIA_HERMES` | PC · sin pregunta general |
| `aporte.memoria_hermes.parche` | En mi memoria cambia "azul" por "verde" | memoria local | `SORA_MEMORIA_HERMES` | PC · según parámetros |
| `aporte.sesiones.guardar_sesion` | Guarda esta conversación como Viaje | base local | `SORA_SESIONES` | PC · sin pregunta general |
| `aporte.sesiones.lista_sesiones` | Lista conversaciones guardadas | base local | `SORA_SESIONES` | PC · sin pregunta general |
| `aporte.sesiones.buscar_sesion` | Busca en conversaciones viaje | base local | `SORA_SESIONES` | PC · sin pregunta general |
| `aporte.sesiones.ver_sesion` | Muestra conversación 1 | base local | `SORA_SESIONES` | PC · sin pregunta general |
| `aporte.sesiones.retomar_sesion` | Retoma conversación 1 | base local | `SORA_SESIONES` | PC · según parámetros |
| `aporte.sesiones.borrar_sesion` | Borra conversación 1 | base local | `SORA_SESIONES` | PC · según parámetros |
| `aporte.seguimientos.programar` | Investiga cada día a las 09:00 sobre robótica | programador | `SORA_SEGUIMIENTOS` | PC · según parámetros |
| `aporte.seguimientos.seguimientos` | Lista seguimientos | programador | `SORA_SEGUIMIENTOS` | PC · sin pregunta general |
| `aporte.seguimientos.leer_seguimiento` | Lee seguimiento 1 | programador | `SORA_SEGUIMIENTOS` | PC · sin pregunta general |
| `aporte.seguimientos.estado_seguimiento` | Pausa seguimiento 1 | programador | `SORA_SEGUIMIENTOS` | PC · sin pregunta general |
| `aporte.seguimientos.borrar_seguimiento` | Borra seguimiento 1 | programador | `SORA_SEGUIMIENTOS` | PC · según parámetros |
| `aporte.gmail_buscar.gmail_buscar` | Busca en Gmail subject:escuela | Google OAuth | `SORA_GMAIL_BUSCAR` | PC · según parámetros |
| `aporte.gmail_buscar.gmail_leer` | Muestra correo 1 de la búsqueda | Google OAuth | `SORA_GMAIL_BUSCAR` | PC · según parámetros |
| `aporte.drive.drive_lista` | Lista archivos de Drive | Google OAuth | `SORA_DRIVE` | PC · según parámetros |
| `aporte.drive.drive_busca` | Busca en Drive apuntes | Google OAuth | `SORA_DRIVE` | PC · según parámetros |
| `aporte.drive.drive_lee` | Lee el archivo 1 de Drive | Google OAuth | `SORA_DRIVE` | PC · según parámetros |
| `aporte.drive.drive_crea` | Crea documento en Drive Título con texto Hola | Google OAuth | `SORA_DRIVE` | PC · según parámetros |
| `aporte.github_issues.issue` | Crea issue en usuario/proyecto con título Revisar documentación | GitHub | `SORA_GITHUB_ISSUES` | PC · según parámetros |
| `aporte.ciencia_jarvis.asteroides` | Asteroides de hoy | internet | `SORA_CIENCIA_JARVIS` | PC · sin pregunta general |
| `aporte.ciencia_jarvis.hn` | Portada de Hacker News | internet | `SORA_CIENCIA_JARVIS` | PC · sin pregunta general |
| `aporte.tablas.stats` | Estadísticas de datos.csv | proyecto | `SORA_TABLAS` | PC · sin pregunta general |
| `aporte.tablas.tabla` | Convierte tabla datos.xlsx a JSON | proyecto | `SORA_TABLAS` | PC · sin pregunta general |
| `aporte.predicciones_lucy.prediccion` | Predice mis notas de series | recomendaciones | `SORA_PREDICCIONES_LUCY` | PC · sin pregunta general |

<a id="utilidad"></a>
## Utilidad

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `utilidad.qr` | Genera un QR para https://example.org | QR | `SORA_QR` | PC · sin pregunta general |
| `utilidad.velocidad` | Prueba de velocidad | VELOCIDAD | `SORA_VELOCIDAD` | PC · sí |
| `utilidad.proton` | ¿Funciona Portal 2 en Linux? | PROTONDB | `SORA_PROTONDB` | PC · sin pregunta general |
| `utilidad.convertir` | Convierte 5 kilómetros a metros | Unidades o divisas | `SORA_UNIDADES` o `SORA_MONEDAS` | PC · sin pregunta general |

<a id="acompanante"></a>
## Acompañante

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `acompanante.idea` | Guarda idea construir un faro | sesión local | `SORA_CUADERNO` | PC · sin pregunta general |
| `acompanante.captura` | Guarda captura como diseño del faro | sesión local | `SORA_CUADERNO` | PC · sí |
| `acompanante.buscar` | Busca mis ideas sobre faro | sesión local | `SORA_CUADERNO` | PC · sin pregunta general |
| `acompanante.calificar` | Califica Frieren con 5 estrellas | sesión local | `SORA_RECOMENDACIONES` | PC · sin pregunta general |
| `acompanante.recomendar` | Recomiéndame una película | sesión local | `SORA_RECOMENDACIONES` | PC · sin pregunta general |
| `acompanante.tiempo` | ¿Cuánto tiempo he jugado hoy? | sesión local | `SORA_TIEMPO_JUEGOS` | PC · sin pregunta general |
| `acompanante.foco` | Evita YouTube durante 25 minutos | sesión local | `SORA_CONCENTRACION` | PC · sin pregunta general |
| `acompanante.fin` | Termina la concentración | sesión local | `SORA_CONCENTRACION` | PC · sin pregunta general |

<a id="entrega"></a>
## Entrega

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `entrega.telegram` | Crea una nota prueba.txt y mándamela por Telegram | telegram | `SORA_TAREAS` | PC, Telegram · plan completo |
| `entrega.discord` | Crea una nota prueba.txt y mándala por Discord | discord | `SORA_TAREAS` | PC, Telegram · plan completo |
| `entrega.drive` | Crea una nota prueba.txt y súbela a Drive | drive | `SORA_TAREAS` · `SORA_DRIVE` | PC, Telegram · plan completo |
| `entrega.kde` | Crea una nota prueba.txt y pásala a mi teléfono | kde | `SORA_TAREAS` | PC, Telegram · plan completo |
| `entrega.gmail` | Crea una nota prueba.txt y envíala a prueba@example.org por Gmail | gmail | `SORA_TAREAS` · `SORA_CORREO` | PC, Telegram · plan completo |

<a id="gmail"></a>
## Gmail

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `gmail.mensajes` | Muestra los cinco últimos mensajes de Gmail | Google OAuth | `SORA_CORREO` | PC, Telegram · no |
| `gmail.desmarcar` | Quita la estrella al correo 1 | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.enviar` | Envía por Gmail a prueba@example.org un mensaje con asunto Prueba y texto Hola | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.papelera` | Mueve el correo 1 a la papelera | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.borrador` | Redacta un borrador en Gmail para prueba@example.org sobre el horario | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.leido` | Marca el correo 1 como leído | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.adjunto` | Descarga el primer adjunto del correo 1 | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.borradores` | Lista mis borradores de Gmail | Google OAuth | `SORA_CORREO` | PC, Telegram · no |
| `gmail.leer` | Lee el correo 1 de Gmail | Google OAuth | `SORA_CORREO` | PC, Telegram · no |
| `gmail.enviar_borrador` | Envía el borrador 1 de Gmail | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.bandeja` | Devuelve el correo 1 a la bandeja de entrada | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.archivar` | Archiva el correo 1 de Gmail | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.responder` | Responde al correo 1 con el texto Recibido | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.destacar` | Destaca el correo 1 de Gmail | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.editar_borrador` | Cambia el asunto del borrador 1 a Reunión | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.no_leido` | Marca el correo 1 como no leído | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.restaurar` | Restaura el correo 1 de la papelera | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.borrar_borrador` | Elimina el borrador 1 de Gmail | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |
| `gmail.reenviar` | Reenvía el correo 1 a prueba@example.org | Google OAuth | `SORA_CORREO` | PC, Telegram · sí |

<a id="drive"></a>
## Drive

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `drive.copiar` | Haz una copia de Ideas en Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.quitar_favorito` | Quita Ideas de destacados en Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.carpeta` | Crea la carpeta Taller en Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.renombrar` | Renombra la nota Prueba de Drive como Ideas | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.mover` | Mueve Ideas a Taller en Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.documento` | Crea un documento en Drive llamado Ideas con texto Hola | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.papelera_drive` | Lista la papelera de Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · no |
| `drive.contenido` | Lee el contenido de Ideas en Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · no |
| `drive.subir` | Sube ejemplo.txt a Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.enlace` | Dame el enlace de Ideas en Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · no |
| `drive.abrir_carpeta` | Abre la carpeta Taller de Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · no |
| `drive.borrar` | Envía Ideas a la papelera de Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.buscar` | Busca en Drive apuntes | Google OAuth | `SORA_DRIVE` | PC, Telegram · PC sí, Telegram no |
| `drive.favorito` | Marca Ideas como favorito de Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.carpetas` | Lista mis carpetas de Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · no |
| `drive.compartir` | Comparte Ideas en Drive con prueba@example.org solo para lectura | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.eliminar_definitivo` | Elimina definitivamente la copia de prueba de la papelera de Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.descargar` | Descarga el archivo 1 de Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |
| `drive.recuperar` | Recupera Ideas de la papelera de Drive | Google OAuth | `SORA_DRIVE` | PC, Telegram · sí |

<a id="discord"></a>
## Discord

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `discord.estado` | Estado de Discord | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · no |
| `discord.canales` | En Discord, lista los canales | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · no |
| `discord.roles` | En Discord, lista los roles | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · no |
| `discord.crear_canal` | En Discord, crea un canal de texto llamado pruebas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.crear_voz` | En Discord, crea un canal de voz llamado Taller | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.crear_categoria` | En Discord, crea una categoría llamada Grupo | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.renombrar_canal` | En Discord, renombra el canal pruebas a notas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.mover_canal` | En Discord, mueve el canal notas a la categoría Grupo | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.tema` | En Discord, cambia el tema de notas a Ideas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.lento` | En Discord, activa el modo lento de 10 segundos en notas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.borrar_canal` | En Discord, elimina el canal pruebas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.publicar` | En Discord, publica Hola en notas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.fijar` | En Discord, fija el mensaje ID en notas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.desfijar` | En Discord, desfija el mensaje ID en notas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.borrar_mensaje` | En Discord, borra el mensaje ID de notas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.editar_mensaje` | En Discord, cambia el mensaje ID de Sora en notas a Bienvenidos | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.crear_rol` | En Discord, crea el rol Artistas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.renombrar_rol` | En Discord, renombra Artistas a Ilustradores | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.color_rol` | En Discord, cambia el color de Artistas a #785aff | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.borrar_rol` | En Discord, elimina el rol de prueba Artistas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.asignar` | En Discord, asigna el rol Artistas a @Usuario | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.quitar` | En Discord, quita el rol Artistas a @Usuario | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.silenciar` | En Discord, aísla a @Usuario durante un minuto | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.habilitar` | En Discord, quita el aislamiento de @Usuario | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.apodo` | En Discord, cambia el apodo de @Usuario a Azul | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.expulsar` | En Discord, expulsa a @Usuario | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.banear` | En Discord, veta a @Usuario | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.desbanear` | En Discord, retira el veto al usuario ID | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.bloquear` | En Discord, bloquea la escritura en notas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.desbloquear` | En Discord, restablece la escritura heredada en notas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.permiso_rol` | En Discord, permite send_messages al rol Artistas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.permiso_canal` | En Discord, permite send_messages al rol Artistas en notas | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.mover_voz` | En Discord, mueve a @Usuario al canal de voz Taller | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.desconectar` | En Discord, desconecta a @Usuario del canal de voz | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.mutear_voz` | En Discord, silencia el micrófono de @Usuario en el servidor | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.activar_voz` | En Discord, reactiva el micrófono de @Usuario en el servidor | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |
| `discord.nombre_servidor` | En Discord, renombra el servidor a Taller de prueba | bot de Discord | permisos del bot y administrador autorizado en Discord | PC, Telegram, Discord · sí |

<a id="agente"></a>
## Agente

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `agente.atlas` | Delega a Atlas revisar el estado del equipo y la hora | IA | `SORA_TAREAS` · `SORA_AGENTE_ATLAS` | PC · plan y cada paso |
| `agente.investigar` | Investiga a fondo energía solar | IA y web | `SORA_TAREAS` · `SORA_INVESTIGACION` | PC · según modalidad |

<a id="auto"></a>
## Auto

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `auto.seguimiento` | Investiga cada día a las 09:00 sobre robótica | IA y web | `SORA_SEGUIMIENTOS` · `SORA_AGENTE_ATLAS` · `SORA_INVESTIGACION` · `SORA_TAREAS` | programador · al programar |
| `auto.resumen` | Activa Resumen al iniciar y vuelve a abrir Sora | fuentes configuradas | `SORA_RESUMEN` · `SORA_RESUMEN_INICIO` | inicio · preferencia |
| `auto.correo` | Desde un remitente permitido escribe «Sora, ¿qué hora es?» | Gmail | `SORA_CORREO` · `SORA_CORREO_AUTOMATICO` · `SORA_CORREO_PERMITIDOS` | correo · según remitente |

<a id="directa"></a>
## Directa

| Operación | Ejemplo | Requiere | Controles | Canal y confirmación |
|---|---|---|---|---|
| `directa.cuenta` | Muestra mis borradores de Gmail | Google | acceso OAuth | PC, Telegram · según operación |
| `directa.obs` | ¿Está grabando OBS? | OBS | conexión OBS | PC, Telegram · según operación |
| `directa.discord` | Estado de Discord | Discord | permisos del bot y usuario | PC, Telegram, Discord · según operación |
| `directa.vista` | /verpc | Telegram | sesión vinculada · `SORA_ESCRITORIO` · `SORA_MODULO_VISION` | Telegram · según operación |
| `directa.estilo` | Sin bromas | perfil | orden local | PC · sin pregunta general |
