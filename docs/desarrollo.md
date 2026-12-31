# Arquitectura y mantenimiento

[Volver al inicio](../README.md) · [Configuración](configuracion.md) · [Habilidades](habilidades.md)

## Recorrido de una petición

1. [sora.py](../sora.py) selecciona la interfaz y configura el espacio de trabajo. La interfaz gráfica ocupa el hilo principal. La escucha, la consola y las comprobaciones periódicas se ejecutan en segundo plano.
2. `bucle_sora` gestiona la activación por voz. `despachar_texto` recibe las órdenes escritas. Las preguntas pendientes pueden consumir una respuesta antes de que se interprete como otra orden.
3. `procesar_comando` delega en [modulo_inteligencia.py](../modulo_inteligencia.py). El registro reúne las acciones de los módulos. El intérprete selecciona las habilidades por tema y coordina [tareas de varios pasos](tareas.md). Si el proveedor no responde, se prueban reglas locales.
4. [modulo_cerebro.py](../modulo_cerebro.py) gestiona proveedores, historial de conversación y resúmenes. El contexto incluye memoria, entorno y proyecto activo. [sora_comun.py](../sora_comun.py) centraliza utilidades y rutas.
5. Cuando una habilidad declara una confirmación aplicable, el intérprete espera la respuesta. La función de la habilidad recibe parámetros, una función para hablar y el contexto compartido. La salida puede aparecer en el chat y reproducirse por voz.
6. Al salir, `apagar_sora` coordina la limpieza. Evita importar el archivo principal para pruebas sin escritorio porque inicializa la interfaz al cargarlo.

## Inventario de permisos

[Consulta la tabla](permisos.md) antes de cambiar el acceso de una habilidad. Cuando añadas una acción, declara sus requisitos, datos y efectos en `modulo_permisos.py`. Las reglas y las peticiones al modelo deben respetar los mismos controles. Comprueba también las rutas directas y las confirmaciones pendientes.

Para regenerar el inventario desde la raíz del proyecto, ejecuta este bloque en el entorno virtual. Usa un perfil de pruebas sin credenciales.

```python
from pathlib import Path
import modulo_inteligencia as ia
import modulo_permisos

ia.registrar_base()
Path("docs/permisos.md").write_text(modulo_permisos.documento(ia), encoding="utf-8")
```

## Archivos locales

Ruta | Contenido
--- | ---
`memoria.sqlite3`, `memoria.json.bak` | Recuerdos, preferencias y respaldo de migración |
`habilidades_sora.sqlite3` | Habilidades personales aprobadas |
`sora_entorno.json` | Información y reglas del entorno de ejecución |
`proyecto_activo.json` | Proyecto seleccionado para trabajar |
`fondos_estado.json` | Estado del gestor de fondos |
`chatgpt_estado.json` | Referencia para continuar una conversación |
`respaldos/` | Copias previas de archivos modificados por las herramientas de proyectos y código |
`sora_terminal.log`, `sora_crash.log` | Registro de terminal y diagnóstico de fallos |
`.venv/` | Entorno Python de Sora. Los proyectos que Sora ejecuta pueden tener entornos independientes |

Algunos archivos aparecen solo al usar la función correspondiente. Antes de compartir un diagnóstico revisa si contiene datos personales o rutas privadas.

## Añadir una habilidad

Consulta [modulo_tiempo.py](../modulo_tiempo.py) como referencia. Define una función con la firma `funcion(p, hablar, ctx)` y añade una entrada con nombre único al diccionario `HABILIDADES` del módulo. Esta es una entrada de ejemplo para un módulo nuevo.

```python
def saludar(p, hablar, ctx):
    nombre = p.get("nombre") or "visitante"
    hablar(f"Hola, {nombre}.")

HABILIDADES = {
    "saludar": {
        "desc": "Saluda a una persona por su nombre.",
        "params": {"nombre": "Nombre de la persona, opcional"},
        "fn": saludar,
    }
}
```

Para un módulo nuevo, inclúyelo en `registrar_base()` de `modulo_inteligencia.py` y clasifica la acción en `FAMILIAS` de `modulo_permisos.py`. En un módulo registrado basta con añadir la entrada. El campo opcional `confirmar` admite una pregunta o una función de los parámetros. Las reglas locales de respaldo se mantienen por separado. Actualiza el catálogo y comprueba tanto la ruta normal como la falta de parámetros.

## Comprobaciones sin abrir el asistente

```bash
bash -n instalar.sh
.venv/bin/python -m compileall -q ./*.py
.venv/bin/python -m pip check
.venv/bin/python -m pip install --dry-run --no-index -r requirements.txt
```

La última orden comprueba si el entorno instalado satisface las versiones fijadas sin descargar paquetes. Para actualizar una dependencia, prueba la versión en el entorno y refleja el cambio en `requirements.txt`. Repite las pruebas de la función afectada.

## Diagnóstico

Síntoma | Qué comprobar
--- | ---
Falta un módulo Python | Ejecuta `.venv/bin/python -c "import sys; print(sys.executable)"` y comprueba que apunta al proyecto. Instala las dependencias desde el mismo intérprete. |
La ventana no aparece | Comprueba que hay sesión gráfica, que `hyprctl monitors` responde y que estás en el espacio Sora. Prueba `SORA_MODO=1 .venv/bin/python sora.py`. |
El avatar no cambia | Revisa que estén los dos PNG indicados en el README y que el modo sea 2. |
No reconoce la voz | Comprueba la entrada de audio predeterminada, PortAudio y la conexión. Prueba la misma frase por texto para aislar el problema. |
No hay voz de salida | Revisa el dispositivo de salida, los avisos de Edge TTS y la disponibilidad de `espeak-ng`. |
No interpreta peticiones libres | Revisa el nombre de la clave y el modelo del proveedor. Reinicia después de editar `.env`. |
La captura falla | Comprueba `command -v grim`, la sesión Wayland y la configuración de Gemini. |
El navegador no responde | Revisa el ejecutable instalado y prueba el modo visible descrito en la guía de configuración. |
Una operación multimedia falla | Comprueba `command -v ffmpeg mpv mpvpaper` según la función. Para música comprueba también `.venv/bin/yt-dlp --version`. |
