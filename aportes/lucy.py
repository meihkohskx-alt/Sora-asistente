"""Adaptación de Pred_Rec de Marcos-RP (Apache 2.0).
Modificado para listas y calificaciones locales, sin pandas ni datos de otros usuarios.
"""
from collections import Counter
from sora_comun import normalizar


def busqueda_concreta(catalogo, notas, datos):
    tipos = "|".join(datos["tipos"])
    sigeneros = "|".join(datos["sigeneros"])
    nogeneros = "|".join(datos["nogeneros"])
    vistas = {titulo for titulo, _, _ in notas}
    favoritas = [tags for _, nota, tags in notas if nota >= 4 and tags]
    conteo_generos = Counter(g for tags in favoritas for g in tags.split())
    rows = len(favoritas)
    generos_mas15 = {g for g, n in conteo_generos.items() if n > rows * 0.15}
    resultados = []
    for tipo, peliculas in catalogo.items():
        if tipo not in tipos.split("|"):
            continue
        for titulo, tags in peliculas.items():
            generos = set(tags.split())
            if normalizar(titulo) in vistas or not generos.intersection(sigeneros.split("|")):
                continue
            if generos.intersection(nogeneros.split("|")):
                continue
            afinidad = sum((nota-3)*len(generos.intersection(g.split())) for _,nota,g in notas)
            resultados.append((afinidad,len(generos & generos_mas15),titulo))
    return [t for _,_,t in sorted(resultados,reverse=True)[:5]]


def predicciones(catalogo, notas, tipo):
    """Balanceo de Pred_Rec.predicciones y regresión de géneros con las notas locales."""
    from random import Random
    import numpy as np
    clases = {}
    for titulo, nota, tags in notas:
        if tags:
            clases.setdefault(nota, []).append((titulo, nota, tags))
    if sum(map(len, clases.values())) < 3 or len(clases) < 2:
        return "Primero califica tres títulos del catálogo con al menos dos puntuaciones distintas."
    conteo = int(min(map(len, clases.values())) * 1.5)
    balance = [x for grupo in clases.values()
               for x in Random(100496072).sample(grupo, min(conteo, len(grupo)))]
    generos = sorted({g for _, _, tags in notas for g in tags.split()})
    tipos = {normalizar(t):k for k,f in catalogo.items() for t in f}
    def vector(t, tags):
        return [float(g in tags.split()) for g in generos] + [float(tipos.get(t) == "serie")]
    x = np.array([vector(t,g) for t,_,g in balance])
    y = np.array([nota for _,nota,_ in balance])
    media = y.mean()
    centro = x.mean(axis=0)
    x -= centro
    pesos = np.linalg.solve(x.T @ x + np.eye(x.shape[1]), x.T @ (y-media))
    vistos = {titulo for titulo,_,_ in notas}
    salida = []
    for t, tags in catalogo[tipo].items():
        if normalizar(t) not in vistos:
            estimada = media + (vector(normalizar(t), tags)-centro) @ pesos
            salida.append((max(1, min(5, estimada)),t))
    return "\n".join(f"{p:.1f}/5 estimado · {t}" for p,t in sorted(salida, reverse=True)[:5]) or "Ya calificaste todo."
