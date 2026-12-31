"""Órdenes locales y validación compartida con las propuestas del modelo."""
import re
from pathlib import Path
from sora_comun import normalizar

PLANAS = {"plano", "cuadrado", "rectangulo", "circulo", "poligono", "estrella"}
FORMAS = PLANAS | {"cubo", "caja", "esfera", "icoesfera", "cilindro", "prisma", "cono",
                   "piramide", "toro", "mono", "texto"}
POLIGONOS = {"triangulo":3, "pentagono":5, "hexagono":6, "octagono":8}
FORMATOS = {"glb", "gltf", "fbx", "obj", "stl", "ply", "vrm"}
COLORES = {"rojo":"ff0000", "azul":"0000ff", "verde":"00b050", "amarillo":"ffdd00",
           "blanco":"ffffff", "negro":"000000", "gris":"808080", "naranja":"ff8000",
           "morado":"8300ce", "rosa":"ff80aa", "dorado":"ffc040", "violeta":"8a2be2"}
PARAMS = {
    "accion":"escena, detalle, crear, editar, duplicar, guardar (copia .blend), exportar o vista",
    "forma":", ".join(sorted(FORMAS | POLIGONOS.keys())),
    "medidas":"lista XYZ en metros, XY para planos, [lado] para cuadrado o cubo",
    "radio":"metros para círculo, esfera, cilindro o cono",
    "altura":"metros para cilindro, cono, pirámide o prisma", "lados":"3 a 256",
    "posicion":"lista XYZ absoluta en metros", "rotacion":"lista XYZ en grados locales",
    "color":"color en español o #RRGGBB", "texto":"contenido de la figura texto",
    "puntos":"polígono personalizado, lista de 3 a 64 pares [x,y] en metros, en orden",
    "extrusion":"extrusión del texto o grosor de una superficie en metros",
    "bisel":"anchura de bisel no destructivo en metros", "objeto":"nombre exacto, por defecto el activo",
    "nombre":"nombre nuevo del objeto o archivo sin carpeta",
    "formato":"glb, gltf, obj, ply, fbx, stl o vrm", "seleccion":"true para exportar solo selección",
    "vision":"true solo si se pide análisis visual", "vista":"viewport, camera o angles",
}
CODIGO = Path(__file__).with_name("blender_escena.py").read_text(encoding="utf8")


def numero(v, positivo=True):
    if type(v) not in (float, int) or not -100000 <= v <= 100000 or (positivo and v < 0.00001):
        raise ValueError("Indica medidas positivas en metros y coordenadas dentro de ±100000.")
    return v


def validar(datos):
    p = dict(datos)
    if any(type(p.get(k, False)) is not bool for k in ("vision","seleccion")):
        raise ValueError("Revisa las opciones de visión y selección.")
    a = normalizar(p.get("accion") or ("crear" if p.get("forma") else "vista" if p.get("vision") else "escena"))
    p["accion"] = a
    permitidos = {"accion", "vision", "vista"}
    if a in ("guardar","exportar"):
        permitidos.update(("nombre","formato","seleccion"))
        fmt = normalizar(p.get("formato") or ("blend" if a == "guardar" else "")).lstrip(".")
        fmt = "glb" if fmt == "gbl" else fmt
        if fmt not in ({"blend"} if a == "guardar" else FORMATOS) or (fmt == "blend" and p.get("seleccion")):
            raise ValueError("Guarda la escena completa en .blend o exporta en " + ", ".join(sorted(FORMATOS)) + ".")
        p["formato"] = fmt
        nombre = p.get("nombre", "Escena")
        if not isinstance(nombre, str) or not re.fullmatch(r"[\w -]{1,60}(?:\."+fmt+")?", nombre, re.I) or not nombre.strip():
            raise ValueError("Indica un nombre de archivo sencillo, sin carpetas ni otra extensión.")
        p["nombre"] = nombre.split(".")[0].strip()
    elif a in ("crear","editar","duplicar","detalle"):
        if a != "crear":
            permitidos.add("objeto")
        if a in ("duplicar","crear"):
            permitidos.add("nombre")
        for k in ("objeto","nombre"):
            if k in p and (not isinstance(p[k],str) or not p[k].strip() or not p[k].isprintable()
                           or len(p[k].encode()) > 63):
                raise ValueError("Indica un nombre de objeto de hasta 63 bytes.")
        if a != "detalle":
            permitidos.update(("medidas","posicion","rotacion","color","bisel"))
            if "bisel" in p:
                numero(p["bisel"])
        if a == "editar" and not {"medidas","posicion","rotacion","color","bisel"}.intersection(p):
            raise ValueError("Indica medidas, posición, rotación o color.")
        if a == "crear":
            permitidos.add("forma")
            f = normalizar(p.get("forma"))
            if f in POLIGONOS:
                p["lados"], f = POLIGONOS[f], "poligono"
            if f not in FORMAS:
                raise ValueError("No reconozco la figura. Prueba un cuadrado, una esfera o un prisma.")
            p["forma"] = f
            if f in PLANAS and "extrusion" in p:
                permitidos.add("extrusion")
                numero(p["extrusion"])
            if f == "poligono" and "puntos" in p:
                permitidos.add("puntos")
                puntos = p["puntos"]
                if (not isinstance(puntos,list) or not 3 <= len(puntos) <= 64
                        or any(not isinstance(v,list) or len(v)!=2 for v in puntos)
                        or "medidas" in p or "lados" in p):
                    raise ValueError("Usa entre 3 y 64 puntos XY sin añadir medidas ni lados.")
                for x,y in puntos:
                    numero(x,False)
                    numero(y,False)
                area = sum(x*y2-y*x2 for (x,y),(x2,y2) in zip(puntos,puntos[1:]+puntos[:1]))
                if len(set(map(tuple,puntos)))!=len(puntos) or abs(area)<1e-10:
                    raise ValueError("Necesito un contorno con área y sin puntos repetidos.")
                if area < 0:
                    p["puntos"] = puntos[::-1]
            elif f in ("estrella","circulo","cilindro","cono","prisma","piramide","poligono","esfera","toro"):
                permitidos.add("lados")
                lados = p.setdefault("lados", {"prisma":6, "piramide":4, "poligono":6, "estrella":5}.get(f,32))
                if type(lados) is not int or not 3 <= lados <= 256:
                    raise ValueError("Indica entre 3 y 256 lados.")
            if f == "texto":
                permitidos.update(("texto","extrusion"))
                if not isinstance(p.get("texto"),str) or not p["texto"].strip() or len(p["texto"]) > 200:
                    raise ValueError("Indica un texto de 1 a 200 caracteres.")
                if "extrusion" in p:
                    numero(p["extrusion"])
            if "radio" in p or "altura" in p:
                if "medidas" in p or f not in ("circulo","esfera","cilindro","cono","piramide","prisma"):
                    raise ValueError("Usa medidas o radio y altura según la figura, sin combinarlos.")
                if f in ("circulo", "esfera") and "altura" in p:
                    raise ValueError("Usa solo el radio para el círculo o la esfera.")
                d = 2 * numero(p.pop("radio", 1))
                p["medidas"] = [d,d] + ([] if f == "circulo" else [d if f == "esfera" else numero(p.pop("altura",2))])
            if "medidas" in p:
                v = p["medidas"]
                n = 2 if f in PLANAS else 3
                if isinstance(v,list) and len(v)==1 and f in ("cuadrado","cubo","plano","esfera","circulo","icoesfera","estrella","poligono"):
                    p["medidas"] = v * n
                if not isinstance(p["medidas"],list) or len(p["medidas"]) != n or f == "texto":
                    raise ValueError(f"Indica {n} medidas para esa figura. Para texto usa extrusión.")
                if f in ("cuadrado","cubo") and any(x != v[0] for x in v):
                    raise ValueError("Usa rectángulo o caja para lados distintos.")
        for k in ("medidas","rotacion","posicion"):
            if k in p:
                if not isinstance(p[k],list) or len(p[k]) not in ((2,3) if k=="medidas" else (3,)):
                    raise ValueError("Indica las componentes de cada eje.")
                for x in p[k]:
                    numero(x,k=="medidas")
    elif a not in ("vista","escena"):
        raise ValueError("Operación de Blender no admitida.")
    if p.keys() - permitidos:
        raise ValueError("Hay parámetros que no corresponden a esa operación de Blender.")
    if a == "vista":
        p["vision"] = True
    if "vista" in p and (not p.get("vision") or p["vista"] not in ("viewport","camera","angles")):
        raise ValueError("Elige una vista del visor, cámara o varios ángulos.")
    if "color" in p:
        color = normalizar(p["color"])
        color = {"roja":"rojo","negra":"negro","blanca":"blanco","amarilla":"amarillo","morada":"morado"}.get(color,color)
        valor = COLORES.get(color, color.removeprefix("#"))
        if not re.fullmatch("[a-f0-9]{6}",valor):
            raise ValueError("Usa un color conocido o #RRGGBB.")
        p["color"] = color
        rgb = [int(valor[i:i+2],16)/255 for i in (0,2,4)]
        p["rgb"] = [v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4 for v in rgb]
    return p


def pregunta(datos):
    try:
        p = validar(datos)
    except ValueError:
        return None  # La ejecución solo comunicará el error de validación.
    a = p["accion"]
    pasos = []
    if a in ("guardar","exportar"):
        alcance = "la selección" if p.get("seleccion") else "la escena completa"
        pasos.append(f"{a} {alcance} como {p['nombre']}.{p['formato']} en una carpeta nueva de ~/Sora/Blender")
    if a in ("crear","editar","duplicar"):
        objeto = p["forma"] if a == "crear" else p.get("objeto","el objeto activo al confirmar")
        detalles = [f"{k} {p[k]}{unidad}" for k,unidad in (("nombre",""),("texto",""),("medidas"," m"),
                    ("posicion"," m"),("rotacion","°"),("extrusion"," m"),("lados",""),("color","")) if k in p]
        if "puntos" in p:
            detalles.append(f"contorno {p['puntos']} m")
        if "bisel" in p:
            detalles.append(f"bisel de {p['bisel']} m")
        lugar = " en el cursor 3D" if a == "crear" and "posicion" not in p else ""
        pasos.append(f"{a} {objeto}{lugar} en Blender" + (" con " + ", ".join(detalles) if detalles else ""))
    if p.get("vision"):
        pasos.append("enviar una captura de Blender a Gemini para describirla")
    return "¿Autorizas " + " y ".join(pasos) + "?" if pasos else None


def codigo(p):
    return CODIGO + f"\nprint('SORA_RESULTADO', operar({p!r}))\n"


NUM = r"(?:\d+(?:[.,]\d+)?|un[oa]?|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|veinte|cincuenta|cien)"
UD = r"(?:milimetros?|centimetros?|metros?|mm|cm|m)"
MED = rf"({NUM})\s*({UD})?"
SEP = r"\s*(?:x|×|por)\s*"
VECTOR = r"\(?\s*(-?\d+(?:\.\d+)?)[, ]+(-?\d+(?:\.\d+)?)[, ]+(-?\d+(?:\.\d+)?)\s*\)?"


def metros(valor, unidad):
    from sora_comun import extraer_numero
    n = float(valor.replace(",",".")) if valor[0].isdigit() else extraer_numero(valor)
    return n / (1000 if unidad and unidad.startswith(("mm","mil")) else
                100 if unidad and unidad.startswith("c") else 1)


def medidas(frase):
    for n in (3,2,1):
        m = re.fullmatch(SEP.join([MED]*n) + r"(?: de lado| de diametro)?", frase)
        if m:
            partes = m.groups()
            return [metros(partes[i], partes[i+1] or partes[-1]) for i in range(0,2*n,2)]


def orden(cmd):
    """Gramática sin proveedor. Nunca descartar en silencio una medida o un modificador."""
    original = " ".join(cmd.strip(" ¡!¿?.,").split())
    frase = normalizar(original)
    if not re.search(r"\bblender\b", frase) and not re.fullmatch(
            r"(?:crea|crear|modela) (?:un |una )?\w+ .*?(?:metros?|cm|mm|m)(?: de lado)?", frase):
        return None
    literal = re.fullmatch(r'(?:en blender[:,]? )?(crea (?:el )?texto|describe|mide) ["«](.+?)["»](?: en blender)?', original, re.I)
    if literal:
        if literal[1].lower().startswith("crea"):
            return {"forma":"texto","texto":literal[2]}
        return {"accion":"detalle","objeto":literal[2]}
    frase = re.sub(r"^(exporta|guarda) (?:el archivo de |el archivo )?blender ",r"\1 ", frase)
    frase = re.sub(r"^(?:en )?blender[:,]? | (?:en |de )?blender$", "", frase)
    frase = re.sub(r"^(?:por favor |puedes )", "", frase)
    if frase in ("describe la escena", "consulta la escena", "que hay en la escena",
                 "que objetos hay", "que hay", "lista los objetos"):
        return {}
    if frase in ("revisa la vista", "revisa blender con vision", "describe la imagen",
                 "que hay en la imagen", "que se ve", "que ves", "describe la vista",
                 "revisa la camara", "revisa desde varios angulos"):
        return {"accion":"vista", "vista":"camera" if "camara" in frase else
                "angles" if "angulos" in frase else "viewport"}
    if frase in ("mide el objeto", "mide el objeto activo", "describe el objeto seleccionado",
                 "que mide el objeto", "cuanto mide el objeto"):
        return {"accion":"detalle"}
    m = re.fullmatch(r"guarda(?:r)?(?: el archivo| el proyecto| la escena| una copia)?(?: como (.+))?",frase)
    if m:
        return {"accion":"guardar", "nombre":m[1] or "Escena"}
    m = re.fullmatch(r"exporta(?:r)?(?: (la seleccion|el objeto seleccionado|la escena|el archivo|todo))? (?:a |en |como )?\.?(\w+)(?: (?:como|con nombre) (.+))?",frase)
    if m:
        return {"accion":"exportar", "seleccion":m[1] in ("la seleccion","el objeto seleccionado"),
                "formato":m[2], "nombre":m[3] or "Escena"}
    objetivo = r"(?:el objeto(?: activo| seleccionado)?|la seleccion|el seleccionado)"
    m = re.fullmatch(r"(mueve|coloca|duplica|gira|rota) "+objetivo+r"(?: (?:a |en )?"+VECTOR+r"(?: grados| metros)?)?", frase)
    if m:
        p = {"accion":"duplicar" if m[1]=="duplica" else "editar"}
        if m[2]:
            p["rotacion" if m[1] in ("rota","gira") else "posicion"] = list(map(float,m.groups()[1:]))
        return p
    m = re.fullmatch(r"(?:pinta|colorea) "+objetivo+r" (?:de |en )?(#?\w+)", frase)
    if m:
        return {"accion":"editar", "color":m[1]}
    m = re.fullmatch(r"(?:redimensiona|escala) "+objetivo+r" a (.+)", frase)
    if m:
        return {"accion":"editar", "medidas":medidas(m[1])}
    m = re.fullmatch(r"(?:crea|crear|haz|agrega|anade|dibuja|modela|genera) (?:un |una )?(\w+)(.*)", frase)
    if not m or m[1] not in FORMAS | POLIGONOS.keys():
        return None
    p = {"forma":m[1]}
    resto = m[2].strip()
    pos = re.search(r"(?:^| )en (?:la posicion )?"+VECTOR+"$", resto)
    if pos:
        p["posicion"] = list(map(float,pos.groups()))
        resto = resto[:pos.start()].strip()
    color = re.search(r"(?:^| )(?:de color |color )?(#\w{6}|roj[oa]|verde|azul|negr[oa]|blanc[oa]|amarill[oa]|gris|naranja|morad[oa]|rosa|dorado|violeta)(?= |$)", resto)
    if color:
        p["color"] = color[1]
        resto = (resto[:color.start()]+resto[color.end():]).strip()
    for clave, palabra in (("bisel","bisel"), ("extrusion","grosor")):
        medida = re.search(r"(?:^| )con "+MED+" de "+palabra+"$", resto)
        if medida:
            p[clave] = metros(medida[1], medida[2])
            resto = resto[:medida.start()].strip()
    puntas = re.match(r"(?:de )?(\d+) puntas(?: |$)", resto)
    if puntas and p["forma"]=="estrella":
        p["lados"] = int(puntas[1])
        resto = resto[puntas.end():]
    lados = re.search(r"(?:^| )(?:(?:con|de) )?(\d+) lados$", resto)
    if lados:
        p["lados"] = int(lados[1])
        resto = resto[:lados.start()].strip()
    if not resto:
        return p
    resto = re.sub(r"^(?:de |con )","",resto)
    radio = re.fullmatch(MED+r" de radio(?: y "+MED+r" de (?:alto|altura))?",resto)
    if radio:
        p["radio"] = metros(radio[1],radio[2])
        if radio[3]:
            p["altura"] = metros(radio[3],radio[4])
        return p
    v = medidas(resto)
    if v:
        return dict(p,medidas=v)
    return None
