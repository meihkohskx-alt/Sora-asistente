"""Puente Win32. Las direcciones son HWND y los escritorios se numeran desde 1."""
import os
import threading

_local = threading.local()
_anterior = None


def inicializar():
    if not getattr(_local, 'com', False):
        import pythoncom
        pythoncom.CoInitialize()
        _local.com = True


def ficha(d):
    return {"id": d.number, "name": d.name or str(d.number)}


def ventana(hwnd):
    import win32gui as gui
    import win32process
    import psutil
    pid = win32process.GetWindowThreadProcessId(hwnd)[1]
    try:
        clase = os.path.splitext(psutil.Process(pid).name())[0]
    except psutil.Error:
        clase = gui.GetClassName(hwnd)
    escritorio = {}
    try:
        from pyvda import AppView
        escritorio = ficha(AppView(hwnd).desktop)
    except Exception:
        pass
    return {"address": hex(hwnd), "pid": pid, "class": clase, "title": gui.GetWindowText(hwnd),
            "workspace": escritorio, "mapped": True, "hidden": False}


def consulta(orden):
    inicializar()
    import win32gui as gui
    if orden == "activewindow":
        hwnd = gui.GetForegroundWindow()
        return ventana(hwnd) if hwnd else {}
    if orden == "clients":
        lista = []
        def agregar(hwnd, _):
            if gui.IsWindowVisible(hwnd) and gui.GetWindowText(hwnd) and not gui.GetWindow(hwnd, 4):
                try:
                    lista.append(ventana(hwnd))
                except gui.error:
                    pass
            return True
        gui.EnumWindows(agregar, None)
        return lista
    if orden in ("workspaces", "activeworkspace"):
        from pyvda import VirtualDesktop, get_virtual_desktops
        if orden == "workspaces":
            return [ficha(d) for d in get_virtual_desktops()]
        return ficha(VirtualDesktop.current())


def destino(valor, escritorios):
    if valor == "previous":
        return next((d for d in escritorios if str(d.id) == _anterior), None)
    if valor.startswith("name:"):
        return next((d for d in escritorios if d.name == valor[5:]), None)
    return next((d for d in escritorios if str(d.number) == valor), None)


def ejecutar(orden, valor):
    global _anterior
    inicializar()
    if orden in ("closewindow", "focuswindow"):
        import win32gui as gui
        import win32con
        hwnd = int(valor.removeprefix("address:"), 0)
        if not gui.IsWindow(hwnd):
            return False
        if orden == "closewindow":
            gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
        else:
            if gui.IsIconic(hwnd):
                gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            gui.SetForegroundWindow(hwnd)
        return True
    from pyvda import VirtualDesktop, AppView, get_virtual_desktops
    todos = get_virtual_desktops()
    actual = VirtualDesktop.current()
    if orden == "remove":
        if len(todos) < 2:
            return False
        actual.remove(next(d for d in todos if d.id != actual.id))
        return True
    if orden == "movetoworkspacesilent":
        numero, hwnd = valor.split(",address:")
        d = destino(numero, todos)
        if not d:
            return False
        app = AppView(int(hwnd, 0))
        app.move(d)
        return app.is_on_desktop(d)
    if orden != "workspace":
        return False
    d = destino(valor, todos)
    if not d and (valor == "empty" or valor.startswith("name:")):
        d = VirtualDesktop.create()
        if valor.startswith("name:"):
            d.rename(valor[5:])
    if not d:
        return False
    d.go()
    _anterior = str(actual.id)
    return True
