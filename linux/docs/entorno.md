[Manual de Linux](manual.md) · [Inicio](../README.md)

# Configurar Linux desde el archivo .env

Abre la terminal junto a `sora.py`, en la carpeta `linux/`. Cierra Sora. Estos comandos conservan el archivo existente y crean uno desde [env.example](../env.example) si falta.

```bash
test -e .env || cp env.example .env
chmod 600 .env
nano .env
```

Guarda en UTF-8 con el nombre exacto `.env`. En Windows comprueba que no termine en `.txt`. Modifica las líneas existentes. Cada clave debe aparecer una sola vez. Un `#` al inicio comenta la línea. Usa comillas simples para rutas con espacios o valores que contengan `#`. Guarda una copia privada antes de editar. Evita compartir el archivo, el historial de consola o capturas con secretos.

## Primer arranque por texto

Este es un ejemplo parcial para editar la plantilla. Conserva el resto de sus interruptores desactivados si todavía no los necesitas. Crear un archivo mínimo puede cambiar el perfil de primer inicio porque algunos módulos tienen base activa.

```dotenv
SORA_MODO=1
SORA_MICROFONO_INICIO=0
SORA_VOZ_INICIO=0
SORA_INICIATIVA=0
SORA_APAGADO_AUTOMATICO=0
SORA_TELEGRAM=0
SORA_TELEGRAM_SINCRONIZAR=0
SORA_MODULO_APPS=1
SORA_ACCION_ABRIR_APP=1
```

```bash
.venv/bin/python sora.py 1
```

Guarda **Inicio** si se abre el asistente. Prueba «¿Qué hora es?» y después «Abre la calculadora». El reloj es local. La segunda orden comprueba el módulo y la habilidad si tienes una calculadora reconocida. Para revocar solo la apertura devuelve `SORA_ACCION_ABRIR_APP` a 0.

## Avatar y escucha local

Prepara el visor, Vosk y Silero y Whisper base en [Componentes](componentes.md). Para usar el avatar sin hablar basta con el visor y el modo 3. El siguiente bloque activa el micrófono y mantiene las respuestas escritas.

```dotenv
SORA_MODO=3
SORA_OPENANI=opcional
SORA_MICROFONO_INICIO=1
SORA_STT=whisper
SORA_WHISPER_MODELO=base
SORA_ACTIVACION_LOCAL=1
SORA_VAD=1
SORA_VOZ_INICIO=0
```

Abre con `.venv/bin/python sora.py 3` y di «Sora, ¿qué hora es?». Whisper procesa el audio localmente. Según la orden, el texto y otros datos pueden llegar a proveedores externos. Para recibir voz activa `SORA_VOZ_INICIO=1` y revisa [Voz y privacidad](recetas.md).

## Qué prevalece cuando dos ajustes se contradicen

1. El número de `sora.py 1`, `2` o `3` elige la interfaz para esa ejecución. Sin argumento se puede aplicar el modo guardado en Inicio.
2. El panel puede fijar el micrófono, las cuentas, los datos del llavero y otras conexiones en el entorno del proceso. También cuentan las variables heredadas de la terminal. El cargador de `.env` conserva los valores que ya existen.
3. Los ajustes guardados en `ajustes.json` pueden sustituir los del archivo en las opciones del panel. Si una sección sigue mostrando otro valor, cámbiala allí y guarda. Revisa también `inicio.json` y el perfil privado. No publiques esos archivos.
4. Cierra todas las instancias y abre de nuevo. Si pruebas otro bot, detén el anterior. Los cambios en una cuenta externa pueden requerir autorización nueva.

Para comprobar el archivo sin imprimir los valores usa este comando tras instalar las dependencias. El resultado muestra cuántos nombres distintos se leyeron y si existe el archivo. No valida las credenciales.

```bash
.venv/bin/python -c "from pathlib import Path; from dotenv import dotenv_values; p=Path('.env'); print(p.is_file(),len(dotenv_values(p)))"
```

## Verificar los valores sin revelar secretos

Si tienes dudas sobre la sintaxis, guarda el siguiente ejemplo como `comprobar_env.py` junto a `sora.py` y ejecútalo con el Python del entorno de esa edición. Lee el archivo y consulta los validadores que usa el panel. No inicia Sora ni envía mensajes. Solo muestra el nombre de los campos que no pasan las comprobaciones.

```python
from pathlib import Path
from dotenv import dotenv_values
import conexiones_sora
import modulo_ajustes

archivo = Path(__file__).with_name(".env")
if not archivo.is_file():
    raise SystemExit("Falta .env junto a sora.py")
errores = []
for nombre, valor in dotenv_values(archivo).items():
    campo = nombre.removeprefix("SORA_")
    try:
        if valor is None:
            raise ValueError
        if nombre.startswith("SORA_") and campo in modulo_ajustes.CAMPOS:
            modulo_ajustes.validar(campo, valor)
        if nombre in conexiones_sora.PUBLICOS:
            conexiones_sora.validar(nombre, valor)
    except ValueError:
        errores.append(nombre)
print("Revisa estos campos", errores) if errores else print("Campos revisados sin errores")
```

```bash
.venv/bin/python comprobar_env.py
```

El ejemplo comprueba los campos reconocidos del panel y las conexiones públicas. No detecta nombres desconocidos, no comprueba claves ni verifica que un servicio responda. Para eso compara los nombres con las tablas y usa **Probar** en el servicio correspondiente. En [Conexiones](servicios.md) tienes un bloque de configuración por servicio.

## Referencia de variables

Los **225 controles del panel** están en [Ajustes](ajustes.md), incluidos todos los interruptores de módulos y habilidades. Los campos de las 15 conexiones se detallan en [Servicios](servicios.md). Los bloques para IA, Telegram y Discord están en [Cuentas](cuentas.md). La siguiente tabla cubre las variables adicionales del código y de la plantilla.

| Nombre | Qué configura | Referencia |
|---|---|---|
| `CODESTRAL_API_KEY` | Clave opcional para generar código con Codestral. | [modulo_agente.py](../modulo_agente.py) |
| `CODESTRAL_MODEL` | Identificador de modelo de código. | [modulo_codigo.py](../modulo_codigo.py) |
| `DEEPSEEK_API_KEY` | Clave privada de DEEPSEEK. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `DEEPSEEK_MODEL` | Identificador del modelo de DEEPSEEK. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `GEMINI_API_KEY` | Clave privada de GEMINI. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `GEMINI_MODEL` | Identificador del modelo de GEMINI. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `GROQ_API_KEY` | Clave privada de GROQ. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `GROQ_BACKUP_MODEL` | Modelo secundario de Groq. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `GROQ_MODEL` | Identificador del modelo de GROQ. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `HF_TOKEN` | Token de Hugging Face para imágenes. | [modulo_creativo.py](../modulo_creativo.py) |
| `MISTRAL_API_KEY` | Clave privada de MISTRAL. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `MISTRAL_MODEL` | Identificador del modelo de MISTRAL. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `OPENAI_API_KEY` | Clave privada de OPENAI. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `OPENAI_MODEL` | Identificador del modelo de OPENAI. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `OPENROUTER_API_KEY` | Clave privada de OPENROUTER. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `OPENROUTER_MODEL` | Identificador del modelo de OPENROUTER. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `POLLINATIONS_TOKEN` | Token de imágenes si lo exige el servicio. | [modulo_creativo.py](../modulo_creativo.py) |
| `SORA_ABRIR_GESTOR` | 0 evita abrir el explorador tras crear archivos. | [modulo_proyectos.py](../modulo_proyectos.py) |
| `SORA_ACTIVITYWATCH_INICIO` | 1 solicita iniciar ActivityWatch al arrancar. Déjalo en 0 hasta revisar los permisos. | [modulo_local.py](../modulo_local.py) |
| `SORA_ACTIVITYWATCH_URL` | Servicio local de actividad, normalmente http://127.0.0.1:5600. | [env.example](../env.example) |
| `SORA_APAGADO_AUTOMATICO` | 0 lo desactiva. 1 programa el apagado tras cinco horas de uso del equipo. | [modulo_tiempo.py](../modulo_tiempo.py) |
| `SORA_AVISOS_PERSONALES` | 1 permite los avisos personales de las 17 y 23 horas locales. | [modulo_tiempo.py](../modulo_tiempo.py) |
| `SORA_CHATGPT_ACTIVO` | 0 desactiva la consulta web a ChatGPT. | [modulo_ajustes.py](../modulo_ajustes.py) |
| `SORA_CHATGPT_MODO` | visible o headless para la ventana del navegador. | [conexiones_sora.py](../conexiones_sora.py) |
| `SORA_CHATGPT_NAVEGADOR` | Navegador preferido. Déjalo sin definir para la detección automática. | [chatgpt_navegador.py](../chatgpt_navegador.py) |
| `SORA_CHATGPT_PERFIL` | Ruta al perfil privado de navegador de Sora. | [modulo_ia_web.py](../modulo_ia_web.py) |
| `SORA_CHATGPT_TEMPORAL` | 1 solicita chats temporales. | [conexiones_sora.py](../conexiones_sora.py) |
| `SORA_CODIGO_RESPALDO` | 0 evita usar otros proveedores si falla Codestral. | [modulo_codigo.py](../modulo_codigo.py) |
| `SORA_CONFIRMAR_CHATGPT` | 1 solicita confirmación para el uso del navegador. | [conexiones_sora.py](../conexiones_sora.py) |
| `SORA_CONVERSACION` | Duración del turno conversacional en segundos, por ejemplo 75. | [sora.py](../sora.py) |
| `SORA_DEEPSEEK` | 1 habilita el proveedor si tienes su clave. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `SORA_DISCORD_CANAL` | ID numérico del canal de texto, distinto del ID del servidor. | [configurar_llamada.py](../configurar_llamada.py) |
| `SORA_DISCORD_TOKEN` | Token privado de un bot. | [configurar_llamada.py](../configurar_llamada.py) |
| `SORA_ESPERA_MAX` | Segundos máximos para la respuesta web, por ejemplo 240. | [modulo_ia_web.py](../modulo_ia_web.py) |
| `SORA_FONDOS_DIR` | Carpeta local de fondos. | [modulo_fondos.py](../modulo_fondos.py) |
| `SORA_FONDOS_SOCKET` | Ruta del socket de mpvpaper. | [modulo_fondos.py](../modulo_fondos.py) |
| `SORA_HF_IMAGEN_URL` | Punto de acceso del servicio de imágenes de Hugging Face. | [modulo_creativo.py](../modulo_creativo.py) |
| `SORA_IMAGEN_GEMINI_MODEL` | Identificador del modelo de imágenes de Gemini. | [modulo_creativo.py](../modulo_creativo.py) |
| `SORA_IMAGEN_PROVEEDORES` | Lista por orden de preferencia, por ejemplo pollinations,huggingface,gemini. | [modulo_creativo.py](../modulo_creativo.py) |
| `SORA_KDE_DESCARGAS` | Carpeta de destino para archivos del teléfono. | [modulo_drive.py](../modulo_drive.py) |
| `SORA_LIMITE_VOZ` | Longitud en caracteres a partir de la cual se trata una respuesta web como larga. | [modulo_ia_web.py](../modulo_ia_web.py) |
| `SORA_MICROFONO_INICIO` | 0 inicia con escucha pausada. Revisa también Inicio. | [configurar_sora.py](../configurar_sora.py) |
| `SORA_MISTRAL` | 1 habilita el proveedor si tienes su clave. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `SORA_MODO` | 1 chat, 2 PNG, 3 VRM. El argumento de arranque tiene prioridad. | [configurar_sora.py](../configurar_sora.py) |
| `SORA_NOMBRE_COMPLETO` | Nombre opcional en el módulo de ánimo. | [modulo_animo.py](../modulo_animo.py) |
| `SORA_OBS_CIERRE_MINUTOS` | Tiempo de cierre de OBS en minutos, por ejemplo 10. | [modulo_obs.py](../modulo_obs.py) |
| `SORA_OCR_LANG` | Código de idioma para Tesseract, por ejemplo spa. | [modulo_conectores.py](../modulo_conectores.py) |
| `SORA_OPENAI` | 1 habilita el proveedor si tienes su clave. | [modulo_cerebro.py](../modulo_cerebro.py) |
| `SORA_OPENANI_DIR` | Ruta absoluta de una instalación de confianza de OpenANI. | [modulo_openani.py](../modulo_openani.py) |
| `SORA_POLLINATIONS_URL` | Dirección de generación con el marcador {prompt}. | [modulo_creativo.py](../modulo_creativo.py) |
| `SORA_RECONOCER_MEI` | Compatibilidad con perfiles anteriores. Utiliza SORA_RECONOCER_VOZ. | [modulo_ajustes.py](../modulo_ajustes.py) |
| `SORA_SCREENPIPE_URL` | Servicio local de pantalla, normalmente http://127.0.0.1:3030. | [modulo_conectores.py](../modulo_conectores.py) |
| `SORA_STOCKFISH` | Nombre o ruta absoluta del motor de ajedrez. | [modulo_conectores.py](../modulo_conectores.py) |
| `SORA_TELEGRAM` | 1 permite iniciar el bot si están configurados el ID y el token. | [configurar_sora.py](../configurar_sora.py) |
| `SORA_TELEGRAM_AVISO` | 1 envía un mensaje al conectar. | [modulo_telegram.py](../modulo_telegram.py) |
| `SORA_TELEGRAM_ID` | ID numérico de la cuenta privada autorizada. | [configurar_telegram.py](../configurar_telegram.py) |
| `SORA_TELEGRAM_SINCRONIZAR` | 1 copia mensajes nuevos del escritorio al chat privado. Incluye texto de voz. | [conexiones_sora.py](../conexiones_sora.py) |
| `SORA_TELEGRAM_TOKEN` | Token privado de BotFather. | [configurar_sora.py](../configurar_sora.py) |
| `SORA_TEMA_QT` | Tema del visor Qt, por ejemplo generic. | [modulo_vrm.py](../modulo_vrm.py) |
| `SORA_UMBRAL_VOZ` | Umbral de similitud del perfil, por ejemplo 0.55. | [modulo_oido.py](../modulo_oido.py) |
| `SORA_USAR_WTYPE` | Mecanismo opcional de escritura de Wayland. Revisa la guía del escritorio. | [modulo_escritorio.py](../modulo_escritorio.py) |
| `SORA_USAR_YDOTOOL` | Eventos globales opcionales. Revisa la guía del escritorio. | [modulo_escritorio.py](../modulo_escritorio.py) |
| `SORA_VIDEO_NVENC` | 1 solicita el codificador NVIDIA compatible de FFmpeg. | [modulo_creativo.py](../modulo_creativo.py) |
| `SORA_VOZ` | Nombre de voz de Edge, por ejemplo es-MX-DaliaNeural. | [modulo_llamada_discord.py](../modulo_llamada_discord.py) |
| `SORA_VOZ_GEMINI` | Nombre de la voz de Gemini, por ejemplo Despina. | [modulo_voz.py](../modulo_voz.py) |
| `SORA_VOZ_MODELO` | Identificador del modelo de síntesis de Gemini. | [modulo_voz.py](../modulo_voz.py) |
| `SORA_VOZ_TONO` | Cambio de tono de Edge, por ejemplo +0Hz. | [sora.py](../sora.py) |
| `SORA_VOZ_VELOCIDAD` | Cambio de velocidad de Edge, por ejemplo +0%. | [sora.py](../sora.py) |
| `SORA_VRM` | Ruta completa de tu archivo .vrm. Omite la variable para el avatar incluido. | [configurar_sora.py](../configurar_sora.py) |
| `SORA_YTM_AUTH` | Archivo privado de autenticación de ytmusicapi. | [modulo_musica.py](../modulo_musica.py) |
| `SORA_YT_COOKIES` | Ruta al archivo privado de cookies de YouTube. | [configurar_sora.py](../configurar_sora.py) |
| `SORA_YT_HISTORIAL` | 0 evita solicitar el registro de la reproducción en el historial. | [conexiones_sora.py](../conexiones_sora.py) |
| `SORA_YT_JS` | Entorno JavaScript de yt-dlp, por ejemplo node. | [modulo_musica.py](../modulo_musica.py) |
| `SORA_YT_NAVEGADOR` | Nombre del navegador con tu sesión de YouTube o ninguno. | [configurar_sora.py](../configurar_sora.py) |
| `SORA_YT_ORIGEN` | navegador o archivo, según el origen de la sesión de YouTube. | [modulo_musica.py](../modulo_musica.py) |
