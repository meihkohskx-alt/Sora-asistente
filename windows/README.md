# Sora para Windows 11

Edición experimental independiente para Windows 11 x64. El programa, los recursos, las preferencias y el entorno Python se mantienen por separado de la edición Linux. No se necesita WSL.

**[Manual completo](docs/manual.md)** · [Funciones con ejemplos](docs/funciones.md) · [Órdenes adicionales](docs/ordenes.md) · [Descargas](docs/componentes.md) · [Cuentas](docs/cuentas.md) · [Servicios](docs/servicios.md) · [Configurar .env](docs/entorno.md) · [Ajustes](docs/ajustes.md) · [Diagnóstico](docs/recetas.md)

## Instalación

1. Descomprime el paquete completo en una ruta corta de tu usuario con permiso de escritura. Si usas el repositorio, entra en `windows`.
2. Abre **Instalar-Sora.cmd**. Si falta Python 3.13 x64, ofrece instalarlo con WinGet. Si no tienes WinGet, instala [Instalador de aplicación](https://apps.microsoft.com/detail/9nblggh4nns1) o [Python 3.13 x64](https://www.python.org/downloads/windows/) con Tk y el lanzador `py`.
3. El instalador prepara el entorno y abre Configuración. Puedes empezar en modo 1 sin cuentas ni micrófono. Para el modo 3 elige **Visor VRM** en Descargas si quedó pendiente.
4. Usa **Sora.cmd** en los siguientes inicios. Para volver al panel usa **Configurar-Sora.cmd**. Activa solo las funciones que necesites. Algunas requieren habilitar tanto el módulo como la acción.

Las claves pueden quedar solo en la sesión o guardarse en el Administrador de credenciales de Windows. Si usas `.env`, guárdalo dentro de esta carpeta. Las preferencias se guardan en `%USERPROFILE%\.config\sora`. Conserva tus datos locales al actualizar. No compartas una carpeta que ya hayas usado con tus cuentas.

## Ejecutar directamente con Python

Necesitas Python 3.13 x64 con Tk y el lanzador `py`. Si ya tienes el ZIP exclusivo de Windows, abre PowerShell junto a `sora.py` y omite el primer comando.

```powershell
cd windows
$env:PYTHONUTF8 = "1"
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe sora.py --configurar
```

Para el avatar abre **Descargas → Visor VRM → Instalar selección**. También puedes instalarlo desde la terminal si ya tienes Node.js con npm.

```powershell
.\.venv\Scripts\python.exe -c "from descargas_sora import gestos; gestos()"
npm.cmd ci --ignore-scripts --prefix visor
```

Cierra el panel y ejecuta el modo que quieras. Cambia el número por 1 o 2 si prefieres otro modo.

```powershell
.\.venv\Scripts\python.exe -X utf8 sora.py 3
```

## Descargas

**Básica** desmarca los extras. **Completa** selecciona lo pendiente entre 32 componentes. También puedes elegirlos uno por uno. Pulsa **Instalar selección**, revisa los requisitos añadidos y confirma. Si falla algo, quedan seleccionados los pendientes para reintentar. Reinicia Sora al terminar.

- El panel usa [WinGet](https://learn.microsoft.com/windows/package-manager/winget/install) para aplicaciones como Node.js, Git, FFmpeg, mpv, LibreOffice, OBS, Blender y Krita. La confirmación autoriza los acuerdos de los paquetes indicados. Windows puede pedir elevación.
- Sora comprueba los ZIP de [Stockfish](https://github.com/official-stockfish/Stockfish/releases/tag/sf_19), [ActivityWatch](https://github.com/ActivityWatch/activitywatch/releases/tag/v0.14.5) y [Screenpipe](https://github.com/screenpipe/screenpipe/releases/tag/cli-latest) con SHA-256. Si cambia el archivo de origen, se detiene esa descarga. Las herramientas portátiles quedan en `.integraciones/`.
- También puedes preparar voz local, traducción, OCR, Chromium, llamadas de Discord y movimiento del avatar. Algunos modelos se descargan al primer uso. Instalar un componente deja sus permisos y cuentas bajo tu control.

## Telegram

En **Telegram**, vincula tu bot siguiendo el código temporal y confirma tu propia cuenta en la PC. Activa **Control del escritorio** y **Capturas y visión** y reinicia Sora. Escribe `/ayuda` o `/controlpc` en el chat privado del bot.

1. Envía `/verpc`, confirma en el chat y acepta en la PC antes de un minuto. Cierra datos sensibles antes de compartir. La pantalla principal se envía a Telegram sin audio. El bot actualiza la misma imagen cuando cambia, aproximadamente cada tres segundos.
2. Prueba `/pc ventanas`, `/pc enfoca Firefox`, `/pc controles`, `/pc pulsa Aceptar` o `/pc escribe aquí Hola`. Los cambios requieren confirmación. Solo se permite escribir en un campo accesible vacío y enfocado.
3. Usa `/pararpc` o el botón rojo. La sesión dura hasta diez minutos y se corta si Windows se bloquea o se revocan los permisos. El bot intenta retirar la imagen al terminar. Si falla la conexión o se cierra Sora de golpe puede quedar una copia en el chat.

Esta edición usa [mensajes de Telegram](https://core.telegram.org/bots/api#editmessagemedia) en lugar del vídeo RTMPS de Linux. El chat y las capturas puntuales funcionan por separado.

## Escritorios y ventanas

Con el módulo Sistema y las acciones correspondientes habilitadas, prueba estas órdenes.

| Orden | Resultado esperado |
| --- | --- |
| Crea un escritorio virtual | Crea un escritorio y cambia a él |
| Ve al escritorio 2 | Selecciona el segundo si existe |
| Mueve Firefox al escritorio 2 | Traslada las ventanas coincidentes |
| Quita el escritorio actual | Pide confirmación y traslada las ventanas a otro escritorio |
| Abre la calculadora en este escritorio | Usa el escritorio actual |

La numeración comienza en 1 y puede cambiar al quitar un escritorio. La integración usa [pyvda](https://pypi.org/project/pyvda/) y depende de la compilación de Windows. Comprueba el resultado con Win+Tab. La automatización local usa UI Automation, exige confirmar cambios y solo escribe en campos vacíos identificables. El sonido usa [pycaw](https://pypi.org/project/pycaw/). El brillo depende del monitor. Luz nocturna y Windows Update abren sus paneles de configuración.

## Funciones opcionales

- El modo 2 usa imágenes locales. El modo 3 usa [el visor VRM](visor/README.md). Los 40 movimientos se extraen de `visor/gestos.zip` durante la instalación.
- En Descargas se preparan modelos y conectores adicionales. Para Google, Telegram, Discord y proveedores de IA configura tus propias cuentas. Git es necesario para los complementos de llamadas que se instalan desde repositorios.
- OBS requiere WebSocket local y un perfil, colección y escena llamados `Sora Pantalla`. Usa una sola fuente visible de captura de pantalla y la carpeta de grabación `%USERPROFILE%\.cache\sora\obs`. Si tienes un solo perfil y una sola captura, cierra OBS y ejecuta `.venv\Scripts\python.exe configurar_obs.py` para preparar una copia independiente.

## Alcance y pruebas

Se excluyen Hyprland, los fondos, el controlador OMEN de Linux y el monitor de interrupciones de voz que dependía de PulseAudio. El audio de otras aplicaciones por MPRIS y las notificaciones de Steam por D-Bus no están disponibles.

Para probar la instalación ejecuta `.venv\Scripts\python.exe -m unittest -v test_windows`. Las pruebas con simulaciones no certifican el hardware. El flujo de GitHub Actions en `.github/workflows/windows.yml` comprueba instalación, panel y chat en un ejecutor Windows Server. Aún falta validar en Windows 11 interactivo el audio, la sesión de Telegram, los escritorios reales, la aceleración 3D y las integraciones con cuentas externas.
