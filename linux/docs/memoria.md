# Memoria y aprendizaje

Al reiniciar Sora, prueba estas órdenes por voz o chat. Si Sora espera una confirmación, respóndela primero.

| Orden | Resultado |
|---|---|
| «Recuerda que tomo el café con leche» | Guarda el dato localmente. |
| «¿Qué recuerdas sobre el café?» | Consulta ese tema. |
| «Corrige el recuerdo de café por tomo el café solo» | Sustituye el dato. Si hay varias coincidencias, especifica una frase más precisa. |
| «Olvida lo del café» | Elimina los recuerdos y preferencias que mencionan ese tema. |
| «¿Qué sabes de mí?» | Lee hasta ocho datos recientes. |

## Preferencias

Tras una respuesta, di «bien» para guardar un ejemplo de lo que te gustó. Si respondes «así no, mejor usa una tabla», Sora guardará esa indicación asociada a palabras de la pregunta anterior. Una corrección sobre el mismo tema sustituye la preferencia anterior. La indicación se incluye en el contexto de respuestas relacionadas. El modelo puede interpretarla de forma diferente. Estas preferencias no conceden permisos ni entrenan el modelo.

La búsqueda local FTS5 usa términos de la orden y omite palabras comunes. Recupera hasta cinco recuerdos para el modelo. Puede fallar con sinónimos sin palabras compartidas. Una consulta de memoria explícita por tema muestra hasta ocho coincidencias. Para olvidar usa una palabra o frase que aparezca en el recuerdo.

## Habilidades personales

Prueba «Aprende la habilidad grito para convertir texto a mayúsculas». También puedes decir «Aprende a contar palabras». Sora usa el proveedor de código configurado. Revisa el script en el chat antes de aceptar la prueba. Tras la prueba revisa el resultado y responde por separado si deseas guardarlo. Una negativa o el vencimiento del plazo cancela ese paso. Si no puedes ver el chat, espera a tenerlo disponible antes de pedir una habilidad.

- «Lista mis habilidades».
- «Usa la habilidad grito con buenos días».
- «Desactiva la habilidad grito».
- «Activa la habilidad grito».
- «Borra la habilidad grito».

Solo se admiten scripts Python cortos de cálculo y transformación de texto, con entrada opcional y salida por print. Se revisan la sintaxis y las operaciones admitidas antes de cada ejecución. Se limitan tiempo, memoria y tamaño de salida y se usa un entorno temporal sin las variables de Sora. La carpeta temporal no proporciona aislamiento de seguridad. No se permiten privilegios, comandos del sistema, acceso directo a archivos ni red. El modelo no puede invocar estas habilidades directamente. Usar, reactivar y borrar requieren confirmación.

## Archivos y privacidad

- `memoria.sqlite3` contiene datos y preferencias. La migración de un JSON compatible conserva el original como `memoria.json.bak`. Al corregir u olvidar, también se retira el dato anterior de esa copia. El respaldo no se vuelve a importar si la base ya se inicializó.
- `habilidades_sora.sqlite3` guarda únicamente las habilidades aprobadas y su estado.
- Ambos archivos son locales y sin cifrar, con permisos de lectura y escritura para su propietario. No compartas estos archivos. El filtro de credenciales es preventivo y puede equivocarse. Evita dictar o escribir contraseñas.
- El reconocimiento y la síntesis de voz pueden usar servicios externos. La respuesta del modelo puede incluir contexto relacionado. Olvidar un recuerdo elimina su registro y depura coincidencias del historial activo y los temas recientes. El chat visible, hilos guardados expresamente, registros externos y archivos exportados son independientes.

En .env puedes poner `SORA_MEMORIA=0`, `SORA_RETROALIMENTACION=0` o `SORA_HABILIDADES_APRENDIDAS=0` y reiniciar. Apagar un módulo conserva los datos. Las habilidades personales son independientes del interruptor de recuerdos.

Las pruebas de `.venv/bin/python -m unittest test_sora.MemoriaAprendizaje -v` usan archivos temporales y respuestas simuladas. Se consultaron [Hermes Agent](https://github.com/NousResearch/hermes-agent) y [Atlas](https://github.com/sharith45/atlas-Assistant) como referencias para la búsqueda y las habilidades. La implementación es propia.
