[Manual de Linux](manual.md) · [Inicio](../README.md)

# Las 136 habilidades de Linux

Cada fila muestra una petición orientativa, los requisitos y los controles necesarios. Para probar una acción activa **todos** sus interruptores en el panel o asigna `1` a las variables indicadas en [el archivo .env](entorno.md). Localiza el nombre de cada control en [Ajustes](ajustes.md). Las peticiones libres pueden requerir una IA. Los nombres internos sirven para buscar en el código.

Antes de confirmar revisa el archivo, la cuenta y el destino. Las órdenes de cierre, borrado, envío y apagado tienen efectos reales. Usa copias de prueba. Consulta [las órdenes adicionales](ordenes.md) y [las guías de uso](recetas.md).

[Álbum de Sora](#fotos_sora) · [Reloj, alarmas y temporizadores](#tiempo) · [Sistema y escritorios](#sistema) · [Aplicaciones y procesos](#apps) · [Navegación](#web) · [Pantalla y visión](#vision) · [Música y vídeo](#musica) · [Correo y portapapeles](#productividad) · [Calendario](#calendario) · [ChatGPT y copias web](#ia_web) · [Memoria](#memoria) · [Terminal, aplicaciones y actualizaciones](#terminal) · [Steam](#steam) · [Proyectos y archivos](#proyectos) · [Código](#codigo) · [Ejecución de proyectos](#ejecucion) · [Información del sistema](#entorno) · [Imágenes y documentos](#creativo) · [Fondos de pantalla](#fondos) · [Juegos](#juegos) · [Herramientas MCP](#mcp) · [Servicios y dispositivos](#conectores) · [Resumen del día](#manana) · [Control de ventanas](#escritorio)

<a id="fotos_sora"></a>
## Álbum de Sora

Vincula [Telegram](cuentas.md#telegram). Los retratos locales del personaje se envían al chat privado. La opción de álbum es independiente del modelo 3D.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`foto_sora`](../modulo_fotos_sora.py) | Envíame una foto de Sora por Telegram | álbum | `SORA_MODULO_FOTOS_SORA` · `SORA_ACCION_FOTO_SORA` | según parámetros · Telegram sí |

<a id="tiempo"></a>
## Reloj, alarmas y temporizadores

Usa la hora local. Deja Sora abierta para oír el aviso. Una alarma se fija para una hora concreta y un temporizador cuenta una duración.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`hora_actual`](../modulo_tiempo.py) | ¿Qué hora es? | reloj local | sin interruptor general | sin pregunta general · Telegram no |
| [`fecha_actual`](../modulo_tiempo.py) | ¿Qué día es hoy? | reloj local | sin interruptor general | sin pregunta general · Telegram no |
| [`tiempo_encendido`](../modulo_tiempo.py) | ¿Cuánto lleva encendida mi computadora? | sistema local, psutil | sin interruptor general | sin pregunta general · Telegram no |
| [`temporizador_crear`](../modulo_tiempo.py) | Pon un temporizador de dos minutos para el té | reloj local | sin interruptor general | sin pregunta general · Telegram sí |
| [`temporizador_cancelar`](../modulo_tiempo.py) | Cancela el temporizador del té | reloj local | sin interruptor general | sin pregunta general · Telegram sí |
| [`temporizador_estado`](../modulo_tiempo.py) | ¿Cuánto falta para que termine el temporizador? | reloj local | sin interruptor general | sin pregunta general · Telegram no |
| [`alarma_crear`](../modulo_tiempo.py) | Pon una alarma para las 18:30 | reloj local | sin interruptor general | sin pregunta general · Telegram sí |
| [`alarma_cancelar`](../modulo_tiempo.py) | Cancela la alarma de las 18:30 | reloj local | sin interruptor general | sin pregunta general · Telegram sí |
| [`alarma_estado`](../modulo_tiempo.py) | ¿Qué alarmas tengo? | reloj local | sin interruptor general | sin pregunta general · Telegram no |
| [`pomodoro`](../modulo_tiempo.py) | Inicia un pomodoro de 25 minutos | reloj local | `SORA_ACCION_POMODORO` | sin pregunta general · Telegram sí |
| [`cancelar_apagado`](../modulo_tiempo.py) | Cancela el apagado | reloj local | sin interruptor general | sin pregunta general · Telegram sí |

<a id="sistema"></a>
## Sistema y escritorios

Prueba primero una consulta de estado. El brillo depende del monitor y los cambios del teclado requieren una distribución disponible. Guarda tus documentos antes de interrumpir la sesión.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`volumen`](../modulo_sistema.py) | Pon el volumen al 30 por ciento | controladores del sistema, wpctl | `SORA_MODULO_SISTEMA` · `SORA_ACCION_VOLUMEN` | sin pregunta general · Telegram sí |
| [`silenciar`](../modulo_sistema.py) | Silencia el sonido | controladores del sistema, wpctl | `SORA_MODULO_SISTEMA` · `SORA_ACCION_SILENCIAR` | sin pregunta general · Telegram sí |
| [`brillo`](../modulo_sistema.py) | Baja el brillo al 50 por ciento | controladores del sistema, brightnessctl | `SORA_MODULO_SISTEMA` · `SORA_ACCION_BRILLO` | sin pregunta general · Telegram sí |
| [`estado_equipo`](../modulo_sistema.py) | ¿Cuánta batería y memoria me quedan? | sistema local | `SORA_MODULO_SISTEMA` · `SORA_ACCION_ESTADO_EQUIPO` | sin pregunta general · Telegram no |
| [`teclado_idioma`](../modulo_sistema.py) | Cambia el teclado a español | controladores del sistema | `SORA_MODULO_SISTEMA` · `SORA_ACCION_TECLADO_IDIOMA` | sin pregunta general |
| [`entorno_crear`](../modulo_sistema.py) | Crea un espacio de trabajo | Hyprland | `SORA_MODULO_SISTEMA` · `SORA_ACCION_ENTORNO_CREAR` | sin pregunta general · Telegram sí |
| [`entorno_ir`](../modulo_sistema.py) | Ve al espacio de trabajo 2 | Hyprland | `SORA_MODULO_SISTEMA` · `SORA_ACCION_ENTORNO_IR` | sin pregunta general · Telegram sí |
| [`entorno_eliminar`](../modulo_sistema.py) | Quita el espacio de trabajo actual | Hyprland | `SORA_MODULO_SISTEMA` · `SORA_ACCION_ENTORNO_ELIMINAR` | sí · Telegram sí |
| [`mover_app_a_entorno`](../modulo_sistema.py) | Mueve Firefox al espacio de trabajo 2 | Hyprland | `SORA_MODULO_SISTEMA` · `SORA_ACCION_MOVER_APP_A_ENTORNO` | sin pregunta general · Telegram sí |
| [`bloquear_pantalla`](../modulo_sistema.py) | Bloquea la pantalla | sesión local | `SORA_MODULO_SISTEMA` · `SORA_ACCION_BLOQUEAR_PANTALLA` | sin pregunta general · Telegram sí |
| [`filtro_luz_azul`](../modulo_sistema.py) | Activa la luz nocturna | controladores del sistema | `SORA_MODULO_SISTEMA` · `SORA_ACCION_FILTRO_LUZ_AZUL` | sin pregunta general · Telegram sí |
| [`vaciar_papelera`](../modulo_sistema.py) | Vacía la papelera | papelera local | `SORA_MODULO_SISTEMA` · `SORA_ACCION_VACIAR_PAPELERA` | sí |
| [`apagar_equipo`](../modulo_sistema.py) | Apaga la computadora | sesión local | `SORA_MODULO_SISTEMA` · `SORA_ACCION_APAGAR_EQUIPO` | sí · Telegram sí |
| [`reiniciar_equipo`](../modulo_sistema.py) | Reinicia el equipo | sesión local | `SORA_MODULO_SISTEMA` · `SORA_ACCION_REINICIAR_EQUIPO` | sí · Telegram sí |
| [`suspender_equipo`](../modulo_sistema.py) | Suspende el equipo | sesión local | `SORA_MODULO_SISTEMA` · `SORA_ACCION_SUSPENDER_EQUIPO` | sin pregunta general · Telegram sí |

<a id="apps"></a>
## Aplicaciones y procesos

Prueba con un programa instalado. Si hay varias ventanas guarda el trabajo antes de cerrarlas. Consulta procesos por CPU o RAM para saber qué aplicación está usando recursos.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`abrir_app`](../modulo_apps.py) | Abre la calculadora | sesión local | `SORA_MODULO_APPS` · `SORA_ACCION_ABRIR_APP` | sin pregunta general · Telegram sí |
| [`cerrar_app`](../modulo_apps.py) | Cierra la calculadora | sesión local | `SORA_MODULO_APPS` · `SORA_ACCION_CERRAR_APP` | sin pregunta general · Telegram sí |
| [`cerrar_todo`](../modulo_apps.py) | Cierra todas las ventanas | sesión local | `SORA_MODULO_APPS` · `SORA_ACCION_CERRAR_TODO` | sí |
| [`minimizar_todo`](../modulo_apps.py) | Muestra el escritorio | Hyprland | `SORA_MODULO_APPS` · `SORA_ACCION_MINIMIZAR_TODO` | sin pregunta general · Telegram sí |
| [`restaurar_ventanas`](../modulo_apps.py) | Restaura las ventanas | Hyprland | `SORA_MODULO_APPS` · `SORA_ACCION_RESTAURAR_VENTANAS` | sin pregunta general · Telegram sí |
| [`apps_instaladas`](../modulo_apps.py) | ¿Tengo instalado Krita? | sistema local | `SORA_MODULO_APPS` · `SORA_ACCION_APPS_INSTALADAS` | sin pregunta general · Telegram sí |
| [`procesos_top`](../modulo_apps.py) | ¿Qué tres procesos consumen más RAM? | sistema local | `SORA_MODULO_APPS` · `SORA_ACCION_PROCESOS_TOP` | sin pregunta general · Telegram sí |
| [`salir_de_sora`](../modulo_apps.py) | Cierra Sora | sesión local | sin interruptor general | sí |

<a id="web"></a>
## Navegación

Comprueba que puedes abrir el sitio en el navegador predeterminado. Una búsqueda envía la consulta al buscador.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`buscar_en_web`](../modulo_web.py) | Busca en internet cómo se forman las nubes | navegador | `SORA_MODULO_WEB` · `SORA_ACCION_BUSCAR_EN_WEB` | sin pregunta general · Telegram sí |
| [`abrir_pagina_web`](../modulo_web.py) | Abre wikipedia.org | navegador | `SORA_MODULO_WEB` · `SORA_ACCION_ABRIR_PAGINA_WEB` | sin pregunta general · Telegram sí |

<a id="vision"></a>
## Pantalla y visión

La captura guarda una imagen o la comparte en el canal solicitado. Describir la pantalla envía una imagen al proveedor configurado. Oculta información privada.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`describir_pantalla`](../modulo_vision.py) | ¿Qué ves en mi pantalla? | Gemini, grim, PIL | `SORA_MODULO_VISION` · `SORA_ACCION_DESCRIBIR_PANTALLA` | sí |
| [`captura_pantalla`](../modulo_vision.py) | Toma una captura de pantalla | sesión gráfica, grim | `SORA_MODULO_VISION` · `SORA_ACCION_CAPTURA_PANTALLA` | sí · Telegram sí |

<a id="musica"></a>
## Música y vídeo

Instala mpv y FFmpeg. Para listas que requieran una sesión consulta [YouTube](cuentas.md#youtube). La reproducción de fondo y la apertura de un vídeo son operaciones separadas.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`musica_fondo`](../modulo_musica.py) | Pon sonidos de lluvia | reproductor y servicio multimedia | `SORA_MODULO_MUSICA` · `SORA_ACCION_MUSICA_FONDO` | sin pregunta general · Telegram sí |
| [`musica_youtube`](../modulo_musica.py) | Busca música instrumental en YouTube | reproductor y servicio multimedia | `SORA_MODULO_MUSICA` · `SORA_ACCION_MUSICA_YOUTUBE` | sin pregunta general · Telegram sí |
| [`video_youtube`](../modulo_musica.py) | Abre un video sobre astronomía en YouTube | reproductor y servicio multimedia | `SORA_MODULO_MUSICA` · `SORA_ACCION_VIDEO_YOUTUBE` | sin pregunta general · Telegram sí |
| [`musica_control`](../modulo_musica.py) | Pausa la música | reproductor y servicio multimedia | `SORA_MODULO_MUSICA` | sin pregunta general · Telegram sí |

<a id="productividad"></a>
## Correo y portapapeles

Para el correo vincula [Google](cuentas.md#google) y revisa Correo. El borrador local es independiente de los [borradores en Gmail](ordenes.md#gmail). Comprueba el portapapeles antes de leerlo en voz alta.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`correo_abrir`](../modulo_productividad.py) | Abre Gmail | navegador | `SORA_MODULO_PRODUCTIVIDAD` · `SORA_ACCION_CORREO_ABRIR` | sin pregunta general |
| [`correo_resumen`](../modulo_productividad.py) | Resume mis correos sin leer | correo configurado | `SORA_MODULO_PRODUCTIVIDAD` · `SORA_ACCION_CORREO_RESUMEN` | sin pregunta general |
| [`leer_portapapeles`](../modulo_productividad.py) | Lee el portapapeles | portapapeles del sistema | `SORA_MODULO_PRODUCTIVIDAD` · `SORA_ACCION_LEER_PORTAPAPELES` | sin pregunta general |
| [`correo_leer`](../modulo_productividad.py) | Lee el primer correo sin leer | correo configurado | `SORA_MODULO_PRODUCTIVIDAD` · `SORA_ACCION_CORREO_LEER` | sin pregunta general |
| [`correo_borrador`](../modulo_productividad.py) | Prepara un borrador para prueba@example.org sobre la reunión | almacenamiento | `SORA_MODULO_PRODUCTIVIDAD` · `SORA_ACCION_CORREO_BORRADOR` | sin pregunta general |

<a id="calendario"></a>
## Calendario

El cálculo de días usa el reloj del equipo. Para eventos vincula [Google Calendar](cuentas.md#google). Verifica fecha, zona horaria y título antes de confirmar.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`calendario_crear`](../modulo_calendario.py) | Agenda Revisión de proyecto mañana a las 17:00 | Google Calendar | `SORA_MODULO_CALENDARIO` · `SORA_ACCION_CALENDARIO_CREAR` | sin pregunta general · Telegram sí |
| [`calendario_consultar`](../modulo_calendario.py) | ¿Qué tengo mañana en mi calendario? | Google Calendar | `SORA_MODULO_CALENDARIO` · `SORA_ACCION_CALENDARIO_CONSULTAR` | sin pregunta general · Telegram sí |
| [`calendario_borrar`](../modulo_calendario.py) | Elimina el evento de prueba Revisión de proyecto de mañana | Google Calendar | `SORA_MODULO_CALENDARIO` · `SORA_ACCION_CALENDARIO_BORRAR` | sin pregunta general · Telegram sí |
| [`dias_hasta`](../modulo_calendario.py) | ¿Cuántos días faltan para Navidad? | reloj local | `SORA_MODULO_CALENDARIO` · `SORA_ACCION_DIAS_HASTA` | sin pregunta general · Telegram no |

<a id="ia_web"></a>
## ChatGPT y copias web

Prepara el [perfil de ChatGPT](cuentas.md#chatgpt). Para una copia web habilita también Copias de páginas web y revisa los archivos descargados.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`consultar_chatgpt`](../modulo_ia_web.py) | Consulta ChatGPT sobre astronomía | navegador y sesión | `SORA_MODULO_IA_WEB` · `SORA_ACCION_CONSULTAR_CHATGPT` | sin pregunta general |
| [`chatgpt_releer`](../modulo_ia_web.py) | Lee la última respuesta de ChatGPT | navegador y sesión | `SORA_MODULO_IA_WEB` · `SORA_ACCION_CHATGPT_RELEER` | sin pregunta general |
| [`chatgpt_sesion`](../modulo_ia_web.py) | Comprueba mi sesión de ChatGPT | navegador y sesión | `SORA_MODULO_IA_WEB` · `SORA_ACCION_CHATGPT_SESION` | sin pregunta general |
| [`web_copia`](../modulo_ia_web.py) | Guarda una copia de https://example.org | navegador | `SORA_MODULO_IA_WEB` · `SORA_ACCION_WEB_COPIA` · `SORA_COPIAS_WEB` | sin pregunta general |

<a id="memoria"></a>
## Memoria

Las preferencias y recuerdos quedan en el equipo. Para distinguir recuerdos, historial visible y conversaciones guardadas consulta [Memoria](memoria.md).

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`recordar`](../modulo_memoria.py) | Recuerda que prefiero té | almacenamiento local | `SORA_ACCION_RECORDAR` · `SORA_MEMORIA` | sin pregunta general · Telegram sí |
| [`olvidar`](../modulo_memoria.py) | Olvida mi preferencia de té | almacenamiento local | `SORA_ACCION_OLVIDAR` · `SORA_MEMORIA` | sin pregunta general · Telegram sí |
| [`corregir_recuerdo`](../modulo_memoria.py) | Corrige mi bebida favorita a café | almacenamiento local | `SORA_ACCION_CORREGIR_RECUERDO` · `SORA_MEMORIA` | sin pregunta general · Telegram sí |
| [`que_sabes_de_mi`](../modulo_memoria.py) | ¿Qué sabes de mí? | almacenamiento local | `SORA_ACCION_QUE_SABES_DE_MI` · `SORA_MEMORIA` | sin pregunta general · Telegram sí |

<a id="terminal"></a>
## Terminal, aplicaciones y actualizaciones

Estas órdenes dependen de la terminal y el gestor de paquetes disponibles en tu distribución. Revisa el comando exacto. Evita compartir el historial, que puede contener rutas o credenciales.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`terminal_ejecutar`](../modulo_terminal.py) | Ejecuta en la terminal python3 --version | terminal | `SORA_MODULO_TERMINAL` · `SORA_ACCION_TERMINAL_EJECUTAR` | según parámetros |
| [`terminal_visible`](../modulo_terminal.py) | Abre una terminal visible y muestra la versión de Python | terminal | `SORA_MODULO_TERMINAL` · `SORA_ACCION_TERMINAL_VISIBLE` | según parámetros |
| [`terminal_teclear`](../modulo_terminal.py) | Por seguridad se rechaza la escritura en terminales abiertas. Usa una terminal nueva. | terminal | `SORA_MODULO_TERMINAL` · `SORA_ACCION_TERMINAL_TECLEAR` | según parámetros |
| [`terminal_historial`](../modulo_terminal.py) | ¿Cuál fue mi último comando en la terminal? | terminal | `SORA_MODULO_TERMINAL` · `SORA_ACCION_TERMINAL_HISTORIAL` | sin pregunta general |
| [`terminal_trabajos`](../modulo_terminal.py) | ¿Hay tareas de terminal en curso? | terminal | `SORA_MODULO_TERMINAL` · `SORA_ACCION_TERMINAL_TRABAJOS` | sin pregunta general |
| [`paquete_buscar`](../modulo_terminal.py) | Busca el paquete Krita | gestor de paquetes | `SORA_MODULO_TERMINAL` · `SORA_ACCION_PAQUETE_BUSCAR` | sin pregunta general |
| [`paquete_instalar`](../modulo_terminal.py) | Instala el primer resultado de la búsqueda | gestor de paquetes | `SORA_MODULO_TERMINAL` · `SORA_ACCION_PAQUETE_INSTALAR` | sin pregunta general |
| [`paquete_desinstalar`](../modulo_terminal.py) | Desinstala el paquete de prueba que elegí | gestor de paquetes | `SORA_MODULO_TERMINAL` · `SORA_ACCION_PAQUETE_DESINSTALAR` | según parámetros |
| [`sistema_actualizar`](../modulo_terminal.py) | Busca actualizaciones del sistema | gestor de paquetes | `SORA_MODULO_TERMINAL` · `SORA_ACCION_SISTEMA_ACTUALIZAR` | según parámetros |

<a id="steam"></a>
## Steam

Inicia el cliente con tu cuenta. En [Conexiones](servicios.md#steam) comprueba la clave y la visibilidad de la biblioteca. Las operaciones sociales están en [Órdenes especiales](ordenes.md#especiales).

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`steam_consulta`](../modulo_steam.py) | ¿Qué juegos tengo en Steam? | Steam | `SORA_MODULO_STEAM` · `SORA_ACCION_STEAM_CONSULTA` | sin pregunta general |

<a id="proyectos"></a>
## Proyectos y archivos

Primero inicia o retoma un proyecto. Las operaciones siguientes utilizan su carpeta activa. Comprueba la ruta antes de crear archivos y guarda una copia antes de modificarlos.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`proyecto_iniciar`](../modulo_proyectos.py) | Inicia un proyecto llamado bitacora | sistema de archivos | `SORA_MODULO_PROYECTOS` · `SORA_ACCION_PROYECTO_INICIAR` | según parámetros |
| [`proyecto_salir`](../modulo_proyectos.py) | Sal del proyecto | sistema de archivos | `SORA_MODULO_PROYECTOS` · `SORA_ACCION_PROYECTO_SALIR` | sin pregunta general · Telegram sí |
| [`carpeta_abrir`](../modulo_proyectos.py) | Abre la carpeta Documentos | sistema de archivos | `SORA_MODULO_PROYECTOS` · `SORA_ACCION_CARPETA_ABRIR` | sin pregunta general |
| [`proyecto_entrar`](../modulo_proyectos.py) | Entra en la carpeta notas del proyecto | sistema de archivos | `SORA_MODULO_PROYECTOS` · `SORA_ACCION_PROYECTO_ENTRAR` | sin pregunta general |
| [`proyecto_subir`](../modulo_proyectos.py) | Sube un nivel en el proyecto | sistema de archivos | `SORA_MODULO_PROYECTOS` · `SORA_ACCION_PROYECTO_SUBIR` | sin pregunta general |
| [`proyecto_estado`](../modulo_proyectos.py) | ¿En qué proyecto estoy? | sistema de archivos | `SORA_MODULO_PROYECTOS` · `SORA_ACCION_PROYECTO_ESTADO` | sin pregunta general · Telegram sí |
| [`crear_carpeta`](../modulo_proyectos.py) | Crea una carpeta llamada notas | almacenamiento | `SORA_MODULO_PROYECTOS` · `SORA_ACCION_CREAR_CARPETA` | sí |
| [`crear_archivo`](../modulo_proyectos.py) | Crea un archivo llamado ejemplo.txt | almacenamiento | `SORA_MODULO_PROYECTOS` · `SORA_ACCION_CREAR_ARCHIVO` | sí |

<a id="codigo"></a>
## Código

Trabaja en una copia. Configura [una IA](cuentas.md#ia) o Codestral. El código y las imágenes que uses para corregir errores pueden enviarse a un proveedor.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`codigo_escribir`](../modulo_codigo.py) | Crea saludo.py para imprimir Hola | proveedor de IA | `SORA_MODULO_CODIGO` · `SORA_ACCION_CODIGO_ESCRIBIR` | según parámetros |
| [`codigo_modificar`](../modulo_codigo.py) | Modifica saludo.py para saludar por nombre | proveedor de IA | `SORA_MODULO_CODIGO` · `SORA_ACCION_CODIGO_MODIFICAR` | sí |
| [`codigo_arreglar`](../modulo_codigo.py) | Corrige el error de sintaxis de saludo.py | proveedor de IA | `SORA_MODULO_CODIGO` · `SORA_ACCION_CODIGO_ARREGLAR` · `SORA_MODULO_EJECUCION` | según parámetros |
| [`codigo_arreglar_visual`](../modulo_codigo.py) | Usa la captura del error para corregir saludo.py | proveedor de IA | `SORA_MODULO_CODIGO` · `SORA_ACCION_CODIGO_ARREGLAR_VISUAL` · `SORA_MODULO_VISION` | sí |
| [`imagen_ver`](../modulo_codigo.py) | Muéstrame ejemplo.png | visor o proveedor de IA | `SORA_MODULO_CODIGO` · `SORA_ACCION_IMAGEN_VER` | sin pregunta general |
| [`codigo_deshacer`](../modulo_codigo.py) | Deshaz el último cambio de código | almacenamiento | `SORA_MODULO_CODIGO` · `SORA_ACCION_CODIGO_DESHACER` | sin pregunta general |
| [`codigo_explicar`](../modulo_codigo.py) | Explícame saludo.py | visor o proveedor de IA | `SORA_MODULO_CODIGO` · `SORA_ACCION_CODIGO_EXPLICAR` | sin pregunta general |

<a id="ejecucion"></a>
## Ejecución de proyectos

Revisa el proyecto y sus dependencias antes de ejecutar. Un comando se ejecuta con los permisos de tu cuenta. Para guardar versiones necesitas Git.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`codigo_ejecutar`](../modulo_ejecucion.py) | Ejecuta saludo.py | intérprete | `SORA_MODULO_EJECUCION` · `SORA_ACCION_CODIGO_EJECUTAR` | según parámetros |
| [`dependencia_instalar`](../modulo_ejecucion.py) | Instala Pillow en el entorno del proyecto | gestor de paquetes | `SORA_MODULO_EJECUCION` · `SORA_ACCION_DEPENDENCIA_INSTALAR` | según parámetros |
| [`proyecto_guardar_version`](../modulo_ejecucion.py) | Guarda una versión del proyecto con el mensaje Primera prueba | almacenamiento | `SORA_MODULO_EJECUCION` · `SORA_ACCION_PROYECTO_GUARDAR_VERSION` | sin pregunta general |

<a id="entorno"></a>
## Información del sistema

Consulta el sistema antes de elegir un instalador o informar de un fallo. Omite identificadores privados al compartir el resultado.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`entorno_info`](../modulo_entorno.py) | ¿Qué sistema operativo uso? | sistema local | `SORA_ACCION_ENTORNO_INFO` | sin pregunta general · Telegram no |

<a id="creativo"></a>
## Imágenes y documentos

Para las conversiones revisa [Componentes](componentes.md) y ejecuta el diagnóstico creativo. Elige una copia de entrada y comprueba el archivo creado antes de usarlo.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`imagen_crear`](../modulo_creativo.py) | Crea una imagen de un faro al amanecer | motor según formato | `SORA_MODULO_CREATIVO` · `SORA_ACCION_IMAGEN_CREAR` | sin pregunta general |
| [`imagen_editar`](../modulo_creativo.py) | Redimensiona foto.png a 640 píxeles | motor según formato | `SORA_MODULO_CREATIVO` · `SORA_ACCION_IMAGEN_EDITAR` | sin pregunta general |
| [`video_editar`](../modulo_creativo.py) | Recorta los primeros diez segundos de muestra.mp4 | motor según formato, ffmpeg | `SORA_MODULO_CREATIVO` · `SORA_ACCION_VIDEO_EDITAR` | sin pregunta general |
| [`documento_crear`](../modulo_creativo.py) | Crea un PDF con tres ideas para estudiar | motor según formato | `SORA_MODULO_CREATIVO` · `SORA_ACCION_DOCUMENTO_CREAR` | sin pregunta general · Telegram sí |
| [`documento_convertir`](../modulo_creativo.py) | Convierte notas.docx a PDF | motor según formato | `SORA_MODULO_CREATIVO` · `SORA_ACCION_DOCUMENTO_CONVERTIR` | sin pregunta general |
| [`creativo_diagnostico`](../modulo_creativo.py) | ¿Qué herramientas tengo para crear documentos? | sistema local | `SORA_MODULO_CREATIVO` · `SORA_ACCION_CREATIVO_DIAGNOSTICO` | sin pregunta general · Telegram sí |
| [`convertir_paginas`](../modulo_creativo.py) | Convierte la primera página de informe.pdf en imagen | motor según formato | `SORA_MODULO_CREATIVO` · `SORA_ACCION_CONVERTIR_PAGINAS` | sin pregunta general |

<a id="fondos"></a>
## Fondos de pantalla

Requiere el entorno de fondos de Linux. Prepara la carpeta y el reproductor en [Configuración](configuracion.md#música-y-fondos). Marcar un fondo como excluido lo aparta de la rotación.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`fondo_cambiar`](../modulo_fondos.py) | Cambia el fondo de pantalla | escritorio | `SORA_MODULO_FONDOS` · `SORA_ACCION_FONDO_CAMBIAR` | sin pregunta general · Telegram sí |
| [`fondo_automatico`](../modulo_fondos.py) | Activa el cambio automático de fondo | escritorio | `SORA_MODULO_FONDOS` | sin pregunta general · Telegram sí |
| [`fondo_marcar`](../modulo_fondos.py) | Marca el fondo actual como favorito | escritorio | `SORA_MODULO_FONDOS` · `SORA_ACCION_FONDO_MARCAR` | sin pregunta general · Telegram sí |
| [`fondo_info`](../modulo_fondos.py) | ¿Cuál es mi fondo actual? | escritorio | `SORA_MODULO_FONDOS` · `SORA_ACCION_FONDO_INFO` | sin pregunta general · Telegram no |
| [`fondo_video`](../modulo_fondos.py) | Pausa el video de fondo | escritorio | `SORA_MODULO_FONDOS` · `SORA_ACCION_FONDO_VIDEO` | sin pregunta general · Telegram sí |
| [`fondo_colores`](../modulo_fondos.py) | Activa los colores dinámicos | escritorio | `SORA_MODULO_FONDOS` · `SORA_ACCION_FONDO_COLORES` | sin pregunta general · Telegram sí |
| [`fondo_reiniciar`](../modulo_fondos.py) | Reinicia el fondo de pantalla | escritorio | `SORA_MODULO_FONDOS` · `SORA_ACCION_FONDO_REINICIAR` | sin pregunta general · Telegram sí |

<a id="juegos"></a>
## Juegos

Empieza una partida y escribe una jugada. Para ahorcado y cinco letras consulta [Acompañante](acompanante.md).

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`jugar_piedra_papel_tijera`](../modulo_juegos.py) | Juguemos piedra, papel o tijera | sesión | `SORA_MODULO_JUEGOS` · `SORA_ACCION_JUGAR_PIEDRA_PAPEL_TIJERA` | sin pregunta general · Telegram no |

<a id="mcp"></a>
## Herramientas MCP

Activa MCP y el perfil concreto. Para probar hora escribe `mcp tiempo`. En [Blender](servicios.md#blender) conecta el complemento antes de abrir la escena de pruebas.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`mcp`](../modulo_mcp.py) | Lista las herramientas MCP disponibles | servidor MCP configurado | `SORA_ACCION_MCP` · `SORA_MCP` | según parámetros |
| [`blender`](../modulo_mcp.py) | Describe la escena de Blender | Blender y MCP | `SORA_ACCION_BLENDER` · `SORA_MCP` · `SORA_BLENDER` | según parámetros |

<a id="conectores"></a>
## Servicios y dispositivos

Elige el componente en [Descargas](componentes.md) y completa [Conexiones](servicios.md). También puedes probar los [atajos directos](ordenes.md#conector) sin depender de la interpretación de una IA.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`estado_historial`](../modulo_conectores.py) | ¿Está activo el registro de actividad? | Screenpipe o ActivityWatch | `SORA_ACCION_ESTADO_HISTORIAL` | según parámetros · Telegram no |
| [`tiempo_por_aplicacion`](../modulo_conectores.py) | ¿Cuánto tiempo usé Firefox hoy? | Screenpipe o ActivityWatch | `SORA_ACCION_TIEMPO_POR_APLICACION` | según parámetros · Telegram no |
| [`registro_pantalla`](../modulo_conectores.py) | Consulta el estado de Screenpipe | Screenpipe, ActivityWatch u OBS | `SORA_ACCION_REGISTRO_PANTALLA` | según parámetros · Telegram según operación |
| [`registro_ventanas`](../modulo_conectores.py) | Detén el registro de ventanas | Screenpipe, ActivityWatch u OBS | `SORA_ACCION_REGISTRO_VENTANAS` | según parámetros · Telegram según operación |
| [`buscar_en_historial_pantalla`](../modulo_conectores.py) | Busca astronomía en mi historial de pantalla | Screenpipe o ActivityWatch | `SORA_ACCION_BUSCAR_EN_HISTORIAL_PANTALLA` | según parámetros · Telegram sí |
| [`ventanas_recientes`](../modulo_conectores.py) | ¿Qué ventanas usé recientemente? | Screenpipe o ActivityWatch | `SORA_ACCION_VENTANAS_RECIENTES` | según parámetros · Telegram sí |
| [`transcribir_audio`](../modulo_conectores.py) | Transcribe muestra.wav | motor de voz, OCR o traducción | `SORA_ACCION_TRANSCRIBIR_AUDIO` | según parámetros |
| [`leer_manga`](../modulo_conectores.py) | Lee el texto japonés de pagina.png | motor de voz, OCR o traducción | `SORA_ACCION_LEER_MANGA` | según parámetros |
| [`extraer_texto_imagen`](../modulo_conectores.py) | Extrae el texto de cartel.png | motor de voz, OCR o traducción | `SORA_ACCION_EXTRAER_TEXTO_IMAGEN` | según parámetros |
| [`traducir_local`](../modulo_conectores.py) | Traduce buenos días al inglés sin conexión | motor de voz, OCR o traducción | `SORA_ACCION_TRADUCIR_LOCAL` | según parámetros · Telegram sí |
| [`telefono_vinculado`](../modulo_conectores.py) | ¿Cuánta batería tiene mi móvil? | KDE Connect | `SORA_ACCION_TELEFONO_VINCULADO` | según parámetros · Telegram sí |
| [`compartir_archivo_local`](../modulo_conectores.py) | Comparte ejemplo.txt por LocalSend | LocalSend, Telegram o Discord | `SORA_ACCION_COMPARTIR_ARCHIVO_LOCAL` | según parámetros · Telegram sí |
| [`buscar_duplicados`](../modulo_conectores.py) | Busca duplicados en la carpeta de prueba | Czkawka | `SORA_ACCION_BUSCAR_DUPLICADOS` | según parámetros |
| [`grabacion_obs`](../modulo_conectores.py) | ¿Está grabando OBS? | Screenpipe, ActivityWatch u OBS | `SORA_ACCION_GRABACION_OBS` | según parámetros · Telegram sí |
| [`notificar_ntfy`](../modulo_conectores.py) | Envíame por ntfy el aviso Prueba | servicio configurado | `SORA_ACCION_NOTIFICAR_NTFY` | según parámetros · Telegram sí |
| [`notificar_apprise`](../modulo_conectores.py) | Envía una notificación de prueba con Apprise | servicio configurado | `SORA_ACCION_NOTIFICAR_APPRISE` | según parámetros · Telegram sí |
| [`archivo_discord`](../modulo_conectores.py) | Envía ejemplo.txt al canal de Discord | LocalSend, Telegram o Discord | `SORA_ACCION_ARCHIVO_DISCORD` | según parámetros |
| [`enviar_discord`](../modulo_conectores.py) | Envía Prueba al canal de Discord | servicio configurado | `SORA_ACCION_ENVIAR_DISCORD` | según parámetros · Telegram sí |
| [`actividad_discord`](../modulo_conectores.py) | Muestra Estudiando como actividad en Discord | servicio configurado | `SORA_ACCION_ACTIVIDAD_DISCORD` | según parámetros · Telegram sí |
| [`enchufe_kasa`](../modulo_conectores.py) | ¿Está encendido mi enchufe Kasa? | dispositivo configurado | `SORA_ACCION_ENCHUFE_KASA` | según parámetros · Telegram sí |
| [`enchufe_tuya`](../modulo_conectores.py) | Consulta el estado de mi enchufe Tuya | dispositivo configurado | `SORA_ACCION_ENCHUFE_TUYA` | según parámetros · Telegram sí |
| [`teclado_omen`](../modulo_conectores.py) | Cambia el teclado OMEN a azul | dispositivo configurado | `SORA_ACCION_TECLADO_OMEN` | según parámetros · Telegram sí |
| [`color_rgb`](../modulo_conectores.py) | Pon las luces RGB en azul | dispositivo configurado | `SORA_ACCION_COLOR_RGB` | según parámetros · Telegram sí |
| [`ajedrez_jugadas_legales`](../modulo_conectores.py) | ¿Qué jugadas son legales después de e4 e5? | chess o Stockfish | `SORA_ACCION_AJEDREZ_JUGADAS_LEGALES` | según parámetros · Telegram sí |
| [`ajedrez_mejor_jugada`](../modulo_conectores.py) | Analiza con Stockfish e4 e5 | chess o Stockfish | `SORA_ACCION_AJEDREZ_MEJOR_JUGADA` | según parámetros · Telegram sí |
| [`buscar_servidores_mcp`](../modulo_conectores.py) | Busca servidores MCP de calendario | catálogo MCP | `SORA_ACCION_BUSCAR_SERVIDORES_MCP` | según parámetros · Telegram sí |
| [`enviar_al_telefono`](../modulo_conectores.py) | Envía ejemplo.txt a mi teléfono | KDE Connect | `SORA_ACCION_ENVIAR_AL_TELEFONO` | según parámetros |
| [`volumen_telefono`](../modulo_conectores.py) | Pon el volumen del móvil al 30 por ciento | KDE Connect | `SORA_ACCION_VOLUMEN_TELEFONO` | según parámetros · Telegram sí |

<a id="manana"></a>
## Resumen del día

Configura las coordenadas en [Clima](servicios.md#clima). Revisa Correo y Calendario para incluir datos personales y activa Resumen al iniciar solo si quieres que se ejecute automáticamente.

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`resumen_matutino`](../modulo_manana.py) | Dame el resumen de hoy | fuentes configuradas | `SORA_ACCION_RESUMEN_MATUTINO` · `SORA_RESUMEN` | sin pregunta general |

<a id="escritorio"></a>
## Control de ventanas

Empieza con una consulta de ventanas. Revisa el destino antes de enfocar o escribir. Usa «Detén el escritorio» para pausar el control. Para Telegram sigue [la guía específica](cuentas.md#telegram).

| Función y código | Ejemplo | Preparación | Activación | Confirmación |
|---|---|---|---|---|
| [`escritorio`](../modulo_escritorio.py) | Lista los controles de la ventana | accesibilidad | `SORA_ACCION_ESCRITORIO` · `SORA_ESCRITORIO` | según parámetros |
