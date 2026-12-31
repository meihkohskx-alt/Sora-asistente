"""Primer inicio en Tk. No importa el avatar ni los motores de audio."""
from contextlib import closing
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

from sora_comun import guardar_json_atomico, entorno_limpio, lanzar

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
CLAVES = {nombre.upper()+"_API_KEY" for nombre in IA} | {"SORA_TELEGRAM_TOKEN", "SORA_DISCORD_TOKEN"}
NAVEGADORES = ("ninguno", "firefox", "chromium", "brave", "chrome")


def leer():
    try:
        datos = json.loads(INICIO.read_text())
        if not isinstance(datos, dict) or not isinstance(datos.get("llavero", []), list):
            raise ValueError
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
    if datos.get("modo") in ("1", "2", "3", "4") and len(sys.argv) == 1:
        os.environ["SORA_MODO"] = datos["modo"]


def importar_cookies(ruta):
    from modulo_google import guardar_privado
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
    guardar_privado(CARPETA/"youtube.txt", "\n".join([lineas[0], *elegidas, ""]))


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
            ("Pillow","PIL"), ("OpenCV","cv2"), ("NumPy","numpy")) if not importlib.util.find_spec(modulo)]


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
            if grupos and not self.ocupado:
                self.ir(grupos[0])
            else:
                self.estado.set("Sin resultados o hay una operación en curso.")
        buscar.bind("<Return>",buscar_ajuste)
        tk.Label(lado,text="Buscar un ajuste  ↵", bg="#161420", fg="#dcceff").pack(anchor="w")
        self.menu = tk.Listbox(lado, width=22, bg="#161420", fg="#ddd6ef", selectbackground="#8055cf", selectforeground="white", selectborderwidth=0,
                               activestyle="none", bd=0, highlightthickness=0, exportselection=False, font=("Sans",11))
        self.menu.pack(fill="both", expand=True, pady=14)
        self.paginas = {"Inicio":self.inicio, "Descargas":self.descargas, "Módulos":self.preferencias, "Inteligencia artificial":self.ia, "Google":self.google,
                        "Telegram":self.telegram, "YouTube":self.youtube, "Bot de Discord":self.discord,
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
        self.texto("¿Cómo quieres iniciar Sora?", 13)
        modos = ["1 · Chat clásico","2 · Avatar 2D","3 · Cámara V4L2","4 · Avatar 3D"]
        modo = self.selector(modos, next((m for m in modos if m[0]==self.datos.get("modo",os.getenv("SORA_MODO","1"))),modos[0]))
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
                if v["grupo"] in ("Conversación","Voz","Avatar") and k not in ("TIEMPO_JUEGOS", "VOZ_INICIO", "STT")}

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

    def ia(self):
        self.texto("Para conversar libremente elige un proveedor. Recibirá tus peticiones y contexto. Puede cobrar por uso. La selección automática admite proveedores de respaldo.")
        proveedor = self.selector(IA, "Groq")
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
            if not valor:
                return self.estado.set("Pega la clave del proveedor seleccionado.")
            if prueba:
                self.tarea(lambda:self.estado.set(probar(nombre,valor)))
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
        self.siguiente("Google")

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
        self.boton("Vincular mi cuenta", conectar)
        def desactivar():
            if self.ocupado:
                return self.estado.set("Espera a que termine la vinculación.")
            for k in ("SORA_TELEGRAM_TOKEN","TELEGRAM","telegram_activo"):
                self.sesion.pop(k, None)
            self.guardar(telegram_activo=False)
            self.estado.set("Telegram desactivado en esta sesión. Si Sora está abierta en otro proceso, reiníciala.")
        self.boton("Desactivar Telegram", desactivar)
        self.siguiente("YouTube")

    def youtube(self):
        self.texto("Para música pública elige «ninguno». Solo si quieres usar tu cuenta, selecciona el navegador con tu sesión o importa un archivo Netscape de YouTube.")
        actual = self.datos.get("youtube","ninguno")
        self.texto("Selección guardada: "+self.datos.get("youtube","sin cambios"))
        nav = self.selector(NAVEGADORES, actual if actual in NAVEGADORES else "ninguno")
        self.boton("Guardar selección", lambda:self.guardar(youtube=nav.get()))
        self.texto("En el navegador con YouTube abierto, usa la exportación de cookies del sitio en formato Netscape. Selecciona cookies.txt. Primera línea de ejemplo: # Netscape HTTP Cookie File. El archivo da acceso a tu sesión. No lo compartas.")
        def archivo():
            ruta = filedialog.askopenfilename(filetypes=[("Cookies Netscape","*.txt")])
            if ruta:
                try:
                    importar_cookies(Path(ruta))
                    self.guardar(youtube="archivo")
                except (ValueError,OSError):
                    self.estado.set("Elige un archivo Netscape válido con cookies de YouTube.")
        self.boton("Seleccionar cookies.txt y guardar", archivo)
        self.siguiente("Bot de Discord")

    def discord(self):
        self.texto("En Discord Developer Portal crea una aplicación y su bot. Invítalo con permiso para ver y enviar mensajes en el canal elegido. En Discord activa el modo desarrollador y copia el ID del canal. El chat por menciones requiere modo 4 y el interruptor en Discord.")
        self.boton("Abrir Discord Developer Portal", lambda:self.enlace("https://discord.com/developers/applications"))
        self.texto("Token del bot · nunca uses el token de una cuenta personal")
        campo = self.entrada(True)
        self.texto("ID del canal · ejemplo ficticio 100000000000000001")
        canal = self.entrada()
        temporal = self.temporal()
        def guardar_bot():
            identificador, token, solo = canal.get().strip(), campo.get().strip(), temporal.get()
            if not re.fullmatch("[1-9][0-9]{16,19}", identificador) or not token:
                return self.estado.set("Comprueba el ID del canal y el token.")
            campo.delete(0,"end")
            self.tarea(lambda:self.secreto("SORA_DISCORD_TOKEN", token, solo, DISCORD=identificador))
        self.boton("Guardar bot", guardar_bot)
        self.siguiente("Personalidad")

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
            self.texto("Modelo 3D del modo 4", 12)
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
