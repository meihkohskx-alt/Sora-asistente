# Colaborar con Sora

Usa una copia limpia sin `.env`, cuentas ni documentos personales. Con Python 3.14, Tk, cabeceras de PortAudio, Poppler (`poppler-utils` en Ubuntu), FFmpeg, Node.js 22 y npm, prepara el entorno desde la raíz.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm ci --ignore-scripts --prefix visor
bash verificar.sh
```

El verificador usa un perfil temporal para Python. Si una suite falla o encuentra cero pruebas, termina con error. Las pruebas de hardware, escritorio y cuentas se hacen aparte con autorización y datos ficticios. Consulta la [matriz](docs/validacion.md).

Para añadir una habilidad, sigue el [ejemplo de desarrollo](docs/desarrollo.md). Declara sus permisos, añade pruebas de éxito, rechazo y desactivación, y regenera el inventario. Describe cómo reproducir el cambio y revertirlo. Conserva los créditos y documenta el origen y licencia de los recursos que incluyas.

Al enviar un aporte autorizas su distribución bajo [LICENSE](LICENSE) en la medida de tus derechos. Respeta el [código de conducta](CODE_OF_CONDUCT.md) y comunica los problemas de seguridad [en privado](SECURITY.md).

Las versiones usan MAYOR.MENOR.PARCHE con sufijo de prueba como `-alpha.1`. Antes de una entrega actualiza VERSION y CHANGELOG.md, y comprueba una copia limpia.
