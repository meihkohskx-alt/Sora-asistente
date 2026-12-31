# Procedencia de las adaptaciones

Cada enlace apunta a la revisión que leyó el conector de GitHub. Se conservaron las licencias en esta carpeta. Los cambios se describen por repositorio.

## sukeesh/Jarvis

MIT · jarvis.py y gato.py. Se extrajeron funciones de conversión, tablas, cálculo lunar y el motor minimax. La interfaz de consola se sustituyó por turnos de chat. La estimación de descarga emplea unidades decimales. El algoritmo lunar del plugin se atribuye a Sean B. Palmer. Se adaptó el intervalo de Adivina el número.

- [jarviscli/plugins/colorconverter.py](https://github.com/sukeesh/Jarvis/blob/0c62c730de3af69d0105d0bbc7c65feee25c6f67/jarviscli/plugins/colorconverter.py)
- [jarviscli/plugins/download_calc.py](https://github.com/sukeesh/Jarvis/blob/0c62c730de3af69d0105d0bbc7c65feee25c6f67/jarviscli/plugins/download_calc.py)
- [jarviscli/plugins/moon_phase.py](https://github.com/sukeesh/Jarvis/blob/0c62c730de3af69d0105d0bbc7c65feee25c6f67/jarviscli/plugins/moon_phase.py)
- [jarviscli/plugins/morse_code.py](https://github.com/sukeesh/Jarvis/blob/0c62c730de3af69d0105d0bbc7c65feee25c6f67/jarviscli/plugins/morse_code.py)
- [jarviscli/plugins/natoalphabet.py](https://github.com/sukeesh/Jarvis/blob/0c62c730de3af69d0105d0bbc7c65feee25c6f67/jarviscli/plugins/natoalphabet.py)
- [jarviscli/plugins/upside_down.py](https://github.com/sukeesh/Jarvis/blob/0c62c730de3af69d0105d0bbc7c65feee25c6f67/jarviscli/plugins/upside_down.py)
- [jarviscli/plugins/tic_tac_toe.py](https://github.com/sukeesh/Jarvis/blob/0c62c730de3af69d0105d0bbc7c65feee25c6f67/jarviscli/plugins/tic_tac_toe.py)
- [jarviscli/plugins/guess_number_game.py](https://github.com/sukeesh/Jarvis/blob/0c62c730de3af69d0105d0bbc7c65feee25c6f67/jarviscli/plugins/guess_number_game.py)

## sharith45/atlas-Assistant

MIT · atlas.py. Se adaptaron CodeSearch, Hit y SearchResult sin renderizadores y con límites de lectura. Se conservaron los auxiliares de enlaces e índices Markdown. Sin sincronización de repositorios ni registro automático de conversaciones.

- [core/code_search.py](https://github.com/sharith45/atlas-Assistant/blob/a42e1bf953d223f3e00f9abdd220b67a2fd8389b/core/code_search.py)
- [core/obsidian_memory.py](https://github.com/sharith45/atlas-Assistant/blob/a42e1bf953d223f3e00f9abdd220b67a2fd8389b/core/obsidian_memory.py)

## NousResearch/hermes-agent

MIT · hermes.py. Se extrajo TodoStore, con validación, revisión, orden, restauración y actualización por identificador. Sin inyección en prompts ni registro de herramientas de Hermes. Sora proporciona el archivo local y las órdenes.

- [tools/todo_tool.py](https://github.com/NousResearch/hermes-agent/blob/fa0f875fe45618a224f0d054f6bc36d11fd7a989/tools/todo_tool.py)

## joseAlliana/NOVA_Personal_Asistente

MIT · nova.py. Se adaptó la lectura de RSS al español de México. Se conservaron partes de los formateadores de GitHub, cambiando el cliente autenticado por peticiones públicas de lectura con límites de resultados.

- [src/nova/agents/morning_digest.py](https://github.com/joseAlliana/NOVA_Personal_Asistente/blob/aea1b9c90a64f2f8c5a512360e2196617b14f8ca/src/nova/agents/morning_digest.py)
- [src/nova/tools/nova_github.py](https://github.com/joseAlliana/NOVA_Personal_Asistente/blob/aea1b9c90a64f2f8c5a512360e2196617b14f8ca/src/nova/tools/nova_github.py)

## larry1sf/Jarvis- · antecedente excluido

CC BY-NC 4.0 · jarvis_nc.py. Registro histórico. No se importa ni se incluye en la distribución. Adaptación del generador de enlaces de Google Flights a MXN y de las ramas locales de archivos. Salidas nuevas y acotadas, sin extracción de ZIP ni envíos a Gemini. Crédito a larry1sf y FatihMakes. Solo para uso no comercial.

- [actions/flight_finder.py](https://github.com/larry1sf/Jarvis-/blob/d080277aed6f8684b235864544a3e9638944f69a/actions/flight_finder.py)
- [actions/file_processor.py](https://github.com/larry1sf/Jarvis-/blob/d080277aed6f8684b235864544a3e9638944f69a/actions/file_processor.py)

## Marcos-RP/Lucy-Prototipo-de-Asistente-Personal

Apache 2.0 · lucy.py. Adaptación parcial de Pred_Rec.busqueda_concreta y del criterio de frecuencia del 15 % de recomendacion. Se sustituyó pandas por conjuntos y Counter. Se usa el catálogo de Sora. No se importaron el modelo de predicción, los datos privados ni las cuentas de Lucy.

- [2 Sistema Final/src/d_b_titulos.py](https://github.com/Marcos-RP/Lucy-Prototipo-de-Asistente-Personal/blob/38d562d58a84473a25ccfe4fb80f621de54f1554/2%20Sistema%20Final/src/d_b_titulos.py)

## Código de Sora

La versión actual implementa las conversiones, estadísticas, operaciones de imagen, texto y listado ZIP en `modulo_archivos.py`. El módulo `modulo_aportes.py` genera la búsqueda de vuelos con `urllib.parse.urlencode`. Se usaron los requisitos de las órdenes y pruebas de Sora, sin importar la adaptación anterior.

El enrutamiento, el almacenamiento de tareas, los límites y la integración con el chat se desarrollaron en modulo_aportes.py. El reloj mundial y el pronóstico usan Open-Meteo. La consulta a Wikipedia usa la API en español. Las operaciones de calendario y bases numéricas usan Python. Estas funciones son implementaciones propias.

## Segunda integración de los seis repositorios

Se mantienen las licencias de cada proyecto indicadas arriba. Estos enlaces identifican la revisión consultada y delimitan qué se adaptó.

| Proyecto y fuente | Qué se usa en Sora |
|---|---|
| Atlas [planner.py](https://github.com/sharith45/atlas-Assistant/blob/a42e1bf953d223f3e00f9abdd220b67a2fd8389b/core/planner.py) y [tareas.py](https://github.com/sharith45/atlas-Assistant/blob/a42e1bf953d223f3e00f9abdd220b67a2fd8389b/core/tareas.py) | Adaptación de la lectura de `plan_maestro`, el renderizador de estados y el cálculo de vencimiento en `atlas.py`. La delegación validada, el almacenamiento SQLite y los hilos usan código de Sora. |
| Hermes [memory_tool_store.py](https://github.com/NousResearch/hermes-agent/blob/fa0f875fe45618a224f0d054f6bc36d11fd7a989/tools/memory_tool_store.py), [session_search_tool.py](https://github.com/NousResearch/hermes-agent/blob/fa0f875fe45618a224f0d054f6bc36d11fd7a989/tools/session_search_tool.py) y [todo_tool.py](https://github.com/NousResearch/hermes-agent/blob/fa0f875fe45618a224f0d054f6bc36d11fd7a989/tools/todo_tool.py) | Coincidencia exacta y por tipografía, fragmentos alrededor del término y generación del árbol de pendientes activos. Las escrituras, la gestión del contexto y los filtros de privacidad son de Sora. |
| NOVA [research_agent.py](https://github.com/joseAlliana/NOVA_Personal_Asistente/blob/aea1b9c90a64f2f8c5a512360e2196617b14f8ca/src/nova/agents/research_agent.py), [nova_google.py](https://github.com/joseAlliana/NOVA_Personal_Asistente/blob/aea1b9c90a64f2f8c5a512360e2196617b14f8ca/src/nova/connectors/nova_google.py) y [nova_github.py](https://github.com/joseAlliana/NOVA_Personal_Asistente/blob/aea1b9c90a64f2f8c5a512360e2196617b14f8ca/src/nova/tools/nova_github.py) | Tres niveles de investigación, Drive y Gmail adaptados en `nova.py` y `nova_servicios.py`. Sora añade la recopilación de fuentes, el proveedor, las confirmaciones y la autenticación. Se reimplementó la creación de incidencias con requests. |
| Jarvis de sukeesh [asteroids_neows.py](https://github.com/sukeesh/Jarvis/blob/0c62c730de3af69d0105d0bbc7c65feee25c6f67/jarviscli/plugins/asteroids_neows.py) y [hackernews.py](https://github.com/sukeesh/Jarvis/blob/0c62c730de3af69d0105d0bbc7c65feee25c6f67/jarviscli/plugins/hackernews.py) | Se adaptaron las consultas de objetos cercanos de NASA y el listado numerado de títulos. Se usa Algolia en lugar de extraer HTML. Sin claves del autor. |
| Antecedente excluido de Jarvis- de larry1sf y FatihMakes [file_processor.py](https://github.com/larry1sf/Jarvis-/blob/d080277aed6f8684b235864544a3e9638944f69a/actions/file_processor.py) y [flight_finder.py](https://github.com/larry1sf/Jarvis-/blob/d080277aed6f8684b235864544a3e9638944f69a/actions/flight_finder.py) | Se habilitaron los parámetros originales de pasajeros y cabina. El análisis y conversión de tablas se reescribieron con csv, statistics y openpyxl en vez de pandas. CC BY-NC 4.0, solo para uso no comercial. |
| Lucy [d_b_titulos.py](https://github.com/Marcos-RP/Lucy-Prototipo-de-Asistente-Personal/blob/38d562d58a84473a25ccfe4fb80f621de54f1554/2%20Sistema%20Final/src/d_b_titulos.py) | Se adaptaron el balanceo por clase, la semilla y la representación por género y tipo. El estimador de regresión regularizada en NumPy es propio y solo utiliza calificaciones locales. |
