# Inventario de permisos de Sora

Cada ID representa una acción o una vía de entrada. PC incluye texto y voz locales. Las reglas locales y el modelo usan el mismo ID cuando llaman a la misma acción. Atlas solo puede proponer el subconjunto delegable.

Los requisitos indican qué se necesita. Los interruptores indican la elección del usuario. La autorización se comprueba al ejecutar y puede depender de parámetros, identidad, cuenta y destino. Esta tabla describe el alcance posible. No acredita que una integración esté configurada ni autoriza operaciones.

Las acciones de un plan pueden pedir confirmaciones adicionales. La columna de confirmación recoge la pregunta general del registro y la política de Telegram. Algunos módulos tienen comprobaciones internas. La lista de herramientas MCP y las habilidades creadas por el usuario se resuelven localmente. El inventario público no contiene sus nombres, rutas ni argumentos.

Si cambias un permiso mientras una acción espera confirmación, tendrás que pedirla de nuevo aunque hayas vuelto a activar ese permiso. Esto se aplica a los controles comprobados en la sesión actual. Las operaciones que ya comenzaron pueden terminar. Consulta [tareas y límites](tareas.md).

ID | Categoría | Requisitos | Datos | Efectos posibles | Canales | Controles | Confirmación
--- | --- | --- | --- | --- | --- | --- | ---
`abrir_app` | apps | sesión local | programas | inicia o termina procesos | PC, Telegram, Atlas | MODULO_APPS, ACCION_ABRIR_APP | sin pregunta general · Telegram sí
`abrir_pagina_web` | web | navegador | consulta o URL | abre sitio externo | PC, Telegram | MODULO_WEB, ACCION_ABRIR_PAGINA_WEB | sin pregunta general · Telegram sí
`acompanante` | acompanante | almacenamiento local | cuaderno, pantalla y actividad | consulta, captura o guarda | PC | sin interruptor general | según parámetros
`acompanante.buscar` | acompañante | sesión local | cuaderno o actividad | buscar | PC | CUADERNO | sin pregunta general
`acompanante.calificar` | acompañante | sesión local | cuaderno o actividad | calificar | PC | RECOMENDACIONES | sin pregunta general
`acompanante.captura` | acompañante | sesión local | cuaderno o actividad | captura | PC | CUADERNO | sí
`acompanante.fin` | acompañante | sesión local | cuaderno o actividad | fin | PC | CONCENTRACION | sin pregunta general
`acompanante.foco` | acompañante | sesión local | cuaderno o actividad | foco | PC | CONCENTRACION | sin pregunta general
`acompanante.idea` | acompañante | sesión local | cuaderno o actividad | idea | PC | CUADERNO | sin pregunta general
`acompanante.recomendar` | acompañante | sesión local | cuaderno o actividad | recomendar | PC | RECOMENDACIONES | sin pregunta general
`acompanante.tiempo` | acompañante | sesión local | cuaderno o actividad | tiempo | PC | TIEMPO_JUEGOS | sin pregunta general
`actividad_discord` | conectores | servicio configurado | mensaje o presencia | publica información | PC, Telegram | ACCION_ACTIVIDAD_DISCORD | según parámetros · Telegram sí
`agente.atlas` | agentes | IA | objetivo | propone pasos | PC | TAREAS, AGENTE_ATLAS | plan y cada paso
`agente.investigar` | agentes | IA y web | tema | consulta y genera informe | PC | TAREAS, INVESTIGACION | según modalidad
`ajedrez_jugadas_legales` | conectores | chess o Stockfish | posición | analiza jugadas | PC, Telegram | ACCION_AJEDREZ_JUGADAS_LEGALES | según parámetros · Telegram sí
`ajedrez_mejor_jugada` | conectores | chess o Stockfish | posición | analiza jugadas | PC, Telegram | ACCION_AJEDREZ_MEJOR_JUGADA | según parámetros · Telegram sí
`alarma_cancelar` | tiempo | reloj local | horarios y etiquetas | programa o cancela avisos o apagado | PC, Telegram | sin interruptor general | sin pregunta general · Telegram sí
`alarma_crear` | tiempo | reloj local | horarios y etiquetas | programa o cancela avisos o apagado | PC, Telegram, Atlas | sin interruptor general | sin pregunta general · Telegram sí
`alarma_estado` | tiempo | reloj local | avisos | consulta | PC, Telegram, Atlas | sin interruptor general | sin pregunta general · Telegram no
`apagar_equipo` | sistema | sesión local | sesión | interrumpe la sesión | PC, Telegram | MODULO_SISTEMA, ACCION_APAGAR_EQUIPO | sí · Telegram sí
`aporte` | aporte | según operación | consulta, cuenta o proyecto | ver operaciones de aportes | PC | sin interruptor general | según parámetros
`aporte.archivos_locales.compress` | aportes | proyecto | imagen, texto, JSON o ZIP | analiza o crea copias | PC | ARCHIVOS_LOCALES | sin pregunta general
`aporte.archivos_locales.convert` | aportes | proyecto | imagen, texto, JSON o ZIP | analiza o crea copias | PC | ARCHIVOS_LOCALES | sin pregunta general
`aporte.archivos_locales.count` | aportes | proyecto | imagen, texto, JSON o ZIP | analiza o crea copias | PC | ARCHIVOS_LOCALES | sin pregunta general
`aporte.archivos_locales.format` | aportes | proyecto | imagen, texto, JSON o ZIP | analiza o crea copias | PC | ARCHIVOS_LOCALES | sin pregunta general
`aporte.archivos_locales.info` | aportes | proyecto | imagen, texto, JSON o ZIP | analiza o crea copias | PC | ARCHIVOS_LOCALES | sin pregunta general
`aporte.archivos_locales.resize` | aportes | proyecto | imagen, texto, JSON o ZIP | analiza o crea copias | PC | ARCHIVOS_LOCALES | sin pregunta general
`aporte.archivos_locales.validate` | aportes | proyecto | imagen, texto, JSON o ZIP | analiza o crea copias | PC | ARCHIVOS_LOCALES | sin pregunta general
`aporte.archivos_locales.zip` | aportes | proyecto | imagen, texto, JSON o ZIP | analiza o crea copias | PC | ARCHIVOS_LOCALES | sin pregunta general
`aporte.ayuda_aportes.ayuda` | aportes | sesión | catálogo o respuesta | muestra o lee el resultado | PC | AYUDA_APORTES | sin pregunta general
`aporte.ayuda_aportes.leer` | aportes | sesión | catálogo o respuesta | muestra o lee el resultado | PC | AYUDA_APORTES | sin pregunta general
`aporte.busqueda_codigo.simbolo` | aportes | proyecto | archivos de código | busca símbolos | PC | BUSQUEDA_CODIGO | sin pregunta general
`aporte.ciencia_jarvis.asteroides` | aportes | internet | consulta | consulta fuentes externas | PC | CIENCIA_JARVIS | sin pregunta general
`aporte.ciencia_jarvis.hn` | aportes | internet | consulta | consulta fuentes externas | PC | CIENCIA_JARVIS | sin pregunta general
`aporte.consultas_publicas.clima` | aportes | internet | consulta o ciudad | consulta servicio público | PC | CONSULTAS_PUBLICAS | sin pregunta general
`aporte.consultas_publicas.hora` | aportes | internet | consulta o ciudad | consulta servicio público | PC | CONSULTAS_PUBLICAS | sin pregunta general
`aporte.consultas_publicas.hoy` | aportes | internet | consulta o ciudad | consulta servicio público | PC | CONSULTAS_PUBLICAS | sin pregunta general
`aporte.consultas_publicas.wiki` | aportes | internet | consulta o ciudad | consulta servicio público | PC | CONSULTAS_PUBLICAS | sin pregunta general
`aporte.drive.drive_busca` | aportes | Google OAuth | documentos | consulta o crea documentos | PC | DRIVE | según parámetros
`aporte.drive.drive_crea` | aportes | Google OAuth | documentos | consulta o crea documentos | PC | DRIVE | según parámetros
`aporte.drive.drive_lee` | aportes | Google OAuth | documentos | consulta o crea documentos | PC | DRIVE | según parámetros
`aporte.drive.drive_lista` | aportes | Google OAuth | documentos | consulta o crea documentos | PC | DRIVE | según parámetros
`aporte.filtros_lucy.filtrar` | aportes | recomendaciones | preferencias | filtra sugerencias | PC | FILTROS_LUCY | sin pregunta general
`aporte.github_issues.issue` | aportes | GitHub | repositorio y contenido | publica incidencia | PC | GITHUB_ISSUES | según parámetros
`aporte.github_publico.commits` | aportes | GitHub | usuario o repositorio | consulta datos públicos | PC | GITHUB_PUBLICO | sin pregunta general
`aporte.github_publico.issues` | aportes | GitHub | usuario o repositorio | consulta datos públicos | PC | GITHUB_PUBLICO | sin pregunta general
`aporte.github_publico.prs` | aportes | GitHub | usuario o repositorio | consulta datos públicos | PC | GITHUB_PUBLICO | sin pregunta general
`aporte.github_publico.repo` | aportes | GitHub | usuario o repositorio | consulta datos públicos | PC | GITHUB_PUBLICO | sin pregunta general
`aporte.github_publico.repos` | aportes | GitHub | usuario o repositorio | consulta datos públicos | PC | GITHUB_PUBLICO | sin pregunta general
`aporte.gmail_buscar.gmail_buscar` | aportes | Google OAuth | mensajes | busca o lee correo | PC | GMAIL_BUSCAR | según parámetros
`aporte.gmail_buscar.gmail_leer` | aportes | Google OAuth | mensajes | busca o lee correo | PC | GMAIL_BUSCAR | según parámetros
`aporte.investigacion.guardar_informe` | aportes | informe previo | último informe | muestra o guarda copia | PC | INVESTIGACION | según parámetros
`aporte.investigacion.informe` | aportes | informe previo | último informe | muestra o guarda copia | PC | INVESTIGACION | sin pregunta general
`aporte.juegos_jarvis.casilla` | aportes | sesión | jugadas | actualiza partida | PC | JUEGOS_JARVIS | sin pregunta general
`aporte.juegos_jarvis.gato` | aportes | sesión | jugadas | actualiza partida | PC | JUEGOS_JARVIS | sin pregunta general
`aporte.juegos_jarvis.intento` | aportes | sesión | jugadas | actualiza partida | PC | JUEGOS_JARVIS | sin pregunta general
`aporte.juegos_jarvis.numero` | aportes | sesión | jugadas | actualiza partida | PC | JUEGOS_JARVIS | sin pregunta general
`aporte.juegos_jarvis.terminar` | aportes | sesión | jugadas | actualiza partida | PC | JUEGOS_JARVIS | sin pregunta general
`aporte.memoria_hermes.lote` | aportes | memoria local | perfil | consulta o actualiza recuerdos | PC | MEMORIA_HERMES | sin pregunta general
`aporte.memoria_hermes.parche` | aportes | memoria local | perfil | consulta o actualiza recuerdos | PC | MEMORIA_HERMES | según parámetros
`aporte.memoria_hermes.perfil` | aportes | memoria local | perfil | consulta o actualiza recuerdos | PC | MEMORIA_HERMES | sin pregunta general
`aporte.noticias_tema.noticias` | aportes | internet | tema | consulta noticias | PC | NOTICIAS_TEMA | sin pregunta general
`aporte.obsidian.exportar` | aportes | carpeta local | ideas o pendientes | exporta texto | PC | OBSIDIAN | según parámetros
`aporte.pendientes.arbol` | aportes | base local | lista de tareas | consulta o edita tareas | PC | PENDIENTES | sin pregunta general
`aporte.pendientes.editar` | aportes | base local | lista de tareas | consulta o edita tareas | PC | PENDIENTES | sin pregunta general
`aporte.pendientes.estado` | aportes | base local | lista de tareas | consulta o edita tareas | PC | PENDIENTES | sin pregunta general
`aporte.pendientes.lista` | aportes | base local | lista de tareas | consulta o edita tareas | PC | PENDIENTES | sin pregunta general
`aporte.pendientes.nueva` | aportes | base local | lista de tareas | consulta o edita tareas | PC | PENDIENTES | sin pregunta general
`aporte.pendientes.priorizar` | aportes | base local | lista de tareas | consulta o edita tareas | PC | PENDIENTES | sin pregunta general
`aporte.pendientes.sub` | aportes | base local | lista de tareas | consulta o edita tareas | PC | PENDIENTES | sin pregunta general
`aporte.predicciones_lucy.prediccion` | aportes | recomendaciones | valoraciones | estima preferencias | PC | PREDICCIONES_LUCY | sin pregunta general
`aporte.seguimientos.borrar_seguimiento` | aportes | programador | temas e informes | consulta o cambia tareas periódicas | PC | SEGUIMIENTOS | según parámetros
`aporte.seguimientos.estado_seguimiento` | aportes | programador | temas e informes | consulta o cambia tareas periódicas | PC | SEGUIMIENTOS | sin pregunta general
`aporte.seguimientos.leer_seguimiento` | aportes | programador | temas e informes | consulta o cambia tareas periódicas | PC | SEGUIMIENTOS | sin pregunta general
`aporte.seguimientos.programar` | aportes | programador | temas e informes | consulta o cambia tareas periódicas | PC | SEGUIMIENTOS | según parámetros
`aporte.seguimientos.seguimientos` | aportes | programador | temas e informes | consulta o cambia tareas periódicas | PC | SEGUIMIENTOS | sin pregunta general
`aporte.sesiones.borrar_sesion` | aportes | base local | conversaciones | guarda, recupera o borra sesiones | PC | SESIONES | según parámetros
`aporte.sesiones.buscar_sesion` | aportes | base local | conversaciones | guarda, recupera o borra sesiones | PC | SESIONES | sin pregunta general
`aporte.sesiones.guardar_sesion` | aportes | base local | conversaciones | guarda, recupera o borra sesiones | PC | SESIONES | sin pregunta general
`aporte.sesiones.lista_sesiones` | aportes | base local | conversaciones | guarda, recupera o borra sesiones | PC | SESIONES | sin pregunta general
`aporte.sesiones.retomar_sesion` | aportes | base local | conversaciones | guarda, recupera o borra sesiones | PC | SESIONES | según parámetros
`aporte.sesiones.ver_sesion` | aportes | base local | conversaciones | guarda, recupera o borra sesiones | PC | SESIONES | sin pregunta general
`aporte.tablas.stats` | aportes | proyecto | CSV o Excel | analiza datos | PC | TABLAS | sin pregunta general
`aporte.tablas.tabla` | aportes | proyecto | CSV o Excel | analiza datos | PC | TABLAS | sin pregunta general
`aporte.utilidades_jarvis.base` | aportes | sesión | valores o texto | calcula o transforma | PC | UTILIDADES_JARVIS | sin pregunta general
`aporte.utilidades_jarvis.bisiesto` | aportes | sesión | valores o texto | calcula o transforma | PC | UTILIDADES_JARVIS | sin pregunta general
`aporte.utilidades_jarvis.color` | aportes | sesión | valores o texto | calcula o transforma | PC | UTILIDADES_JARVIS | sin pregunta general
`aporte.utilidades_jarvis.decodificar` | aportes | sesión | valores o texto | calcula o transforma | PC | UTILIDADES_JARVIS | sin pregunta general
`aporte.utilidades_jarvis.descarga` | aportes | sesión | valores o texto | calcula o transforma | PC | UTILIDADES_JARVIS | sin pregunta general
`aporte.utilidades_jarvis.fecha` | aportes | sesión | valores o texto | calcula o transforma | PC | UTILIDADES_JARVIS | sin pregunta general
`aporte.utilidades_jarvis.invertir` | aportes | sesión | valores o texto | calcula o transforma | PC | UTILIDADES_JARVIS | sin pregunta general
`aporte.utilidades_jarvis.luna` | aportes | sesión | valores o texto | calcula o transforma | PC | UTILIDADES_JARVIS | sin pregunta general
`aporte.utilidades_jarvis.morse` | aportes | sesión | valores o texto | calcula o transforma | PC | UTILIDADES_JARVIS | sin pregunta general
`aporte.utilidades_jarvis.otan` | aportes | sesión | valores o texto | calcula o transforma | PC | UTILIDADES_JARVIS | sin pregunta general
`aporte.vuelos.vuelo` | aportes | sesión | itinerario | genera enlace de búsqueda | PC | VUELOS | sin pregunta general
`apps_instaladas` | apps | sistema local | equipo, aplicaciones o procesos | consulta | PC, Telegram, Atlas | MODULO_APPS, ACCION_APPS_INSTALADAS | sin pregunta general · Telegram sí
`aprendida_activar` | aprendizaje | base local | habilidades guardadas | elimina o cambia estado | PC | ACCION_APRENDIDA_ACTIVAR, HABILIDADES_APRENDIDAS | según parámetros
`aprendida_borrar` | aprendizaje | base local | habilidades guardadas | elimina o cambia estado | PC | HABILIDADES_APRENDIDAS | según parámetros
`aprendida_desactivar` | aprendizaje | base local | habilidades guardadas | elimina o cambia estado | PC | HABILIDADES_APRENDIDAS | sin pregunta general
`aprendida_proponer` | aprendizaje | intérprete | entrada y código | propone, prueba o ejecuta | PC | ACCION_APRENDIDA_PROPONER, HABILIDADES_APRENDIDAS | sin pregunta general
`aprendida_usar` | aprendizaje | intérprete | entrada y código | propone, prueba o ejecuta | PC | ACCION_APRENDIDA_USAR, HABILIDADES_APRENDIDAS | según parámetros
`aprendidas_listar` | aprendizaje | base local | habilidades guardadas | consulta | PC | HABILIDADES_APRENDIDAS | sin pregunta general
`archivo_discord` | conectores | LocalSend, Telegram o Discord | archivo | envía a otro dispositivo o canal | PC | ACCION_ARCHIVO_DISCORD | según parámetros
`auto.correo` | automatización | Gmail | mensajes | procesa correo autorizado | correo | CORREO, CORREO_AUTOMATICO, CORREO_PERMITIDOS | según remitente
`auto.resumen` | automatización | fuentes configuradas | agenda | presenta resumen | inicio | RESUMEN, RESUMEN_INICIO | preferencia
`auto.seguimiento` | automatización | IA y web | tema guardado | consulta y guarda informe | programador | SEGUIMIENTOS, AGENTE_ATLAS, INVESTIGACION, TAREAS | al programar
`blender` | mcp | Blender y MCP | escena, vista o archivo | consulta, modifica, guarda, exporta o envía vista a Gemini | PC | ACCION_BLENDER, MCP, BLENDER | según parámetros
`bloquear_pantalla` | sistema | sesión local | sesión | interrumpe la sesión | PC, Telegram | MODULO_SISTEMA, ACCION_BLOQUEAR_PANTALLA | sin pregunta general · Telegram sí
`brillo` | sistema | controladores del sistema, brightnessctl | estado del dispositivo | cambia ajustes | PC, Telegram, Atlas | MODULO_SISTEMA, ACCION_BRILLO | sin pregunta general · Telegram sí
`buscar_duplicados` | conectores | Czkawka | carpetas | analiza archivos | PC | ACCION_BUSCAR_DUPLICADOS | según parámetros
`buscar_en_historial_pantalla` | conectores | Screenpipe o ActivityWatch | historial de actividad | consulta | PC, Telegram | ACCION_BUSCAR_EN_HISTORIAL_PANTALLA | según parámetros · Telegram sí
`buscar_en_web` | web | navegador | consulta o URL | abre sitio externo | PC, Telegram | MODULO_WEB, ACCION_BUSCAR_EN_WEB | sin pregunta general · Telegram sí
`buscar_servidores_mcp` | conectores | catálogo MCP | consulta | busca servidores | PC, Telegram | ACCION_BUSCAR_SERVIDORES_MCP | según parámetros · Telegram sí
`calendario_borrar` | calendario | Google Calendar | eventos | crea o elimina eventos | PC, Telegram | MODULO_CALENDARIO, ACCION_CALENDARIO_BORRAR | sin pregunta general · Telegram sí
`calendario_consultar` | calendario | Google Calendar | agenda | consulta | PC, Telegram, Atlas | MODULO_CALENDARIO, ACCION_CALENDARIO_CONSULTAR | sin pregunta general · Telegram sí
`calendario_crear` | calendario | Google Calendar | eventos | crea o elimina eventos | PC, Telegram, Atlas | MODULO_CALENDARIO, ACCION_CALENDARIO_CREAR | sin pregunta general · Telegram sí
`cancelar_apagado` | tiempo | reloj local | horarios y etiquetas | programa o cancela avisos o apagado | PC, Telegram | sin interruptor general | sin pregunta general · Telegram sí
`captura_pantalla` | vision | sesión gráfica, grim | pantalla | guarda captura o la envía por Telegram | PC, Telegram | MODULO_VISION, ACCION_CAPTURA_PANTALLA | sí · Telegram sí
`carpeta_abrir` | proyectos | sistema de archivos | rutas | cambia proyecto o abre carpeta | PC | MODULO_PROYECTOS, ACCION_CARPETA_ABRIR | sin pregunta general
`cerrar_app` | apps | sesión local | programas | inicia o termina procesos | PC, Telegram | MODULO_APPS, ACCION_CERRAR_APP | sin pregunta general · Telegram sí
`cerrar_todo` | apps | sesión local | programas | inicia o termina procesos | PC | MODULO_APPS, ACCION_CERRAR_TODO | sí
`chatgpt_releer` | ia_web | navegador y sesión | preguntas y respuestas | interactúa con proveedor externo | PC | MODULO_IA_WEB, ACCION_CHATGPT_RELEER | sin pregunta general
`chatgpt_sesion` | ia_web | navegador y sesión | preguntas y respuestas | interactúa con proveedor externo | PC | MODULO_IA_WEB, ACCION_CHATGPT_SESION | sin pregunta general
`codigo_arreglar` | codigo | proveedor de IA | código o imagen | consulta IA y modifica archivos | PC | MODULO_CODIGO, ACCION_CODIGO_ARREGLAR, MODULO_EJECUCION | según parámetros
`codigo_arreglar_visual` | codigo | proveedor de IA | código o imagen | consulta IA y modifica archivos | PC | MODULO_CODIGO, ACCION_CODIGO_ARREGLAR_VISUAL, MODULO_VISION | sí
`codigo_deshacer` | codigo | almacenamiento | archivos | crea o restaura contenido | PC | MODULO_CODIGO, ACCION_CODIGO_DESHACER | sin pregunta general
`codigo_ejecutar` | ejecucion | intérprete | proyecto y argumentos | ejecuta código sin instalar paquetes | PC | MODULO_EJECUCION, ACCION_CODIGO_EJECUTAR | según parámetros
`codigo_escribir` | codigo | proveedor de IA | código o imagen | consulta IA y modifica archivos | PC | MODULO_CODIGO, ACCION_CODIGO_ESCRIBIR | según parámetros
`codigo_explicar` | codigo | visor o proveedor de IA | archivo | muestra o analiza | PC | MODULO_CODIGO, ACCION_CODIGO_EXPLICAR | sin pregunta general
`codigo_modificar` | codigo | proveedor de IA | código o imagen | consulta IA y modifica archivos | PC | MODULO_CODIGO, ACCION_CODIGO_MODIFICAR | sí
`color_rgb` | conectores | dispositivo configurado | estado del equipo | consulta o controla hardware | PC, Telegram | ACCION_COLOR_RGB | según parámetros · Telegram sí
`compartir_archivo_local` | conectores | LocalSend, Telegram o Discord | archivo | envía a otro dispositivo o canal | PC, Telegram | ACCION_COMPARTIR_ARCHIVO_LOCAL | según parámetros · Telegram sí
`conector` | conector | según servicio | argumentos del conector | ver servicios vinculados | PC | sin interruptor general | según parámetros
`conector.activitywatch` | conectores | Screenpipe o ActivityWatch | historial de actividad | consulta | PC | ACCION_VENTANAS_RECIENTES | según parámetros
`conector.ajedrez` | conectores | chess o Stockfish | posición | analiza jugadas | PC | ACCION_AJEDREZ_JUGADAS_LEGALES | según parámetros
`conector.apprise` | conectores | servicio configurado | mensaje o presencia | publica información | PC | ACCION_NOTIFICAR_APPRISE | según parámetros
`conector.argos` | conectores | motor de voz, OCR o traducción | archivo o texto | procesa contenido | PC | ACCION_TRADUCIR_LOCAL | según parámetros
`conector.catalogo` | conectores | catálogo MCP | consulta | busca servidores | PC | ACCION_BUSCAR_SERVIDORES_MCP | según parámetros
`conector.czkawka` | conectores | Czkawka | carpetas | analiza archivos | PC | ACCION_BUSCAR_DUPLICADOS | según parámetros
`conector.discord` | conectores | servicio configurado | mensaje o presencia | publica información | PC | ACCION_ENVIAR_DISCORD | según parámetros
`conector.discord_archivo` | conectores | LocalSend, Telegram o Discord | archivo | envía a otro dispositivo o canal | PC | ACCION_ARCHIVO_DISCORD | según parámetros
`conector.estado_historial` | conectores | Screenpipe o ActivityWatch | historial de actividad | consulta | PC | ACCION_ESTADO_HISTORIAL | según parámetros
`conector.kasa` | conectores | dispositivo configurado | estado del equipo | consulta o controla hardware | PC | ACCION_ENCHUFE_KASA | según parámetros
`conector.kde` | conectores | KDE Connect | dispositivo o archivos | consulta, controla o transfiere | PC | ACCION_TELEFONO_VINCULADO | según parámetros
`conector.localsend` | conectores | LocalSend, Telegram o Discord | archivo | envía a otro dispositivo o canal | PC | ACCION_COMPARTIR_ARCHIVO_LOCAL | según parámetros
`conector.manga` | conectores | motor de voz, OCR o traducción | archivo o texto | procesa contenido | PC | ACCION_LEER_MANGA | según parámetros
`conector.ntfy` | conectores | servicio configurado | mensaje o presencia | publica información | PC | ACCION_NOTIFICAR_NTFY | según parámetros
`conector.obs` | conectores | Screenpipe, ActivityWatch u OBS | pantalla o ventanas | consulta o controla grabación | PC | ACCION_GRABACION_OBS | según parámetros
`conector.omen` | conectores | dispositivo configurado | estado del equipo | consulta o controla hardware | PC | ACCION_TECLADO_OMEN | según parámetros
`conector.openrgb` | conectores | dispositivo configurado | estado del equipo | consulta o controla hardware | PC | ACCION_COLOR_RGB | según parámetros
`conector.presencia` | conectores | servicio configurado | mensaje o presencia | publica información | PC | ACCION_ACTIVIDAD_DISCORD | según parámetros
`conector.registro_pantalla` | conectores | Screenpipe, ActivityWatch u OBS | pantalla o ventanas | consulta o controla grabación | PC | ACCION_REGISTRO_PANTALLA | según parámetros
`conector.registro_ventanas` | conectores | Screenpipe, ActivityWatch u OBS | pantalla o ventanas | consulta o controla grabación | PC | ACCION_REGISTRO_VENTANAS | según parámetros
`conector.screenpipe` | conectores | Screenpipe o ActivityWatch | historial de actividad | consulta | PC | ACCION_BUSCAR_EN_HISTORIAL_PANTALLA | según parámetros
`conector.stockfish` | conectores | chess o Stockfish | posición | analiza jugadas | PC | ACCION_AJEDREZ_MEJOR_JUGADA | según parámetros
`conector.tesseract` | conectores | motor de voz, OCR o traducción | archivo o texto | procesa contenido | PC | ACCION_EXTRAER_TEXTO_IMAGEN | según parámetros
`conector.tiempo_actividad` | conectores | Screenpipe o ActivityWatch | historial de actividad | consulta | PC | ACCION_TIEMPO_POR_APLICACION | según parámetros
`conector.tuya` | conectores | dispositivo configurado | estado del equipo | consulta o controla hardware | PC | ACCION_ENCHUFE_TUYA | según parámetros
`conector.whisper` | conectores | motor de voz, OCR o traducción | archivo o texto | procesa contenido | PC | ACCION_TRANSCRIBIR_AUDIO | según parámetros
`consultar_chatgpt` | ia_web | navegador y sesión | preguntas y respuestas | interactúa con proveedor externo | PC | MODULO_IA_WEB, ACCION_CONSULTAR_CHATGPT | sin pregunta general
`convertir_paginas` | creativo | motor según formato | archivos o petición | crea archivos y puede consultar IA | PC | MODULO_CREATIVO, ACCION_CONVERTIR_PAGINAS | sin pregunta general
`corregir_recuerdo` | memoria | almacenamiento local | recuerdos | escribe o elimina memoria | PC, Telegram | ACCION_CORREGIR_RECUERDO, MEMORIA | sin pregunta general · Telegram sí
`correo_abrir` | productividad | navegador | consulta o URL | abre sitio externo | PC | MODULO_PRODUCTIVIDAD, ACCION_CORREO_ABRIR | sin pregunta general
`correo_borrador` | productividad | almacenamiento | destinatario y texto | crea borrador local | PC | MODULO_PRODUCTIVIDAD, ACCION_CORREO_BORRADOR | sin pregunta general
`correo_leer` | productividad | correo configurado | mensajes | consulta o resume | PC | MODULO_PRODUCTIVIDAD, ACCION_CORREO_LEER | sin pregunta general
`correo_resumen` | productividad | correo configurado | mensajes | consulta o resume | PC | MODULO_PRODUCTIVIDAD, ACCION_CORREO_RESUMEN | sin pregunta general
`crear_archivo` | proyectos | almacenamiento | archivos | crea o restaura contenido | PC | MODULO_PROYECTOS, ACCION_CREAR_ARCHIVO | sí
`crear_carpeta` | proyectos | almacenamiento | archivos | crea o restaura contenido | PC, Atlas | MODULO_PROYECTOS, ACCION_CREAR_CARPETA | sí
`creativo_diagnostico` | creativo | sistema local | equipo, aplicaciones o procesos | consulta | PC, Telegram, Atlas | MODULO_CREATIVO, ACCION_CREATIVO_DIAGNOSTICO | sin pregunta general · Telegram sí
`dependencia_instalar` | ejecucion | gestor de paquetes | paquetes y entorno | modifica software | PC | MODULO_EJECUCION, ACCION_DEPENDENCIA_INSTALAR | según parámetros
`describir_pantalla` | vision | Gemini, grim, PIL | pantalla | envía imagen al proveedor | PC | MODULO_VISION, ACCION_DESCRIBIR_PANTALLA | sí
`dias_hasta` | calendario | reloj local | fecha y hora | consulta | PC, Telegram, Atlas | MODULO_CALENDARIO, ACCION_DIAS_HASTA | sin pregunta general · Telegram no
`directa.cuenta` | cuentas | Google | mensajes y archivos | consulta, modifica o comparte | PC, Telegram | acceso OAuth | según operación
`directa.discord` | administración | Discord | canales y usuarios | administra servidor | PC, Telegram, Discord | permisos del bot y usuario | según operación
`directa.estilo` | identidad | perfil | preferencias | cambia trato o estilo | PC | orden local | sin pregunta general
`directa.obs` | grabación | OBS | pantalla | consulta o graba | PC, Telegram | conexión OBS | según operación
`directa.vista` | escritorio | Telegram | pantalla y controles | transmite o interactúa | Telegram | sesión vinculada, ESCRITORIO, MODULO_VISION | según operación
`discord.activar_voz` | administración | bot de Discord | miembros, mensajes o canales | permitir micrófono en servidor (usuario ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.apodo` | administración | bot de Discord | miembros, mensajes o canales | cambiar apodo (usuario ID, nombre) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.asignar` | administración | bot de Discord | miembros, mensajes o canales | dar rol (rol, usuario ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.banear` | administración | bot de Discord | miembros, mensajes o canales | vetar (usuario ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.bloquear` | administración | bot de Discord | miembros, mensajes o canales | bloquear escritura de todos en un canal (canal) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.borrar_canal` | administración | bot de Discord | miembros, mensajes o canales | eliminar canal (canal) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.borrar_mensaje` | administración | bot de Discord | miembros, mensajes o canales | eliminar mensaje (canal, mensaje ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.borrar_rol` | administración | bot de Discord | miembros, mensajes o canales | eliminar rol (rol) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.canales` | administración | bot de Discord | miembros, mensajes o canales | listar canales | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | no
`discord.color_rol` | administración | bot de Discord | miembros, mensajes o canales | color del rol (rol, color hexadecimal) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.crear_canal` | administración | bot de Discord | miembros, mensajes o canales | crear canal de texto (nombre, categoria opcional) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.crear_categoria` | administración | bot de Discord | miembros, mensajes o canales | crear categoría (nombre) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.crear_rol` | administración | bot de Discord | miembros, mensajes o canales | crear rol (nombre, color hexadecimal opcional) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.crear_voz` | administración | bot de Discord | miembros, mensajes o canales | crear canal de voz (nombre, categoria opcional) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.desbanear` | administración | bot de Discord | miembros, mensajes o canales | retirar veto (usuario ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.desbloquear` | administración | bot de Discord | miembros, mensajes o canales | restablecer escritura heredada del canal (canal) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.desconectar` | administración | bot de Discord | miembros, mensajes o canales | desconectar de voz (usuario ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.desfijar` | administración | bot de Discord | miembros, mensajes o canales | desfijar mensaje (canal, mensaje ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.editar_mensaje` | administración | bot de Discord | miembros, mensajes o canales | editar mensaje de Sora (canal, mensaje ID, texto) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.estado` | administración | bot de Discord | miembros, mensajes o canales | ver permisos del bot y estado del servidor | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | no
`discord.expulsar` | administración | bot de Discord | miembros, mensajes o canales | expulsar (usuario ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.fijar` | administración | bot de Discord | miembros, mensajes o canales | fijar mensaje (canal, mensaje ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.habilitar` | administración | bot de Discord | miembros, mensajes o canales | quitar aislamiento (usuario ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.lento` | administración | bot de Discord | miembros, mensajes o canales | modo lento (canal, segundos, 0 lo desactiva) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.mover_canal` | administración | bot de Discord | miembros, mensajes o canales | mover (canal, categoria) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.mover_voz` | administración | bot de Discord | miembros, mensajes o canales | mover miembro a canal de voz (usuario ID, canal) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.mutear_voz` | administración | bot de Discord | miembros, mensajes o canales | silenciar micrófono en servidor (usuario ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.nombre_servidor` | administración | bot de Discord | miembros, mensajes o canales | renombrar servidor (nombre) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.permiso_canal` | administración | bot de Discord | miembros, mensajes o canales | editar permiso de rol en canal (canal, rol, permiso en inglés según discord.py, permitir booleano o null para heredar) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.permiso_rol` | administración | bot de Discord | miembros, mensajes o canales | editar permiso de un rol normal (rol, permiso en inglés según discord.py, permitir booleano) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.publicar` | administración | bot de Discord | miembros, mensajes o canales | publicar (canal, texto literal) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.quitar` | administración | bot de Discord | miembros, mensajes o canales | quitar rol (rol, usuario ID) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.renombrar_canal` | administración | bot de Discord | miembros, mensajes o canales | renombrar (canal, nombre) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.renombrar_rol` | administración | bot de Discord | miembros, mensajes o canales | renombrar rol (rol, nombre) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.roles` | administración | bot de Discord | miembros, mensajes o canales | listar roles | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | no
`discord.silenciar` | administración | bot de Discord | miembros, mensajes o canales | aislar temporalmente (usuario ID, segundos) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`discord.tema` | administración | bot de Discord | miembros, mensajes o canales | establecer tema (canal, texto) | PC, Telegram, Discord | permisos del bot y administrador autorizado en Discord | sí
`documento_convertir` | creativo | motor según formato | archivos o petición | crea archivos y puede consultar IA | PC, Atlas | MODULO_CREATIVO, ACCION_DOCUMENTO_CONVERTIR | sin pregunta general
`documento_crear` | creativo | motor según formato | archivos o petición | crea archivos y puede consultar IA | PC, Telegram, Atlas | MODULO_CREATIVO, ACCION_DOCUMENTO_CREAR | sin pregunta general · Telegram sí
`drive.abrir_carpeta` | Drive | Google OAuth | documentos y metadatos | abrir carpeta | PC, Telegram | DRIVE | no
`drive.borrar` | Drive | Google OAuth | documentos y metadatos | Mover a la papelera | PC, Telegram | DRIVE | sí
`drive.buscar` | Drive | Google OAuth | documentos y metadatos | buscar | PC, Telegram | DRIVE | PC sí, Telegram no
`drive.carpeta` | Drive | Google OAuth | documentos y metadatos | crear carpeta | PC, Telegram | DRIVE | sí
`drive.carpetas` | Drive | Google OAuth | documentos y metadatos | carpetas | PC, Telegram | DRIVE | no
`drive.compartir` | Drive | Google OAuth | documentos y metadatos | Compartir | PC, Telegram | DRIVE | sí
`drive.contenido` | Drive | Google OAuth | documentos y metadatos | contenido | PC, Telegram | DRIVE | no
`drive.copiar` | Drive | Google OAuth | documentos y metadatos | Duplicar | PC, Telegram | DRIVE | sí
`drive.descargar` | Drive | Google OAuth | documentos y metadatos | descargar | PC, Telegram | DRIVE | sí
`drive.documento` | Drive | Google OAuth | documentos y metadatos | crear documento | PC, Telegram | DRIVE | sí
`drive.eliminar_definitivo` | Drive | Google OAuth | documentos y metadatos | Eliminar para siempre, sin recuperación | PC, Telegram | DRIVE | sí
`drive.enlace` | Drive | Google OAuth | documentos y metadatos | enlace | PC, Telegram | DRIVE | no
`drive.favorito` | Drive | Google OAuth | documentos y metadatos | Destacar | PC, Telegram | DRIVE | sí
`drive.mover` | Drive | Google OAuth | documentos y metadatos | Mover | PC, Telegram | DRIVE | sí
`drive.papelera_drive` | Drive | Google OAuth | documentos y metadatos | papelera drive | PC, Telegram | DRIVE | no
`drive.quitar_favorito` | Drive | Google OAuth | documentos y metadatos | Quitar de destacados | PC, Telegram | DRIVE | sí
`drive.recuperar` | Drive | Google OAuth | documentos y metadatos | Restaurar | PC, Telegram | DRIVE | sí
`drive.renombrar` | Drive | Google OAuth | documentos y metadatos | Renombrar | PC, Telegram | DRIVE | sí
`drive.subir` | Drive | Google OAuth | documentos y metadatos | subir | PC, Telegram | DRIVE | sí
`enchufe_kasa` | conectores | dispositivo configurado | estado del equipo | consulta o controla hardware | PC, Telegram | ACCION_ENCHUFE_KASA | según parámetros · Telegram sí
`enchufe_tuya` | conectores | dispositivo configurado | estado del equipo | consulta o controla hardware | PC, Telegram | ACCION_ENCHUFE_TUYA | según parámetros · Telegram sí
`entorno_crear` | sistema | Hyprland | ventanas | reorganiza el escritorio | PC, Telegram | MODULO_SISTEMA, ACCION_ENTORNO_CREAR | sin pregunta general · Telegram sí
`entorno_eliminar` | sistema | Hyprland | ventanas | reorganiza el escritorio | PC, Telegram | MODULO_SISTEMA, ACCION_ENTORNO_ELIMINAR | sí · Telegram sí
`entorno_info` | entorno | sistema local | equipo, aplicaciones o procesos | consulta | PC, Telegram | ACCION_ENTORNO_INFO | sin pregunta general · Telegram no
`entorno_ir` | sistema | Hyprland | ventanas | reorganiza el escritorio | PC, Telegram | MODULO_SISTEMA, ACCION_ENTORNO_IR | sin pregunta general · Telegram sí
`entrega.discord` | planes | discord | archivo del paso previo | adjuntar al canal configurado de Discord | PC, Telegram | TAREAS | plan completo
`entrega.drive` | planes | drive | archivo del paso previo | subir a Mi unidad de Google Drive | PC, Telegram | TAREAS, DRIVE | plan completo
`entrega.gmail` | planes | gmail | archivo del paso previo | enviar por Gmail | PC, Telegram | TAREAS, CORREO | plan completo
`entrega.kde` | planes | kde | archivo del paso previo | transferir al teléfono por KDE Connect | PC, Telegram | TAREAS | plan completo
`entrega.telegram` | planes | telegram | archivo del paso previo | enviar al chat privado de Telegram | PC, Telegram | TAREAS | plan completo
`enviar_al_telefono` | conectores | KDE Connect | dispositivo o archivos | consulta, controla o transfiere | PC | ACCION_ENVIAR_AL_TELEFONO | según parámetros
`enviar_discord` | conectores | servicio configurado | mensaje o presencia | publica información | PC, Telegram | ACCION_ENVIAR_DISCORD | según parámetros · Telegram sí
`escritorio` | escritorio | accesibilidad | ventanas y controles | lee, enfoca, escribe o pulsa | PC | ACCION_ESCRITORIO, ESCRITORIO | según parámetros
`estado_equipo` | sistema | sistema local | equipo, aplicaciones o procesos | consulta | PC, Telegram, Atlas | MODULO_SISTEMA, ACCION_ESTADO_EQUIPO | sin pregunta general · Telegram no
`estado_historial` | conectores | Screenpipe o ActivityWatch | historial de actividad | consulta | PC, Telegram | ACCION_ESTADO_HISTORIAL | según parámetros · Telegram no
`extraer_texto_imagen` | conectores | motor de voz, OCR o traducción | archivo o texto | procesa contenido | PC | ACCION_EXTRAER_TEXTO_IMAGEN | según parámetros
`fecha_actual` | tiempo | reloj local | fecha y hora | consulta | PC, Telegram, Atlas | sin interruptor general | sin pregunta general · Telegram no
`filtro_luz_azul` | sistema | controladores del sistema | estado del dispositivo | cambia ajustes | PC, Telegram | MODULO_SISTEMA, ACCION_FILTRO_LUZ_AZUL | sin pregunta general · Telegram sí
`fondo_automatico` | fondos | escritorio | fondos y preferencias | modifica fondo o rotación | PC, Telegram | MODULO_FONDOS | sin pregunta general · Telegram sí
`fondo_cambiar` | fondos | escritorio | fondos y preferencias | modifica fondo o rotación | PC, Telegram | MODULO_FONDOS, ACCION_FONDO_CAMBIAR | sin pregunta general · Telegram sí
`fondo_colores` | fondos | escritorio | fondos y preferencias | modifica fondo o rotación | PC, Telegram | MODULO_FONDOS, ACCION_FONDO_COLORES | sin pregunta general · Telegram sí
`fondo_info` | fondos | escritorio | fondo actual | consulta | PC, Telegram, Atlas | MODULO_FONDOS, ACCION_FONDO_INFO | sin pregunta general · Telegram no
`fondo_marcar` | fondos | escritorio | fondos y preferencias | modifica fondo o rotación | PC, Telegram | MODULO_FONDOS, ACCION_FONDO_MARCAR | sin pregunta general · Telegram sí
`fondo_reiniciar` | fondos | escritorio | fondos y preferencias | modifica fondo o rotación | PC, Telegram | MODULO_FONDOS, ACCION_FONDO_REINICIAR | sin pregunta general · Telegram sí
`fondo_video` | fondos | escritorio | fondos y preferencias | modifica fondo o rotación | PC, Telegram | MODULO_FONDOS, ACCION_FONDO_VIDEO | sin pregunta general · Telegram sí
`foto_sora` | fotos_sora | álbum | fotografías | muestra o comparte | PC, Telegram | MODULO_FOTOS_SORA, ACCION_FOTO_SORA | según parámetros · Telegram sí
`gmail.adjunto` | Gmail | Google OAuth | mensajes y adjuntos | adjunto | PC, Telegram | CORREO | sí
`gmail.archivar` | Gmail | Google OAuth | mensajes y adjuntos | archivar | PC, Telegram | CORREO | sí
`gmail.bandeja` | Gmail | Google OAuth | mensajes y adjuntos | bandeja | PC, Telegram | CORREO | sí
`gmail.borrador` | Gmail | Google OAuth | mensajes y adjuntos | borrador | PC, Telegram | CORREO | sí
`gmail.borradores` | Gmail | Google OAuth | mensajes y adjuntos | borradores | PC, Telegram | CORREO | no
`gmail.borrar_borrador` | Gmail | Google OAuth | mensajes y adjuntos | borrar borrador | PC, Telegram | CORREO | sí
`gmail.desmarcar` | Gmail | Google OAuth | mensajes y adjuntos | desmarcar | PC, Telegram | CORREO | sí
`gmail.destacar` | Gmail | Google OAuth | mensajes y adjuntos | destacar | PC, Telegram | CORREO | sí
`gmail.editar_borrador` | Gmail | Google OAuth | mensajes y adjuntos | editar borrador | PC, Telegram | CORREO | sí
`gmail.enviar` | Gmail | Google OAuth | mensajes y adjuntos | enviar | PC, Telegram | CORREO | sí
`gmail.enviar_borrador` | Gmail | Google OAuth | mensajes y adjuntos | enviar borrador | PC, Telegram | CORREO | sí
`gmail.leer` | Gmail | Google OAuth | mensajes y adjuntos | leer | PC, Telegram | CORREO | no
`gmail.leido` | Gmail | Google OAuth | mensajes y adjuntos | leido | PC, Telegram | CORREO | sí
`gmail.mensajes` | Gmail | Google OAuth | mensajes y adjuntos | mensajes | PC, Telegram | CORREO | no
`gmail.no_leido` | Gmail | Google OAuth | mensajes y adjuntos | no leido | PC, Telegram | CORREO | sí
`gmail.papelera` | Gmail | Google OAuth | mensajes y adjuntos | papelera | PC, Telegram | CORREO | sí
`gmail.reenviar` | Gmail | Google OAuth | mensajes y adjuntos | reenviar | PC, Telegram | CORREO | sí
`gmail.responder` | Gmail | Google OAuth | mensajes y adjuntos | responder | PC, Telegram | CORREO | sí
`gmail.restaurar` | Gmail | Google OAuth | mensajes y adjuntos | restaurar | PC, Telegram | CORREO | sí
`grabacion_obs` | conectores | Screenpipe, ActivityWatch u OBS | pantalla o ventanas | consulta o controla grabación | PC, Telegram | ACCION_GRABACION_OBS | según parámetros · Telegram sí
`hora_actual` | tiempo | reloj local | fecha y hora | consulta | PC, Telegram, Atlas | sin interruptor general | sin pregunta general · Telegram no
`imagen_crear` | creativo | motor según formato | archivos o petición | crea archivos y puede consultar IA | PC | MODULO_CREATIVO, ACCION_IMAGEN_CREAR | sin pregunta general
`imagen_editar` | creativo | motor según formato | archivos o petición | crea archivos y puede consultar IA | PC | MODULO_CREATIVO, ACCION_IMAGEN_EDITAR | sin pregunta general
`imagen_ver` | codigo | visor o proveedor de IA | archivo | muestra o analiza | PC | MODULO_CODIGO, ACCION_IMAGEN_VER | sin pregunta general
`jugar_piedra_papel_tijera` | juegos | sesión | jugadas | actualiza partida | PC, Telegram | MODULO_JUEGOS, ACCION_JUGAR_PIEDRA_PAPEL_TIJERA | sin pregunta general · Telegram no
`leer_manga` | conectores | motor de voz, OCR o traducción | archivo o texto | procesa contenido | PC | ACCION_LEER_MANGA | según parámetros
`leer_portapapeles` | productividad | portapapeles del sistema | texto copiado | lectura | PC | MODULO_PRODUCTIVIDAD, ACCION_LEER_PORTAPAPELES | sin pregunta general
`mcp` | mcp | servidor MCP configurado | argumentos y recursos del servidor | lista o invoca herramientas externas | PC | ACCION_MCP, MCP | según parámetros
`minimizar_todo` | apps | Hyprland | ventanas | reorganiza el escritorio | PC, Telegram, Atlas | MODULO_APPS, ACCION_MINIMIZAR_TODO | sin pregunta general · Telegram sí
`mover_app_a_entorno` | sistema | Hyprland | ventanas | reorganiza el escritorio | PC, Telegram | MODULO_SISTEMA, ACCION_MOVER_APP_A_ENTORNO | sin pregunta general · Telegram sí
`musica_control` | musica | reproductor y servicio multimedia | consulta y reproducción | busca o controla reproducción | PC, Telegram | MODULO_MUSICA | sin pregunta general · Telegram sí
`musica_fondo` | musica | reproductor y servicio multimedia | consulta y reproducción | busca o controla reproducción | PC, Telegram | MODULO_MUSICA, ACCION_MUSICA_FONDO | sin pregunta general · Telegram sí
`musica_youtube` | musica | reproductor y servicio multimedia | consulta y reproducción | busca o controla reproducción | PC, Telegram | MODULO_MUSICA, ACCION_MUSICA_YOUTUBE | sin pregunta general · Telegram sí
`notificar_apprise` | conectores | servicio configurado | mensaje o presencia | publica información | PC, Telegram | ACCION_NOTIFICAR_APPRISE | según parámetros · Telegram sí
`notificar_ntfy` | conectores | servicio configurado | mensaje o presencia | publica información | PC, Telegram | ACCION_NOTIFICAR_NTFY | según parámetros · Telegram sí
`olvidar` | memoria | almacenamiento local | recuerdos | escribe o elimina memoria | PC, Telegram | ACCION_OLVIDAR, MEMORIA | sin pregunta general · Telegram sí
`palabras` | juegos | sesión | jugadas | actualiza partida | PC | MODULO_JUEGOS, ACCION_PALABRAS, PALABRAS | sin pregunta general
`paquete_buscar` | terminal | gestor de paquetes | consulta | busca paquetes | PC | MODULO_TERMINAL, ACCION_PAQUETE_BUSCAR | sin pregunta general
`paquete_desinstalar` | terminal | gestor de paquetes | paquetes y entorno | modifica software | PC | MODULO_TERMINAL, ACCION_PAQUETE_DESINSTALAR | según parámetros
`paquete_instalar` | terminal | gestor de paquetes | paquetes y entorno | modifica software | PC | MODULO_TERMINAL, ACCION_PAQUETE_INSTALAR | sin pregunta general
`pomodoro` | tiempo | reloj local | horarios y etiquetas | programa o cancela avisos o apagado | PC, Telegram, Atlas | ACCION_POMODORO | sin pregunta general · Telegram sí
`procesos_top` | apps | sistema local | equipo, aplicaciones o procesos | consulta | PC, Telegram, Atlas | MODULO_APPS, ACCION_PROCESOS_TOP | sin pregunta general · Telegram sí
`proyecto_entrar` | proyectos | sistema de archivos | rutas | cambia proyecto o abre carpeta | PC | MODULO_PROYECTOS, ACCION_PROYECTO_ENTRAR | sin pregunta general
`proyecto_estado` | proyectos | sistema de archivos | ruta activa | consulta | PC, Telegram, Atlas | MODULO_PROYECTOS, ACCION_PROYECTO_ESTADO | sin pregunta general · Telegram sí
`proyecto_guardar_version` | ejecucion | almacenamiento | archivos | crea o restaura contenido | PC | MODULO_EJECUCION, ACCION_PROYECTO_GUARDAR_VERSION | sin pregunta general
`proyecto_iniciar` | proyectos | sistema de archivos | rutas | cambia proyecto o abre carpeta | PC, Atlas | MODULO_PROYECTOS, ACCION_PROYECTO_INICIAR | según parámetros
`proyecto_salir` | proyectos | sistema de archivos | rutas | cambia proyecto o abre carpeta | PC, Telegram | MODULO_PROYECTOS, ACCION_PROYECTO_SALIR | sin pregunta general · Telegram sí
`proyecto_subir` | proyectos | sistema de archivos | rutas | cambia proyecto o abre carpeta | PC | MODULO_PROYECTOS, ACCION_PROYECTO_SUBIR | sin pregunta general
`que_sabes_de_mi` | memoria | almacenamiento local | perfil | lectura | PC, Telegram | ACCION_QUE_SABES_DE_MI, MEMORIA | sin pregunta general · Telegram sí
`recordar` | memoria | almacenamiento local | recuerdos | escribe o elimina memoria | PC, Telegram | ACCION_RECORDAR, MEMORIA | sin pregunta general · Telegram sí
`registro_pantalla` | conectores | Screenpipe, ActivityWatch u OBS | pantalla o ventanas | consulta o controla grabación | PC, Telegram | ACCION_REGISTRO_PANTALLA | según parámetros · Telegram según operación
`registro_ventanas` | conectores | Screenpipe, ActivityWatch u OBS | pantalla o ventanas | consulta o controla grabación | PC, Telegram | ACCION_REGISTRO_VENTANAS | según parámetros · Telegram según operación
`reiniciar_equipo` | sistema | sesión local | sesión | interrumpe la sesión | PC, Telegram | MODULO_SISTEMA, ACCION_REINICIAR_EQUIPO | sí · Telegram sí
`restaurar_ventanas` | apps | Hyprland | ventanas | reorganiza el escritorio | PC, Telegram, Atlas | MODULO_APPS, ACCION_RESTAURAR_VENTANAS | sin pregunta general · Telegram sí
`resumen_matutino` | manana | fuentes configuradas | agenda y resumen | consulta y presenta información | PC, Atlas | ACCION_RESUMEN_MATUTINO, RESUMEN | sin pregunta general
`salir_de_sora` | apps | sesión local | programas | inicia o termina procesos | PC | sin interruptor general | sí
`silenciar` | sistema | controladores del sistema, wpctl | estado del dispositivo | cambia ajustes | PC, Telegram, Atlas | MODULO_SISTEMA, ACCION_SILENCIAR | sin pregunta general · Telegram sí
`sistema_actualizar` | terminal | gestor de paquetes | paquetes y entorno | modifica software | PC | MODULO_TERMINAL, ACCION_SISTEMA_ACTUALIZAR | según parámetros
`steam_consulta` | steam | Steam | biblioteca, perfil y amigos | consulta o cambia avisos | PC | MODULO_STEAM, ACCION_STEAM_CONSULTA | sin pregunta general
`steam_desinstalar` | steam | Steam | juego elegido | solicita desinstalación | PC | MODULO_STEAM, ACCION_STEAM_DESINSTALAR | según parámetros
`steam_social` | steam | Steam | biblioteca, perfil y amigos | consulta o cambia avisos | PC | MODULO_STEAM, ACCION_STEAM_SOCIAL | sin pregunta general
`suspender_equipo` | sistema | sesión local | sesión | interrumpe la sesión | PC, Telegram | MODULO_SISTEMA, ACCION_SUSPENDER_EQUIPO | sin pregunta general · Telegram sí
`teclado_idioma` | sistema | controladores del sistema | estado del dispositivo | cambia ajustes | PC | MODULO_SISTEMA, ACCION_TECLADO_IDIOMA | sin pregunta general
`teclado_omen` | conectores | dispositivo configurado | estado del equipo | consulta o controla hardware | PC, Telegram | ACCION_TECLADO_OMEN | según parámetros · Telegram sí
`telefono_vinculado` | conectores | KDE Connect | dispositivo o archivos | consulta, controla o transfiere | PC, Telegram | ACCION_TELEFONO_VINCULADO | según parámetros · Telegram sí
`temporizador_cancelar` | tiempo | reloj local | horarios y etiquetas | programa o cancela avisos o apagado | PC, Telegram | sin interruptor general | sin pregunta general · Telegram sí
`temporizador_crear` | tiempo | reloj local | horarios y etiquetas | programa o cancela avisos o apagado | PC, Telegram, Atlas | sin interruptor general | sin pregunta general · Telegram sí
`temporizador_estado` | tiempo | reloj local | avisos | consulta | PC, Telegram, Atlas | sin interruptor general | sin pregunta general · Telegram no
`terminal_ejecutar` | terminal | terminal | comandos y entorno | ejecuta instrucciones | PC | MODULO_TERMINAL, ACCION_TERMINAL_EJECUTAR | según parámetros
`terminal_historial` | terminal | terminal | historial y trabajos | lectura | PC | MODULO_TERMINAL, ACCION_TERMINAL_HISTORIAL | sin pregunta general
`terminal_teclear` | terminal | terminal | comandos y entorno | ejecuta instrucciones | PC | MODULO_TERMINAL, ACCION_TERMINAL_TECLEAR | según parámetros
`terminal_trabajos` | terminal | terminal | historial y trabajos | lectura | PC | MODULO_TERMINAL, ACCION_TERMINAL_TRABAJOS | sin pregunta general
`terminal_visible` | terminal | terminal | comandos y entorno | ejecuta instrucciones | PC | MODULO_TERMINAL, ACCION_TERMINAL_VISIBLE | según parámetros
`tiempo_encendido` | tiempo | sistema local, psutil | equipo, aplicaciones o procesos | consulta | PC, Telegram, Atlas | sin interruptor general | sin pregunta general · Telegram no
`tiempo_por_aplicacion` | conectores | Screenpipe o ActivityWatch | historial de actividad | consulta | PC, Telegram | ACCION_TIEMPO_POR_APLICACION | según parámetros · Telegram no
`traducir_local` | conectores | motor de voz, OCR o traducción | archivo o texto | procesa contenido | PC, Telegram | ACCION_TRADUCIR_LOCAL | según parámetros · Telegram sí
`transcribir_audio` | conectores | motor de voz, OCR o traducción | archivo o texto | procesa contenido | PC | ACCION_TRANSCRIBIR_AUDIO | según parámetros
`utilidad` | utilidad | según operación | consulta o texto | cálculo, QR o consulta de red | PC | sin interruptor general | según parámetros
`utilidad.convertir` | utilidades | UNIDADES o MONEDAS | cantidad y unidades | convierte o consulta divisas | PC | UNIDADES o MONEDAS | sin pregunta general
`utilidad.proton` | utilidades | PROTONDB | juego | consulta ProtonDB | PC | PROTONDB | sin pregunta general
`utilidad.qr` | utilidades | QR | texto | crea imagen local | PC | QR | sin pregunta general
`utilidad.velocidad` | utilidades | VELOCIDAD | conexión | descarga de prueba | PC | VELOCIDAD | sí
`vaciar_papelera` | sistema | papelera local | archivos eliminados | borra definitivamente | PC | MODULO_SISTEMA, ACCION_VACIAR_PAPELERA | sí
`ventanas_recientes` | conectores | Screenpipe o ActivityWatch | historial de actividad | consulta | PC, Telegram | ACCION_VENTANAS_RECIENTES | según parámetros · Telegram sí
`video_editar` | creativo | motor según formato, ffmpeg | archivos o petición | crea archivos y puede consultar IA | PC | MODULO_CREATIVO, ACCION_VIDEO_EDITAR | sin pregunta general
`video_youtube` | musica | reproductor y servicio multimedia | consulta y reproducción | busca o controla reproducción | PC, Telegram | MODULO_MUSICA, ACCION_VIDEO_YOUTUBE | sin pregunta general · Telegram sí
`volumen` | sistema | controladores del sistema, wpctl | estado del dispositivo | cambia ajustes | PC, Telegram, Atlas | MODULO_SISTEMA, ACCION_VOLUMEN | sin pregunta general · Telegram sí
`volumen_telefono` | conectores | KDE Connect | dispositivo o archivos | consulta, controla o transfiere | PC, Telegram | ACCION_VOLUMEN_TELEFONO | según parámetros · Telegram sí
`web_copia` | ia_web | navegador | URL y página | descarga copia local | PC | MODULO_IA_WEB, ACCION_WEB_COPIA, COPIAS_WEB | sin pregunta general
