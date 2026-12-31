import base64
from email.message import EmailMessage
import time
import unittest
from unittest.mock import Mock, patch

import modulo_cuenta as c
import modulo_drive as d
import modulo_inteligencia as ia
import modulo_telegram as tg


def mensaje(mid="m2"):
    m = EmailMessage()
    m["To"] = "demo@example.org"
    m["From"] = "prueba@example.com"
    m["Message-ID"] = "<id@example.com>"
    m["Subject"] = "Prueba"
    m.set_content("<style>oculto</style><p>" + "x"*8200 + " FINAL</p>", subtype="html")
    return dict(id=mid, threadId="hilo", raw=base64.urlsafe_b64encode(m.as_bytes()).decode())


class Cuenta(unittest.TestCase):
    def setUp(self):
        self.bot = tg.Bot("prueba", "31")
        self.s = self.bot.drive
        self.orden = self.bot.comando
        self.enterContext(patch.object(c, "activo", return_value=True))
        self.modelo = self.enterContext(patch.object(c, "decidir", return_value={}))
        self.api = self.enterContext(patch.object(c, "gmail")).return_value
        self.msg = self.api.messages.return_value
        self.msg.list.return_value.execute.return_value = {"messages":[{"id":"m1"},{"id":"m2"}]}
        self.msg.get.side_effect = lambda **kw: Mock(execute=lambda: mensaje(kw["id"]) if kw["format"]=="raw" else {})
        self.draft = self.api.drafts.return_value
        self.dato = {"id":"b1","message":mensaje()}
        self.draft.list.return_value.execute.return_value = {"drafts":[self.dato]}
        self.draft.create.return_value.execute.return_value = self.dato
        self.draft.get.return_value.execute.return_value = self.dato
        self.files = self.enterContext(patch.object(c,"servicio_drive")).return_value.files.return_value
        self.f = dict(id="f",name="A.pdf",mimeType="application/pdf",version="1",trashed=False)
        self.files.get.return_value.execute.return_value = self.f
        self.files.list.return_value.execute.return_value = {"files":[self.f]}

    def test_lectura_y_respuesta(self):
        self.assertIn("2.",self.orden("mis últimos tres correos"))
        self.assertEqual(self.msg.list.call_args.kwargs["q"],"in:inbox")
        texto = self.orden("lee el segundo completo")
        self.assertIn("FINAL",texto)
        self.assertNotIn("oculto",texto)
        self.assertEqual(self.msg.get.call_args.kwargs["id"],"m2")
        self.assertIn("prueba@example.com",self.orden("respóndele que llegaré a las 9"))
        self.msg.send.assert_not_called()
        self.orden("sí")
        self.orden("sí")
        self.msg.send.assert_called_once()
        self.assertEqual(self.msg.send.call_args.kwargs["body"]["threadId"],"hilo")
        self.modelo.assert_not_called()

    def test_borrador(self):
        vista = self.orden("redacta un correo para demo@example.org con asunto Reunión y dile que llegaré a las cuatro")
        self.assertIn("llegaré",vista)
        self.draft.create.assert_not_called()
        self.orden("sí")
        self.draft.create.assert_called_once()
        self.assertIn("FINAL",self.orden("envíalo"))
        self.draft.send.assert_not_called()
        self.orden("sí")
        self.draft.send.assert_called_once()
        self.msg.send.assert_not_called()

    def test_cambio_borrador(self):
        self.orden("mis borradores")
        self.assertIn("FINAL",self.orden("envía el borrador 1"))
        self.draft.get.return_value.execute.return_value={"message":mensaje("otra")}
        self.assertIn("cambió",self.orden("sí"))
        self.draft.send.assert_not_called()

    def test_escritorio(self):
        hablar,mostrar = Mock(),Mock()
        with patch.object(ia,"_pendiente",None):
            ctx = {"transferencias_drive":self.s,"mostrar":mostrar}
            ia.procesar("envía un correo a demo@example.org asunto cita que diga llego pronto",hablar,ctx)
            self.assertIn("llego pronto",mostrar.call_args.args[0])
            self.assertNotIn("llego pronto",hablar.call_args.args[0])
            self.orden("sí")
            self.msg.send.assert_not_called()
            ia.procesar("sí",hablar,ctx)
            self.msg.send.assert_called_once()

    def test_otros_canales(self):
        self.orden("mis correos")
        for orden in ("manda el archivo por Discord", "envía el primero a mi teléfono", "lee el portapapeles"):
            self.assertIsNone(self.s.preparar(orden))
        self.modelo.assert_not_called()

    def test_papelera_gmail(self):
        self.orden("mis correos")
        self.assertIn("papelera",self.orden("borra el primero"))
        self.msg.trash.assert_not_called()
        self.orden("sí")
        self.msg.trash.assert_called_once_with(userId="me",id="m1")
        self.msg.delete.assert_not_called()

    def test_drive(self):
        self.s._lista = Mock()
        self.s.filas=[self.f]
        self.s.hasta=time.monotonic()+60
        self.s.cuenta.contexto="drive"
        self.assertIn("A.pdf",self.orden("borra el primero"))
        self.files.update.assert_not_called()
        self.orden("sí")
        self.files.update.assert_called_once_with(fileId="f",body={"trashed":True})
        self.files.delete.assert_not_called()

    def test_archivo_modificado(self):
        self.modelo.return_value=dict(accion="renombrar",nombre="A.pdf",nuevo="B.pdf")
        self.assertIn("B.pdf",self.orden("renombra A.pdf de Drive a B.pdf"))
        self.files.get.return_value.execute.return_value=self.f | {"version":"2"}
        self.assertIn("cambió",self.orden("sí"))
        self.files.update.assert_not_called()

    def test_restaurar(self):
        self.f["trashed"]=True
        self.orden("papelera de Drive")
        self.assertIn("Restaurar",self.orden("restaura el primero"))
        self.orden("sí")
        self.files.update.assert_called_once_with(fileId="f",body={"trashed":False})

    def test_sin_destinatario_inventado(self):
        self.modelo.return_value=dict(accion="enviar",para="otra@example.org",cuerpo="Hola")
        self.assertIn("dirección",self.orden("manda un correo a Luis"))
        self.orden("sí")
        self.msg.send.assert_not_called()

    def test_adjunto_en_vista_previa(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as carpeta:
            archivo=Path(carpeta)/"reporte.txt"
            archivo.write_text("datos ficticios")
            self.s.recibir(archivo)
            plan=self.s.preparar("envía un correo a demo@example.org asunto informe que diga listo",adjuntar=True)
            self.assertIn("reporte.txt",plan.pregunta)
            self.msg.send.assert_not_called()
            plan.ejecutar()
            enviado=c.decodificar(self.msg.send.call_args.kwargs["body"]["raw"])
            self.assertEqual(next(enviado.iter_attachments()).get_payload(decode=True),b"datos ficticios")

    def test_compartir_con_gmail(self):
        self.modelo.return_value=dict(accion="compartir",nombre="A.pdf",para="demo@gmail.com",permiso="reader")
        vista=self.orden("comparte A.pdf de Drive con demo@gmail.com como lector")
        self.assertIn("como lector",vista)
        self.orden("no")
        self.files.update.assert_not_called()

    def test_rechazar_eliminacion_fuera_de_papelera(self):
        self.modelo.return_value=dict(accion="eliminar_definitivo",nombre="A.pdf")
        self.assertIn("papelera",self.orden("elimina definitivamente A.pdf de Drive"))
        self.orden("sí")
        self.files.delete.assert_not_called()
