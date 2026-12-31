"""Primer inicio en Tk. No importa el avatar ni los motores de audio."""
from contextlib import closing
import conexiones_sora as conexiones
import sqlite3
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from sora_comun import modo_interfaz, guardar_json_atomico, entorno_limpio, lanzar

RAIZ = Path(__file__).resolve().parent
CARPETA = Path(os.getenv("XDG_CONFIG_HOME") or Path.home()/".config")/"sora"
INICIO = CARPETA/"inicio.json"
IA = {
    "Groq": ("console.groq.com/keys", "api.groq.com/openai/v1/models"),
    "Gemini": ("aistudio.google.com/apikey", "generativelanguage.googleapis.com/v1beta/models"),
    "OpenRouter": ("openrouter.ai/settings/keys", "openrouter.ai/api/v1/key"),
    "Mistral": ("console.mistral.ai", "api.mistral.ai/v1/models"),
    "OpenAI": ("platform.openai.com/api-keys", "api.openai.com/v1/models"),
    "DeepSeek": ("platform.deepseek.com/api_keys", "api.deepseek.com/models"),
}
CLAVES = conexiones.PRIVADOS | {nombre.upper()+"_API_KEY" for nombre in IA} | {"SORA_TELEGRAM_TOKEN", "SORA_DISCORD_TOKEN"}
NAVEGADORES = ("ninguno", "firefox", "chromium", "brave", "chrome")


def leer():
    try:
        datos = json.loads(INICIO.read_text())
        if not isinstance(datos, dict) or not isinstance(datos.get("llavero", []), list):
            raise ValueError
        if not isinstance(datos.get("conexiones",{}),dict) or not all(isinstance(k,str) for k in datos.get("llavero",[])):
            raise ValueError
        # Migración de preferencias de la edición anterior del visor.
        if datos.get("modo") in ("4", 4):
            datos["modo"] = "3"
        elif modo := modo_interfaz(datos.get("modo")):
            datos["modo"] = modo
        return datos
    except FileNotFoundError:
        return {}


def guardar(datos, **cambios):
    CARPETA.mkdir(mode=0o700, parents=True, exist_ok=True)
    guardar_json_atomico(INICIO, datos | cambios)
    if "telegram_activo" in cambios or "TELEGRAM" in cambios:
        from modulo_permisos import revocar
        revocar("SESION_TELEGRAM")
    datos.update(cambios)


def llavero(accion, clave, valor=None):
    if clave not in CLAVES:
        raise ValueError
    args = ["secret-tool", accion]
    if accion == "store":
        args.append("--label=Sora · "+clave)
    r = subprocess.run(args+["aplicacion", "sora", "campo", clave], input=valor or "",
                       text=True, capture_output=True, timeout=30, env=entorno_limpio(), check=True)
    return r.stdout.strip()


def aplicar(datos, sesion):
    disponibles = set(sesion)
    for clave in CLAVES.intersection(datos.get("llavero", [])):
        if clave not in sesion:
            try:
                valor = llavero("lookup", clave)
                if not valor:
                    raise OSError
                os.environ[clave] = valor
                disponibles.add(clave)
            except (OSError, subprocess.SubprocessError):
                os.environ[clave] = ""
                print("[Sora] Llavero no disponible para", clave)
    os.environ.update({k:v for k,v in sesion.items() if k in CLAVES})
    conexiones.aplicar(datos)
    conexiones.aplicar(sesion)
    datos = datos | sesion
    for nombre in ("MISTRAL", "OPENAI", "DEEPSEEK"):
        clave = nombre+"_API_KEY"
        if clave in disponibles:
            os.environ["SORA_"+nombre] = "1"
    for servicio, campo in (("TELEGRAM", "ID"), ("DISCORD", "CANAL")):
        identificador = datos.get(servicio, "")
        if "SORA_"+servicio+"_TOKEN" in disponibles and re.fullmatch(r"[1-9][0-9]{0,19}", str(identificador)):
            os.environ["SORA_"+servicio+"_"+campo] = str(identificador)
            if servicio == "TELEGRAM":
                os.environ["SORA_TELEGRAM"] = "1" if datos.get("telegram_activo") else "0"
    if datos.get("telegram_activo") is False:
        os.environ["SORA_TELEGRAM"] = "0"
    yt = datos.get("youtube")
    if yt in NAVEGADORES or yt == "archivo":
        os.environ.update(SORA_YT_ORIGEN="archivo" if yt == "archivo" else "navegador",
                          SORA_YT_NAVEGADOR="ninguno" if yt == "archivo" else yt,
                          SORA_YT_COOKIES=str(CARPETA/"youtube.txt") if yt == "archivo" else "")
    if isinstance(datos.get("vrm"), str) and datos["vrm"]:
        os.environ.setdefault("SORA_VRM", datos["vrm"])
    if "microfono" in datos:
        os.environ["SORA_MICROFONO_INICIO"] = "1" if datos["microfono"] is True else "0"
    if len(sys.argv) == 1 and (modo := modo_interfaz(datos.get("modo"))):
        os.environ["SORA_MODO"] = modo


def leer_cookies(ruta):
    if ruta.is_symlink() or not ruta.is_file() or ruta.stat().st_size > 2_000_000:
        raise ValueError
    lineas = ruta.read_text(encoding="utf8").splitlines()
    if not lineas or lineas[0] not in ("# Netscape HTTP Cookie File", "# HTTP Cookie File"):
        raise ValueError
    elegidas = []
    for linea in lineas[1:]:
        campos = linea.removeprefix("#HttpOnly_").split("\t")
        dominio = campos[0].lower().lstrip(".")
        if dominio == "youtube.com" or dominio.endswith(".youtube.com"):
            if len(campos) != 7 or not campos[4].isdigit() or not campos[5]:
                raise ValueError
            elegidas.append(linea)
    if not elegidas:
        raise ValueError
    return lineas[0],elegidas


def importar_cookies(ruta):
    from modulo_google import guardar_privado
    cabecera,elegidas=leer_cookies(ruta)
    guardar_privado(CARPETA/"youtube.txt", "\n".join([cabecera, *elegidas, ""]))


def probar(nombre, valor):
    import requests
    headers = {"x-goog-api-key": valor} if nombre == "Gemini" else {"Authorization": "Bearer "+valor}
    with requests.get("https://"+IA[nombre][1], headers=headers, timeout=12, allow_redirects=False) as r:
        if r.status_code == 200:
            return "Conexión correcta. Esta prueba no genera mensajes."
        return {401:"Clave rechazada.", 403:"Permiso denegado.", 429:"Límite de uso alcanzado."}.get(
            r.status_code, f"El proveedor respondió con el código {r.status_code}.")


def faltantes():
    return [paquete for paquete, modulo in (("SpeechRecognition", "speech_recognition"), ("pygame","pygame"),
            ("Edge TTS","edge_tts"), ("requests","requests"), ("python-dotenv","dotenv"),
            ("Pillow","PIL"), ("NumPy","numpy")) if not importlib.util.find_spec(modulo)]


def diagnostico_local():
    herramientas = ("secret-tool", "mpv", "grim", "ffmpeg", "node", "espeak-ng", "pandoc", "libreoffice")
    return {"python": sys.version.split()[0], "paquetes_pendientes": faltantes(),
            "herramientas": {nombre: bool(shutil.which(nombre)) for nombre in herramientas}}


def estilo_sora(root):
    estilo = ttk.Style(root)
    estilo.theme_use("clam")
    # Los elementos de ttk duran tanto como el intérprete, incluso al reabrir el panel.
    principal = root.winfo_toplevel() if isinstance(root, tk.Tk) else root.master
    if hasattr(principal, "_imagenes_sora"):
        return estilo
    principal._imagenes_sora = []

    def fondo(color):
        imagen = tk.PhotoImage(master=root, width=48, height=32)
        imagen.put(color, to=(0,10,48,22))
        for y in range(10):
            borde = round(10 - (100 - (y-10)**2)**.5)
            imagen.put(color, to=(borde,y,48-borde,y+1))
            imagen.put(color, to=(borde,31-y,48-borde,32-y))
        principal._imagenes_sora.append(imagen)
        return imagen

    for nombre, color in (("TButton","#39314e"), ("Principal.TButton","#8055cf")):
        elemento = "Sora."+nombre+".fondo"
        estilo.element_create(elemento,"image",fondo(color),("active",fondo("#674da0")),
                              ("focus",fondo("#644c92")),border=10,padding=0,sticky="nsew")
        estilo.layout(nombre,[(elemento,{"sticky":"nsew","children":[
            ("Button.padding",{"sticky":"nsew","children":[("Button.label",{"sticky":"nsew"})]})]})])
    estilo.element_create("Sora.tarjeta","image",fondo("#2d283b"),border=10,sticky="nsew")
    estilo.layout("Tarjeta.TFrame",[("Sora.tarjeta",{"sticky":"nsew"})])
    return estilo


# Las consultas y columnas son constantes. El panel nunca acepta SQL ni rutas de base.
CATEGORIAS = {
    "Recuerdos y notas": ("memoria.sqlite3", "recuerdos", "texto, tema, tipo", "tipo IN ('dato','nota')"),
    "Preferencias aprendidas": ("memoria.sqlite3", "recuerdos", "texto, tema", "tipo='preferencia'"),
    "Sesiones guardadas": ("memoria.sqlite3", "sesiones", "titulo, fecha, mensajes", "1"),
    "Habilidades aprendidas": ("habilidades_sora.sqlite3", "aprendidas", "nombre, codigo, activa", "1"),
}


def registros_locales(categoria, *, borrar=False):
    nombre, tabla, columnas, filtro = CATEGORIAS[categoria]
    ruta = RAIZ / nombre
    if ruta.is_symlink():
        raise ValueError("La base de datos es un enlace.")
    if not ruta.exists():
        return []
    modo = "rw" if borrar else "ro"
    with closing(sqlite3.connect(ruta.as_uri()+"?mode="+modo, uri=True, timeout=2)) as db, db:
        if borrar:
            db.execute("PRAGMA secure_delete=ON")
            db.execute("BEGIN IMMEDIATE")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (tabla,)).fetchone():
            return []
        if borrar:
            db.execute(f"DELETE FROM {tabla} WHERE {filtro}")
            return []
        db.row_factory = sqlite3.Row
        return [dict(fila) for fila in db.execute(f"SELECT {columnas} FROM {tabla} WHERE {filtro}")]


def exportar_registros(destino, filas):
    texto = json.dumps(filas, ensure_ascii=False, indent=2)
    with os.fdopen(os.open(destino, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf8") as archivo:
        archivo.write(texto)


class Panel:
    def __init__(self, root, datos, sesion, incompleta=False, ajustes=None, pagina="Inicio"):
        from modulo_ajustes import Ajustes
        self.root, self.datos, self.sesion = root, datos, sesion
        self.en_vivo = ajustes is not None
        self.ajustes = ajustes or Ajustes()
        if "microfono" not in datos and (self.ajustes.ruta.exists() or (RAIZ/".env").is_file()):
            datos["microfono"] = os.getenv("SORA_MICROFONO_INICIO","1") != "0"
        self.ocupado = self.iniciar = False
        self.faltan = faltantes()
        self.incompleta = incompleta or bool(self.faltan)
        root.title("Configuración de Sora")
        root.geometry("920x720")
        root.minsize(720, 500)
        root.configure(bg="#201d2c")
        estilo = estilo_sora(root)
        estilo.configure(".", background="#201d2c", foreground="#faf8ff", font=("Sans",10),
                         bordercolor="#514762", lightcolor="#201d2c", darkcolor="#201d2c",
                         fieldbackground="#161420", insertcolor="white", focuscolor="#b89aff")
        estilo.configure("TButton", padding=(14,10), background="#201d2c", foreground="#eee7ff",
                         borderwidth=0, font=("Sans",10,"bold"))
        estilo.configure("Principal.TButton", foreground="white", background="#201d2c")
        estilo.configure("Lado.Principal.TButton", background="#161420")
        estilo.configure("Lado.TButton", background="#161420")
        estilo.configure("Tarjeta.TButton", background="#2d283b")
        for control in ("TEntry","TCombobox"):
            estilo.configure(control, padding=8, foreground="#faf8ff", arrowcolor="#ddd0ff",
                             background="#302941", lightcolor="#161420", darkcolor="#161420")
            estilo.map(control, fieldbackground=[("readonly","#161420")],
                       foreground=[("readonly","#faf8ff")], bordercolor=[("focus","#b89aff")])
        estilo.configure("Vertical.TScrollbar", background="#54486f", troughcolor="#201d2c",
                         arrowcolor="#cdbaff", arrowsize=11)
        estilo.map("TCheckbutton", background=[("active","#302941")])
        root.option_add("*TCombobox*Listbox.background","#161420")
        root.option_add("*TCombobox*Listbox.foreground","#faf8ff")
        root.option_add("*TCombobox*Listbox.selectBackground","#8055cf")
        lado = tk.Frame(root, bg="#161420", padx=16, pady=20)
        lado.pack(side="left", fill="y")
        tk.Label(lado, text="●   S O R A", font=("Sans",15,"bold"), bg="#161420", fg="#cdbaff").pack(anchor="w")
        tk.Label(lado,text="Asistente virtual",bg="#161420",fg="#c4badb").pack(anchor="w")
        buscar = ttk.Entry(lado,width=21)
        buscar.pack(fill="x", pady=(16,2))
        def buscar_ajuste(evento):
            consulta = buscar.get().strip().casefold()
            grupos = [k for k in self.paginas if consulta in k.casefold()]
            grupos += [s["grupo"] for s in self.ajustes.campos.values() if consulta in s["titulo"].casefold()]
            for k,(titulo,_,_,campos) in conexiones.SERVICIOS.items():
                if consulta and not grupos and (consulta in titulo.casefold() or any(consulta in c.casefold() for c in campos)):
                    if not self.ocupado:
                        self.servicio=k
                        return self.ir("Conexiones")
            if grupos and not self.ocupado:
                self.ir(grupos[0])
            else:
                self.estado.set("Sin resultados o hay una operación en curso.")
        buscar.bind("<Return>",buscar_ajuste)
        tk.Label(lado,text="Buscar un ajuste  ↵", bg="#161420", fg="#dcceff").pack(anchor="w")
        self.menu = tk.Listbox(lado, width=22, bg="#161420", fg="#ddd6ef", selectbackground="#8055cf", selectforeground="white", selectborderwidth=0,
                               activestyle="none", bd=0, highlightthickness=0, exportselection=False, font=("Sans",11))
        self.menu.pack(fill="both", expand=True, pady=14)
        self.paginas = {"Inicio":self.inicio, "Descargas":self.descargas, "Módulos":self.preferencias, "Inteligencia artificial":self.ia, "ChatGPT":self.chatgpt, "Google":self.google,
                        "Telegram":self.telegram, "YouTube":self.youtube, "Bot de Discord":self.discord, "Conexiones":self.conexiones,
                        "Personalidad":self.personalidad, "Datos locales":self.datos_locales, "Diagnóstico":self.diagnostico}
        for spec in self.ajustes.campos.values():
            self.paginas.setdefault(spec["grupo"], self.preferencias)
        for seccion in self.paginas:
            self.menu.insert("end", seccion)
        self.menu.bind("<<ListboxSelect>>", self.mostrar)
        if not self.en_vivo:
            ttk.Button(lado, text="Abrir Sora", style="Lado.Principal.TButton", command=self.abrir).pack(fill="x")
        ttk.Button(lado, text="Volver a Sora" if self.en_vivo else "Continuar luego", style="Lado.TButton", command=lambda:cerrar()).pack(fill="x", pady=5)
        self.estado = tk.StringVar(value=self.ajustes.aviso or "Puedes omitir cualquier servicio.")
        def cerrar():
            if self.ocupado:
                self.estado.set("Espera a que termine la operación antes de cerrar el panel.")
            else:
                root.destroy()
        root.bind("<Escape>",lambda e:cerrar())
        root.protocol("WM_DELETE_WINDOW", cerrar)
        ttk.Label(root, textvariable=self.estado, padding=(24,14), foreground="#cdbaff", background="#191722", wraplength=470).pack(side="bottom", fill="x")
        estilo.layout("Sora.Vertical.TScrollbar", [("Vertical.Scrollbar.trough", {"sticky":"ns","children":[
            ("Vertical.Scrollbar.thumb", {"expand":True,"sticky":"nswe"})]})])
        barra = ttk.Scrollbar(root, style="Sora.Vertical.TScrollbar")
        def desplazar(inicio, fin):
            if float(inicio) <= 0 and float(fin) >= 1:
                barra.pack_forget()
            elif not barra.winfo_manager():
                barra.pack(side="right",fill="y",before=self.canvas)
            barra.set(inicio,fin)
        self.canvas = tk.Canvas(root, background="#201d2c", highlightthickness=0, yscrollcommand=desplazar)
        self.canvas.pack(fill="both", expand=True)
        barra.config(command=self.canvas.yview)
        self.cuerpo = ttk.Frame(self.canvas, padding=22)
        ventana = self.canvas.create_window(0, 0, window=self.cuerpo, anchor="nw")
        self.canvas.bind("<Configure>", lambda e:self.canvas.itemconfigure(ventana, width=e.width))
        self.cuerpo.bind("<Configure>", lambda e:self.canvas.config(scrollregion=self.canvas.bbox("all")))
        for evento, n in (("<Button-4>",-1),("<Button-5>",1)):
            root.bind(evento, lambda e, n=n:self.canvas.yview_scroll(n,"units"))
        self.ir(pagina)

    def ir(self, pagina):
        self.menu.selection_clear(0,"end")
        i = list(self.paginas).index(pagina)
        self.menu.selection_set(i)
        self.menu.activate(i)
        self.menu.see(i)
        self.mostrar()

    def mostrar(self, evento=None):
        if not self.menu.curselection():
            return
        destino = self.menu.get(self.menu.curselection()[0])
        if self.ocupado:
            self.menu.selection_clear(0,"end")
            self.menu.selection_set(list(self.paginas).index(self.actual))
            return
        if evento is not None and destino == getattr(self, "actual", None):
            return
        self.actual = destino
        for w in self.cuerpo.winfo_children():
            w.destroy()
        if evento or hasattr(self,"modo"):
            self.estado.set("Guarda los cambios antes de cambiar de sección.")
        ttk.Label(self.cuerpo, text="CONFIGURACIÓN DE SORA", font=("Sans",9,"bold"),
                  foreground="#b99af7").pack(anchor="w")
        self.texto(self.actual if self.actual != "Inicio" else "Tu espacio con Sora", 19)
        self.paginas[self.actual]()
        self.canvas.yview_moveto(0)

    def texto(self, texto, tam=0):
        ttk.Label(self.cuerpo, text=texto, wraplength=max(400,self.root.winfo_width()-320) if self.root.winfo_width()>1 else 570,
                  foreground="#faf8ff" if tam else "#c9c1da",
                  font=("Sans",tam,"bold") if tam else ("Sans",10)).pack(anchor="w", pady=5)

    def boton(self, texto, accion):
        principal = texto.startswith(("Guardar","Configurar","Vincular","Elegir JSON","Seleccionar cookies"))
        ttk.Button(self.cuerpo, text=texto, command=accion, cursor="hand2",
                   style="Principal.TButton" if principal else "TButton").pack(anchor="w", pady=5)

    def enlace(self, url):
        if not lanzar(["xdg-open", url]):
            self.estado.set("Abre esta dirección en el navegador: "+url)

    def entrada(self, oculta=False):
        campo = ttk.Entry(self.cuerpo, show="•" if oculta else "", exportselection=False)
        campo.pack(fill="x", pady=4)
        return campo

    def selector(self, opciones, inicial):
        campo = ttk.Combobox(self.cuerpo, values=list(opciones), state="readonly")
        campo.set(inicial)
        campo.pack(fill="x", pady=4)
        return campo

    def guardar(self, **cambios):
        guardar(self.datos, **cambios)
        self.estado.set("Guardado. Reinicia Sora para aplicar el cambio." if getattr(self,"en_vivo",False) else "Guardado. Se aplicará al abrir Sora.")

    def abrir(self):
        if self.ocupado:
            return self.estado.set("Espera a que termine la comprobación.")
        if self.incompleta:
            return self.ir("Diagnóstico")
        if "youtube" not in self.datos and not (RAIZ/".env").exists() and not os.getenv("SORA_YT_NAVEGADOR") and not os.getenv("SORA_YT_COOKIES") and not (Path.home()/".config/sora/cookies.txt").exists():
            self.datos["youtube"] = "ninguno"
        if self.actual == "Inicio":
            self.guardar(listo=True, modo=self.modo.get()[0], microfono=self.micro.get())
        else:
            self.guardar(listo=True, microfono=self.datos.get("microfono",False))
        self.iniciar = True
        self.root.destroy()

    def inicio(self):
        tarjeta = ttk.Frame(self.cuerpo, style="Tarjeta.TFrame",padding=(18,0))
        tarjeta.pack(fill="x", pady=(9,15))
        try:
            self.retrato = tk.PhotoImage(master=self.root,file=str(RAIZ/"assets/sora_cerrada.png")).subsample(6)
            tk.Label(tarjeta, image=self.retrato, bg="#2d283b", bd=0).pack(side="right")
        except tk.TclError:
            pass
        tk.Label(tarjeta, text="¿Qué quieres hacer hoy?", font=("Sans",13,"bold"),
                 bg="#2d283b", fg="#faf8ff").pack(anchor="w", pady=(20,6))
        tk.Label(tarjeta, text="Prueba una orden local sin cuentas, micrófono ni conexión.",
                 wraplength=245, justify="left", bg="#2d283b", fg="#d8cfea").pack(anchor="w")
        def prueba():
            from modulo_tiempo import _hora_actual
            _hora_actual({}, self.estado.set, {})
        ttk.Button(tarjeta, text="¿Qué hora es?", style="Tarjeta.TButton", command=prueba).pack(anchor="w", pady=(12,20))
        def continuar():
            if not self.en_vivo:
                self.guardar(modo=modo.get()[0], microfono=micro.get())
            self.ir("Inteligencia artificial")
        acciones = ttk.Frame(self.cuerpo)
        acciones.pack(fill="x",pady=5)
        ttk.Button(acciones, text="Cuentas y conexiones →" if self.en_vivo else "Configurar paso a paso →",
                   style="Principal.TButton", command=continuar).pack(side="left")
        ttk.Button(acciones, text="Diagnóstico", command=lambda:self.ir("Diagnóstico")).pack(side="left",padx=10)
        ttk.Button(acciones, text="Avanzado", command=lambda:self.ir("Módulos")).pack(side="left")
        self.texto("En un perfil nuevo las funciones opcionales empiezan apagadas. En Módulos puedes elegir un perfil. Revisa Habilidades para conectar dispositivos o grabar.")
        self.boton("Descargar componentes opcionales",lambda:self.ir("Descargas"))
        self.boton("Conexiones · teléfono, OBS y más",lambda:self.ir("Conexiones"))
        self.texto("¿Cómo quieres iniciar Sora?", 13)
        modos = ["1 · Chat clásico", "2 · Avatar 2D", "3 · Avatar 3D (VRM)"]
        activo = modo_interfaz(self.datos.get("modo") or os.getenv("SORA_MODO")) or "1"
        modo = self.selector(modos, modos[int(activo)-1])
        micro = tk.BooleanVar(value=self.datos.get("microfono", False))
        ttk.Checkbutton(self.cuerpo, text="Empezar con el micrófono activo", variable=micro).pack(anchor="w", pady=5)
        self.texto("El reconocimiento predeterminado envía audio a Google. En Voz puedes elegir Whisper local. Puedes activar el micrófono después. En Voz elige si quieres enviar el texto a Gemini o Edge para escuchar respuestas.")
        self.modo, self.micro = modo, micro
        self.boton("Guardar inicio", lambda:self.guardar(modo=modo.get()[0], microfono=micro.get()))
        self.texto("Guarda cada sección antes de cambiar de página. En Diagnóstico puedes importar y exportar preferencias.")
        if self.incompleta:
            self.texto("Instalación incompleta. Abre Diagnóstico para ver cómo continuar.",12)

    def siguiente(self, pagina):
        self.boton("Siguiente · "+pagina+" →", lambda:self.ir(pagina))

    def descargas(self):
        import descargas_sora as motor
        self.texto("La instalación básica usa el chat y el panel. Añade los recursos que necesites o prepara el conjunto completo de Sora. Puedes volver aquí para reintentar.", 11)
        self.texto("Instalar no habilita permisos, cámaras, micrófonos ni registros. Las cuentas, el emparejamiento de dispositivos y los complementos de otras aplicaciones se configuran aparte.")
        seleccion = {}
        resumen = tk.StringVar()
        progreso = tk.StringVar()
        parar = threading.Event()
        botones = ttk.Frame(self.cuerpo)
        botones.pack(fill="x", pady=6)

        def actualizar():
            mib = sum(motor.OPCIONES[k][1] for k,v in seleccion.items() if v.get())
            libre = shutil.disk_usage(RAIZ).free / 1024**3
            resumen.set(f"Estimación inicial {mib/1024:.1f} GiB · libres {libre:.1f} GiB. Las cachés pueden necesitar más.")

        def perfil(completo):
            if not self.ocupado:
                for v in seleccion.values():
                    v.set(completo)
                actualizar()

        def empezar():
            if self.ocupado:
                return
            elegidos = [k for k,v in seleccion.items() if v.get()]
            if not elegidos:
                return self.estado.set("La instalación básica no necesita otras descargas.")
            if not motor.PY.is_file():
                return self.estado.set("Ejecuta Instalar-Sora.desktop para preparar el entorno básico primero.")
            mensaje = "\n".join("• "+motor.OPCIONES[k][0] for k in elegidos)
            if not messagebox.askyesno("Instalar componentes", mensaje+"\n\n"+resumen.get()+
                    "\nSe descargarán dependencias de terceros. Mantén Sora abierta hasta terminar.", parent=self.root):
                return
            parar.clear()
            def trabajar():
                try:
                    fallos = motor.lote(elegidos, progreso.set, parar)
                except ValueError as exc:
                    self.estado.set(str(exc))
                    return
                if fallos:
                    for k,v in seleccion.items():
                        v.set(k in fallos)
                    actualizar()
                    progreso.set("Pendientes · "+" · ".join(f"{k} ({v})" for k,v in fallos.items()))
                    self.estado.set("Quedaron seleccionados los componentes que fallaron. Puedes reintentar.")
                elif parar.is_set():
                    self.estado.set("Se detuvo el lote. Conservé las instalaciones terminadas.")
                else:
                    self.estado.set("Descargas terminadas. Reinicia Sora y elige tus permisos en Configuración.")
            self.tarea(trabajar)

        for titulo, accion in (("Básica",lambda:perfil(False)),("Completa",lambda:perfil(True)),
                               ("Instalar selección",empezar),("Parar al terminar el actual",parar.set)):
            ttk.Button(botones,text=titulo,command=accion).pack(side="left",padx=2)
        for variable in (resumen,progreso):
            ttk.Label(self.cuerpo,textvariable=variable,wraplength=510,foreground="#cdbaff").pack(anchor="w",pady=4)
        for k,(nombre,mib) in motor.OPCIONES.items():
            seleccion[k] = tk.BooleanVar(value=False)
            marca = "✓ Detectado · " if motor.detectado(k) else ""
            ttk.Checkbutton(self.cuerpo,text=f"{marca}{nombre} · ~{mib} MiB",variable=seleccion[k],
                            command=actualizar).pack(anchor="w",pady=3)
        actualizar()
        self.texto("Programas de CachyOS", 12)
        self.texto("Estos programas se instalan en el sistema mediante pacman. La autorización se solicita en el diálogo del sistema. Puedes omitir los que ya tienes.")
        for grupo, paquetes in motor.SISTEMA.items():
            def preparar(g=grupo, paquetes=paquetes):
                if self.ocupado or not messagebox.askyesno("Paquetes del sistema",
                        "¿Instalar con pacman los paquetes que falten?\n"+" ".join(paquetes),parent=self.root):
                    return
                def instalar():
                    try:
                        motor.sistema(g)
                    except (OSError, subprocess.SubprocessError):
                        self.estado.set("Instalación cancelada o fallida. Revisa pacman y el agente de autorización.")
                    else:
                        self.estado.set("Programas del sistema preparados.")
                self.tarea(instalar)
            self.boton(grupo,preparar)
        self.texto("Para usar Whisper, selecciona el reconocimiento local en Voz. Blender requiere conectar su complemento MCP. Abre la guía para revisar requisitos y permisos.")
        self.boton("Guía de descarga y activación", lambda:self.enlace((RAIZ/"docs/descargas.md").as_uri()))

    def diagnostico(self):
        self.texto("Asistente · "+(", ".join(self.faltan)+" pendientes" if self.faltan else
                  "instalación incompleta" if self.incompleta else "componentes principales detectados"), 12)
        if self.incompleta:
            self.texto("Vuelve a abrir Instalar-Sora.desktop con conexión. Revisa el error de instalación en la terminal.")
        informe = diagnostico_local()
        for nombre, presente in informe["herramientas"].items():
            self.texto(nombre + (" disponible" if presente else " pendiente"))
        def exportar():
            vista = json.dumps(informe, ensure_ascii=False, indent=2)
            if not messagebox.askyesno("Revisa el diagnóstico", vista+"\n¿Guardar este contenido?", parent=self.root):
                return
            destino = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json", confirmoverwrite=False)
            if destino:
                try:
                    exportar_registros(destino, informe)
                    self.estado.set("Diagnóstico guardado.")
                except OSError:
                    self.estado.set("Elige un nombre nuevo y comprueba los permisos.")
        self.boton("Revisar y exportar diagnóstico", exportar)
        if self.en_vivo:
            def detener():
                from modulo_inteligencia import controlar_tarea
                if not controlar_tarea("cancelar tarea", self.estado.set, {}):
                    self.estado.set("No hay una tarea en curso.")
            self.texto("Puedes cancelar los siguientes pasos de una tarea local. El paso actual puede terminar.")
            self.boton("Cancelar tarea local", lambda:self.tarea(detener))
        from modulo_permisos import historial_controles
        cambios = historial_controles()
        if cambios:
            self.texto("Cambios de módulos y habilidades de esta sesión", 12)
            for clave, activo in cambios:
                campo = self.ajustes.campos.get(clave)
                if campo:
                    self.texto(campo["titulo"] + (" · activada" if activo else " · desactivada"))
        self.texto("Preferencias portátiles", 12)
        self.texto("Solo conversación, voz y avatar. Se omiten cuentas, permisos y memoria.")
        self.boton("Exportar preferencias", self.exportar)
        self.boton("Importar preferencias", self.importar)
        self.texto("Los extras del sistema se instalan con bash instalar.sh --extras. Para reparar el visor 3D usa bash instalar.sh --visor.")
        self.boton("Ver guía del visor", lambda:self.enlace((RAIZ/"visor/README.md").as_uri()))

    def portatiles(self):
        return {k:self.ajustes.valores[k] for k,v in self.ajustes.campos.items()
                if v["grupo"] in ("Conversación","Voz","Avatar") and k not in ("TIEMPO_JUEGOS", "VOZ_INICIO", "STT","ACTIVACION_LOCAL","RECONOCER_VOZ")}

    def exportar(self):
        destino = filedialog.asksaveasfilename(defaultextension=".json", initialfile="preferencias-sora.json")
        if destino:
            guardar_json_atomico(destino, self.portatiles())
            self.estado.set("Preferencias exportadas.")

    def importar(self):
        origen = filedialog.askopenfilename(filetypes=[("Preferencias","*.json")])
        if not origen:
            return
        ruta = Path(origen)
        try:
            if not ruta.is_file() or ruta.stat().st_size > 65536:
                raise ValueError
            valores = json.loads(ruta.read_text(encoding="utf8"))
            if not isinstance(valores,dict) or not valores or not valores.keys() <= self.portatiles().keys():
                raise ValueError
        except (ValueError,OSError):
            return self.estado.set("Elige una exportación de preferencias de Sora.")
        if messagebox.askyesno("Importar", "¿Aplicar las preferencias de voz, conversación y avatar del archivo?"):
            resultado = self.ajustes.guardar(valores)
            self.estado.set(resultado["aviso"] or "Preferencias importadas.")

    def tarea(self, funcion):
        if self.ocupado:
            return self.estado.set("Ya hay una operación en curso.")
        self.ocupado = True
        self.estado.set("Comprobando…")
        def ejecutar():
            try:
                funcion()
            except ImportError:
                self.estado.set("Faltan paquetes. Repite la instalación y revisa Diagnóstico.")
            except (OSError, subprocess.SubprocessError):
                self.estado.set("Revisa la conexión, el archivo o el llavero. Puedes usar solo esta sesión.")
            except Exception:
                self.estado.set("No se pudo completar. Comprueba los datos y permisos del servicio.")
            finally:
                self.ocupado = False
        threading.Thread(target=ejecutar, daemon=True).start()

    def secreto(self, clave, valor, temporal, **extras):
        if not valor or len(valor)>1024 or not valor.isascii() or not valor.isprintable() or " " in valor:
            raise ValueError
        if temporal:
            self.sesion[clave] = valor
            self.sesion.update(extras)
            self.estado.set("Disponible solo para la próxima apertura desde este panel.")
        else:
            llavero("store", clave, valor)
            self.guardar(llavero=sorted(set(self.datos.get("llavero", [])) | {clave}), **extras)
            self.sesion.pop(clave, None)
            for k in extras:
                self.sesion.pop(k, None)

    def temporal(self):
        if self.en_vivo:
            self.texto("Se guardará en el llavero para el próximo inicio. Para usar una clave temporal, abre Sora.desktop con Sora cerrada.")
            return tk.BooleanVar(value=False)
        variable = tk.BooleanVar(value=not shutil.which("secret-tool"))
        ttk.Checkbutton(self.cuerpo, text="Solo esta sesión · sin guardar en el llavero", variable=variable).pack(anchor="w")
        return variable

    def preferencias_conexion(self):
        return self.datos.get("conexiones",{}) | self.sesion.get("conexiones",{})

    def guardar_conexion(self, valores, temporal=False):
        publicos={k:conexiones.validar(k,v) for k,v in valores.items() if k in conexiones.PUBLICOS}
        privados={k:conexiones.validar(k,v) for k,v in valores.items() if k in conexiones.PRIVADOS and v}
        if temporal:
            self.sesion.update(privados)
            self.sesion.setdefault("conexiones",{}).update(publicos)
            self.estado.set("Disponible solo al abrir Sora desde este panel.")
            return
        for k,v in privados.items():
            llavero("store",k,v)
        self.guardar(conexiones=self.datos.get("conexiones",{}) | publicos,
                     llavero=sorted(set(self.datos.get("llavero",[])) | privados.keys()))
        for k in privados:
            self.sesion.pop(k,None)
        for k in publicos:
            self.sesion.get("conexiones",{}).pop(k,None)

    def valor_privado(self, clave):
        if clave in self.sesion:
            return self.sesion[clave]
        if clave in self.datos.get("llavero",[]):
            valor=llavero("lookup",clave)
            if not valor:
                raise OSError("Llavero no disponible")
            return valor
        return ""

    def retirar(self, campos, **cambios):
        if self.ocupado or not messagebox.askyesno("Quitar configuración",
                "¿Retirar estos ajustes y sus claves del panel y del llavero? Las cuentas y credenciales externas se conservan. Reinicia después.", parent=self.root):
            return
        def borrar():
            claves=set(self.datos.get("llavero",[]))
            for k in claves.intersection(campos):
                llavero("clear",k)
            for k in campos:
                self.sesion.pop(k,None)
                self.sesion.get("conexiones",{}).pop(k,None)
            for k in cambios:
                self.sesion.pop(k,None)
            self.guardar(conexiones={k:v for k,v in self.datos.get("conexiones",{}).items() if k not in campos},
                         llavero=sorted(claves.difference(campos)),**cambios)
            self.refrescar_conexion("Configuración retirada del panel. Reinicia Sora.")
        self.tarea(borrar)

    def refrescar_conexion(self, aviso):
        pagina=self.actual
        def actualizar():
            if self.ocupado:
                self.root.after(50,actualizar)
            elif self.actual==pagina:
                self.ir(pagina)
                self.estado.set(aviso)
        self.root.after(0,actualizar)

    def conexiones(self):
        catalogo=conexiones.SERVICIOS
        servicio=getattr(self,"servicio","kde")
        titulo,guia,enlace,campos=catalogo[servicio]
        self.texto("Elige un servicio. Guardar datos no activa sus permisos. Las comprobaciones se hacen solo al pulsar Probar.")
        lista=self.selector([s[0] for s in catalogo.values()],titulo)
        lista.configure(height=len(catalogo))
        def cambiar(evento):
            if self.ocupado:
                lista.set(titulo)
                return
            self.servicio=list(catalogo)[lista.current()]
            self.ir("Conexiones")
        lista.bind("<<ComboboxSelected>>",cambiar)
        ajustes=self.preferencias_conexion()
        guardados=set(self.datos.get("llavero",[])) | self.sesion.keys()
        privados=conexiones.PRIVADOS.intersection(campos)
        estado=tk.StringVar(value="Configuración guardada · sin verificar" if any(k in ajustes or k in guardados for k in campos)
                            else "Sin configurar en el panel" if campos else "Comprobación local pendiente")
        ttk.Label(self.cuerpo,textvariable=estado,foreground="#cdbaff",wraplength=450).pack(anchor="w",pady=8)
        self.texto(guia)
        self.boton("Abrir página del servicio",lambda:self.enlace(enlace))
        if servicio=="krita":
            self.boton("Abrir complemento incluido",lambda:self.enlace((RAIZ/"recursos/krita/pykrita").as_uri()))
        entradas={}
        for k,etiqueta in campos.items():
            self.texto(etiqueta+(" · guardada" if k in privados and k in guardados else ""))
            if k in conexiones.OPCIONES:
                opciones=conexiones.OPCIONES[k]
                entradas[k]=self.selector(opciones,ajustes.get(k,opciones[0]))
            else:
                entradas[k]=self.entrada(k in privados)
                if k not in privados:
                    entradas[k].insert(0,ajustes.get(k,os.getenv(k,"")))
            entradas[k].bind("<KeyRelease>",lambda e:estado.set("Cambios sin comprobar"))
            entradas[k].bind("<<ComboboxSelected>>",lambda e:estado.set("Cambios sin comprobar"))
        if servicio=="kde":
            def buscar():
                import modulo_telefono
                salida=modulo_telefono.cli("--list-available")
                def mostrar():
                    if not entradas["SORA_KDE_ID"].winfo_exists():
                        return
                    if not salida:
                        return estado.set("Sin dispositivos disponibles. Abre KDE Connect en ambos equipos.")
                    ventana=tk.Toplevel(self.root)
                    ventana.title("Elige tu teléfono")
                    ventana.transient(self.root)
                    ventana.grab_set()
                    for linea in salida.splitlines():
                        m=re.search(r":\s*([\w-]+)\s*\(",linea)
                        if m:
                            def elegir(ident=m[1]):
                                campo=entradas["SORA_KDE_ID"]
                                campo.delete(0,"end")
                                campo.insert(0,ident)
                                estado.set("Equipo elegido · comprueba y guarda")
                                ventana.destroy()
                            ttk.Button(ventana,text=linea,command=elegir).pack(fill="x")
                    if not ventana.winfo_children():
                        ttk.Label(ventana,text=salida+"\nCopia el identificador del dispositivo vinculado.").pack()
                self.root.after(0,mostrar)
            self.boton("Buscar teléfonos disponibles",lambda:self.tarea(buscar))
        if servicio=="discord":
            def carpeta():
                ruta=filedialog.askdirectory(parent=self.root)
                if ruta:
                    entrada=entradas["SORA_DISCORD_MUSICA"]
                    entrada.delete(0,"end")
                    entrada.insert(0,ruta)
            self.boton("Elegir carpeta de música",carpeta)
        if privados:
            self.texto("Las claves se ocultan. Deja una clave guardada vacía para conservarla. Para cambiar de dispositivo vuelve a introducirla.")
        temporal=self.temporal() if privados else None

        def accion(probar):
            if self.ocupado:
                return
            if probar and servicio in ("ntfy","apprise") and not messagebox.askyesno("Aviso de prueba",
                    "¿Enviar «Prueba de conexión de Sora» al destino seleccionado?",parent=self.root):
                return
            datos={k:e.get() if k in privados else e.get().strip() for k,e in entradas.items()}
            solo=bool(temporal and temporal.get())
            destino_cambio=any(datos[k]!=ajustes.get(k,"") for k in campos if k.endswith(("_HOST","_PORT","_ID","_USER")))
            def trabajar():
                try:
                    valores=datos.copy()
                    for k in privados:
                        if not valores[k] and k in guardados:
                            if destino_cambio:
                                return estado.set("Introduce de nuevo la clave para el nuevo destino.")
                            if not probar and not solo and k in self.sesion:
                                return estado.set("Escribe la clave para guardarla en el llavero.")
                            valores[k]=self.valor_privado(k)
                    conexiones.revisar(servicio,valores)
                    if probar:
                        resultado=conexiones.prueba(servicio,valores)
                        estado.set(resultado)
                        self.estado.set(resultado)
                    else:
                        self.guardar_conexion(datos,solo)
                        self.refrescar_conexion(self.estado.get())
                except ValueError as error:
                    estado.set(str(error) if isinstance(error,conexiones.CampoInvalido) else "El servicio no pudo validar los datos.")
                    self.estado.set("Revisa los campos del servicio.")
                except Exception:
                    estado.set("No se pudo verificar o guardar. Revisa el destino, las dependencias y el llavero.")
                    self.estado.set("Operación pendiente.")
            estado.set("Comprobando…" if probar else "Guardando…")
            self.tarea(trabajar)
        if campos:
            self.boton("Guardar configuración",lambda:accion(False))
        self.boton("Enviar aviso de prueba" if servicio in ("ntfy","apprise") else "Probar conexión o componentes",lambda:accion(True))
        if campos:
            self.boton("Quitar configuración",lambda:self.retirar(campos))
        for destino in ("Descargas","Herramientas" if not campos else "Habilidades"):
            self.boton("Abrir "+destino,lambda d=destino:self.ir(d))
        self.siguiente("Personalidad")

    def chatgpt(self):
        self.texto("ChatGPT en el navegador",13)
        self.texto("Para la API de OpenAI usa Inteligencia artificial. Aquí puedes iniciar sesión con un perfil separado para Sora. El sitio recibe las preguntas y puede pedir verificación. No escribas tu contraseña en el chat.")
        self.texto("1. Instala Chromium desde Descargas → Multimedia y escritorio o usa Chrome o Brave.\n2. Abre la ventana de inicio de sesión, entra en tu cuenta y cierra esa ventana.\n3. Comprueba la sesión y guarda tus preferencias. Revisa los permisos en Módulos antes de pedir «Consulta ChatGPT sobre astronomía».")
        ajustes=self.preferencias_conexion()
        def actual(k,base):
            return ajustes.get(k,os.getenv(k,base))
        nombres=conexiones.OPCIONES["SORA_CHATGPT_NAVEGADOR"]
        elegido=actual("SORA_CHATGPT_NAVEGADOR","")
        self.texto("Navegador del sistema")
        nav=self.selector(("Automático",*nombres[1:]),elegido if elegido in nombres[1:] else "Automático")
        import modulo_ia_web as web
        estado=tk.StringVar(value="Perfil local detectado · sesión sin verificar" if Path(web.PERFIL).is_dir() else "Sin perfil de Sora")
        ttk.Label(self.cuerpo,textvariable=estado,wraplength=460,foreground="#cdbaff").pack(anchor="w",pady=5)
        def navegador():
            return "" if nav.get()=="Automático" else nav.get()
        def abrir(salir=False):
            if self.ocupado:
                return
            try:
                web.abrir_cuenta(navegador(),salir)
                estado.set("En el menú de tu cuenta elige Cerrar sesión y cierra la ventana." if salir else "Inicia sesión en el navegador y cierra esa ventana antes de comprobar.")
            except OSError:
                estado.set("No se pudo abrir el navegador. Revisa la instalación.")
        def comprobar():
            elegido=navegador()
            def prueba():
                web.comprobar_cuenta(elegido,estado.set)
                self.estado.set(estado.get())
            self.tarea(prueba)
        self.boton("Abrir inicio de sesión",abrir)
        self.boton("Comprobar sesión sin enviar preguntas",comprobar)
        self.boton("Abrir perfil para cerrar sesión",lambda:abrir(True))
        opciones={}
        for k,titulo,base in (("SORA_CONFIRMAR_CHATGPT","Pedir confirmación antes de consultar","1"),
                              ("SORA_CHATGPT_TEMPORAL","Solicitar conversaciones temporales","0"),
                              ("SORA_CHATGPT_MODO","Mostrar el navegador durante las consultas","headless")):
            opciones[k]=tk.BooleanVar(value=actual(k,base) in ("1","visible"))
            ttk.Checkbutton(self.cuerpo,text=titulo,variable=opciones[k]).pack(anchor="w",pady=4)
        def guardar_web():
            valores={k:str(int(v.get())) for k,v in opciones.items()}
            valores["SORA_CHATGPT_MODO"]="visible" if opciones["SORA_CHATGPT_MODO"].get() else "headless"
            valores["SORA_CHATGPT_NAVEGADOR"]=navegador()
            self.guardar_conexion(valores)
        self.boton("Guardar preferencias de ChatGPT",guardar_web)
        self.boton("Abrir Módulos para activar o desactivar ChatGPT",lambda:self.ir("Módulos"))
        self.boton("Restablecer preferencias sin borrar el perfil",lambda:self.retirar([*opciones,"SORA_CHATGPT_NAVEGADOR"]))
        self.siguiente("Google")

    def probar_bot(self, servicio, campo, canal=None):
        clave="SORA_"+servicio+"_TOKEN"
        token=campo.get().strip()
        ident=canal.get().strip() if canal is not None else ""
        def prueba():
            import requests
            valor=token or self.valor_privado(clave)
            if not valor:
                return self.estado.set("Pega el token del bot o vincula una cuenta primero.")
            if servicio=="TELEGRAM":
                if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]{20,}",valor):
                    return self.estado.set("Revisa el token de BotFather.")
                with requests.get("https://api.telegram.org/bot"+valor+"/getMe",timeout=10,allow_redirects=False) as r:
                    ok=r.status_code==200 and r.json().get("ok")
            else:
                if not re.fullmatch("[1-9][0-9]{16,19}",ident):
                    return self.estado.set("Revisa el ID numérico del canal.")
                with requests.get("https://discord.com/api/v10/channels/"+ident,headers={"Authorization":"Bot "+valor},
                                  timeout=10,allow_redirects=False) as r:
                    ok=r.status_code==200 and r.json().get("id")==ident
            self.estado.set(("Token de Telegram válido. Revisa la vinculación de tu cuenta." if servicio=="TELEGRAM" else
                             "Bot conectado. Canal accesible para lectura.") if ok else "No se pudo verificar. Revisa token y permisos.")
        self.tarea(prueba)

    def ia(self):
        self.texto("Para conversar libremente elige un proveedor. Recibirá tus peticiones y contexto. Puede cobrar por uso. La selección automática admite proveedores de respaldo.")
        proveedor = self.selector(IA, "Groq")
        self.texto("Para usar ChatGPT con tu cuenta abre ChatGPT. Para un modelo local abre Conexiones → Ollama.")
        self.texto("1. Abre el portal e inicia sesión.\n2. En API Keys crea una clave para Sora.\n3. Copia la clave completa aquí. Ejemplo ficticio: gsk_XXXXXXXX.")
        self.boton("Abrir portal del proveedor", lambda:self.enlace("https://"+IA[proveedor.get()][0]))
        campo = self.entrada(True)
        temporal = self.temporal()
        def elegir(evento=None):
            campo.delete(0,"end")
            clave = proveedor.get().upper()+"_API_KEY"
            presente = clave in self.sesion or clave in self.datos.get("llavero",[]) or os.getenv(clave)
            self.estado.set("Clave configurada, sin verificar." if presente else "Sin clave. Pega una nueva para continuar.")
        proveedor.bind("<<ComboboxSelected>>", elegir)
        elegir()
        def accion(prueba):
            nombre, valor, solo = proveedor.get(), campo.get().strip(), temporal.get()
            if prueba:
                def verificar():
                    clave=valor or self.valor_privado(nombre.upper()+"_API_KEY")
                    self.estado.set(probar(nombre,clave) if clave else "Pega una clave o guarda una en el panel.")
                self.tarea(verificar)
            elif not valor:
                self.estado.set("Pega la clave del proveedor seleccionado.")
            else:
                campo.delete(0,"end")
                self.tarea(lambda:self.secreto(nombre.upper()+"_API_KEY",valor,solo))
        self.boton("Probar conexión con esta clave", lambda:accion(True))
        self.boton("Guardar clave", lambda:accion(False))
        def quitar():
            clave = proveedor.get().upper()+"_API_KEY"
            if self.ocupado or not messagebox.askyesno("Quitar clave","¿Quitar esta clave del panel y el llavero? Las claves externas de .env permanecen."):
                return
            def eliminar():
                claves = set(self.datos.get("llavero", []))
                if clave in claves:
                    llavero("clear", clave)
                    self.guardar(llavero=sorted(claves-{clave}))
                self.sesion.pop(clave,None)
                self.estado.set("Clave retirada del panel. Revócala en el portal si ya no la necesitas.")
            self.tarea(eliminar)
        self.boton("Quitar clave del panel", quitar)
        self.siguiente("ChatGPT")

    def google(self):
        self.texto("Gmail, Calendario y Drive", 13)
        self.texto("1. Crea un proyecto en Google Cloud y habilita Gmail API, Google Calendar API y Google Drive API.\n2. En Google Auth Platform configura el público y añade tu cuenta de prueba.\n3. En Clientes crea un cliente OAuth de escritorio y descarga su JSON.\n4. Selecciónalo y revisa los permisos en el navegador. Drive se autoriza por separado.")
        self.texto('Ejemplo de archivo: client_secret_123.json · debe contener la sección “installed”.')
        self.boton("Abrir Google Cloud", lambda:self.enlace("https://console.cloud.google.com/"))
        def vincular():
            archivo = filedialog.askopenfilename(filetypes=[("Cliente de escritorio","*.json")])
            if archivo:
                def conectar():
                    import configurar_google
                    configurar_google.main(Path(archivo), self.estado.set)
                self.tarea(conectar)
        self.boton("Elegir JSON y autorizar", vincular)
        self.texto("Cliente local detectado." if (RAIZ/"credentials.json").is_file() else "Sin cliente local.")
        def verificar_google():
            import configurar_google
            configurar_google.main(RAIZ/"credentials.json",self.estado.set)
        def quitar_google():
            if self.ocupado or not messagebox.askyesno("Desvincular Google",
                    "¿Eliminar las copias locales de credentials.json, token.json y drive.json? Revoca también el acceso en Google. Cierra otras instancias de Sora antes de continuar.",parent=self.root):
                return
            for f in (RAIZ/"token.json",CARPETA/"drive.json",RAIZ/"credentials.json"):
                f.unlink(missing_ok=True)
            self.ir("Google")
            self.estado.set("Copias locales retiradas. Reinicia Sora.")
        if (RAIZ/"credentials.json").is_file():
            self.boton("Probar Google y revisar autorizaciones",lambda:self.tarea(verificar_google))
        if any(f.is_file() for f in (RAIZ/"credentials.json",RAIZ/"token.json",CARPETA/"drive.json")):
            self.boton("Desvincular Google de este equipo",quitar_google)
        self.boton("Revisar aplicaciones autorizadas",lambda:self.enlace("https://myaccount.google.com/connections"))
        self.siguiente("Telegram")

    def telegram(self):
        self.texto("Crea un bot exclusivo en BotFather con /newbot. Elige nombre y usuario, copia su token y cierra otras instancias del bot. Ejemplo ficticio: 123456:ABC…")
        self.boton("Abrir BotFather", lambda:self.enlace("https://t.me/BotFather"))
        campo = self.entrada(True)
        temporal = self.temporal()
        self.texto("Envía el código al bot por privado. Confirma solo tu cuenta. Podrá enviar órdenes a Sora. El código dura cinco minutos.")
        log = tk.Text(self.cuerpo, height=7, width=35, bg="#161420", fg="#eee7ff", relief="flat", wrap="word", state="disabled")
        log.pack(fill="x")
        def avisar(texto):
            log.config(state="normal")
            log.insert("end", texto+"\n")
            log.see("end")
            log.config(state="disabled")
            self.estado.set(texto if "start" not in texto else "Sigue las instrucciones del panel.")
        def confirmar(pregunta):
            resultado = []
            fin = threading.Event()
            def preguntar():
                resultado.append(messagebox.askyesno("Telegram","¿Reconoces la cuenta que aparece en el panel?"))
                fin.set()
            self.root.after(0,preguntar)
            fin.wait()
            return "sí" if resultado[0] else "no"
        def conectar():
            valor, solo = campo.get().strip(), temporal.get()
            if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]{20,}", valor):
                return self.estado.set("Revisa el formato del token de BotFather.")
            campo.delete(0,"end")
            def guardar_bot(token, usuario):
                self.secreto("SORA_TELEGRAM_TOKEN", token, solo, TELEGRAM=usuario, telegram_activo=True)
            def iniciar():
                from configurar_telegram import vincular
                vincular(valor, avisar, confirmar, guardar_bot)
            self.tarea(iniciar)
        self.texto("Cuenta vinculada · sin verificar" if self.sesion.get("telegram_activo",self.datos.get("telegram_activo")) else "Vinculación pendiente o desactivada")
        self.boton("Probar token sin enviar mensajes",lambda:self.probar_bot("TELEGRAM",campo))
        self.boton("Vincular mi cuenta", conectar)
        sync=tk.BooleanVar(value=self.preferencias_conexion().get("SORA_TELEGRAM_SINCRONIZAR",os.getenv("SORA_TELEGRAM_SINCRONIZAR","1"))=="1")
        self.texto("Con la sincronización activa se copia al chat privado el texto nuevo del escritorio, incluidas las órdenes de voz.")
        ttk.Checkbutton(self.cuerpo,text="Sincronizar mensajes del escritorio",variable=sync).pack(anchor="w")
        self.boton("Guardar sincronización",lambda:self.guardar_conexion({"SORA_TELEGRAM_SINCRONIZAR":str(int(sync.get()))}))
        def desactivar():
            if self.ocupado:
                return self.estado.set("Espera a que termine la vinculación.")
            for k in ("SORA_TELEGRAM_TOKEN","TELEGRAM","telegram_activo"):
                self.sesion.pop(k, None)
            self.guardar(telegram_activo=False)
            self.estado.set("Telegram desactivado en esta sesión. Si Sora está abierta en otro proceso, reiníciala.")
        self.boton("Desactivar Telegram", desactivar)
        self.boton("Quitar token y cuenta",lambda:self.retirar(["SORA_TELEGRAM_TOKEN"],TELEGRAM="",telegram_activo=False))
        self.siguiente("YouTube")

    def youtube(self):
        self.texto("1. En Descargas → Multimedia y escritorio instala mpv, yt-dlp, FFmpeg y Chromium si lo necesitas. Activa Música en Módulos.\n2. Para una cuenta, inicia sesión en YouTube Music en tu navegador. Vuelve aquí, elige el mismo navegador y guarda. Puedes omitir el archivo.\n3. Reinicia Sora y prueba «Pon mi música» con tu lista de Me gusta.")
        self.boton("Abrir YouTube Music",lambda:self.enlace("https://music.youtube.com/"))
        self.texto("Para música pública elige «ninguno». Solo si quieres usar tu cuenta, selecciona el navegador con tu sesión o importa un archivo Netscape de YouTube.")
        actual = self.datos.get("youtube","ninguno")
        self.texto("Selección guardada: "+self.datos.get("youtube","sin cambios"))
        nav = self.selector((*NAVEGADORES,"archivo") if (CARPETA/"youtube.txt").is_file() else NAVEGADORES, actual)
        historial=tk.BooleanVar(value=self.preferencias_conexion().get("SORA_YT_HISTORIAL",os.getenv("SORA_YT_HISTORIAL","1"))=="1")
        ttk.Checkbutton(self.cuerpo,text="Solicitar que se marque lo reproducido en el historial",variable=historial).pack(anchor="w")
        def seleccionar(origen):
            self.guardar(youtube=origen,conexiones=self.datos.get("conexiones",{}) | {"SORA_YT_HISTORIAL":str(int(historial.get()))})
            self.ir("YouTube")
            self.estado.set("Selección guardada. Reinicia Sora si está abierta.")
        self.boton("Guardar selección",lambda:seleccionar(nav.get()))
        self.texto("Archivo alternativo · solo si ya dispones de una exportación de tu propia sesión. Si tu navegador no ofrece exportación compatible, usa la selección anterior. Evita compartir cookies o subirlas a sitios externos.",11)
        self.texto("1. Si tu gestor de cookies permite exportar por sitio, elige solo youtube.com con tu propia cuenta abierta y formato Netscape. Guarda el archivo en una carpeta privada.\n2. Selecciona cookies.txt. La primera línea debe ser # Netscape HTTP Cookie File. Sora solo importa entradas de YouTube.\n3. Pulsa Probar acceso. La prueba consulta Me gusta sin reproducir audio. Si la sesión caduca, reemplaza la copia.")
        def archivo():
            ruta = filedialog.askopenfilename(filetypes=[("Cookies Netscape","*.txt")])
            if ruta:
                try:
                    importar_cookies(Path(ruta))
                    seleccionar("archivo")
                except (ValueError,OSError):
                    self.estado.set("Elige un archivo Netscape válido con cookies de YouTube.")
        self.boton("Seleccionar cookies.txt y guardar", archivo)
        def verificar():
            origen=nav.get()
            if origen!="ninguno" and not messagebox.askyesno("Comprobar YouTube",
                    "¿Consultar una entrada de Me gusta con la sesión seleccionada? No se reproducirá música.",parent=self.root):
                return
            self.tarea(lambda:self.estado.set(conexiones.youtube(origen,CARPETA/"youtube.txt")))
        self.boton("Probar acceso a YouTube",verificar)
        def quitar():
            if not self.ocupado and messagebox.askyesno("Quitar cuenta","¿Eliminar la copia privada importada y volver al modo público? La sesión original del navegador seguirá abierta.",parent=self.root):
                (CARPETA/"youtube.txt").unlink(missing_ok=True)
                seleccionar("ninguno")
        self.boton("Quitar cuenta y copia de cookies",quitar)
        self.siguiente("Bot de Discord")

    def discord(self):
        self.texto("En Discord Developer Portal crea una aplicación y su bot. Invítalo con permiso para ver y enviar mensajes en el canal elegido. En Discord activa el modo desarrollador y copia el ID del canal. El chat por menciones requiere modo 3 y el interruptor en Discord.")
        self.texto("Para llamadas instala Discord · voz en llamadas en Descargas y abre Conexiones → Discord. Para menciones revisa Discord → Responder a menciones. Los mensajes son públicos en ese canal.")
        self.boton("Abrir Discord Developer Portal", lambda:self.enlace("https://discord.com/developers/applications"))
        self.texto("Token del bot · nunca uses el token de una cuenta personal")
        campo = self.entrada(True)
        self.texto("ID del canal · ejemplo ficticio 100000000000000001")
        canal = self.entrada()
        canal.insert(0,self.sesion.get("DISCORD",self.datos.get("DISCORD","")))
        self.texto("Bot guardado · sin verificar" if canal.get() else "Bot pendiente")
        temporal = self.temporal()
        def guardar_bot():
            identificador, token, solo = canal.get().strip(), campo.get().strip(), temporal.get()
            if not re.fullmatch("[1-9][0-9]{16,19}", identificador):
                return self.estado.set("Comprueba el ID del canal y el token.")
            campo.delete(0,"end")
            def guardar():
                valor=token or self.valor_privado("SORA_DISCORD_TOKEN")
                if not valor:
                    return self.estado.set("Pega el token del bot.")
                self.secreto("SORA_DISCORD_TOKEN",valor,solo,DISCORD=identificador)
                self.refrescar_conexion(self.estado.get())
            self.tarea(guardar)
        self.boton("Probar acceso al canal",lambda:self.probar_bot("DISCORD",campo,canal))
        self.boton("Guardar bot", guardar_bot)
        self.boton("Quitar bot y canal",lambda:self.retirar(["SORA_DISCORD_TOKEN"],DISCORD=""))
        self.siguiente("Conexiones")

    def datos_locales(self):
        self.texto("Elige qué consultar. Las exportaciones son privadas y pueden contener conversaciones o código. Guárdalas fuera de Sora y de carpetas sincronizadas.")
        self.texto("El borrado afecta solo a la categoría elegida en la base local. No elimina respaldos antiguos, exportaciones, ajustes, cuentas ni copias de proveedores.")
        categoria = self.selector(CATEGORIAS, next(iter(CATEGORIAS)))

        def procesar(accion):
            grupo = categoria.get()
            try:
                filas = registros_locales(grupo)
                if not filas:
                    self.estado.set("Sin registros en esta categoría.")
                    return
                if accion == "Consultar":
                    ventana = tk.Toplevel(self.root)
                    ventana.title(grupo)
                    vista = tk.Text(ventana, wrap="word", bg="#161420", fg="#ddd6ef", exportselection=False)
                    vista.insert("1.0", json.dumps(filas, ensure_ascii=False, indent=2))
                    vista.configure(state="disabled")
                    vista.pack(fill="both", expand=True)
                elif accion == "Exportar":
                    ruta = filedialog.asksaveasfilename(parent=self.root, defaultextension=".json", confirmoverwrite=False)
                    if ruta:
                        exportar_registros(ruta, filas)
                        self.estado.set("Exportación guardada. Protege esta copia.")
                elif accion == "Borrar" and not self.en_vivo and messagebox.askyesno(
                        "Borrado permanente", f"¿Borrar todos los registros de «{grupo}»? Hay {len(filas)}. Esta acción no se puede deshacer.",
                        default="no", parent=self.root):
                    registros_locales(grupo, borrar=True)
                    self.estado.set("Categoría borrada de la base local.")
            except FileExistsError:
                self.estado.set("El archivo ya existe. Elige un nombre nuevo.")
            except (OSError, ValueError, sqlite3.Error):
                self.estado.set("No se pudo completar la operación. Revisa los permisos y cierra otras instancias de Sora.")

        for accion in ("Consultar", "Exportar", "Borrar"):
            if accion == "Borrar" and self.en_vivo:
                self.texto("Para borrar, cierra Sora y abre el panel con .venv/bin/python sora.py --configurar.")
            else:
                self.boton(accion, lambda a=accion: procesar(a))

    def personalidad(self):
        from modulo_personalidad import ajustar
        self.texto("Cada botón aplica una preferencia. Puedes cambiarla también hablando con Sora.")
        for frase in ("Tutéame","Háblame de usted","Sin bromas","Usa más humor","Ve al grano","Restablece tu personalidad"):
            self.boton(frase, lambda f=frase:self.estado.set(ajustar(f)))
        self.siguiente("Voz")

    def perfil_voz(self):
        import modulo_oido as oido
        self.texto("Perfil de voz · "+("guardado" if oido.PERFIL.is_file() else "sin registrar"),12)
        self.texto("Opcional. Con Vosk instalado, lee tres frases en un lugar tranquilo. Solo se guarda un vector local, no el audio. Puede equivocarse. El filtro no acredita tu identidad.")
        if self.en_vivo:
            self.texto("Para registrar o borrar, cierra Sora y abre Sora.desktop → Voz.")
            return
        def registrar():
            import descargas_sora
            if not descargas_sora.detectado("voz"):
                return self.estado.set("Primero instala Vosk y Silero en Descargas.")
            if self.ocupado or not messagebox.askokcancel("Registrar mi voz",
                    "Se usará el micrófono al aceptar cada frase. Al completar las tres se reemplazará el perfil anterior. ¿Continuar?",parent=self.root):
                return
            def confirmar(frase):
                fin=threading.Event()
                respuesta=[]
                def preguntar():
                    try:
                        respuesta.append(messagebox.askokcancel("Lee la frase al aceptar",frase,parent=self.root))
                    finally:
                        fin.set()
                self.root.after(0,preguntar)
                fin.wait()
                return bool(respuesta and respuesta[0])
            def trabajar():
                try:
                    ok=oido.registrar(confirmar)
                except Exception:
                    return self.estado.set("No se guardó el perfil. Revisa el micrófono y los modelos de Vosk.")
                self.refrescar_conexion("Perfil guardado. Activa el filtro y guarda la sección." if ok else "Registro cancelado.")
            self.tarea(trabajar)
        def borrar():
            if self.ocupado or not messagebox.askyesno("Borrar perfil","¿Desactivar el filtro y borrar el perfil de voz local?",parent=self.root):
                return
            resultado=self.ajustes.guardar({"RECONOCER_VOZ":"0"})
            if resultado["aviso"]:
                return self.estado.set(resultado["aviso"])
            oido.PERFIL.unlink(missing_ok=True)
            self.ir("Voz")
            self.estado.set("Perfil eliminado y filtro desactivado.")
        self.boton("Registrar mi voz",registrar)
        if oido.PERFIL.is_file():
            self.boton("Borrar perfil de voz",borrar)

    def preferencias(self):
        controles = {}
        def guardar_seccion():
            cambios = {k:opciones.get(campo.get(),campo.get()) for k,(campo,opciones) in controles.items()}
            resultado = self.ajustes.guardar(cambios)
            self.estado.set(resultado["aviso"] or ("Guardado. Hay cambios pendientes de reinicio."
                            if resultado["pendiente"] else "Ajustes guardados."))
        if self.actual == "Habilidades":
            self.texto("Elige qué acciones puede usar Sora. También debe estar activo el módulo correspondiente. Los controles de parada y las funciones básicas se conservan.")
            filtro = tk.StringVar()
            activas = tk.BooleanVar()
            filas = {}
            cuadro = ttk.Entry(self.cuerpo, textvariable=filtro)
            cuadro.pack(fill="x", pady=5)
            def filtrar(*_):
                consulta = filtro.get().strip().casefold()
                for k, tarjeta in filas.items():
                    tarjeta.pack_forget()
                    info = self.ajustes.campos[k]
                    if (not activas.get() or controles[k][0].get()=="1") and consulta in (info["titulo"]+" "+info["nota"]).casefold():
                        tarjeta.pack(fill="x",pady=3)
            filtro.trace_add("write", filtrar)
            ttk.Checkbutton(self.cuerpo,text="Mostrar solo activas",variable=activas,command=filtrar).pack(anchor="w")
            def marcar(valor):
                for k, tarjeta in filas.items():
                    if tarjeta.winfo_manager():
                        controles[k][0].set(valor)
                filtrar()
            barra_acciones = ttk.Frame(self.cuerpo)
            barra_acciones.pack(fill="x",pady=5)
            for titulo, valor in (("Activar visibles","1"),("Desactivar visibles","0")):
                ttk.Button(barra_acciones,text=titulo,command=lambda v=valor:marcar(v)).pack(side="left")
            ttk.Button(barra_acciones,text="Guardar",command=guardar_seccion,style="Principal.TButton").pack(side="right")
            lista = ttk.Frame(self.cuerpo)
            lista.pack(fill="x")
        if self.actual == "Módulos":
            from modulo_ajustes import ESENCIALES
            self.texto("Siempre activos", 12)
            for titulo, nota in ESENCIALES.items():
                self.texto(f"{titulo} · {nota}")
            self.texto("Módulos opcionales", 12)
            self.texto("Los interruptores afectan a las órdenes nuevas. No borran datos ni revocan permisos. Las demás herramientas conservan sus propios ajustes.")
            acciones = ttk.Frame(self.cuerpo)
            acciones.pack(fill="x", pady=6)
            perfiles = {"Mínimo":set(), "Productividad":{"apps","web","productividad","calendario","proyectos","creativo"},
                        "Juego":{"apps","sistema","musica","juegos","steam","fondos"}}
            perfiles["Personalizado"] = {k.removeprefix("MODULO_").lower() for k, v in self.ajustes.valores.items()
                                         if k.startswith("MODULO_") and v == "1"}
            def aplicar_perfil(nombre):
                for k,(variable,_) in controles.items():
                    variable.set("1" if k.removeprefix("MODULO_").lower() in perfiles[nombre] else "0")
                self.estado.set("Revisa los módulos seleccionados y guarda la sección.")
            perfil = ttk.Combobox(self.cuerpo, values=list(perfiles), state="readonly")
            perfil.set("Elegir perfil de módulos")
            perfil.pack(fill="x", pady=4)
            perfil.bind("<<ComboboxSelected>>",lambda _:aplicar_perfil(perfil.get()))
            def desmarcar():
                for variable, _ in controles.values():
                    variable.set("0")
                self.estado.set("Selección preparada. Activa lo que quieras conservar y pulsa Guardar sección.")
            ttk.Button(acciones,text="Desmarcar opcionales",command=desmarcar).pack(side="left")
            ttk.Button(acciones,text="Guardar sección",style="Principal.TButton",command=guardar_seccion).pack(side="right")
        if self.actual == "Avatar":
            from modulo_openani import validar_avatar
            self.texto("Modelo 3D del modo 3", 12)
            self.texto("El cambio se guarda al elegir el archivo y se aplica al iniciar Sora. SORA_VRM tiene prioridad.")
            etiqueta = ttk.Label(self.cuerpo, text=Path(self.datos.get("vrm") or "Sora Atlas").name)
            etiqueta.pack(anchor="w")
            def elegir(restaurar=False):
                ruta = "" if restaurar else filedialog.askopenfilename(filetypes=[("Avatar VRM","*.vrm")])
                if not ruta and not restaurar:
                    return
                try:
                    validar_avatar(Path(ruta) if ruta else RAIZ/"assets/Sora.vrm")
                    self.guardar(vrm=ruta)
                except (RuntimeError, OSError) as error:
                    return self.estado.set(str(error))
                etiqueta.config(text=Path(ruta).name if ruta else "Sora Atlas")
            self.boton("Elegir archivo VRM", elegir)
            self.boton("Restaurar Sora Atlas", lambda: elegir(True))
        if self.actual == "Voz":
            self.texto("Edge convierte texto en audio en línea. El motor automático puede usar Gemini.")
        for clave, spec in self.ajustes.campos.items():
            if spec["grupo"] != self.actual:
                continue
            fila = ttk.Frame(lista if self.actual=="Habilidades" else self.cuerpo,style="Tarjeta.TFrame",padding=(14,11))
            if self.actual == "Habilidades":
                filas[clave] = fila
            fila.pack(fill="x",pady=3)
            valor = self.ajustes.valores[clave]
            opciones = spec["opciones"]
            if clave == "INTENSIDAD":
                from modulo_personalidad import ejemplo_intensidad
                campo = tk.StringVar(value=valor)
                muestra = ttk.Label(fila, text=ejemplo_intensidad(int(valor)), wraplength=325)
                muestra.pack(side="bottom", fill="x")
                def cambiar_intensidad(numero, variable=campo, etiqueta=muestra):
                    n = round(float(numero))
                    variable.set(str(n))
                    etiqueta.config(text=f"{n} · {ejemplo_intensidad(n)}")
                barra = ttk.Scale(fila, from_=0, to=100, value=int(valor), command=cambiar_intensidad)
                barra.pack(side="bottom",fill="x")
            elif spec["limites"] or clave in ("SILENCIO","DISCORD_ADMIN_ID","CORREO_PERMITIDOS"):
                largo = clave in ("CORREO_PERMITIDOS","DISCORD_ADMIN_ID")
                campo = ttk.Entry(fila,width=22 if largo else 11)
                campo.insert(0,valor.replace("\n",", "))
                campo.pack(side="bottom" if largo else "right",fill="x",pady=(6,0) if largo else 0)
            elif opciones:
                campo = ttk.Combobox(fila,values=list(opciones.values()),state="readonly",width=17)
                campo.set(opciones[valor])
                campo.pack(side="right")
            else:
                campo = tk.StringVar(value=valor)
                def alternar(v=campo):
                    v.set("0" if v.get()=="1" else "1")
                boton = tk.Canvas(fila,width=42,height=24,bg="#2d283b",highlightthickness=1,
                                  highlightbackground="#2d283b",highlightcolor="#b89aff",cursor="hand2",takefocus=True)
                boton.pack(side="right")
                def pintar(*_, v=campo, lienzo=boton):
                    activo = v.get()=="1"
                    fondo = "#8860dc" if activo else "#60586f"
                    lienzo.delete("all")
                    lienzo.create_line(12,12,30,12,width=23,fill=fondo,capstyle="round")
                    x = 30 if activo else 12
                    lienzo.create_oval(x-9,3,x+9,21,fill="white",outline="")
                pintar()
                identificador = campo.trace_add("write",pintar)
                boton.bind("<Destroy>",lambda e,v=campo,t=identificador:v.trace_remove("write",t))
                for evento in ("<Button-1>","<space>","<Return>"):
                    boton.bind(evento,lambda e, f=alternar:f())
            controles[clave] = campo, {v:k for k,v in (opciones or {}).items()}
            tk.Label(fila,text=spec["titulo"],font=("Sans",10,"bold"),fg="#faf8ff",
                     bg="#2d283b",wraplength=270,justify="left").pack(anchor="w")
            nota = " · ".join(filter(None,[spec["nota"], " – ".join(map(str,spec["limites"] or [])),
                                          "Al reiniciar Sora" if spec["reiniciar"] else ""]))
            if nota:
                tk.Label(fila,text=nota,fg="#c4badb",bg="#2d283b",wraplength=305,justify="left").pack(anchor="w")
        self.boton("Guardar sección",guardar_seccion)
        if self.actual == "Voz":
            self.perfil_voz()
            self.siguiente("Avatar")
        elif self.actual == "Avatar":
            self.siguiente("Módulos")


def abrir_panel(padre, ajustes, pagina="Inicio", visor=None):
    if padre is not None:
        anterior = padre.children.get("configuracion")
        if anterior:
            anterior.lift()
            anterior.focus_set()
            return
    try:
        datos = leer()
    except (ValueError, OSError):
        messagebox.showerror("Sora", "No se pudo leer inicio.json. Se conserva el archivo anterior.")
        return
    root = tk.Toplevel(padre, name="configuracion") if padre is not None else tk.Tk()
    Panel(root, datos, {}, ajustes=ajustes, pagina=pagina)
    if visor is not None:
        def comprobar_visor():
            if visor.poll() is None:
                root.after(400, comprobar_visor)
            else:
                root.destroy()
        root.after(400, comprobar_visor)
        root.mainloop()


def inicio_privado(datos):
    # Se conserva la elección de instalaciones anteriores y del entorno explícito.
    if datos.get("perfil_inicial") != "privado":
        if datos.get("listo") or (RAIZ/".env").exists():
            return
        datos["perfil_inicial"] = "privado"
    from modulo_ajustes import CAMPOS
    for clave, campo in CAMPOS.items():
        if campo["grupo"] in {"Módulos", "Agentes", "Aportes", "Herramientas"} and campo["base"] == "1":
            os.environ.setdefault("SORA_"+clave, "0")
    from modulo_conectores import HABILIDADES as conectores
    for nombre in conectores:
        os.environ.setdefault("SORA_ACCION_" + nombre.upper(), "0")
    for clave in ("MICROFONO_INICIO", "VOZ_INICIO", "MEMORIA", "TIEMPO_JUEGOS", "HABILIDADES_APRENDIDAS",
                  "INICIATIVA", "RESUMEN_INICIO", "DISCORD_CHAT", "CORREO_AUTOMATICO",
                  "CORREO", "RETROALIMENTACION", "RESUMEN"):
        os.environ.setdefault("SORA_"+clave, "0")


def arranque():
    if sys.argv[1:2] == ["--desde-panel"]:
        sys.argv.pop(1)
        return
    try:
        datos = leer()
    except (ValueError, OSError):
        messagebox.showerror("Sora","No se pudo leer inicio.json. Se conserva el archivo anterior.")
        raise SystemExit(1)
    inicio_privado(datos)
    sesion = {}
    opcion = sys.argv[1] if len(sys.argv)>1 else ""
    if opcion in ("--configurar","--incompleta") or (not datos.get("listo") and os.getenv("DISPLAY")):
        if opcion in ("--configurar","--incompleta"):
            sys.argv.pop(1)
        try:
            root = tk.Tk()
        except tk.TclError:
            raise SystemExit("Abre Sora desde una sesión gráfica con Tk y XWayland.")
        entorno_inicial = os.environ.copy()
        try:
            from dotenv import load_dotenv
            load_dotenv(RAIZ/".env")
        except ImportError:
            pass
        def error(tipo, valor, traza):
            messagebox.showerror("Sora","No se pudo completar la acción. Revisa los datos y los permisos de la carpeta de configuración.")
        root.report_callback_exception = error
        panel = Panel(root,datos,sesion,opcion=="--incompleta")
        root.mainloop()
        if not panel.iniciar:
            raise SystemExit(0)
        # Las integraciones pueden haber importado el motor de IA con claves antiguas.
        os.environ.clear()
        os.environ.update(entorno_inicial)
        if not datos.get("modo") and len(sys.argv)==1:
            os.environ.setdefault("SORA_MODO","1")
        aplicar(datos,sesion)
        os.execv(sys.executable, [sys.executable, str(RAIZ/"sora.py"), "--desde-panel", *sys.argv[1:]])
    aplicar(datos,sesion)
