# Aportes de los repositorios

«Sora, lista las funciones nuevas» muestra ejemplos en el chat. Las órdenes de esta página se reconocen antes de llamar al modelo. El botón de voz y el micrófono conservan los proveedores que ya usa Sora. Por privacidad, el contenido de archivos, listas, resultados de GitHub y enlaces de vuelos se muestra en el chat. El texto recuperado no se procesa como una orden.

Consulta también la [guía de agentes, memoria y servicios externos](agentes.md).

## Órdenes y opciones

Pon la variable indicada en 0 en `.env` y reinicia para desactivar ese grupo. Las funciones no requieren paquetes nuevos.

| Variable | Ejemplos |
|---|---|
| `SORA_PENDIENTES` | «Agrega tarea preparar exposición», «agrega subtarea a 1 buscar imágenes», «inicia tarea 2», «edita tarea 2 como elegir portada», «completa tarea 2», «reabre tarea 2», «descarta tarea 2», «lista tareas», «lista pendientes» |
| `SORA_OBSIDIAN` | «Exporta mis pendientes a Obsidian», «exporta mis ideas a Obsidian». Espera confirmación |
| `SORA_BUSQUEDA_CODIGO` | «Busca símbolo iniciar», «dónde se usa PanelSora», «busca archivo main.py» |
| `SORA_ARCHIVOS_LOCALES` | «Info de imagen foto.png», «redimensiona foto.png a 640 px», «comprime imagen foto.png calidad 80», «convierte imagen foto.png a webp», «cuenta palabras de informe.md», «valida JSON datos.json», «formatea JSON datos.json», «lista ZIP fotos.zip» |
| `SORA_GITHUB_PUBLICO` | «Repositorios de GitHub de python», «info de GitHub python/cpython», «issues de python/cpython», «PRs de python/cpython», «commits de python/cpython» |
| `SORA_NOTICIAS_TEMA` | «Noticias sobre exploración espacial» |
| `SORA_CONSULTAS_PUBLICAS` | «Wikipedia Linux», «hora en Tokio», «pronóstico en Mérida», «necesito paraguas en Cancún» |
| `SORA_VUELOS` | «Vuelos de Mérida a Lima el 2027-04-02 regreso 2027-04-10». El regreso es opcional |
| `SORA_FILTROS_LUCY` | «Recomiéndame series de anime sin comedia», «busca películas de misterio» |
| `SORA_UTILIDADES_JARVIS` | «Color #785aff», «color RGB 255 0 0», «color HSL 120 100 50», «Morse hola», «lee Morse ... --- ...», «deletrea en OTAN Sora», «texto al revés hola», «fase lunar», «tiempo de descarga de 1 GB a 8 Mbps», «255 en hexadecimal», «20 en binario», «32 en octal», «qué día fue el 12/05/2025», «2028 es bisiesto» |
| `SORA_JUEGOS_JARVIS` | «Juguemos al gato», «casilla 5», «termina el gato», «adivina el número difícil», «mi número es 50», «termina el juego de números» |
| `SORA_AYUDA_APORTES` | «Lista las funciones nuevas» |

## Alcance y datos

- Hermes mantiene hasta 256 pendientes con identificadores, estado y relación padre-hijo. Se guardan en `~/.local/share/sora/pendientes.json` según XDG_DATA_HOME. «Lista tareas» incluye completadas y descartadas. Son entradas de una lista personal. Marcarlas en curso no ejecuta lo que dicen.
- Las exportaciones crean carpetas independientes en `Obsidian` junto a esa lista. Cada carpeta incluye un índice y notas Markdown enlazadas. No se modifica una bóveda existente. El contenido se guarda en texto claro.
- La búsqueda necesita un proyecto activo. Devuelve nombres de archivo y líneas de declaraciones y referencias sin su contenido. Es una búsqueda de patrones, limitada a 5000 archivos de código y 32 MiB. Omite carpetas ocultas, dependencias y enlaces simbólicos.
- Los archivos se resuelven desde la carpeta actual del proyecto. Las conversiones generan copias. La reducción de tamaño conserva la proporción. La compresión convierte a JPEG y pierde la transparencia. No se procesan imágenes animadas. Límites de 24 MB, 24 megapíxeles y 2 MB para texto. ZIP muestra hasta 30 entradas sin extraerlas.
- GitHub recibe el identificador consultado. Se leen resultados públicos de la primera página, sin iniciar sesión. Google News recibe el tema, Wikipedia el título y Open-Meteo la ciudad. El pronóstico usa la primera coincidencia y muestra el país. Los enlaces de vuelos se construyen localmente en MXN. No consultan disponibilidad ni reservan.
- El filtro de Lucy ordena el catálogo local según géneros y calificaciones. No se entrenó un modelo con datos de terceros. La fase lunar y los tiempos de descarga son estimaciones. Usa Mbps para megabits y MB/s para megabytes.
- Se mantienen las capacidades existentes de voz, memoria, calendario, terminal, navegador, MCP, documentos y avatar. Mem0 no se ha instalado. Quedan fuera de esta entrega la paridad completa con los repositorios, las interfaces originales, el control autónomo irrestricto, la cámara y WhatsApp. Tampoco se incorporaron herramientas de apuestas, extracción de contraseñas, exploración ofensiva de redes ni mecanismos para evadir controles de acceso.

Consulta [fuentes, licencias y modificaciones](../aportes/ORIGEN.md) y [mediciones](rendimiento.md). Pruebas locales con `.venv/bin/python -m unittest test_sora.Aportes -v`.
