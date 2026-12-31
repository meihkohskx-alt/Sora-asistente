# Fase 0 · Rendimiento del modo 4

Mediciones del 25 de diciembre de 2026 en la sesión gráfica local. Cada celda muestra la media antes → después de instrumentar los turnos.

| Estado | Proceso | CPU % | RSS MiB | GPU GFX % |
|---|---|---:|---:|---:|
| Reposo | Sora | 0,50 → 0,33 | 158,37 → 158,43 | sin contador |
| Reposo | Visor | 18,15 → 16,15 | 860,24 → 858,63 | 7,27 → 7,05 |
| Voz | Sora | 1,17 → 1,00 | 165,85 → 166,07 | sin contador |
| Voz | Visor | 23,31 → 22,32 | 864,40 → 862,40 | 9,07 → 8,77 |

Ejecuta `.venv/bin/python medir_rendimiento.py` con el escritorio abierto y sin otra Sora. Abre y cierra su propio visor. Carga Sora sin sus bucles de fondo ni micrófono, espera 10 s y toma 12 muestras cada medio segundo por estado. Usa eSpeak local, sincronización labial y salida SDL silenciosa. Una corrida por versión sirve de referencia, sin demostrar una mejora. El primer audio de prueba comenzó a los 224 ms desde la llamada de prueba, sin reconocimiento ni consulta al modelo.

CPU de 100 % equivale a un núcleo. El visor incluye sus subprocesos y la suma RSS puede contar memoria compartida varias veces. GFX usa el incremento de drm-engine-gfx por cliente en /proc/PID/fdinfo dividido por el tiempo transcurrido. Mide actividad gráfica atribuible, sin identificar la tarjeta ni medir toda la GTX. Un contador ausente no implica consumo cero.

## Tiempos de uso real

Ejecuta `.venv/bin/python sora.py 4` y pregunta la hora por texto y por voz. Busca `[Tiempos ms]` en la terminal. Para apagar este registro agrega `SORA_METRICAS=0` a .env y reinicia. Se mantienen los avisos anteriores.

- escuchar incluye espera de frase y reconocimiento del clip aceptado, sin calibración.
- entender suma el tiempo de procesamiento fuera de habilidades y respuestas, incluida la espera del enrutador.
- ejecutar suma las habilidades sin contar el tiempo dentro de hablar.
- primer_audio mide desde la entrada de la orden ya reconocida hasta el primer play de pygame. No mide la latencia física del altavoz.
- total va desde esa misma entrada hasta terminar el turno. Un guion indica dato no disponible, por ejemplo texto sin micrófono, voz desactivada o eSpeak directo sin pygame.

## Pruebas

Antes de editar, test_sora tuvo 23 éxitos de 24. test_insiste_cada_vez_menos_y_luego_calla esperaba 10 intervenciones y obtuvo 5. Después hubo 26 éxitos de 27 con el mismo fallo. En la suite adicional tests/ hubo 20 éxitos de 25 tras adaptar el entorno de prueba. Quedan pendientes test_trato_y_humor, test_espera_real_del_registro, test_saludo_con_pregunta_y_voz_apagada, test_no_insiste y test_borrador_y_confirmacion_aplazan. No hay medición previa de esa suite.

## Fase 1 · Solo voz durante los juegos

En el modo 4, Sora revisa los procesos cada dos segundos. Detecta PGR.exe, StarRail.exe y Wuthering Waves.exe, además de Client-Win64-Shipping.exe cuando la ruta corresponde a Wuthering Waves. No se activa por pantalla completa ni por abrir solo Steam o el launcher. Si Sora arranca mientras juegas, aplaza la carga del avatar.

Prueba con el micrófono y el altavoz activados. Abre uno de los juegos, minimízalo y pregunta «Sora, ¿qué hora es?». La ventana debe seguir oculta hasta dos revisiones consecutivas sin juegos (unos 2 a 4 segundos tras cerrar el último). El cambio conserva el historial, la configuración de voz y el estado del micrófono. El fondo y las demás funciones siguen como estaban. Para desactivar la detección pon `SORA_MODO_JUEGO=0` en .env y reinicia.

Prueba en Hyprland con el visor real y un proceso simulado llamado PGR.exe. Se comprobó la desaparición y reaparición de la ventana por PID. En seis segundos oculto, el visor registró 0,00 % CPU, 856,91 MiB RSS y 0,00 % GFX frente a 16,15 %, 858,63 MiB y 7,05 % en reposo visible en fase 0. Se conserva el modelo en memoria. Esta prueba aisló el visor, sin juego real, micrófono ni síntesis de voz.

## Fase 2 · Voz

Mismo protocolo local y salida silenciosa de la fase 0. El micrófono estaba deshabilitado, por lo que esta comparación no mide el coste de Silero, Vosk ni la cancelación de eco.

| Estado | Proceso | CPU % | RSS MiB | GFX % |
|---|---|---:|---:|---:|
| Reposo | Sora | 0,50 | 158,98 | sin contador |
| Reposo | Visor | 15,65 | 858,61 | 6,45 |
| Voz | Sora | 1,00 | 166,40 | sin contador |
| Voz | Visor | 21,98 | 862,56 | 8,47 |

El primer audio de eSpeak en la prueba completa tardó 326 ms frente a 224 ms en fase 0. Una sola corrida no demuestra una mejora de latencia. En otra prueba aislada con dos oraciones sintéticas y reproducción silenciosa se midieron 72 ms en la primera pasada y 49 ms al reutilizar la caché. Hubo dos síntesis en total para cuatro oraciones reproducidas. Sin mediciones de Gemini ni Edge.

## Fase 3 · Selección y tareas

Con el protocolo de la fase 0 y sin una tarea activa, las medias fueron las siguientes. Una muestra corta por estado no permite atribuir variaciones al selector.

| Estado | Proceso | CPU % | RSS MiB | GFX % |
|---|---|---:|---:|---:|
| Reposo | Sora | 0,50 | 160,06 | sin contador |
| Reposo | Visor | 17,65 | 861,99 | 6,92 |
| Voz | Sora | 1,17 | 167,67 | sin contador |
| Voz | Visor | 23,65 | 866,34 | 10,24 |

En ocho órdenes simuladas con 97 habilidades, modo avatar y 1.800 caracteres de contexto, el primer mensaje de sistema midió entre 7.495 y 10.038 caracteres. La plantilla anterior más el catálogo sumaban unos 39.600 antes de añadir contexto y personalidad. El segundo intento con todas las firmas midió 5.096 caracteres. No son conteos de tokens. Para Groq se quitan pares antiguos de historial y se evita enviar mensajes del selector que superen el presupuesto local de 13.500 caracteres incluso sin historial. No se gastó cuota para comprobar el límite remoto.

Las 12 pruebas de la fase pasaron. Resultado global de test_sora, 48 de 49. En tests/ pasaron 20 de 25. Persisten los fallos registrados en fase 0.

## Fase 4 · Memoria y aprendizaje

Prueba de modo 4 sin consultar recuerdos ni ejecutar habilidades durante el muestreo. Se mantiene el protocolo de la fase 0. Los valores muestran fase 0 instrumentada → fase 4.

| Estado | Proceso | CPU % | RSS MiB | GFX % |
|---|---|---:|---:|---:|
| Reposo | Sora | 0,33 → 0,33 | 158,43 → 160,36 | sin contador |
| Reposo | Visor | 16,15 → 17,15 | 858,63 → 872,39 | 7,05 → 7,07 |
| Voz | Sora | 1,00 → 1,17 | 166,07 → 167,96 | sin contador |
| Voz | Visor | 22,32 → 26,98 | 862,40 → 875,46 | 8,77 → 8,44 |

Primer audio de eSpeak en 289 ms. Una sola corrida no permite atribuir el aumento de CPU del visor a los cambios de memoria. FTS5 recuperó el dato correcto en primera posición en diez preguntas con palabras relacionadas y no devolvió datos para una pregunta ajena. No se evaluó Mem0. Se verificó la copia de migración y se abrió la base en un segundo proceso. Pasaron las 12 pruebas nuevas, 60 de 61 en test_sora y 20 de 25 en tests/. Persisten los fallos anteriores de conversación e iniciativa.

## Fase 5 · Integraciones

Protocolo de la fase 0 con Telegram apagado y sin peticiones a servicios durante la medición. Fase 0 instrumentada → fase 5.

| Estado | Proceso | CPU % | RSS MiB | GFX % |
|---|---|---:|---:|---:|
| Reposo | Sora | 0,33 → 0,50 | 158,43 → 162,55 | sin contador |
| Reposo | Visor | 16,15 → 16,65 | 858,63 → 854,60 | 7,05 → 7,11 |
| Voz | Sora | 1,00 → 1,33 | 166,07 → 170,13 | sin contador |
| Voz | Visor | 22,32 → 22,98 | 862,40 → 858,68 | 8,77 → 9,19 |

Primer audio de eSpeak a los 299 ms. Las cifras no miden una conversión, el uso de Blender ni el navegador. Se probaron las exportaciones de Chromium sobre una página local sin conexión, el protocolo MCP con un servidor de prueba y la lista real de herramientas de Blender MCP. No se editó una escena. Las fuentes públicas del resumen respondieron. Google y Telegram se probaron con datos simulados sin enviar mensajes.

## Fase 6

Fase 0 instrumentada → fase 6 con el mismo protocolo local, audio silenciado y sin micrófono.

| Estado | Proceso | CPU % | RSS MiB | GFX % |
|---|---|---:|---:|---:|
| Reposo | Sora | 0,33 → 0,33 | 158,43 → 163,30 | sin contador |
| Reposo | Visor | 16,15 → 14,98 | 858,63 → 860,02 | 7,05 → 6,76 |
| Voz | Sora | 1,00 → 1,33 | 166,07 → 170,88 | sin contador |
| Voz | Visor | 22,32 → 22,48 | 862,40 → 863,95 | 8,77 → 9,30 |

Primer audio a los 87 ms. Una sola medición no permite atribuir variaciones pequeñas a esta fase. No había juegos abiertos ni acciones AT-SPI durante la muestra. El puente se lanza solo al solicitar una operación. Por separado se validaron lectura de controles, escritura con acento, cambio de casilla y bloqueo de contraseña en una ventana GTK temporal.

## Fase 7

Fase 0 instrumentada → fase 7. Mismo protocolo con fondo opaco, sin micrófono, con audio local silenciado y sin juego real.

| Estado | Proceso | CPU % | RSS MiB | GFX % |
|---|---|---:|---:|---:|
| Reposo | Sora | 0,33 → 0,33 | 158,43 → 163,21 | sin contador |
| Reposo | Visor | 16,15 → 16,48 | 858,63 → 859,78 | 7,05 → 6,14 |
| Voz | Sora | 1,00 → 1,33 | 166,07 → 170,77 | sin contador |
| Voz | Visor | 22,32 → 23,14 | 862,40 → 863,82 | 8,77 → 8,07 |

Primer audio a los 89 ms. La muestra no mide el coste de la máscara transparente. En una prueba independiente con un proceso temporal llamado PGR.exe el visor se ocultó, marcó 0 % de CPU y GFX y mantuvo 932,55 MiB RSS. El contador anotó 10 segundos y el visor volvió a mostrarse. Estas pruebas no miden FPS de juegos.

Con fondo transparente y máscara activa, en una prueba independiente del visor en reposo, se midieron 20,15 % CPU, 861,11 MiB RSS y 6,21 % GFX. Frente a la muestra opaca se observaron 3,67 puntos más de CPU. La comparación incluye el cambio de fondo y no aísla solo la máscara.

## Fase 8 · Diagnóstico aislado de OpenANI-1

[Resultados y protocolo](openani.md). La referencia instrumentada de fase 0 para Sora en reposo y voz fue 0,33 y 1,00 % CPU, con 158,43 y 166,07 MiB RSS. El visor consumió 16,15 y 22,32 % CPU, 858,63 y 862,40 MiB y 7,05 y 8,77 % GFX. El productor por separado consumió 40,8 % CPU en reposo y 132,4–147,2 % con voz, con un máximo observado de 633,7 MiB RSS. Se usó PyTorch para CPU, sin CUDA ni renderizado. No hay medición de GPU ni comparación conjunta con el visor en esta prueba. Sora no carga el productor al iniciar.

## Fase 8 · Movimiento corporal integrado

Prueba de modo 4 con `SORA_OPENANI=1`, detector de juegos activo, audio eSpeak local silenciado, sin micrófono y sin modelo facial de OpenANI-1. Cada cifra de CPU usa 100 % por núcleo lógico. Los valores del motor son independientes de los del visor. Los datos del visor y Sora son promedios y el RSS del motor se tomó al final de cada intervalo de seis segundos.

| Estado | Proceso | CPU % fase 0 → actual | RSS MiB fase 0 → actual | GFX % fase 0 → actual |
|---|---|---:|---:|---:|
| Reposo | Sora | 0,33 → 2,49 | 158,43 → 165,70 | sin contador |
| Reposo | Visor | 16,15 → 18,98 | 858,63 → 969,83 | 7,05 → 7,53 |
| Reposo | OpenANI-1 | ausente → 44,20 | ausente → 590,19 | solo CPU |
| Voz | Sora | 1,00 → 2,67 | 166,07 → 166,77 | sin contador |
| Voz | Visor | 22,32 → 25,32 | 862,40 → 974,49 | 8,77 → 10,26 |
| Voz | OpenANI-1 | ausente → 44,70 | ausente → 594,49 | solo CPU |

Primer audio a los 87 ms. Se comprobó visualmente la aplicación de poses sobre Sora.vrm y el cambio de vuelta al movimiento normal. La prueba utilizó los ejecutables simulados PGR.exe y StarRail.exe solapados. El proceso de movimiento terminó y el visor permaneció oculto hasta cerrar ambos. Con Wuthering Waves.exe simulado se probó el arranque oculto, la interrupción durante la carga, la reanudación y el cierre sin dejar el productor activo. El proceso de la ventana queda oculto para preservar el chat. No se midieron FPS en los juegos reales.

## Integraciones de repositorios

Mismo protocolo de la fase 0, voz local silenciada, sin micrófono, sin juego ni OpenANI. Las funciones nuevas se invocan bajo demanda. Esta medición no ejecuta conversiones ni consultas de red.

| Estado | Proceso | CPU % fase 0 → actual | RSS MiB fase 0 → actual | GFX % fase 0 → actual |
|---|---|---:|---:|---:|
| Reposo | Sora | 0,33 → 0,33 | 158,43 → 163,57 | sin contador |
| Reposo | Visor | 16,15 → 17,15 | 858,63 → 860,25 | 7,05 → 7,32 |
| Voz | Sora | 1,00 → 1,00 | 166,07 → 171,08 | sin contador |
| Voz | Visor | 22,32 → 23,82 | 862,40 → 863,56 | 8,77 → 8,93 |

Primer audio a los 91 ms. Una sola ejecución no permite atribuir las diferencias a estos módulos.
