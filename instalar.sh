#!/usr/bin/env bash
# Sora para CachyOS / Arch. El panel solo usa Python y Tk.
set -eu
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
command -v python3 >/dev/null || { echo 'Instala Python 3.14 para comenzar.'; exit 1; }
sistema() {
    if ! command -v pacman >/dev/null || ! command -v sudo >/dev/null; then
        echo "Instala con el gestor de tu distribución: $*"
        return 1
    fi
    sudo pacman -S --needed "$@"
}

if ! python3 -c 'import tkinter, tkinter.ttk' 2>/dev/null; then
    sistema tk || exit 1
    python3 -c 'import tkinter, tkinter.ttk'
fi
visor() {
    if ! command -v npm >/dev/null || ! /usr/bin/python3 -c 'from PyQt6.QtWebEngineWidgets import QWebEngineView' 2>/dev/null; then
        sistema npm python-pyqt6-webengine || return 1
    fi
    /usr/bin/python3 -c 'from PyQt6.QtWebEngineWidgets import QWebEngineView' || return 1
    npm ci --ignore-scripts --prefix visor
}

case "${1:-}" in
    --visor) visor; exit ;;
    --menu)
        if [[ -x .venv/bin/python ]]; then exec .venv/bin/python sora.py --configurar; fi
        exec python3 sora.py --configurar ;;
    --extras)
        sistema grim slurp wl-clipboard playerctl brightnessctl ydotool mpv yt-dlp \
            xdg-utils xdg-user-dirs hyprsunset espeak-ng ffmpeg libsecret
        exit ;;
    "") ;;
    *) echo 'Uso: bash instalar.sh [--menu|--extras|--visor]'; exit 2 ;;
esac

preparar() {
    if command -v pacman >/dev/null && ! pacman -Q portaudio base-devel >/dev/null 2>&1; then
        sistema portaudio base-devel || return 1
    fi
    if [[ ! -x .venv/bin/python ]]; then
        python3 -m venv .venv || return 1
    fi
    .venv/bin/python -m pip install -r requirements.txt || return 1
    .venv/bin/python -m pip check || return 1
    .venv/bin/python preparar_oido.py || echo "Silero es opcional. Se usará el filtro de duración."
}
if preparar; then
    visor || echo "Visor 3D pendiente. Reintenta con bash instalar.sh --visor."
    exec .venv/bin/python sora.py --configurar
else
    echo 'Instalación incompleta. Puedes abrir los ajustes y reintentar después.'
    exec python3 sora.py --incompleta
fi
