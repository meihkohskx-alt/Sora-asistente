# Validación de 0.1.0-alpha.1

La candidata se probó localmente con Python 3.14 y un perfil temporal. Ejecuta `bash verificar.sh` tras [preparar el entorno](../CONTRIBUTING.md). Incluye comprobaciones de dependencias, pruebas de Python, canales faciales y animaciones. Muchas integraciones usan respuestas simuladas. El flujo de GitHub Actions queda preparado para el futuro repositorio.

## Pruebas de campo pendientes

Los 17 recorridos requieren validación integral. Usa cuentas de prueba y archivos desechables. Pide consentimiento para observar sesiones o usar dispositivos. No ejecutes acciones externas sin permiso. Las referencias C1–C8 cubren instalación, configuración, credenciales y módulos. D1–D4 cubren identidad, trato, humor y memoria.

| ID | Prueba | Criterio observable |
|---|---|---|
| 01 | Instalar desde clon limpio en otro equipo, sin claves, avatar propio ni micrófono | Arranca por texto, responde hora, abre ajustes, reinicia y sale sin trazas |
| 02 | Probar cuatro modos, pantallas pequeñas, teclado, escalado, cámara ausente y GPU limitada | Controles accesibles, alternativa funcional y cierre limpio |
| 03 | Ejecutar C1–C8 con perfil nuevo y migrado, credenciales ficticias y cuenta de prueba | Preferencias coherentes, reversibles y sin secretos expuestos |
| 04 | Preguntas D1–D4, conversación larga, memoria ficticia, olvido y perfil diferente | Atribución exacta, continuidad y separación de datos tras reiniciar |
| 05 | Silencio, ruido, voz humana, interrupción, desconexión de audio, Vosk, Silero y TTS | Medir errores por orden, latencia y activaciones falsas. Respetar silencio y permisos |
| 06 | Abrir calculadora, leer ventana, OCR y captura permitida o rechazada | Ventana correcta y cero capturas o envíos denegados |
| 07 | Tarea de varios pasos, cancelar a mitad, revocar, repetir y perder conexión | Informar pasos completados y pendientes, sin duplicar efectos |
| 08 | Proyecto temporal, generación, edición, respaldo, restauración, terminal, dependencias y aprendizaje | Solo cambia el destino aprobado. Restauración exacta y limpieza de procesos |
| 09 | PDF, DOCX, XLSX, PPTX, EPUB, conversiones, imágenes, tablas y consultas de vuelos | Abrir resultados y comparar contenido con datos conocidos |
| 10 | Alarmas, calendario, recordatorios, Pomodoro, resumen e iniciativas | Horario y zona correctos, entrega única y respeto del silencio |
| 11 | IA, navegador, búsqueda, visión y música con red normal, lenta, caída y cuota agotada | Error accionable, alternativa consentida y recuperación |
| 12 | Google, Drive, correo, Telegram, Discord, llamadas y administración con usuarios de prueba | Permisos por remitente, vista previa, cancelación, revocación y ausencia de envíos imprevistos |
| 13 | Steam, juegos, OBS, Blender, teléfono, luces, enchufes, teclado, notificaciones y MCP | Confirmar efecto en dispositivo de prueba y restaurar estado. Marcar hardware ausente |
| 14 | Modos 2D/VRM, V4L2, gestos, baile, OpenANI y juego con distintas GPU | Sin bloqueos, comprobar sincronía visual, prioridad y recuperación |
| 15 | Apagar todas las habilidades y probar chat, voz, reglas locales, agente, canales y tareas programadas | Ninguna acción desactivada se ejecuta. Se puede volver a ajustes |
| 16 | Exportar, borrar, reiniciar y revisar memoria, registros, cachés y tráfico del modo local | Sin datos recuperados indebidamente, secretos en diagnósticos ni conexiones externas |
| 17 | Actualizar desde versión anterior, simular configuración dañada y volver atrás | Recuperación sin pérdida de preferencias ni mezcla de perfiles |

Para cada prueba anota versión, entorno, identificador del [inventario](permisos.md), canal, entrada, permisos, resultado esperado y observado, efectos, limpieza y evidencia sin datos personales. Distingue simulación y prueba real. Marca cada caso como pendiente, aprobado, fallido o bloqueado. Repite con parámetros inválidos, denegación, cancelación, permisos revocados, dependencia ausente y fallo externo donde corresponda.

Antes de considerar estable esta versión falta medir arranque, latencia, memoria y CPU/GPU en el mismo equipo, con 20 repeticiones, mediana y percentil 95. Falta observar una sesión de ocho horas y la experiencia de tres personas con consentimiento.
