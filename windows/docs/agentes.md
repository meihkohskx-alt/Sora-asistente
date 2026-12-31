[Manual de Windows 11](manual.md) · [Inicio](../README.md)

# Agentes, memoria e integraciones de Sora

En modo 3 abre el engranaje y elige **Agentes**. Cada interruptor tiene ejemplos. Los resultados se muestran en el chat. También puedes usar las órdenes en los otros modos con chat.


## Atlas y NOVA

| Orden de ejemplo | Qué hace |
|---|---|
| Delega a Atlas revisar el estado del equipo y la hora | Propone un plan con hasta cuatro habilidades permitidas. Verifica los nombres y parámetros y pide aprobación para el plan. Cada paso conserva sus confirmaciones. |
| Agente Atlas compara baterías de litio y sodio | Divide un objetivo público en consultas a fuentes concretas. Si el modelo no genera un plan útil, usa una selección de fuentes por tema. |
| Investigación rápida sobre astronomía | Consulta una fuente y pide un resumen breve. |
| Investiga sobre energía solar | Usa dos búsquedas y solicita contexto y puntos clave. |
| Investiga a fondo energía solar | Amplía la búsqueda y pide antecedentes, resultados y preguntas abiertas. |
| Estado de la tarea / cancela la tarea | Muestra el progreso o interrumpe los pasos pendientes. Una petición de red ya iniciada puede terminar primero. |
| Muestra el último informe / lee el resultado | Recupera el informe de esta sesión o lee el resumen. |
| Guarda el informe en Obsidian | Tras confirmar, crea una copia Markdown en la carpeta de datos de Sora, dentro de Obsidian/Informes. |

Los temas de investigación deben ser públicos. Sora puede enviar el tema o subconsultas a Wikipedia en español, Crossref, Google News y GitHub. El proveedor de IA recibe términos, títulos y extractos. Los enlaces los añade Sora a partir de los resultados. Se usan metadatos y extractos, sin garantía de que el modelo interprete bien cada fuente. Si falla la IA se muestran extractos. Si todas las búsquedas fallan se informa del fallo.

El agente de investigación solo consulta fuentes. Para actuar sobre Sora usa «delega a Atlas». Las acciones disponibles se enumeran en [DELEGABLES](../modulo_misiones.py). Los documentos, las páginas y los mensajes recibidos nunca se pasan al ejecutor como órdenes. El agente no obtiene acceso libre a la terminal.

## Seguimientos diarios

Di «investiga cada día a las 09:00 sobre robótica» y confirma. Usa la hora local de tu equipo. Puedes pedir «lista seguimientos», «lee seguimiento 1», «pausa seguimiento 1», «reanuda seguimiento 1» y «borra seguimiento 1». Un seguimiento puede consumir cuota de IA. No se crea ninguno al instalar la función.

Sora debe estar abierta. Revisa vencimientos cada 30 segundos cuando está libre. El modo juego aplaza nuevos seguimientos. Al volver se ejecuta una vez cada seguimiento vencido. Los diez espacios guardan el tema, el horario y el último informe en `~/.local/share/sora/seguimientos.sqlite3` o la ubicación equivalente de XDG. Se reserva cada intento antes de comenzar. Si falla o se cancela, el próximo intento automático será al día siguiente.

## Memoria de Hermes

- «Guarda recuerdos: prefiero té; estudio música» añade hasta doce datos sin repetirlos. «Guarda notas: revisar la libreta» guarda un apunte separado del perfil personal. La búsqueda de recuerdos puede recuperar ambos para consultas posteriores.
- «Muestra mi perfil de memoria» muestra datos, notas y preferencias. Escribe `en mi memoria cambia "té" por "café"` para reemplazar una coincidencia inequívoca tras confirmar.
- «Guarda esta conversación como Viaje» archiva los intercambios recientes del modelo en la base local, sin órdenes ejecutadas. «Lista conversaciones guardadas», «busca en conversaciones viaje» y «muestra conversación 1» permiten recuperar copias. Se muestran hasta 20 resultados por consulta.
- «Retoma conversación 1» sustituye el contexto tras confirmar. «Borra conversación 1» elimina esa copia tras confirmar. El historial activo, las copias guardadas, la conversación visible y los recuerdos son independientes. La memoria local está en texto claro. El contexto que retomes puede llegar a los proveedores de IA.
- «Prioriza tarea 2» da prioridad dentro de la lista. Las tareas en curso conservan preferencia sobre las pendientes. «Muestra el árbol de tareas» incluye los padres de subtareas abiertas aunque el padre esté completado.

## Integraciones y utilidades

| Orden | Requisitos y alcance |
|---|---|
| Busca en Gmail subject:escuela · Muestra correo 1 de la búsqueda | Usa la conexión de Gmail de lectura. Muestra en el chat hasta diez coincidencias y el cuerpo de texto plano del correo elegido. |
| Lista archivos de Drive · Busca en Drive apuntes · Lee archivo 1 de Drive | Habilita Google Drive API en el proyecto OAuth de escritorio de `credentials.json`. Sora pide permiso separado para consultar archivos y crear documentos. Guarda la sesión en `~/.config/sora/drive.json` según XDG. Lectura limitada a texto y Google Docs. |
| Crea documento en Drive Viaje con texto Lista de preparativos | Crea un documento nuevo en tu cuenta solo tras confirmar. |
| Crea issue en usuario/proyecto con título Revisar guía y descripción Falta un ejemplo | Requiere `GITHUB_TOKEN` con permiso de escritura de incidencias en el repositorio. El título y la descripción se publicarán al confirmar. |
| Asteroides de hoy · Portada de Hacker News | NASA usa DEMO_KEY o tu variable opcional `NASA_API_KEY`. Hacker News utiliza Algolia. |
| Estadísticas de datos.csv · Convierte tabla datos.xlsx a JSON | En el proyecto activo. Entrada CSV o primera hoja activa de XLSX, salida CSV, XLSX o JSON. Máximo 2 MB, 80 columnas, 10 000 filas y unas 100 000 celdas. Crea copias y omite las fórmulas sin valor almacenado. |
| Vuelos de Mérida a Lima el 2027-04-02 para 2 personas en clase ejecutiva | Enlace de búsqueda. Admite de uno a nueve pasajeros y clase económica, premium, ejecutiva o primera. |
| Predice mis notas de series · Predice mis notas de películas | Califica previamente tres títulos con al menos dos puntuaciones diferentes. Estima hasta cinco notas sobre cinco del catálogo local. |

Las claves se configuran fuera del chat. Los servicios que requieren cuentas se conectan únicamente al pedir la operación. Consulta [procedencia y modificaciones](../aportes/ORIGEN.md).
