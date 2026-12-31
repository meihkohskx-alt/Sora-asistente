"""Prepara una colección y perfil independientes de OBS. Se ejecuta como el usuario."""
import configparser
import json
import os
from pathlib import Path
import uuid

NOMBRE = "Sora Pantalla"
BASE = Path.home()/".config/obs-studio/basic"
TEMP = Path.home()/".cache/sora/obs"


def preparar():
    os.umask(0o077)
    coleccion = BASE/"scenes/Sora_Pantalla.json"
    perfil = BASE/"profiles/Sora_Pantalla/basic.ini"
    TEMP.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not coleccion.exists():
        original = json.loads((BASE/"scenes/Sin_título.json").read_text())
        fuente = next(s for s in original["sources"] if s["id"]=="pipewire-screen-capture-source")
        escena = next(s for s in original["sources"] if s["id"]=="scene")
        item = next(i for i in escena["settings"]["items"] if i["source_uuid"]==fuente["uuid"])
        fuente.update(uuid=str(uuid.uuid4()), muted=True, enabled=True, hotkeys={})
        item.update(visible=True, locked=True, source_uuid=fuente["uuid"])
        escena.update(name=NOMBRE, uuid=str(uuid.uuid4()), hotkeys={})
        escena["settings"]["items"] = [item]
        nueva = dict(name=NOMBRE, sources=[fuente,escena],scene_order=[{"name":NOMBRE}],
                     current_scene=NOMBRE,current_program_scene=NOMBRE,version=original["version"],
                     resolution=original["resolution"],transition_duration=300)
        for clave in ("DesktopAudioDevice1","AuxAudioDevice1"):
            if clave in original:
                nueva[clave] = dict(original[clave],muted=True,uuid=str(uuid.uuid4()),hotkeys={})
        with coleccion.open("x") as f:
            json.dump(nueva,f,ensure_ascii=False)
    if not perfil.exists():
        config = configparser.ConfigParser(interpolation=None)
        config.optionxform = str
        config.read(BASE/"profiles/Sin_título/basic.ini")
        config["General"]["Name"]=NOMBRE
        config["Output"].update(Mode="Simple",FilenameFormatting="Sora_%CCYY-%MM-%DD_%hh-%mm-%ss",OverwriteIfExists="false")
        config["SimpleOutput"].update(FilePath=str(TEMP),RecFormat2="hybrid_mp4",RecRB="false")
        config["AdvOut"].update(RecFilePath=str(TEMP),RecSplitFile="false")
        perfil.parent.mkdir(exist_ok=True)
        with perfil.open("x") as f:
            config.write(f,space_around_delimiters=False)


if __name__ == "__main__":
    preparar()
