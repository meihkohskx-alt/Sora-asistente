"""Asistente local para vincular Gmail, Calendario y Drive con Sora."""
import json
import os
from pathlib import Path
import sys

from dotenv import set_key
import modulo_google as google
from aportes.nova_servicios import servicio_drive


def validar(datos):
    cliente = datos.get("installed", {}) if isinstance(datos, dict) else {}
    if not isinstance(cliente, dict) or not cliente.get("client_secret") or not str(cliente.get("client_id", "")).endswith(".apps.googleusercontent.com"):
        raise ValueError("Elige el JSON de un cliente OAuth de escritorio.")
    if cliente.get("auth_uri") not in ("https://accounts.google.com/o/oauth2/auth", "https://accounts.google.com/o/oauth2/v2/auth") or cliente.get("token_uri") != "https://oauth2.googleapis.com/token":
        raise ValueError("Las direcciones de autorización del JSON no coinciden con Google.")
    return cliente


def preparar(archivo):
    destino = Path(google.CREDENCIALES)
    if archivo.is_symlink() or not archivo.is_file() or archivo.stat().st_size > 65536:
        raise ValueError("Selecciona un archivo JSON local de Google.")
    datos = json.loads(archivo.read_text(encoding="utf-8"))
    cliente = validar(datos)
    if destino.exists():
        anterior = validar(json.loads(destino.read_text(encoding="utf-8")))
        if anterior["client_id"] != cliente["client_id"]:
            raise ValueError("Ya hay otro cliente vinculado. Revisa el proyecto antes de sustituirlo.")
    google.guardar_privado(destino, json.dumps(datos))


def elegir():
    if len(sys.argv) == 2:
        return Path(sys.argv[1]).expanduser()
    if Path(google.CREDENCIALES).is_file():
        return Path(google.CREDENCIALES)
    if sys.stdin.isatty():
        print("En el proyecto Sora habilita las API de Gmail, Google Calendar y Google Drive.")
        print("En Google Auth Platform configura el público y añade tu correo como usuario de prueba.")
        print("En Clientes crea un cliente OAuth de escritorio y descarga el JSON en Descargas.")
        input("Cuando tengas el archivo en Descargas, pulsa Enter para continuar. ")
    archivos = sorted({a for d in ("Descargas", "Downloads") for a in (Path.home()/d).glob("client_secret*.json")})
    if len(archivos) == 1:
        return archivos[0]
    if archivos:
        for n, a in enumerate(archivos, 1):
            print(n, a.name)
        n = int(input("Elige el número de tu cliente de Sora: "))
        if 1 <= n <= len(archivos):
            return archivos[n-1]
        raise ValueError("Número de archivo incorrecto.")
    return Path(input("Ruta al JSON de escritorio de Sora: ").strip().strip("\"'")).expanduser()


def comprobar(nombre, consulta):
    try:
        consulta().execute()
    except Exception as error:
        codigo = getattr(getattr(error, "resp", None), "status", None)
        print(nombre, "pendiente.", codigo or type(error).__name__)
        if codigo == 403:
            print("Verifica que la API esté habilitada en el proyecto y que aceptaste sus permisos.")
        return False
    print(nombre, "verificado.")
    return True


def ampliar():
    for nombre, ruta, scopes in (("Gmail y Calendario", google.TOKEN, google.SCOPES),
                                 ("Drive", google.TOKEN_DRIVE, google.SCOPES_DRIVE)):
        if Path(ruta).exists():
            anterior = google.Credentials.from_authorized_user_file(str(ruta))
            if anterior.has_scopes(scopes) and anterior.refresh_token and anterior.valid:
                print(nombre, "ya autorizado.")
                continue
        print("Esperando autorización para", nombre, flush=True)
        try:
            cred = google.autorizar(scopes)
            if not cred.refresh_token or not set(scopes).issubset(cred.granted_scopes or cred.scopes or []):
                print(nombre, "sin permisos suficientes. Se conserva la sesión anterior.")
                continue
            if ruta == google.TOKEN_DRIVE:
                api = google.build("drive","v3", credentials=cred,cache_discovery=False)
                api.files().list(pageSize=1,fields="kind").execute()
            else:
                api = google.build("gmail","v1", credentials=cred,cache_discovery=False)
                api.users().drafts().list(userId="me",maxResults=1,fields="resultSizeEstimate").execute()
                google.build("calendar","v3",credentials=cred,cache_discovery=False).events().list(
                    calendarId="primary",maxResults=1,fields="kind").execute()
            google.guardar_privado(ruta,cred.to_json())
            print(nombre, "verificado y actualizado.", flush=True)
        except Exception as error:
            print(nombre, "pendiente.", type(error).__name__,flush=True)


def main(archivo=None, avisar=print):
    if archivo is None and sys.argv[1:] == ["--ampliar"]:
        return ampliar()
    if not google.GOOGLE_DISPONIBLE:
        avisar("Abre el asistente con el Python de .venv.")
        return
    try:
        preparar(archivo or elegir())
    except json.JSONDecodeError:
        avisar("El archivo no es un JSON válido.")
        return
    except ValueError as error:
        avisar(str(error))
        return
    avisar("Autoriza Gmail y Calendario en tu navegador. Después se abrirá Drive por separado.")
    creds = google.obtener_credenciales(avisar)
    if not creds:
        avisar("Revisa el usuario de prueba y vuelve a ejecutar el asistente.")
        return
    def servicio(api, version):
        return google.build(api,version,credentials=creds,cache_discovery=False)
    gmail = comprobar("Gmail", lambda: servicio("gmail","v1").users().getProfile(userId="me", fields="messagesTotal"))
    agenda = comprobar("Calendario", lambda: servicio("calendar","v3").events().list(calendarId="primary",maxResults=1,fields="kind"))
    drive = comprobar("Drive", lambda: servicio_drive().files().list(pageSize=1,fields="kind"))
    if archivo is not None:
        for nombre, ok in (("Gmail", gmail), ("Calendario", agenda), ("Drive", drive)):
            avisar(nombre + (" verificado." if ok else " pendiente. Revisa permisos y API habilitadas."))
        return
    if gmail and agenda and drive:
        avisar("Google vinculado. Ya puedes pedir el resumen matutino.")
        if input("¿También quieres el resumen al abrir Sora de 6 a 12, una vez al día? [sí/no] ").strip().lower() in ("sí","si"):
            set_key(str(Path(__file__).with_name(".env")), "SORA_RESUMEN_INICIO", "1", quote_mode="never")
            avisar("Resumen automático activado. Reinicia Sora para aplicarlo.")


if __name__ == "__main__":
    os.umask(0o077)
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print("Asistente cerrado.")
    except Exception as error:
        print("No se pudo completar la configuración.", type(error).__name__)
