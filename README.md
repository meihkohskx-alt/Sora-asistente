<div align="center">
  <img src="linux/assets/sora_cerrada.png" width="148" alt="Sora">
  <h1>Sora</h1>
  <p>Asistente de escritorio en español con chat, voz y avatar 3D</p>
  <p><a href="linux/README.md">Linux</a> · <a href="windows/README.md">Windows 11</a> · Alpha</p>
</div>

Puedes empezar escribiendo «¿Qué hora es?» o «Pon un temporizador de dos minutos» sin conectar una cuenta. Para conversar con una IA, usar Telegram o conectar otros servicios, abre **Configuración**.

| Elige tu edición | Inicio rápido | Integración con el escritorio |
| --- | --- | --- |
| [Linux](linux/README.md) · CachyOS y Hyprland | Entra en `linux/` y ejecuta `bash instalar.sh` | Espacios de trabajo, fondos y herramientas de Hyprland |
| [Windows 11 x64](windows/README.md) · experimental | Entra en `windows/` y abre `Instalar-Sora.cmd`. Después usa `Sora.cmd` | Escritorios virtuales, ventanas, audio y controles accesibles de Windows |

Cada carpeta contiene una aplicación independiente con su propio código, dependencias, recursos y pruebas. Elige una sola para instalar. Si descargaste un ZIP, extráelo por completo en una carpeta de tu usuario. El tamaño de la descarga excluye los entornos, las herramientas y los modelos que instalarás después.

## Manuales de configuración

| Qué quieres hacer | Linux | Windows 11 |
|---|---|---|
| Encontrar todas las guías | [Manual de Linux](linux/docs/manual.md) | [Manual de Windows](windows/docs/manual.md) |
| Buscar una función y probar un ejemplo | [136 habilidades](linux/docs/funciones.md) | [128 habilidades](windows/docs/funciones.md) |
| Consultar atajos, Gmail, Drive y Discord | [Órdenes adicionales](linux/docs/ordenes.md) | [Órdenes adicionales](windows/docs/ordenes.md) |
| Elegir qué descargar | [Componentes](linux/docs/componentes.md) | [Componentes](windows/docs/componentes.md) |
| Configurar desde el código | [Ejemplos de .env](linux/docs/entorno.md) · [Plantilla](linux/env.example) | [Ejemplos de .env](windows/docs/entorno.md) · [Plantilla](windows/env.example) |
| Buscar un interruptor o un valor permitido | [225 ajustes](linux/docs/ajustes.md) | [216 ajustes](windows/docs/ajustes.md) |
| Conectar IA, Google, Telegram, Discord y YouTube | [Cuentas](linux/docs/cuentas.md) | [Cuentas](windows/docs/cuentas.md) |
| Vincular el teléfono, OBS y otros servicios | [15 conexiones](linux/docs/servicios.md) | [15 conexiones](windows/docs/servicios.md) |
| Probar voz y avatar o resolver fallos | [Guías de uso](linux/docs/recetas.md) | [Guías de uso](windows/docs/recetas.md) |

**Ejemplo de configuración manual.** Cierra Sora y copia `env.example` como `.env` junto a la copia de `sora.py` que vas a ejecutar. Si ya existe, edítalo sin sobrescribir tus claves. Para probar el chat y abrir aplicaciones por texto, ajusta estas líneas una sola vez dentro de la plantilla.

```dotenv
SORA_MODO=1
SORA_MICROFONO_INICIO=0
SORA_VOZ_INICIO=0
SORA_MODULO_APPS=1
SORA_ACCION_ABRIR_APP=1
```

Inicia Sora y escribe «Abre la calculadora». Si no responde, revisa **Módulos → Aplicaciones y ventanas** y **Habilidades → Abrir app**. Los ajustes guardados en el panel pueden tener prioridad sobre el archivo. Para revocar solo la apertura de programas desactiva esa habilidad.

## Modos de interfaz

| Número | Interfaz |
| --- | --- |
| 1 | Chat clásico con voz opcional |
| 2 | Avatar 2D con imágenes PNG |
| 3 | Avatar VRM en 3D con chat, gestos y sincronización de labios |

Elige el modo en **Inicio → Guardar inicio**. El número que pases a `sora.py` se aplica a esa ejecución. Sin número, se usa la preferencia guardada. Si una instalación antigua fijaba el avatar en `.env`, usa `SORA_MODO=3`.

## Ejecutar desde el código

Abre una terminal en la carpeta que contiene `linux/` y `windows/`. Puedes obtener el código con Git o con **Code → Download ZIP**.

```sh
git clone https://github.com/meihkohskx-alt/Sora-asistente.git Sora-app
cd Sora-app
```

### Windows 11 · PowerShell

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

### Linux · Bash

Necesitas una sesión gráfica, Python 3.14, Tk, las cabeceras de PortAudio y herramientas de compilación. Para el visor instala también npm y PyQt6 WebEngine en el Python del sistema. Consulta [los requisitos de Linux](linux/README.md#instalacion).

```bash
cd linux
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m pip check
.venv/bin/python sora.py --configurar
```

Cierra el panel. Para usar el avatar instala los paquetes del visor una vez y arranca el modo 3. Para el chat basta con `.venv/bin/python sora.py 1`.

```bash
npm ci --ignore-scripts --prefix visor
.venv/bin/python sora.py 3
```

## Descargas y permisos

En Windows, **Descargas → Completa** selecciona los componentes pendientes. Revisa la lista, el espacio estimado y los programas de terceros antes de confirmar. En ambas ediciones puedes instalar solo lo que necesitas. Configura aparte las cuentas, los dispositivos y los permisos. Mantén privados `.env`, tokens, memoria, registros y archivos de configuración.

## Telegram

Vincula tu cuenta en el panel de Telegram y escribe `/ayuda` al bot por privado. Para controlar el escritorio consulta `/controlpc`. Linux ofrece vídeo a un canal privado. En [Windows](windows/README.md#telegram) la pantalla se actualiza por imágenes en el chat, con autorización en la PC y un límite de 10 minutos. Detén la sesión con `/pararpc` o el botón local.

## Pruebas y licencias

Desde `linux/` ejecuta `bash verificar.sh`. Desde `windows/` usa `.\.venv\Scripts\python.exe -m unittest -v test_windows`. Las pruebas automáticas se complementan con pruebas manuales de pantalla, audio, cuentas y hardware. Consulta la [licencia](LICENSE), los recursos de [Linux](linux/THIRD_PARTY_NOTICES.md) y [Windows](windows/THIRD_PARTY_NOTICES.md) y los [avisos de seguridad](SECURITY.md).
