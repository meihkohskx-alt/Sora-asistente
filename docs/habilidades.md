# Catálogo de habilidades
Estas son las acciones que los módulos declaran en `HABILIDADES`. Los nombres son internos. Usa lenguaje natural para pedirlas. Cada enlace lleva a la declaración en el código. La columna de parámetros enumera también los opcionales.

## Escritorio

Acción | Función | Parámetros
--- | --- | ---
[`escritorio`](../modulo_escritorio.py) | Consulta ventanas y controles. Pide confirmación para enfocar, escribir o pulsar. [Uso y límites](escritorio.md) | `operacion`, `ventana`, `texto`, `control`

## Apps

Acción | Función | Parámetros
--- | --- | ---
[`abrir_app`](../modulo_apps.py#L680) | Abre CUALQUIER programa instalado en la computadora por su nombre (Discord, Steam, Krita, Lutris, calculadora, btop, fish, nvim, VS Code...), una carpeta (documentos, descargas, escritorio, imágenes, música, videos) o el explorador de archivos. | `app`, `entorno`
[`cerrar_app`](../modulo_apps.py#L688) | Cierra una aplicación por su nombre y TERMINA también sus procesos (aunque se quede en la bandeja, como Steam o Discord). | `app`, `forzar`
[`cerrar_todo`](../modulo_apps.py#L694) | Cierra TODAS las ventanas abiertas (menos Sora). | —
[`minimizar_todo`](../modulo_apps.py#L697) | Despeja el escritorio: esconde todas las ventanas (muestra el escritorio). | —
[`restaurar_ventanas`](../modulo_apps.py#L699) | Devuelve a la vista las ventanas escondidas con minimizar_todo (maximizar). | —
[`apps_instaladas`](../modulo_apps.py#L701) | Dice qué aplicaciones hay instaladas, o cuáles coinciden con algo ('qué editores de video tengo', 'tengo krita?'). | `filtro`
[`procesos_top`](../modulo_apps.py#L704) | Dice qué procesos consumen más procesador o memoria (como btop): 'qué está gastando la RAM', 'qué consume más'. | `orden`, `cantidad`
[`salir_de_sora`](../modulo_apps.py#L708) | Cierra y apaga a la propia Sora ('cierra a Sora', 'apágate', 'sal del programa'). | —

## Calendario

Acción | Función | Parámetros
--- | --- | ---
[`calendario_crear`](../modulo_calendario.py#L197) | Guarda un recordatorio o evento en Google Calendar en una fecha (y hora opcional). | `titulo`, `fecha`, `hora`
[`calendario_consultar`](../modulo_calendario.py#L202) | Dice qué hay agendado en un día o rango ('qué tengo mañana', 'mi agenda de la semana'). | `fecha`, `fecha_fin`
[`calendario_borrar`](../modulo_calendario.py#L205) | Elimina un evento de Google Calendar por su nombre. | `titulo`, `fecha`
[`dias_hasta`](../modulo_calendario.py#L208) | Dice cuántos días faltan para una fecha o fiesta (Navidad, un cumpleaños...). | `fecha`, `nombre`

## Código

Acción | Función | Parámetros
--- | --- | ---
[`codigo_escribir`](../modulo_codigo.py#L725) | ESCRIBE código (script, programa, función, página web...) con un modelo dedicado a programar y lo guarda en un archivo del proyecto activo (o de la carpeta personal sin proyecto). La instalación se solicita por separado. Para 'escribe un script que...', 'hazme un programa en python que...', 'crea calculadora.py y escríbele código'. SIEMPRE esta y no crear_archivo cuando haya que redactar código. | `descripcion`, `archivo`, `carpeta`, `lenguaje`
[`codigo_modificar`](../modulo_codigo.py#L735) | MODIFICA un archivo de código que ya existe (agregar una función, cambiar algo). | `archivo`, `cambio`
[`codigo_arreglar`](../modulo_codigo.py#L741) | REPARA un programa: lo EJECUTA, lee el error de la terminal, propone una corrección y pide permiso antes de volver a probar. La instalación de dependencias requiere una solicitud separada. Para 'repara los errores', 'no funciona', 'sale un error', 'arréglalo', 'hazlo funcionar'. Sin nombre usa main.py o el .py más reciente. | `archivo`, `intentos`, `carpeta`
[`codigo_arreglar_visual`](../modulo_codigo.py#L749) | Repara lo que se ve MAL de un HTML o una interfaz: mira una imagen de la carpeta (o captura la página HTML por sí sola), detecta los defectos visuales y corrige el código. | `archivo`, `problema`, `imagen`
[`imagen_ver`](../modulo_codigo.py#L757) | Mira una IMAGEN guardada en la carpeta del proyecto (no la pantalla) y la describe o responde sobre ella. | `imagen`, `pregunta`
[`codigo_deshacer`](../modulo_codigo.py#L762) | Devuelve un archivo de código a su versión anterior (la que Sora respaldó antes de cambiarlo). | `archivo`
[`codigo_explicar`](../modulo_codigo.py#L765) | Explica por voz qué hace un archivo de código ('explícame calculadora.py', 'qué hace main.py'). | `archivo`, `pregunta`

## Creativo

Acción | Función | Parámetros
--- | --- | ---
[`imagen_crear`](../modulo_creativo.py#L1625) | CREA una imagen nueva con IA a partir de una descripción (ilustración, foto, logo, fondo, arte, personaje...). | `descripcion`, `estilo`, `formato`, `cantidad`, `archivo`, `proveedor`
[`imagen_editar`](../modulo_creativo.py#L1635) | EDITA una imagen existente y guarda una copia nueva (el original no se toca): redimensionar, recortar a una proporción, rotar, voltear, blanco y negro, brillo, contraste, desenfocar, nitidez, convertir formato, comprimir, escribir texto encima, quitar el fondo, o 'ia' para cambios creativos ('ponle un sombrero', 'cámbiale el fondo a una playa'). | `accion`, `archivo`, `ancho`, `alto`, `porcentaje`, `relacion`, `angulo`, `direccion`, `valor`, `formato`, `calidad`, `texto`, `posicion`, `color`, `instruccion`, `salida`
[`video_editar`](../modulo_creativo.py#L1652) | EDITA un video con ffmpeg y guarda una copia nueva: cortar un fragmento, unir varios videos, extraer el audio, quitarle el audio, ponerle música de fondo, convertir de formato, comprimir, cambiar resolución o velocidad, rotar/voltear, hacer un gif, sacar un fotograma, escribirle texto encima. | `accion`, `archivo`, `archivos`, `audio`, `volumen`, `inicio`, `fin`, `duracion`, `formato`, `calidad`, `resolucion`, `velocidad`, `angulo`, `direccion`, `texto`, `posicion`, `salida`
[`documento_crear`](../modulo_creativo.py#L1670) | CREA un documento completo redactado por IA: Word (docx), PDF, libro epub, presentación PowerPoint (pptx) u hoja de Excel (xlsx). | `tipo`, `tema`, `contenido`, `titulo`, `instrucciones`, `extension`, `cantidad`, `tema_visual`, `con_imagenes`, `portada`, `estilo`, `idioma`, `archivo`
[`documento_convertir`](../modulo_creativo.py#L1686) | CONVIERTE un documento existente a otro formato (docx/xlsx/pptx/odt/txt/html a pdf, md a epub o docx, etc.) y guarda una copia nueva. | `archivo`, `a`, `salida`
[`creativo_diagnostico`](../modulo_creativo.py#L1692) | Dice qué herramientas, librerías y claves de API tiene o le faltan a Sora para crear imágenes, videos y documentos. | —

## Ejecución

Acción | Función | Parámetros
--- | --- | ---
[`codigo_ejecutar`](../modulo_ejecucion.py#L693) | EJECUTA un programa (.py .sh .js) del proyecto, informa del resultado y deja la instalación de dependencias para una aprobación separada. | `archivo`, `segundos`, `carpeta`
[`dependencia_instalar`](../modulo_ejecucion.py#L701) | Instala una librería de Python (pygame, numpy, requests...) en el .venv del proyecto o en el sistema (pacman). Sin nombre instala lo que pida requirements.txt o lo que le falte al programa. NUNCA uses pip con terminal_ejecutar. | `nombre`, `archivo`, `donde`
[`proyecto_guardar_version`](../modulo_ejecucion.py#L708) | Guarda una versión (commit de git) del proyecto activo para poder volver atrás. | `mensaje`

## Entorno

Acción | Función | Parámetros
--- | --- | ---
[`entorno_info`](../modulo_entorno.py#L211) | Dice en qué sistema está Sora (Linux, CachyOS, Hyprland, Caelestia...), versión de Python y qué herramientas hay instaladas; vuelve a medirlo. | —

## Fondos

Acción | Función | Parámetros
--- | --- | ---
[`fondo_cambiar`](../modulo_fondos.py#L1065) | Cambia el FONDO DE PANTALLA ANIMADO (mpvpaper): 'pon un fondo aleatorio', 'cambia el fondo', 'cambia tres fondos' (cambia varias veces seguidas, como pulsar Super+Tab, y se queda en el último), 'siguiente fondo', 'vuelve al fondo anterior', 'pon uno de mis favoritos', 'ponme el de lluvia' (por nombre), 'un fondo oscuro/claro/de noche'. | `modo`, `veces`, `nombre`, `brillo`, `pausa`
[`fondo_automatico`](../modulo_fondos.py#L1077) | Activa, detiene o consulta el CAMBIO AUTOMÁTICO del fondo de pantalla animado: 'cambia el fondo cada 10 minutos', 'cambia de fondo cada vez que termine el video', 'cada dos repeticiones', 'deja de cambiar el fondo solo', 'cambia aleatoriamente cada hora entre mis favoritos', 'claros de día y oscuros de noche'. | `accion`, `cada`, `unidad`, `al_terminar`, `repeticiones`, `modo`, `brillo`, `cambios`, `permanente`, `nombre`
[`fondo_marcar`](../modulo_fondos.py#L1092) | Marca fondos de pantalla: 'este fondo es favorito', 'quítalo de favoritos', 'no quiero ver más este fondo' (lo excluye de la rotación de Sora, sin borrarlo), 'vuelve a permitir ese fondo'. | `marca`, `nombre`
[`fondo_info`](../modulo_fondos.py#L1098) | Informa sobre los fondos de pantalla: 'qué fondo tengo puesto', 'cuántos fondos tengo', 'lista mis favoritos', 'qué fondos excluí', 'cómo va el cambio automático'. | `consulta`
[`fondo_video`](../modulo_fondos.py#L1103) | Controla el VIDEO del fondo animado: 'pausa el fondo', 'reanuda el fondo', 'reinicia el video del fondo', 'pon el fondo más lento/más rápido', 'velocidad normal'. | `accion`, `velocidad`
[`fondo_colores`](../modulo_fondos.py#L1109) | Activa o desactiva los COLORES DINÁMICOS del sistema que se adaptan al fondo animado (lo mismo que Super+Espacio): 'activa los colores dinámicos', 'desactiva los colores del fondo', 'están activos los colores'. | `accion`
[`fondo_reiniciar`](../modulo_fondos.py#L1114) | Vuelve a iniciar el fondo animado (mpvpaper) si se cerró o no responde: 'reinicia el fondo animado', 'el fondo se quedó negro'. | `forzar`

## IA web

Acción | Función | Parámetros
--- | --- | ---
[`consultar_chatgpt`](../modulo_ia_web.py#L543) | Consulta a ChatGPT (real, en un navegador interno en segundo plano, sin abrir ventanas) y lee su respuesta. | `pregunta`, `continuar`
[`chatgpt_sesion`](../modulo_ia_web.py#L558) | Inicia sesión en ChatGPT (abre una ventana con el perfil propio de Sora para que el señor entre una sola vez con la cuenta de Sora) o comprueba si la sesión está activa. | `accion`

## Memoria

[Uso, privacidad y habilidades aprendidas](memoria.md)

Acción | Función | Parámetros
--- | --- | ---
[`recordar`](../modulo_memoria.py#L263) | Guarda un dato explícito. | `dato`
[`olvidar`](../modulo_memoria.py#L264) | Olvida un tema. | `tema`
[`corregir_recuerdo`](../modulo_memoria.py#L265) | Sustituye un único recuerdo. | `tema`, `nuevo`
[`que_sabes_de_mi`](../modulo_memoria.py#L266) | Consulta datos recientes o relacionados. | `tema`

## Música

Acción | Función | Parámetros
--- | --- | ---
[`musica_fondo`](../modulo_musica.py#L564) | Reproduce música de AMBIENTE o género (lofi, jazz, lluvia, 'para concentrarme/estudiar/trabajar/dormir') sin abrir ventanas: una lista de resultados de YouTube. | `busqueda`
[`musica_youtube`](../modulo_musica.py#L568) | BUSCA Y REPRODUCE una canción o artista de YouTube Music con la CUENTA del señor (su algoritmo e historial), directamente y SIN abrir ventanas; luego sigue con canciones similares. | `busqueda`, `solo_esa`, `ventana`
[`video_youtube`](../modulo_musica.py#L576) | Busca un VIDEO en YouTube (con imagen) en el navegador, o abre YouTube. | `busqueda`
[`musica_control`](../modulo_musica.py#L579) | Controla la música que suena: pausar, reanudar, siguiente, anterior o detener. | `accion`

## Productividad

Acción | Función | Parámetros
--- | --- | ---
[`correo_abrir`](../modulo_productividad.py#L76) | Abre Gmail en el navegador. | —
[`correo_resumen`](../modulo_productividad.py#L77) | Lee en voz alta los correos sin leer de Gmail (remitente y asunto). | `cantidad`
[`leer_portapapeles`](../modulo_productividad.py#L80) | Lee en voz alta lo que el señor tiene copiado en el portapapeles. | —

## Proyectos

Acción | Función | Parámetros
--- | --- | ---
[`proyecto_iniciar`](../modulo_proyectos.py#L907) | Empieza o retoma un PROYECTO de trabajo: crea su carpeta (en la carpeta personal o donde se indique; si ya existe la retoma) y a partir de ahí todo lo que se cree va SOLO dentro de él. | `nombre`, `ubicacion`
[`proyecto_salir`](../modulo_proyectos.py#L915) | TERMINA el modo proyecto (Sora vuelve a poder crear en cualquier lugar). | —
[`carpeta_abrir`](../modulo_proyectos.py#L919) | Entra a una CARPETA existente y abre el gestor de archivos DENTRO de ella; la deja como carpeta actual para crear o modificar cosas ahí SIN ser un proyecto. | `carpeta`, `archivo`, `ubicacion`
[`proyecto_entrar`](../modulo_proyectos.py#L929) | Igual que carpeta_abrir (alias). | `carpeta`, `archivo`, `ubicacion`
[`proyecto_subir`](../modulo_proyectos.py#L933) | Sube UNA carpeta dentro del proyecto. | —
[`proyecto_estado`](../modulo_proyectos.py#L937) | Dice en qué proyecto y carpeta estamos y qué hay ahí ('¿dónde estamos?', 'qué proyecto es', 'qué hay aquí'). | —
[`crear_carpeta`](../modulo_proyectos.py#L940) | Crea una CARPETA (y opcionalmente un archivo dentro de ella) y abre el gestor de archivos ahí. | `nombre`, `archivo`, `ubicacion`
[`crear_archivo`](../modulo_proyectos.py#L948) | Crea un ARCHIVO (vacío o con un texto corto) y abre el gestor de archivos ahí. | `nombre`, `carpeta`, `contenido`, `ubicacion`

## Sistema

Acción | Función | Parámetros
--- | --- | ---
[`volumen`](../modulo_sistema.py#L405) | Controla el volumen del sistema (subir, bajar, poner un nivel). | `nivel`, `accion`, `cantidad`
[`silenciar`](../modulo_sistema.py#L411) | Silencia o reactiva el sonido del sistema (mute). | `estado`
[`brillo`](../modulo_sistema.py#L414) | Controla el brillo de la pantalla. | `nivel`, `accion`, `cantidad`
[`estado_equipo`](../modulo_sistema.py#L419) | Diagnóstico del equipo por voz: CPU, RAM, disco, GPU, temperatura, batería. | `componentes`
[`teclado_idioma`](../modulo_sistema.py#L423) | Cambia la distribución del teclado (español, inglés, latino, japonés...). | `idioma`
[`entorno_crear`](../modulo_sistema.py#L426) | Crea y salta a un entorno (escritorio/workspace) nuevo. | —
[`entorno_ir`](../modulo_sistema.py#L427) | Cambia al entorno (escritorio/workspace) número N. | `numero`
[`entorno_eliminar`](../modulo_sistema.py#L430) | Cierra TODAS las ventanas del entorno actual y sale de él. | —
[`mover_app_a_entorno`](../modulo_sistema.py#L434) | Mueve una aplicación abierta a otro entorno/escritorio. | `app`, `numero`
[`bloquear_pantalla`](../modulo_sistema.py#L437) | Bloquea la pantalla/sesión. | —
[`filtro_luz_azul`](../modulo_sistema.py#L438) | Activa o desactiva el filtro de luz azul / modo nocturno. | —
[`vaciar_papelera`](../modulo_sistema.py#L439) | Vacía la papelera de reciclaje (irreversible). | —
[`apagar_equipo`](../modulo_sistema.py#L442) | Apaga la computadora. | —
[`reiniciar_equipo`](../modulo_sistema.py#L445) | Reinicia la computadora. | —
[`suspender_equipo`](../modulo_sistema.py#L448) | Suspende la computadora (dormir). | —

## Terminal

Acción | Función | Parámetros
--- | --- | ---
[`terminal_ejecutar`](../modulo_terminal.py#L989) | Ejecuta un comando en la terminal REAL de Linux (bash) y dice el resultado. | `comando`, `shell`
[`terminal_visible`](../modulo_terminal.py#L999) | Abre una ventana de terminal VISIBLE (la del señor) y ejecuta ahí un comando que él quiere VER o que es interactivo (htop/btop, ssh, un script largo, 'abre una terminal y corre X'). | `comando`, `entorno`
[`terminal_teclear`](../modulo_terminal.py#L1004) | Rechaza el tecleo en terminales abiertas porque no se puede identificar una solicitud de contraseña. | `texto`, `enter`
[`terminal_historial`](../modulo_terminal.py#L1008) | Lee el historial de la terminal del señor (fish/bash/zsh): qué comandos ejecutó, cuándo, o si usó alguno concreto ('qué hice hoy en la terminal', 'cuál fue el último comando', 'usé pacman ayer?'). | `cantidad`, `filtro`, `quien`
[`terminal_trabajos`](../modulo_terminal.py#L1014) | Dice qué comandos siguen ejecutándose en segundo plano (instalaciones, actualizaciones) o los cancela. | `accion`
[`paquete_buscar`](../modulo_terminal.py#L1017) | Busca en Steam si se pide expresamente. En búsquedas generales muestra coincidencias de Steam junto a las opciones de pacman, AUR y Flatpak. Espera la elección del usuario. | `origen`, `nombre`
[`paquete_instalar`](../modulo_terminal.py#L1021) | Instala una opción elegida. En Steam solicita al cliente la instalación de títulos gratuitos o con licencia verificada y pide revisar Descargas. Sin compras. La consulta de biblioteca requiere STEAM_WEB_API_KEY y visibilidad de la cuenta. | `eleccion`, `origen`
[`paquete_desinstalar`](../modulo_terminal.py#L1027) | Desinstala un programa (pacman o Flatpak). | `nombre`
[`sistema_actualizar`](../modulo_terminal.py#L1030) | Actualiza todo el sistema (pacman -Syu, AUR y Flatpak). | —

## Tiempo

Acción | Función | Parámetros
--- | --- | ---
[`hora_actual`](../modulo_tiempo.py#L336) | Dice la hora actual. | —
[`fecha_actual`](../modulo_tiempo.py#L337) | Dice qué día y fecha es hoy. | —
[`tiempo_encendido`](../modulo_tiempo.py#L338) | Dice cuánto tiempo lleva encendida la computadora. | —
[`temporizador_crear`](../modulo_tiempo.py#L339) | Cuenta regresiva que avisa por voz al terminar. | `segundos`, `etiqueta`
[`temporizador_cancelar`](../modulo_tiempo.py#L344) | Cancela todos los temporizadores. | —
[`temporizador_estado`](../modulo_tiempo.py#L345) | Dice cuánto falta para los temporizadores activos. | —
[`alarma_crear`](../modulo_tiempo.py#L346) | Pone una alarma a una hora del día (hoy o la próxima vez que llegue esa hora). | `hora`, `minuto`
[`alarma_cancelar`](../modulo_tiempo.py#L350) | Cancela todas las alarmas. | —
[`alarma_estado`](../modulo_tiempo.py#L351) | Dice qué alarmas hay activas. | —
[`pomodoro`](../modulo_tiempo.py#L352) | Activa el modo Pomodoro: avisa cuando termina el tiempo de concentración. | `minutos`
[`cancelar_apagado`](../modulo_tiempo.py#L355) | Cancela un apagado automático programado de la computadora. | —

## Visión

Acción | Función | Parámetros
--- | --- | ---
[`describir_pantalla`](../modulo_vision.py#L123) | Mira la pantalla (visión por IA) y dice qué hay, o responde una pregunta sobre lo que se ve ('qué ves', 'mira esto', 'qué dice este error', 'lee lo que aparece'). | `pregunta`
[`captura_pantalla`](../modulo_vision.py#L128) | Guarda una captura de pantalla (screenshot) en el escritorio. | `area`

## Web

Acción | Función | Parámetros
--- | --- | ---
[`buscar_en_web`](../modulo_web.py#L91) | Abre en el navegador los RESULTADOS de una búsqueda (Google, YouTube, imágenes, mapas, Wikipedia). | `consulta`, `motor`
[`abrir_pagina_web`](../modulo_web.py#L98) | Abre una página web (YouTube, Gmail, GitHub, Reddit, WhatsApp Web, cualquier dominio) en el navegador. | `destino`

## Integraciones

Consulta [configuración y ejemplos](integraciones.md).

Acción | Función | Parámetros
--- | --- | ---
[`convertir_paginas`](../modulo_creativo.py) | Imágenes a PDF o PDF a PNG | `imagenes`, `pdf`, `desde`, `hasta`, `salida`, `ubicacion`
[`web_copia`](../modulo_ia_web.py) | Exportar página pública | `url`, `formato`, `salida`
[`mcp`](../modulo_mcp.py#L200) | Listar o usar herramientas permitidas | `servidor`, `herramienta`, `argumentos`
[`blender`](../modulo_mcp.py#L204) | Consultar escena y vista, crear, editar, duplicar, guardar y exportar | [Parámetros](../modulo_blender.py)
[`correo_leer`](../modulo_productividad.py#L155) | Leer mensaje sin adjuntos | `numero`
[`correo_borrador`](../modulo_productividad.py#L157) | Redactar un correo local | `para`, `asunto`, `cuerpo`
[`resumen_matutino`](../modulo_manana.py) | Clima, agenda, correos y noticias | —

## Órdenes directas de otros asistentes

[`aporte`](../modulo_aportes.py) integra las [órdenes de tareas, proyectos, archivos, consultas, juegos y utilidades](aportes.md). Solo se activa mediante peticiones literales del usuario.

## Steam

Acción | Función | Parámetros
--- | --- | ---
[`steam_consulta`](../modulo_steam.py#L305) | Consulta cuántos títulos muestra Steam, horas por juego, actividad de las últimas dos semanas, logros pendientes y título más jugado. Recomienda un título poco jugado. Requiere STEAM_WEB_API_KEY y una biblioteca visible. | `accion`, `juego`
[`steam_social`](../modulo_steam_social.py#L427) | Resumen semanal de Steam, amigos visibles, apodos locales y avisos opcionales de conexiones, juegos e invitaciones. | Orden directa
[`steam_desinstalar`](../modulo_steam_social.py#L428) | Solicita la desinstalación al cliente de Steam con título exacto o AppID instalado y confirmación válida durante 60 segundos. | Orden directa

Puede preguntar «¿Cuál es mi juego más jugado?» y después «¿Qué logros me faltan?». El contexto conserva el último título identificado para esa cuenta. Si hay varias coincidencias, indique el nombre completo o el AppID. Steam puede incluir títulos gratuitos jugados y omitir estadísticas de algunos juegos.

- «Dame mi resumen semanal de Steam» suma sesiones cerradas de los últimos siete días según los registros de esta PC. Puede incluir otras cuentas locales y omitir sesiones en otros dispositivos o registros borrados.
- «Busca a mis amigos de Steam», «Busca a mi amigo Nube en Steam» y «¿Quiénes están en línea en Steam?» consultan la lista visible. El chat muestra los SteamID para distinguir nombres repetidos.
- «Ponle el apodo Luna a Nube en Steam», «Revisa si Luna está en línea», «¿A qué juega Luna?» y «Quita el apodo de Luna en Steam». Sora guarda los apodos por cuenta en la configuración local de usuario, dentro de sora, sin modificar el perfil de Steam.
- «Avísame cuando Luna se conecte» o «Activa los avisos de amigos de Steam» habilitan la revisión cada 90 segundos. La primera lectura sirve de referencia. Puede perder cambios breves o privados. «Deja de avisarme cuando Luna se conecte» o «Desactiva los avisos de amigos de Steam» detienen el seguimiento correspondiente.
- «Activa los avisos de invitaciones de Steam», «¿Recibí una invitación para jugar?» y «Desactiva los avisos de invitaciones de Steam». Requiere busctl y notificaciones de Steam en el escritorio Linux en español o inglés. Las invitaciones internas del cliente pueden pasar inadvertidas. Sora conserva en memoria la hora de la última detección de la sesión.
- Los avisos respetan los ajustes de iniciativa, silencio y pantalla completa. Los pendientes caducan a los cinco minutos.
- «Desinstala Nombre del juego de Steam» pide confirmación antes de abrir el diálogo del cliente. Revise el resultado en Steam.

## Conectores · acciones adicionales

Acción | Función | Parámetros
--- | --- | ---
[`actividad_discord`](../modulo_conectores.py#L606) | Cambiar actividad visible | `estado`
[`ajedrez_jugadas_legales`](../modulo_conectores.py#L611) | Mostrar posición y movimientos posibles | `jugadas`
[`ajedrez_mejor_jugada`](../modulo_conectores.py#L612) | Sugerir movimiento con Stockfish | `jugadas`
[`archivo_discord`](../modulo_conectores.py#L604) | Adjuntar un archivo al canal configurado de Discord | `archivo`
[`buscar_duplicados`](../modulo_conectores.py#L600) | Detectar archivos repetidos sin borrar | `carpeta`
[`buscar_en_historial_pantalla`](../modulo_conectores.py#L592) | Recuperar texto visto antes en pantalla sin audio | `consulta`
[`buscar_servidores_mcp`](../modulo_conectores.py#L613) | Buscar herramientas en Awesome MCP Servers | `consulta`
[`color_rgb`](../modulo_conectores.py#L610) | Luces del equipo o teclado. Para encender sin color usa FFFFFF | `color`, `segunda_mitad`, `destino`
[`compartir_archivo_local`](../modulo_conectores.py#L599) | Enviar por red local con LocalSend | `archivo`
[`enchufe_kasa`](../modulo_conectores.py#L607) | Controlar dispositivo Kasa | `accion`
[`enchufe_tuya`](../modulo_conectores.py#L608) | Controlar dispositivo Tuya | `accion`
[`enviar_al_telefono`](../modulo_conectores.py) | Compartir directamente con mi teléfono por KDE Connect. Captura y envío en una acción. | `tipo`, `contenido`
[`enviar_discord`](../modulo_conectores.py#L605) | Publicar en el canal configurado | `mensaje`
[`estado_historial`](../modulo_conectores.py#L588) | Comprobar ambos registros sin iniciarlos | —
[`extraer_texto_imagen`](../modulo_conectores.py#L596) | Copiar texto por OCR | `imagen`
[`grabacion_obs`](../modulo_conectores.py#L601) | Grabar pantalla con OBS | `accion`
[`leer_manga`](../modulo_conectores.py#L595) | Extraer japonés de viñetas | `imagen`
[`notificar_apprise`](../modulo_conectores.py#L603) | Mandar aviso al destino configurado | `mensaje`
[`notificar_ntfy`](../modulo_conectores.py#L602) | Enviar notificación con texto a mi celular, teléfono o móvil por ntfy | `mensaje`
[`registro_pantalla`](../modulo_conectores.py#L590) | Solo si pide registrar historial de pantalla con Screenpipe sin audio | `accion`
[`registro_ventanas`](../modulo_conectores.py#L591) | Solo si pide registrar actividad de ventanas con ActivityWatch | `accion`
[`teclado_omen`](../modulo_conectores.py#L609) | Teclado HP OMEN. activar solo si pide activar el controlador de Linux | `modo`
[`telefono_vinculado`](../modulo_conectores.py#L598) | Consultar o controlar mi celular vinculado mediante KDE Connect | `accion`
[`tiempo_por_aplicacion`](../modulo_conectores.py#L589) | Tiempo de cada app en primer plano según ActivityWatch | `dia`, `aplicacion`
[`traducir_local`](../modulo_conectores.py#L597) | Traducir sin internet | `origen`, `destino`, `texto`
[`transcribir_audio`](../modulo_conectores.py#L594) | Pasar una grabación a texto | `archivo`
[`ventanas_recientes`](../modulo_conectores.py#L593) | Qué aplicaciones estaba usando | —
[`volumen_telefono`](../modulo_conectores.py) | Volumen multimedia del celular mediante su reproductor activo. Máximo 100. | `nivel`

## Fotos sora · acciones adicionales

Acción | Función | Parámetros
--- | --- | ---
[`foto_sora`](../modulo_fotos_sora.py) | Enviar por Telegram una o varias fotos de Sora de su álbum local. Solo retratos del personaje. | `cantidad`, `estilo`

## Ia web · acciones adicionales

Acción | Función | Parámetros
--- | --- | ---
[`chatgpt_releer`](../modulo_ia_web.py#L553) | Lee la ÚLTIMA respuesta que dio ChatGPT, sin volver a consultar. Para 'lee la respuesta completa', 'léemela toda', 'ahora el resumen', 'repite lo de ChatGPT'. NUNCA la reconstruyas de memoria en la charla. | `formato`

## Juegos · acciones adicionales

Acción | Función | Parámetros
--- | --- | ---
[`jugar_piedra_papel_tijera`](../modulo_juegos.py#L15) | Juega una ronda de piedra, papel o tijera con Sora, con marcador. | `jugada`
