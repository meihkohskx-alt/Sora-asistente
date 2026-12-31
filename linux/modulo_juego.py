"""Cambio automático entre avatar y voz según los procesos de los juegos."""
import os
import threading

import psutil


def habilitado():
    return os.getenv("SORA_MODO_JUEGO", "1").strip().lower() not in ("0", "off", "no", "false")


def identificar(nombre, ruta="", carpeta=""):
    nombre = nombre.casefold()
    ruta = ruta.strip('"').replace("\\", "/").casefold()
    carpeta = carpeta.replace("\\", "/").casefold()
    ejecutable = ruta.rsplit("/", 1)[-1]
    for archivo, juego in (("pgr.exe", "Punishing Gray Raven"),
                           ("starrail.exe", "Honkai Star Rail"),
                           ("wuthering waves.exe", "Wuthering Waves")):
        if archivo in (nombre, ejecutable):
            return juego
    # Linux puede truncar el nombre a 15 bytes. Otros juegos de Unreal
    # también usan Client-Win64-Shipping.exe, así que comprobamos la ruta.
    if (ejecutable == "client-win64-shipping.exe" or nombre.startswith("client-win64-sh")):
        if any("/wuthering waves game/" in p or "/steamapps/compatdata/3513350/" in p
               for p in (ruta, carpeta + "/")):
            return "Wuthering Waves"
    return None


def abiertos():
    for proceso in psutil.process_iter():
        try:
            nombre = proceso.name().casefold()
            if not nombre.startswith(("pgr", "starrail", "wuthering", "client-win64", "wine", "mainthrd", "gamethread", "unitymain")):
                continue
            if proceso.status() == psutil.STATUS_ZOMBIE:
                continue
            juego = identificar(nombre)
            if juego:
                yield juego
                continue
            args = proceso.cmdline()
            if not args:
                continue
            ruta = args[0]
            if os.path.basename(ruta) in ("wine", "wine64", "wine-preloader", "wine64-preloader") and len(args) > 1:
                ruta = args[1]
            juego = identificar(nombre, ruta)
            if juego:
                yield juego
                continue
            if "client-win64" in nombre or "client-win64" in ruta.casefold():
                juego = identificar(nombre, ruta, proceso.cwd())
                if juego:
                    yield juego
        except (psutil.Error, OSError):
            continue


def detectar():
    return next(abiertos(), None)


def vigilar(panel, ventana, cierre, registrar=None):
    """Mantener vivo el visor. Dos lecturas vacías evitan parpadeos al cambiar de proceso."""
    def bucle():
        ausencias = 0
        while not cierre.wait(2) and ventana.poll() is None:
            try:
                if registrar:
                    juegos = set(abiertos())
                    registrar(juegos)
                    juego = next(iter(juegos), None)
                else:
                    juego = detectar()
                ausencias = 0 if juego else ausencias + 1
                if bool(juego) == panel.solo_voz or (not juego and ausencias < 2):
                    continue
                ventana.stdin.write(b"0" if juego else b"1")
                ventana.stdin.flush()
                panel.solo_voz = bool(juego)
                print(f"[Juego] Solo voz • {juego}" if juego else "[Juego] Avatar restaurado")
            except (OSError, ValueError, psutil.Error) as error:
                print(f"[Juego] No pude actualizar el visor ({error})")

        if registrar:
            registrar(set())

    threading.Thread(target=bucle, daemon=True, name="modo-juego").start()


def contar(cierre, registrar):
    def bucle():
        while not cierre.wait(5):
            registrar(set(abiertos()))
        registrar(set())
    threading.Thread(target=bucle, daemon=True, name="tiempo-juego").start()
