# Ver la PC en vivo desde Telegram

Sora envía un flujo continuo H.264 de hasta 1280 × 720 a 20 cuadros por segundo,
con cursor y sin sonido. Telegram puede introducir varios segundos de retardo.
El canal recibe el video y el chat privado del bot recibe las órdenes.
La PC debe estar encendida y desbloqueada, con Sora, **Control del escritorio** y **Capturas y visión** activos. Si desactivas cualquiera de los dos controles, Sora interrumpe la transmisión en la siguiente comprobación.

## Configuración

1. Crea un canal privado de Telegram sin otros miembros ni enlaces de invitación activos.
   Todos sus miembros podrán ver la pantalla. Sora no puede comprobar quién pertenece al canal.
2. En el perfil del canal, abre la transmisión en vivo y elige la opción para
   transmitir con una aplicación externa. Telegram proporciona el servidor y la clave.
3. Escribe `/configurarpc` al bot. En la ventana de la PC introduce la URL RTMPS
   de Telegram y después la clave. También puedes abrir el configurador con
   `.venv/bin/python modulo_vista_telegram.py configurar` desde el proyecto.
   No envíes la clave por chat. Se guarda en `~/.config/sora/directo-telegram`
   con permisos de lectura y escritura para tu usuario. Si se expone, renuévala en Telegram.
4. Antes de pulsar **Iniciar transmisión** en el canal, escribe `/verpc` al bot y confirma
   en 60 segundos. Espera a que Sora empiece a enviar video. Vuelve al mismo canal,
   pulsa **Iniciar transmisión** y comprueba que se ve la pantalla. Si cambia la clave,
   repite la configuración. Sora comparte el monitor elegido al pedir la confirmación.
5. Para terminar usa `/pararpc` o pulsa el botón rojo de la PC. Finaliza también el
   directo en Telegram. Sora interrumpe la emisión cuando detecta la sesión bloqueada
   o inactiva y después de 30 minutos. El video no se graba en la PC.

## Control desde el bot

- `/pc ventanas` y `/pc enfoca Firefox` permiten consultar y cambiar de ventana.
- `/pc controles` muestra los primeros controles accesibles de la aplicación.
- `/pc pulsa Aceptar` pulsa un botón identificado por su nombre.
- `/pc escribe aquí Hola` escribe en un campo compatible que ya tiene el foco.
- `/apagar` solicita confirmación antes de apagar el equipo, incluso fuera del directo.

El control depende de la accesibilidad de cada aplicación. No permite tocar directamente
el video, manejar una terminal ni desbloquear la PC. Evita abrir contraseñas, datos
personales y conversaciones privadas durante el directo.

El equipo usa Hyprland, loginctl, Tk, gpu-screen-recorder y libavformat con RTMPS.
Consulta la [ayuda de Telegram sobre transmisiones en vivo](https://telegram.org/faq#q-what-is-a-live-stream).
