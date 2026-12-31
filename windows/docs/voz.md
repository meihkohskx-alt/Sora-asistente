[Manual de Windows 11](manual.md) · [Inicio](../README.md)

# Voz de Sora

Usa [Descargas](componentes.md) para preparar los modelos en `.venv/share/sora`. También puedes ejecutar `.\.venv\Scripts\python.exe preparar_oido.py --vosk` tras instalar requirements.txt. Sin el argumento solo se prepara Silero. Selecciona Vosk y Silero en Descargas para preparar ambos.

## Probar y configurar

Inicia Sora con `.\.venv\Scripts\python.exe sora.py 3`. Pregunta «Sora, ¿qué hora es?» y después pide una respuesta de varias oraciones. La voz elegida se conserva. Cambia estas variables en .env y reinicia para ajustar las funciones.

| Variable | Valor inicial | Uso |
|---|---|---|
| SORA_VAD | 1 | Aplica Silero en CPU a 16 kHz y 16 bits antes de Google. Conserva el mínimo de medio segundo. Si falta Silero queda el filtro de duración. |
| SORA_POR_FRASES | 1 | Empieza a reproducir mientras prepara las siguientes oraciones. Puede aumentar las solicitudes de síntesis. Con 0 vuelve a agrupar líneas. |
| SORA_CACHE_VOZ | 1 | Reutiliza frases cortas según texto, voz y ánimo. Máximo de 128 audios y 16 MiB en memoria hasta cerrar Sora. |
| SORA_ACTIVACION_LOCAL | 0 | Fuera del periodo de conversación y de las preguntas o confirmaciones pendientes, exige que Vosk oiga el nombre antes de enviar el clip a Google. También aplica a órdenes directas. |
| SORA_RECONOCER_VOZ | 0 | Filtra las órdenes de voz por similitud con el perfil local. |
| SORA_UMBRAL_VOZ | 0.55 | Similitud mínima entre 0 y 1. Al subirla se rechazan más muestras. |

Usa 0 para desactivar cualquiera de los interruptores. Las dos opciones de Vosk se cargan solo al necesitarlas. Si falta un modelo o el perfil requerido, se descarta el audio correspondiente y el chat sigue funcionando. Cuando se admite una llamada se envía el clip completo al reconocimiento habitual. La activación local puede equivocarse.

## Escucha por turnos

En Windows espera al final de la respuesta antes de hablar de nuevo. Si hay eco, prueba auriculares. Si el micrófono no capta audio, revisa el dispositivo de entrada predeterminado y el permiso de micrófono para aplicaciones de escritorio. Para probar Whisper local instala el modelo Base o Small desde Descargas y elige el mismo en Voz.

## Perfil opcional

Con Sora cerrada, abre **Configurar-Sora.cmd → Voz → Registrar mi voz** y lee las tres frases cuando se indique. Solo se guarda el vector medio en `~/.local/share/sora/voz.json`. Repetir el registro sustituye el perfil. Para olvidarlo, pulsa **Borrar perfil de voz** en el mismo panel. Activa el filtro solo después del registro. Las respuestas muy cortas, como «sí», pueden carecer de datos suficientes. En ese caso usa el chat. El perfil no acredita identidad ni sustituye las confirmaciones.

## Modelos y licencias

Como referencia para filtrar antes de transcribir se consultó [Atlas](https://github.com/sharith45/atlas-Assistant). Se ejecutan el modelo ONNX de [Silero VAD](https://github.com/snakers4/silero-vad) y los [modelos de Vosk](https://alphacephei.com/vosk/models) en español y de locutor. El instalador conserva la licencia de Silero junto al modelo.

Si ya usabas el filtro anterior, con Sora cerrada cambia el nombre de la opción a `SORA_RECONOCER_VOZ` y registra de nuevo tu voz antes de activarlo. El perfil anterior permanece en el equipo.
