[Manual de Windows 11](manual.md) · [Inicio](../README.md)

# Acompañante

Las órdenes de esta página se reconocen directamente en español. Anteponles «Sora» por voz. Para desactivar una función asigna 0 a su variable en `.env` y reinicia. Los valores iniciales están en `env.example`.

## Avisos

Por defecto, el intervalo de silencio va desde las 23:00 hasta las 07:00 locales. Cambia `SORA_SILENCIO=23:00-07:00` o usa `00:00-00:00` para desactivar el horario. Los comentarios espontáneos y avisos del equipo y concentración comparten un máximo de cuatro en los últimos 60 minutos de sesión, con al menos un minuto entre ellos. Configura `SORA_AVISOS_HORA` o ponlo en 0 para suspenderlos. `SORA_MAX_SEGUIDAS` limita los comentarios consecutivos sin tema. Al reiniciar se restablece el contador.

«Solo responde» pausa la iniciativa. «Habla por tu cuenta» la reanuda. También puedes iniciar con `SORA_INICIATIVA=0`. Las respuestas, alarmas y temporizadores solicitados siguen disponibles.

## Órdenes

| Función | Prueba | Variable |
|---|---|---|
| Ideas | «Guarda idea construir un faro» y «busca mis ideas sobre faro» | `SORA_CUADERNO` |
| Capturas | «Guarda captura como diseño del faro», confirma y pide «busca capturas sobre faro» | `SORA_CUADERNO` |
| Uso | «Tiempo de juego» o «¿cuánto he jugado a WuWa?» | `SORA_TIEMPO_JUEGOS` |
| Concentración | «Evita YouTube durante 25 minutos» y «termina la concentración» | `SORA_CONCENTRACION` |
| Preferencias | «Califica Frieren con 5 estrellas» y «recomiéndame una película» | `SORA_RECOMENDACIONES` |
| Ahorcado | «Juguemos al ahorcado», «letra a», «me rindo» | `SORA_PALABRAS` |
| Cinco letras | «Juguemos a cinco letras» o «inicia cinco letras», «palabra barco», «termina la partida» | `SORA_PALABRAS` |
| Linux | «¿Funciona Portal 2 en Linux?» o «¿620 funciona en Linux?» | `SORA_PROTONDB` |
| Divisas | «Convierte 100 dólares a pesos» o «10 EUR en MXN» | `SORA_MONEDAS` |
| Medidas | «Convierte 32 F a C», «2 km en metros» | `SORA_UNIDADES` |
| QR | «Crea un QR para https://example.org» | `SORA_QR` |
| Descarga | «Prueba de velocidad» y confirma | `SORA_VELOCIDAD` |
| Avatar | En el modo 3, pulsa el botón de fondo transparente | `SORA_CLICS_AVATAR` |

## Almacenamiento y límites

- Los datos locales se guardan en `$XDG_DATA_HOME/sora/acompanante` o `~/.local/share/sora/acompanante`. La base SQLite y los PNG quedan sin cifrar. No incluyas credenciales. Las entradas y respuestas pueden aparecer en el chat y en los servicios de voz habituales.
- El cuaderno guarda texto y nombres. La búsqueda muestra hasta diez coincidencias recientes y la ruta de cada captura. Sora captura la pantalla tras confirmar. Revisa antes qué ventanas hay abiertas. El generador local de códigos QR crea un PNG sin visitar el enlace.
- El contador suma tiempo mientras Sora detecta abiertos Wuthering Waves, Punishing Gray Raven y Honkai Star Rail. Incluye segundo plano y cuenta cada juego simultáneo una vez. No importa horas anteriores de Steam. El muestreo de 2 a 5 segundos es aproximado. Desactivar el contador conserva el cambio automático de avatar a voz.
- La concentración compara el texto indicado con el título activo del navegador en Windows aproximadamente cada minuto, cuando se permiten avisos. No guarda títulos ni bloquea sitios. Puede omitir pestañas sin el nombre esperado, sesiones muy cortas y ventanas a pantalla completa.
- Las recomendaciones usan un catálogo local de 22 títulos. Cada género recibe la calificación menos tres puntos. Para un título externo di «califica Mi película con 5 estrellas género misterio». La nueva nota sustituye la anterior. Las partidas duran hasta seis fallos en ahorcado o seis propuestas en Cinco letras.
- La consulta de compatibilidad envía el nombre a Steam y el identificador a [ProtonDB](https://www.protondb.com/). Las experiencias de la comunidad no garantizan el funcionamiento en tu equipo. [Frankfurter](https://frankfurter.dev/) recibe el par de divisas y devuelve una tasa de referencia fechada. La prueba descarga 5 MB desde [Cloudflare](https://speed.cloudflare.com/) e incluye el establecimiento de la conexión. No mide subida ni garantiza la velocidad contratada.
- En fondo transparente, Qt recibe una región aproximada del avatar y los controles cuatro veces por segundo. Puede haber unos píxeles de margen o retraso durante gestos rápidos. El fondo opaco restablece toda la superficie. El compositor decide el destino final del clic.

Se consultaron [Jarvis](https://github.com/sukeesh/Jarvis) para juegos y utilidades y [OpenANImates](https://github.com/howdeploy/OpenANImates/blob/main/docs/desktop.md) para el comportamiento de la silueta. La implementación de Sora es propia.
