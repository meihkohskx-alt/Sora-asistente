from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch, Mock

import modulo_drive as d
import modulo_telegram as tg
import modulo_inteligencia as ia


class Transferencias(unittest.TestCase):
    def setUp(self):
        self.base = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(d,"descargas",return_value=self.base))
        self.bot = tg.Bot("prueba","31")
        self.bot.api = Mock()
        self.s = self.bot.drive
        self.msg = {"chat":{"type":"private","id":31},"from":{"id":31},"date":int(time.time()),
                    "message_id":9,"photo":[{"file_id":"mini"},{"file_id":"grande"}]}
        self.filas = [dict(name=x,id=str(i),mimeType="application/pdf",version="1",modifiedTime="2026-01-01")
                      for i,x in enumerate(("apuntes.pdf","clase.pdf"))]
        self.busca = self.enterContext(patch.object(d,"buscar",return_value=self.filas))
        self.ia = self.enterContext(patch.object(d,"interpretar",return_value={"accion":"buscar","tema":"algebra"}))
        self.subida = self.enterContext(patch.object(d,"servicio_drive"))
        self.get = self.enterContext(patch.object(tg.requests,"get"))
        respuesta = self.get.return_value.__enter__.return_value
        respuesta.status_code = 200
        respuesta.iter_content.return_value = [b"abc"]
        self.bot.api.return_value={"file_path":"photos/a.jpg","file_size":3}

    def test_telegram_a_drive(self):
        self.bot.atender(self.msg | {"caption":"Súbela a mi Drive"})
        self.bot.api.assert_any_call("getFile",{"file_id":"grande"})
        self.subida.assert_not_called()
        self.assertIn("Foto_9.jpg",self.bot.pendiente[1].pregunta)
        crear = self.subida.return_value.files.return_value.create
        crear.return_value.execute.return_value={"name":"Foto_9.jpg","id":"archivo-9"}
        self.assertIn("Subí",self.bot.comando("sí"))
        crear.assert_called_once()
        self.bot.comando("sí")
        crear.assert_called_once()
        self.ia.assert_not_called()

    def test_destino_telegram(self):
        self.bot.atender(self.msg)
        pregunta = self.bot.comando('Súbela al drive en una carpeta llamada "registros de Sora"')
        self.assertIn("Mi unidad/registros de Sora", pregunta)
        self.subida.assert_not_called()
        api = self.subida.return_value.files.return_value
        api.list.return_value.execute.return_value = {"files":[]}
        api.create.return_value.execute.side_effect = [{"id":"carpeta"}, {"id":"foto","name":"Foto_9.jpg"}]
        self.assertIn("Mi unidad/registros de Sora", self.bot.comando("sí"))
        self.assertEqual(api.create.call_args.kwargs["body"]["parents"], ["carpeta"])

    def test_reusar_carpeta(self):
        api = Mock()
        api.list.return_value.execute.return_value = {"files":[{"id":"uno","ownedByMe":True,"shared":False}]}
        self.assertEqual(d.carpeta_raiz(api,"registros de Sora"), "uno")
        api.create.assert_not_called()
        api.list.return_value.execute.return_value = {"files":[{"id":"uno"},{"id":"dos"}]}
        with self.assertRaises(d.Aviso):
            d.carpeta_raiz(api,"registros de Sora")
        api.create.assert_not_called()

    def test_archivo_documento(self):
        msg = self.msg.copy()
        del msg["photo"]
        msg["document"]={"file_id":"doc","file_name":"../../ejemplo.pdf"}
        self.bot.atender(msg)
        archivo=self.s.adjunto[0]
        self.assertEqual(archivo.parent,self.base/"Sora"/"Telegram")
        self.assertEqual(archivo.read_bytes(),b"abc")
        self.bot.atender(msg)
        self.assertNotEqual(self.s.adjunto[0],archivo)
        self.assertIsNone(self.s.preparar("sube el volumen al 40"))
        self.assertIn("Mi unidad",self.bot.comando("súbelo a Drive"))
        self.bot.comando("no")
        self.subida.assert_not_called()

    def test_ignora_otro_y_excesivo(self):
        self.bot.atender(self.msg | {"from":{"id":42}})
        self.bot.api.assert_not_called()
        self.bot.atender(self.msg | {"photo":[{"file_id":"bad","file_size":21000000}]})
        self.get.assert_not_called()
        self.assertIsNone(self.s.adjunto)

    def test_kde_a_drive(self):
        archivo = self.base/"foto.png"
        archivo.write_bytes(b"imagen")
        (self.base/"client_secret_x.json").write_text("{}")
        self.assertIn("foto.png",self.bot.comando("Sora la foto que te acabo de mandar por kde súbela a drive"))
        archivo.write_bytes(b"imagen cambiada")
        self.assertIn("cambió",self.bot.comando("si"))
        self.subida.assert_not_called()

    def test_tema_elegir_y_kde(self):
        texto=self.bot.comando("Sora busca en mi Drive algo relacionado con álgebra y mándamelo por KDE")
        self.busca.assert_called_once_with("algebra")
        self.assertIn("2. clase.pdf",texto)
        with patch.object(d,"descargar",return_value=self.base/"clase.pdf") as descarga, patch.object(d.telefono,"enviar") as enviar:
            self.assertIn("clase.pdf",self.bot.comando("el segundo"))
            descarga.assert_not_called()
            self.bot.comando("sí")
            descarga.assert_called_once_with(self.filas[1],d.MAX)
            enviar.assert_called_once()
            self.assertEqual(enviar.call_args.args[0]["contenido"],str(self.base/"clase.pdf"))

    def test_seleccion_desde_pc(self):
        self.bot.comando("/buscar algebra")
        mostrar = Mock()
        ctx={"transferencias_drive":self.s}
        with patch.object(ia,"_pendiente",None),patch.object(d,"descargar",return_value=self.base/"clase.pdf") as descarga,patch.object(self.s,"enviar_chat") as entrega:
            ia.procesar("el 2 por Telegram",mostrar,ctx)
            self.assertTrue(ia.hay_confirmacion_pendiente())
            self.bot.comando("sí")
            descarga.assert_not_called()
            ia.procesar("sí",mostrar,ctx)
            entrega.assert_called_once()

    def test_destino_despues(self):
        self.bot.comando("/buscar algebra")
        self.assertIn("número",self.bot.comando("el 8"))
        self.assertIn("Elegiste",self.bot.comando("2"))
        self.assertIn("clase.pdf",self.bot.comando("por Telegram"))
        self.assertIn("cancelada",self.bot.comando("no"))
        self.s.hasta=0
        self.assertIsNone(self.s.preparar("el 2 por kde"))

    def test_exportacion_por_partes(self):
        item = self.filas[0] | {"name":"Apuntes","mimeType":"application/vnd.google-apps.document"}
        api=self.subida.return_value.files.return_value
        api.get.return_value.execute.return_value=item
        class Partes:
            def __init__(self,f,*a,**kw):
                self.f=f
            def next_chunk(self,**kw):
                self.f.write(b"abc")
                return None,self.f.tell()==6
        with patch("googleapiclient.http.MediaIoBaseDownload",Partes):
            ruta=d.descargar(item,d.MAX)
            self.assertEqual(ruta.name,"Apuntes.pdf")
            self.assertEqual(ruta.read_bytes(),b"abcabc")
            api.export_media.assert_called_once_with(fileId="0",mimeType="application/pdf")
            with self.assertRaises(d.Aviso):
                d.descargar(item,4)
            self.assertEqual(list(ruta.parent.iterdir()),[ruta])

    def test_varias_fotos_kde(self):
        for nombre in ("primera.png","segunda.jpg"):
            (self.base/nombre).write_bytes(b"imagen")
        lista = self.bot.comando("sube la foto que te mande por KDE a Drive")
        self.assertIn("varias descargas",lista)
        self.assertIsNone(self.bot.pendiente)
        self.assertIn(self.s.candidatos[1][0].name,self.bot.comando("la segunda"))
        self.bot.comando("no")
        self.subida.assert_not_called()

    def test_busqueda_pc_requiere_confirmacion(self):
        ctx={"transferencias_drive":self.s}
        with patch.object(ia,"_pendiente",None):
            ia.procesar("busca en Drive mis apuntes",Mock(),ctx)
            self.busca.assert_not_called()
            ia.procesar("sí",Mock(),ctx)
            self.assertEqual(ctx["drive"],self.filas)
            self.assertIn("clase.pdf",self.bot.comando("la segunda por KDE"))

    def test_video_con_pie_gmail(self):
        import modulo_cuenta as cuenta
        msg = self.msg.copy()
        del msg["photo"]
        msg["video"] = {"file_id":"clip","mime_type":"video/mp4","file_size":3}
        with patch.object(cuenta,"gmail") as gmail, patch.object(cuenta,"decidir") as ia_correo:
            enviar = gmail.return_value.messages.return_value.send
            self.bot.atender(msg | {"caption":"Sora mándale este video a demo@example.org, el asusto será Respuesta de Sora"})
            self.bot.api.assert_any_call("getFile",{"file_id":"clip"})
            vista = self.bot.pendiente[1].pregunta
            self.assertIn("Video_9.mp4",vista)
            self.assertIn("Respuesta de Sora",vista)
            self.assertIn("demo@example.org",vista)
            ia_correo.assert_not_called()
            gmail.assert_not_called()
            self.bot.comando("sí")
            self.bot.comando("sí")
            enviar.assert_called_once()
            correo=cuenta.decodificar(enviar.call_args.kwargs["body"]["raw"])
            self.assertEqual(str(correo["Subject"]),"Respuesta de Sora")
            self.assertEqual(str(correo["To"]),"demo@example.org")
            adjunto,=correo.iter_attachments()
            self.assertEqual(adjunto.get_content_type(),"video/mp4")
            self.assertEqual(adjunto.get_payload(decode=True),b"abc")

    def test_video_y_orden_despues(self):
        import modulo_cuenta as cuenta
        msg = self.msg.copy()
        del msg["photo"]
        msg["video"] = {"file_id":"clip","file_name":"viaje.mp4"}
        with patch.object(cuenta,"gmail") as gmail, patch.object(cuenta,"decidir") as modelo:
            self.bot.atender(msg)
            self.assertIsNone(self.bot.pendiente)
            vista=self.bot.comando("Mándalo a demo@example.org con asunto Respuesta de Sora")
            self.assertIn("viaje.mp4",vista)
            self.assertIn("Respuesta de Sora",vista)
            self.bot.comando("no")
            self.bot.comando("sí")
            gmail.assert_not_called()
            modelo.assert_not_called()

    def test_video_no_reutilizar_anterior(self):
        msg = self.msg.copy()
        del msg["photo"]
        self.bot.atender(msg | {"video_note":{"file_id":"clip"}})
        self.assertEqual(self.s.adjunto[0].suffix,".mp4")
        self.bot.atender(msg | {"video":{"file_id":"otro","file_size":21000000},
                                "caption":"Sora mándalo a demo@example.org"})
        self.assertIsNone(self.s.adjunto)
        self.assertIsNone(self.bot.pendiente)
        self.assertIn("Pásame", self.bot.comando("Envía ese video a demo@example.org"))

    def test_no_adjunta_por_mencion_en_el_cuerpo(self):
        archivo=self.base/"privado.mp4"
        archivo.write_bytes(b"abc")
        self.s.recibir(archivo)
        vista = self.bot.comando("envía un correo a demo@example.org asunto pregunta que diga viste el video")
        self.assertIn("viste el video",vista)
        self.assertNotIn("privado.mp4",vista)
        self.bot.comando("no")

    def test_video_con_mensaje(self):
        msg=self.msg.copy()
        del msg["photo"]
        self.bot.atender(msg | {"video":{"file_id":"clip","file_name":"clip.mp4"},
            "caption":"Sora, mándale este video a demo@example.org con asunto Viaje y que diga ¡Mira esto!"})
        vista=self.bot.pendiente[1].pregunta
        self.assertIn("clip.mp4",vista)
        self.assertIn("¡Mira esto!",vista)
        self.assertIn("Viaje",vista)
        self.bot.comando("no")
