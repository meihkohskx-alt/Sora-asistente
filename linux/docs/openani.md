# Movimiento opcional con OpenANI-1

En el modo 3 pulsa **OpenANI** en la barra superior. Mientras aparece «Cargando…» se conserva la animación habitual y puedes cancelar la carga con el mismo botón. Con «OpenANI ✓» el movimiento está activo. Otra pulsación vuelve al modo normal y libera el proceso. Si aparece «Reintentar», Sora seguirá usando su animación normal.

| Valor en `.env` | Al abrir Sora |
|---|---|
| `SORA_OPENANI=opcional` o sin variable | Movimiento normal y botón disponible |
| `SORA_OPENANI=1` | Movimiento OpenANI-1 seleccionado al arrancar |
| `SORA_OPENANI=0` | Sin botón ni productor |

Los cambios del botón duran la sesión. Los de `.env` se aplican al reiniciar. [Descargas](descargas.md) instala en `.integraciones/openani`. Una instalación previa en `~/.local/share/sora/openani` tiene prioridad y ocupa unos 1,1 GiB. Para otra ubicación usa `SORA_OPENANI_DIR` con una carpeta de confianza. La ruta predeterminada respeta `XDG_DATA_HOME`. El productor y sus dependencias se ejecutan en otro proceso de CPU. No se descargan archivos al pulsar el botón.

## Modo juego

Con `SORA_MODO_JUEGO=1` (predeterminado), al detectar Wuthering Waves, Punishing Gray Raven o Honkai Star Rail, Sora pasa a solo voz, cancela incluso una carga en curso, descarta las poses y el audio de movimiento y cierra el proceso de PyTorch. Si hay varios juegos, espera a que todos se cierren. Tras dos lecturas sin juegos, el avatar vuelve y solo se inicia el productor si estaba seleccionado. Durante la recarga puedes seguir hablando con Sora. Si ya hay un juego abierto al iniciar, se aplazan el visor y el movimiento.

## Cómo se integra

- `modulo_openani.py` valida el peso de cuerpo y las rotaciones recibidas. Usa el mismo archivo VRM que el visor. La integración actual funciona con VRM 1.0. Si el avatar no es compatible, vuelve al movimiento habitual.
- `modulo_labios.py` comparte el audio de voz de Sora ya decodificado en mono PCM16 a 16 kHz. El proceso lo recibe mediante un WAV temporal privado y lo remuestrea. No recibe el micrófono, el texto del chat ni claves de servicios. Si interrumpes la voz se cancela el movimiento de ese audio.
- `modulo_vrm.py` transmite la pose más reciente. `visor/avatar.js` combina las rotaciones con la mirada y da prioridad a los gestos VRMA. Si dejan de llegar poses, la mezcla vuelve progresivamente a la animación habitual. El modelo facial de OpenANI-1 se reserva para el diagnóstico.
- El coste medido y la prueba de los tres procesos simulados están en [rendimiento](rendimiento.md). El movimiento puede atravesar ropa o pelo, especialmente con otros avatares. No se ha configurado un perfil de colisión para la ropa.

## Diagnóstico independiente de cuerpo y cara

`probar_openani.py` es un diagnóstico manual. Sora no lo importa al arrancar. No cambia la voz, los gestos, las dependencias de `.venv` ni la configuración del visor. Para detenerlo usa Ctrl+C. Si detecta cualquiera de los tres juegos de Sora, cancela la prueba incluso si se desactivó el cambio automático de ventana.

## Entorno de prueba

El diagnóstico necesita un directorio de confianza fuera del proyecto. Ejecuta el productor de ese directorio con los permisos del usuario. La separación de entornos Python evita conflictos de dependencias, pero no constituye una máquina virtual ni un aislamiento de seguridad.

- Se usó [OpenANI-1 de OpenANImates](https://github.com/howdeploy/OpenANImates/tree/main/models/openani-1), copyright 2026 OpenANImates contributors, licencia Apache 2.0. Conserva `LICENSE` y `NOTICE` junto a `openani_producer.py`, `rig.py` y el paquete `openani/`. Las fuentes están en `recursos/openani`. Los pesos se descargan aparte.
- Coloca junto al productor los archivos `openani-1-body.safetensors` y `openani-1-face.safetensors` de [la revisión comprobada del modelo](https://huggingface.co/howdeploy/OpenANI-1/tree/8e2d10e43d4991cb364c48a1cedb2f8d77518f3b). Se verifican ambos SHA-256 antes de arrancar. La descarga automática del productor está desactivada.
- El subdirectorio `venv` del productor contiene Python 3.14, PyTorch para CPU, NumPy, SciPy y safetensors. Con el directorio del productor en la variable de shell `ANI`, estos son los comandos desde la raíz del proyecto.

```sh
# Solo para preparar un entorno nuevo en una carpeta con el productor y los pesos
uv venv --python /usr/bin/python3.14 "$ANI/venv"
uv pip install --only-binary :all: --python "$ANI/venv/bin/python" --torch-backend cpu torch==2.16.0+cpu numpy==2.5.5 scipy==1.18.1 safetensors==0.8.0
.venv/bin/python probar_openani.py "$ANI"
```

## Qué comprueba

1. Lee del GLB local de `assets/Sora.vrm` los nombres de huesos y expresiones VRM 1.0. Genera con eSpeak NG una frase corta en WAV temporal sin reproducirla. No usa cámara, micrófono ni servicios de voz externos.
2. Abre un proceso de CPU con dos hilos OpenMP y solicita el [protocolo NDJSON de OpenANImates](https://github.com/howdeploy/OpenANImates/blob/main/docs/openani.md). Envía `init` con los huesos disponibles y espera `ready`. La petición `speech` lleva `wav_path` y `start_ms`. El productor lee PCM de 16 bits, mezcla a mono y remuestrea a 24 kHz. La integración del visor reutiliza la decodificación de los formatos comprimidos. La pista de cinco vocales de `modulo_labios.py` por sí sola no contiene ese audio.
3. Pide 90 poses de reposo y 90 con voz a 30 solicitudes por segundo, con 400 ms de anticipación para el audio. Valida los tiempos, los huesos, las rotaciones unitarias y los pesos faciales finitos. Exige movimiento de cabeza y mayor apertura mandibular al hablar. Envía `speech_clear` y `stop`. Si algo falla, cierra el proceso.
4. Informa del uso de CPU del productor, el máximo RSS observado en cada intervalo y los tiempos de ida y vuelta. El productor precalcula poses. Las latencias no representan la duración de una inferencia individual. No se mide la sincronización audiovisual percibida, la calidad de los gestos, las colisiones con ropa ni el coste de dibujar el avatar.

La cara del avatar ofrece expresiones VRM como `aa`, `ih`, `ou`, `ee`, `oh`, `blinkLeft` y `blinkRight`. El productor emite canales ARKit como `jawOpen` y `eyeBlinkLeft`. Aplicar esos valores al visor requiere una conversión y resolver qué sistema controla los labios y parpadeos. Para el cuerpo hay que respetar la base de reposo de cada hueso y la prioridad de los gestos existentes.

## Resultados con Sora.vrm

Dos ejecuciones con Python 3.14.10, torch 2.16.0+cpu, NumPy 2.5.5, SciPy 1.18.1 y safetensors 0.8.0. PyTorch ocupó 788 MiB instalados. El entorno entero ocupó 1002 MiB y los pesos sumaron 139,7 MiB. El arranque hasta `ready` tardó 4,61 s en ambas pruebas.

| Métrica del productor aislado | Reposo | Voz |
|---|---:|---:|
| CPU, 100 % por núcleo lógico | 40,8 % | 132,4–147,2 % |
| RSS máximo de las muestras | 628,7–629,1 MiB | 633,2–633,7 MiB |
| Latencia p95 | 1,27–24,53 ms | 19,29–21,35 ms |
| Mayor latencia observada | 34,32 ms | 32,72 ms |
| Apertura máxima de mandíbula | 0 | 0,226 |

El productor devolvió rotaciones válidas de 43 de los 54 huesos en ambas ejecuciones. No emitió rotaciones para cadera, ojos ni los ocho huesos de piernas, pies y dedos de los pies. Hubo 90 orientaciones de cabeza distintas por tramo. De los 52 canales faciales posibles se observaron 49 y ninguno coincidió por nombre con las 18 expresiones de Sora. El movimiento corporal superior y la respuesta al WAV quedaron comprobados a nivel de datos. No se renderizaron las poses en el visor.

Una tercera ejecución se interrumpió al arrancar un proceso temporal denominado PGR.exe. El diagnóstico terminó en 0,55 s y no quedó ningún proceso hijo. No se usó un juego real.

La integración mantiene el movimiento original como opción predeterminada y conserva la sincronización labial del visor.
