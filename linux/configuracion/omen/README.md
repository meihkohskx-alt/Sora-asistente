# Teclado OMEN de Sora

El servicio de sistema `sora-omen-rgb.service` se inicia al arrancar la computadora, incluso sin abrir Sora. La unidad instalada en `/etc/systemd/system/` ejecuta una copia de `sora-omen-rgb` en `/usr/local/sbin/`. Ambas pertenecen a root. Los cambios en este directorio del proyecto no modifican esas copias.

Antes de habilitar el servicio, configura la cuenta local que controlará la iluminación. Con `sudo systemctl edit sora-omen-rgb.service`, añade estas líneas y sustituye `tu_usuario` por el nombre de la cuenta. Sin esa opción, el script se detiene antes de cambiar el controlador en una placa compatible.

```ini
[Service]
Environment=SORA_OMEN_USUARIO=tu_usuario
```

Se validaron la placa 88FF y el módulo OMEN 1.5 del kernel 7.4.0-3-cachyos. Si un kernel carece del módulo compatible o cambia su versión de fuentes, se conserva el controlador de HP. En ese caso hay que revisar y compilar el módulo para ese kernel.

El servicio evita cargar los dos controladores a la vez. Cambiar de controlador puede afectar a los perfiles de energía. Solo concede permisos de iluminación. No cambia ajustes de ventilación ni fuerza el encendido del teclado. Si la carga o validación falla tras retirar hp_wmi, intenta restaurarlo.

## Comprobación después de reiniciar

Ejecuta `systemctl status sora-omen-rgb.service` y comprueba que existe `/sys/devices/platform/omen-rgb-keyboard/rgb_zones/zone00`. Para ver los detalles del arranque usa `journalctl -b -u sora-omen-rgb.service`. Sora también puede consultar el estado del teclado.

## Volver al controlador de HP

Ejecuta `sudo systemctl disable sora-omen-rgb.service` y reinicia cuando hayas guardado tu trabajo. HP sigue habilitado para el arranque normal. Para recuperar el inicio automático de OMEN, ejecuta `sudo systemctl enable --now sora-omen-rgb.service`.
