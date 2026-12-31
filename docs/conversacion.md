# Conversación con Sora

La voz conversacional se define en [sora.txt](../assets/personalidad/sora.txt). Edita ese archivo y reinicia el asistente para cambiar el tono. Los ejemplos orientan al proveedor. Los mensajes fijos de las habilidades conservan su redacción propia. Los archivos sora-comun.txt y sora-ft.txt son referencias y no se cargan.

## Autoría y estilo

A «¿Quién te creó?» Sora responde «Me creó mei-hko con ayuda de Claude y Codex». La respuesta se resuelve localmente y se conserva al cambiar el trato o el proveedor. La intensidad va de 0 para un estilo neutro a 100 para el perfil teatral completo. Los ejemplos del panel permiten comparar el tono antes de guardar.

## Preferencias entre sesiones

Di o escribe una petición por separado. Si Sora está esperando una confirmación, respóndela primero.

Petición | Efecto
--- | ---
«Tutéame» o «Háblame de usted» | Cambia el trato |
«No me llames señor» | Omite el título en la conversación generada |
«Ve al grano» | Prioriza respuestas muy breves |
«Dame más detalles de ahora en adelante» | Pide razonamientos y ejemplos |
«Sin bromas» o «Usa más humor» | Ajusta el humor |
«Vuelve a tu estilo normal» | Restablece todas las preferencias guardadas |

Los ajustes se reconocen localmente. La generación de respuestas depende del proveedor. La conversación y la interpretación de órdenes pueden incluir hasta 12 pares recientes de pregunta y respuesta, con un máximo conjunto de 6400 caracteres de historial. El historial se mantiene en memoria y puede enviarse al proveedor de respaldo si falla el principal. El chat visible, la memoria explícita y las preferencias son independientes. El trato y el estilo se guardan en `preferencias_sora.json`. Reiniciar vacía el contexto activo, sin borrar la [memoria local](memoria.md).

## Hilo guardado

«Guarda esta conversación» reemplaza el único hilo guardado en `hilo_sora.json` con los diálogos recientes del modelo, sin los turnos de ejecución de habilidades. «Retoma el hilo» sustituye el contexto activo por esa copia. Las siguientes consultas pueden compartir ese contexto con los proveedores habilitados. «Borra el hilo guardado» borra la copia y vacía el contexto. El chat visible y las preferencias son independientes.

## Modelos y diagnóstico

Las frases breves reconocidas usan Groq 120B y luego 20B. Las órdenes con catálogo completo empiezan por Gemini y OpenRouter. Mistral queda fuera hasta activar `SORA_MISTRAL=1`. Para otros respaldos, configura en `.env` las variables de [env.example](../env.example). OpenAI y DeepSeek necesitan clave propia, un modelo disponible y su interruptor en 1. Ollama necesita un servidor en 127.0.0.1:11434 y el nombre de un modelo local instalado. Reinicia Sora tras cualquier cambio.

La terminal muestra texto del chat, tiempos del proveedor, generación de voz por fragmento, duración del turno desde la orden reconocida y gestos activos. No incluye el tiempo previo de captura o dictado. Para ver estos datos inicia Sora desde una terminal. El lanzador del escritorio inicia el modo 4 sin terminal.

## Prueba de continuidad

Pregunta «¿Eres mejor que Ani?». Luego precisa «Me refería a cómo conversas» y continúa con «¿Qué cambiarías de tu última respuesta?». Observa si Sora mantiene el tema, justifica su criterio y evita atribuir capacidades sin evidencia. Prueba «Sin bromas» y repite la comparación para evaluar el cambio de estilo.

Para ejecutar las pruebas sin red desde la raíz del proyecto usa `.venv/bin/python -m unittest discover -s tests -v`. El fallo 503 en la salida es simulado.

## Conversación espontánea

Después del saludo, de una charla o de una orden, Sora prepara un comentario. Si el modelo propone un detalle relacionado, lo reserva para la pausa. También hay ideas locales, por ejemplo sobre juegos, programación y avatares. Una pregunta anterior admite una observación sin encadenar otra pregunta. Las despedidas y los temas que el modelo marca como delicados quedan en silencio.

La pausa se mide desde el final de la respuesta, incluida la voz. Cambiar de aplicación o de escritorio en Hyprland no afecta el contador. Un nuevo mensaje sustituye la idea anterior. Sora interviene una sola vez por pausa y espera un nuevo turno antes de volver a tomar la iniciativa. El comentario no ejecuta acciones ni genera consultas periódicas a la IA. Se incorpora al contexto para que puedas contestar directamente. Con el micrófono activo puedes responder durante los siguientes 45 segundos sin decir «Sora».

- «Solo responde» o «Desactiva la iniciativa» pausa los comentarios hasta reactivarlos o reiniciar. Las alarmas y los temporizadores que pediste siguen funcionando.
- «Habla por tu cuenta» o «Activa la iniciativa» los reanuda.
- En `.env`, `SORA_INICIATIVA=1` activa los comentarios al arrancar y `0` los desactiva. La pausa predeterminada es `SORA_PAUSA=40` segundos, con un mínimo de 20. Entre dos comentarios espontáneos transcurren al menos 60 segundos. Consulta el [horario y límite compartido](acompanante.md).
- El micrófono apagado permite seguir por texto. Con la voz apagada, los comentarios aparecen solo en el chat. Sora espera mientras hay una orden, una locución, dictado en proceso, mensajes en cola, una confirmación pendiente o escritura reciente. Un borrador deja de bloquear tras 30 segundos sin escribir y se conserva en la barra.
- El visor recibe el indicador `inactiva` por WebSocket. Los comentarios usan expresiones y gestos existentes. El avatar sigue en su sitio.
- Para probarlo, inicia el modo 4, escribe «hola» y cambia de aplicación. Busca `[Iniciativa] Comentario preparado` y después `[Iniciativa] Comentario espontáneo` en la terminal. Si se aplaza, verás el motivo.
- «Ciérrate» termina Sora localmente. El texto funciona incluso durante la reproducción. La voz necesita que el micrófono esté escuchando.
- `SORA_LECTURA_WEB=resumen` reduce la locución de respuestas largas y conserva el texto completo en el chat. Usa `preguntar` para recuperar la elección anterior o `completa` para leer todo.
