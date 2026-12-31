"""UI Automation se ejecuta en un proceso aislado por cada solicitud."""
import json
import re
import sys


def ejecutar(p):
    import win32gui
    import win32process
    from pywinauto import Desktop
    v = p["ventana"]
    hwnd = int(v["address"], 16)

    def comprobar():
        if (hwnd != win32gui.GetForegroundWindow() or win32gui.GetWindowText(hwnd) != v["title"]
                or win32process.GetWindowThreadProcessId(hwnd)[1] != v["pid"]):
            raise ValueError("La ventana activa cambió.")

    comprobar()
    op = p["operacion"]
    if v["class"].lower() in {"windowsterminal", "conhost", "powershell", "cmd", "pwsh"}:
        raise ValueError("No se admite control de terminales.")
    raiz = Desktop(backend="uia").window(handle=hwnd).wrapper_object()
    controles = []
    for c in raiz.descendants():
        if c.element_info.control_type not in ("Edit", "Button") or not c.is_enabled() or not c.is_visible():
            continue
        nombre = c.element_info.name or ""
        if c.element_info.element.CurrentIsPassword or re.search(
                r"password|contrase|clave|token|secret|pin\b|tarjeta|seguridad", nombre, re.I):
            continue
        controles.append((nombre, c))
    if op == "controles":
        return {"controles": [n for n, _ in controles if n][:30]}
    if op == "clic":
        opciones = [(n, c) for n, c in controles if c.element_info.control_type == "Button"
                    and n.casefold() == p["control"].casefold()]
    elif op == "escribir":
        opciones = [(n, c) for n, c in controles if c.element_info.control_type == "Edit"
                    and c.element_info.element.CurrentHasKeyboardFocus and not c.iface_value.CurrentValue]
    else:
        raise ValueError("Acción desconocida.")
    if len(opciones) != 1:
        raise ValueError("Necesito un botón único o un campo vacío enfocado.")
    nombre, c = opciones[0]
    identidad = {"nombre": nombre, "id": list(c.element_info.element.GetRuntimeId())}
    if "previo" not in p:
        return identidad
    if p["previo"] != identidad:
        raise ValueError("El control cambió.")
    comprobar()
    if op == "clic":
        c.iface_invoke.Invoke()
        return {"verificado": not c.is_enabled() or win32gui.GetForegroundWindow() != hwnd}
    if not c.iface_value.CurrentValue and c.element_info.element.CurrentHasKeyboardFocus:
        c.iface_value.SetValue(p["texto"])
        return {"verificado": c.iface_value.CurrentValue == p["texto"]}
    raise ValueError("El campo cambió.")


if __name__ == "__main__":
    try:
        resultado = ejecutar(json.load(sys.stdin))
    except ValueError as error:
        resultado = {"error": str(error)}
    except Exception:
        resultado = {"error": "No pude verificar el control de Windows."}
    print(json.dumps(resultado))
