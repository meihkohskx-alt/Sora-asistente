"""Google Drive y GitHub adaptados de NOVA. El acceso de Drive es independiente del de Gmail."""
import os
from pathlib import Path


def servicio_drive(interactivo=True):
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from googleapiclient.discovery import build
    import modulo_google
    ruta = modulo_google.TOKEN_DRIVE
    scopes = modulo_google.SCOPES_DRIVE
    creds = Credentials.from_authorized_user_file(str(ruta)) if ruta.exists() else None
    if not creds or not creds.valid:
        if creds and creds.refresh_token:
            creds.refresh(Request())
        elif interactivo:
            creds = modulo_google.autorizar(scopes)
        else:
            raise RuntimeError("Vincula Drive en la computadora.")
        modulo_google.guardar_privado(ruta, creds.to_json())
    return build("drive","v3",credentials=creds,cache_discovery=False)


class _Drive:
    def _svc(self):
        return servicio_drive()

    def buscar(self, query: str, max_results: int = 10) -> list[dict]:
        """Busca archivos en Drive por nombre."""
        svc = self._svc()
        query = query.replace("\\", "\\\\").replace("'", "\\'")
        res = svc.files().list(
            q=f"name contains '{query}' and trashed=false",
            pageSize=max_results,
            fields="files(id,name,mimeType,modifiedTime,webViewLink)"
        ).execute()
        return res.get("files", [])

    def leer(self, item):
        svc = self._svc()
        tipo = item["mimeType"]
        if tipo == "application/vnd.google-apps.document":
            req = svc.files().export_media(fileId=item["id"], mimeType="text/plain")
        elif tipo.startswith("text/"):
            req = svc.files().get_media(fileId=item["id"])
        else:
            return "Solo puedo leer documentos de Google y archivos de texto."
        from googleapiclient.http import MediaIoBaseDownload
        import io
        fh = io.BytesIO()
        MediaIoBaseDownload(fh, req, chunksize=32768).next_chunk()
        return fh.getvalue()[:32768].decode("utf-8", errors="replace")[:7600]

    def crear(self, nombre: str, contenido: str = "", carpeta_id: str = "") -> dict:
        """Crea un documento de texto en Drive."""
        svc = self._svc()
        meta: dict[str, Any] = {"name": nombre, "mimeType": "application/vnd.google-apps.document"}
        if carpeta_id:
            meta["parents"] = [carpeta_id]

        from googleapiclient.http import MediaInMemoryUpload
        media = MediaInMemoryUpload(contenido.encode("utf-8"), mimetype="text/plain")
        f = svc.files().create(body=meta, media_body=media, fields="id,webViewLink").execute()
        return {"id": f["id"], "url": f.get("webViewLink", "")}

    def listar(self, max_results: int = 20) -> list[dict]:
        """Lista archivos recientes en Drive."""
        svc = self._svc()
        res = svc.files().list(
            pageSize=max_results,
            orderBy="modifiedTime desc",
            q="trashed=false",
            fields="files(id,name,mimeType,modifiedTime)"
        ).execute()
        return res.get("files", [])


def crear_issue(repo, titulo, cuerpo=""):
    import requests
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        return "Falta configurar GITHUB_TOKEN con permiso para crear incidencias."
    r = requests.post(f"https://api.github.com/repos/{repo}/issues",
                      json={"title":titulo, "body":cuerpo}, timeout=(4,10),
                      headers={"Authorization":"Bearer "+token}, allow_redirects=False)
    if r.status_code != 201:
        return "GitHub no confirmó la creación. Revisa el repositorio y los permisos."
    issue = r.json()
    return f"Issue #{issue['number']} creado · {issue['html_url']}"



def buscar_gmail(svc, query, max_results=10):
    """Adaptación de nova_google._Gmail.buscar y _get_meta a la sesión de Sora."""
    api = svc.users().messages()
    res = api.list(userId="me", q=query, maxResults=max_results).execute()
    salida = []
    for m in res.get("messages", []):
        msg = api.get(userId="me", id=m["id"], format="metadata",
                      metadataHeaders=["Subject","From","Date"]).execute()
        headers = {h["name"].lower(): h["value"] for h in msg.get("payload",{}).get("headers",[])}
        salida.append(dict(id=m["id"], asunto=headers.get("subject","(sin asunto)"),
                           de=headers.get("from",""), fecha=headers.get("date","")))
    return salida


def leer_gmail(svc, mensaje):
    import base64
    import email
    from email.policy import default
    api = svc.users().messages()
    datos = api.get(userId="me", id=mensaje["id"], format="raw").execute()
    if len(datos["raw"]) > 3_000_000:
        return "El mensaje es demasiado grande. Ábrelo en Gmail."
    contenido = email.message_from_bytes(base64.urlsafe_b64decode(datos["raw"]),policy=default)
    cuerpo = contenido.get_body(preferencelist=("plain",))
    return cuerpo.get_content().strip()[:6000] if cuerpo else "El mensaje no contiene una versión de texto plano."
