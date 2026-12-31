[Manual de Windows 11](manual.md) · [Inicio](../README.md)

# Llamadas de Discord

Con el bot ya configurado, abre Descargas y selecciona **Discord · voz en llamadas**. El panel añade Git y FFmpeg si faltan.
El receptor de voz es una [extensión de terceros con soporte DAVE](https://github.com/Boschaynamo/discord-ext-voice-recv-dave)
fijada a una revisión concreta. La primera entrada descarga Whisper base y puede tardar.

1. Crea un canal de texto llamado **sora-llamada** en el servidor del canal de chat.
   El bot debe poder ver ambos y enviar mensajes. Si hay canales duplicados,
   define `SORA_DISCORD_CANAL_LLAMADA` con el ID del elegido en .env.
2. Concede al bot Conectar y Hablar en los canales de voz donde quieras usarlo.
   Limita esos permisos a las salas participantes. Usa canales de voz normales.
3. Pon archivos autorizados MP3, WAV, FLAC, OGG o M4A en `musica_discord/`
   desde el directorio de inicio de Sora o define `SORA_DISCORD_MUSICA` con una ruta absoluta.
   Los nombres se muestran en el chat. No se usan cuentas, cookies ni servicios de música.
4. Reinicia Sora. Entra a voz y menciona al bot en #sora-llamada con **@Sora entra**.
   Solo hay una llamada activa. Quienes estén en ella pueden escribir con la mención
   o comenzar una frase con «Sora». Por ejemplo, «Sora, ¿cómo se forma un arcoíris?».
   Di el nombre y la petición seguidos. Una pausa de 650 ms o 15 segundos de audio
   termina el turno. En el canal de chat original continúa el uso habitual de @Sora.

| Mensaje | Función |
| --- | --- |
| @Sora busca en YouTube Luna | Comparte la búsqueda en YouTube Music sin usar cookies de la laptop. No transmite el audio. |
| @Sora música | Lista la biblioteca |
| @Sora pon Luna | Añade una pista local. También acepta «reproduce título de artista» para archivos «Artista - Título.mp3» |
| @Sora pausa / @Sora continúa | Pausa o reanuda la música |
| @Sora siguiente | Salta una pista |
| @Sora detén | Vacía la cola y para la música |
| @Sora sal | Desconecta a Sora |

El administrador registrado puede pedir acciones de Discord. Las vistas previas
y resultados administrativos se muestran en texto. Para confirmar escribe **@Sora sí**
en el mismo canal antes de 60 segundos. Para seleccionar miembros usa menciones por texto.

## Privacidad

Avisa a los participantes antes de invitar al bot. Mientras está conectado procesa
el audio de cada hablante localmente en memoria para detectar el nombre. No guarda
grabaciones. Las preguntas activadas pasan al chat de Sora y las respuestas públicas
a Edge TTS. Los lectores del canal de texto pueden ver las respuestas aunque no
estén en voz. Usa permisos de canal acordes y pide **@Sora sal** al terminar.
