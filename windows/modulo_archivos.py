"""Operaciones locales del proyecto. Las rutas se autorizan en modulo_aportes.proyecto."""
from contextlib import contextmanager
import csv
import json
import math
from pathlib import Path
import statistics
import tempfile
from zipfile import ZipFile


@contextmanager
def copia(origen, etiqueta, extension):
    with tempfile.NamedTemporaryFile(dir=origen.parent, prefix=origen.stem+"_"+etiqueta+"_",
                                     suffix="."+extension, delete=False) as f:
        destino = Path(f.name)
    try:
        yield destino
    except BaseException:
        destino.unlink(missing_ok=True)
        raise


def texto(ruta, operacion):
    contenido = ruta.read_text(encoding="utf-8-sig")
    if operacion == "count":
        return f"{len(contenido.split())} palabras · {len(contenido.splitlines())} líneas · {len(contenido)} caracteres"
    def invalido(constante):
        raise ValueError("Constante no válida en JSON")

    datos = json.loads(contenido, parse_constant=invalido)
    if operacion == "validate":
        return "JSON válido."
    with copia(ruta, "formato", "json") as salida:
        salida.write_text(json.dumps(datos, ensure_ascii=False, indent=2, allow_nan=False)+"\n", encoding="utf8")
    return "Guardé "+salida.name


def contenido_zip(ruta):
    with ZipFile(ruta) as archivo:
        entradas = archivo.infolist()
        return "\n".join([f"{len(entradas)} entradas"] +
                         [f"{e.filename[:200]} · {e.file_size} bytes" for e in entradas[:30]])


def imagen(ruta, operacion, valor):
    from PIL import Image, ImageOps
    with Image.open(ruta) as original:
        if original.width * original.height > 24_000_000 or getattr(original, "n_frames", 1) != 1:
            raise ValueError
        if operacion == "info":
            return f"{original.format} · {original.width} × {original.height} px · {ruta.stat().st_size} bytes"
        foto = ImageOps.exif_transpose(original)
        opciones = {}
        if operacion == "resize":
            ancho = int(valor)
            alto = max(1,round(foto.height * ancho / foto.width))
            if ancho <= 0 or ancho * alto > 24_000_000:
                raise ValueError
            foto = foto.resize((ancho,alto),Image.Resampling.LANCZOS)
            etiqueta, extension = "resized", ruta.suffix[1:].lower()
        elif operacion == "compress":
            calidad = int(valor or 80)
            if not 1 <= calidad <= 100:
                raise ValueError
            opciones["quality"] = calidad
            etiqueta, extension = "comprimida", "jpg"
        else:
            etiqueta, extension = "convertida", valor.lower()
        if extension not in ("png","webp","bmp","tiff","jpg","jpeg"):
            raise ValueError
        if extension in ("jpg","jpeg"):
            foto = foto.convert("RGB")
        with copia(ruta, etiqueta, extension) as salida:
            foto.save(salida, **opciones)
    return "Guardé "+salida.name


def _filas(ruta):
    if ruta.suffix.lower() == ".csv":
        with ruta.open(encoding="utf-8-sig", newline="") as f:
            yield from csv.reader(f)
        return
    import openpyxl
    with ZipFile(ruta) as paquete:
        if sum(e.file_size for e in paquete.infolist()) > 24_000_000:
            raise ValueError
    libro = openpyxl.load_workbook(ruta, read_only=True, data_only=True, keep_links=False)
    try:
        hoja = libro.active
        if (hoja.max_row or 0)>10001 or (hoja.max_column or 0)>80:
            raise ValueError
        yield from hoja.values
    finally:
        libro.close()


def _celda(valor):
    if isinstance(valor,str) and valor.lstrip().startswith(("=", "+", "-", "@")):
        try:
            if math.isfinite(float(valor)):
                return valor
        except ValueError:
            pass
        return "'"+valor
    return valor


def tabla(ruta, formato):
    filas = []
    for i, fila in enumerate(_filas(ruta)):
        if not 1 <= len(fila) <= 80 or i > 10000 or i * len(fila) > 100000:
            raise ValueError
        if filas and len(fila) != len(filas[0]):
            raise ValueError
        filas.append(fila)
    if not filas:
        raise ValueError
    nombres = [str(v).strip() if v is not None else "" for v in filas[0]]
    if not all(nombres) or len(set(nombres)) != len(nombres):
        raise ValueError
    if not formato:
        resumen = [f"{len(filas)-1} filas · {len(nombres)} columnas"]
        for titulo, columna in zip(nombres,zip(*filas[1:])):
            numeros = []
            for valor in columna:
                try:
                    numero = float(valor)
                except (TypeError,ValueError):
                    continue
                if math.isfinite(numero):
                    numeros.append(numero)
            if numeros:
                resumen.append(f"{titulo}: media {statistics.fmean(numeros):g}, mediana {statistics.median(numeros):g}, "
                               f"mínimo {min(numeros):g}, máximo {max(numeros):g}")
        return "\n".join(resumen)
    if formato not in ("csv","xlsx","json"):
        raise ValueError
    with copia(ruta, "tabla", formato) as salida:
        if formato == "json":
            registros = [dict(zip(nombres,f)) for f in filas[1:]]
            salida.write_text(json.dumps(registros,ensure_ascii=False,default=str,allow_nan=False),encoding="utf8")
        elif formato == "csv":
            with salida.open("w",encoding="utf8",newline="") as archivo:
                csv.writer(archivo).writerows([_celda(v) for v in fila] for fila in filas)
        else:
            import openpyxl
            libro = openpyxl.Workbook(write_only=True)
            hoja = libro.create_sheet()
            for fila in filas:
                hoja.append([_celda(v) for v in fila])
            libro.save(salida)
    return "Guardé "+salida.name
