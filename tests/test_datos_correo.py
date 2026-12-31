from datetime import datetime, timezone
from email.message import EmailMessage
import unittest
from unittest.mock import patch

import requests
import modulo_autocorreo as correo
import modulo_datos_correo as datos
import modulo_inteligencia as ia


class ChatInformativo(unittest.TestCase):
    def setUp(self):
        self.red = self.enterContext(patch.object(datos, "_get", side_effect=self.datos))
        self.modelo = self.enterContext(patch.object(ia.modulo_cerebro, "consultar",
            return_value='{"texto":"Una explicación.", "dato":"charla"}'))
        self.enterContext(patch.object(ia, "procesar", side_effect=AssertionError))
        self.enterContext(patch.object(ia, "_ejecutar", side_effect=AssertionError))

    def datos(self, url, **params):
        if "geocoding" in url:
            return {"results":[dict(name=params["name"], country="País", timezone="UTC",
                                    latitude=1.2, longitude=2.3)]}
        return {"current":{"temperature_2m":21, "weather_code":2},
                "daily":{"time":["2026-12-28"],"temperature_2m_min":[9]*7,
                         "temperature_2m_max":[25]*7,
                         "precipitation_probability_max":[0,85,22,23,24,25,26]}}

    def test_clima_fecha_y_seguimiento(self):
        q = "¿Qué clima hay en Ciudad de México?"
        r = ia.conversar_correo(q)
        self.assertIn("Ciudad de México",r)
        self.assertIn("21 °C",r)
        otro = ia.conversar_correo("¿Y mañana?",[dict(pregunta=q,respuesta=r)])
        self.assertIn("Ciudad de México",otro)
        self.assertIn("85 %",otro)
        self.assertNotIn("21 °C",otro)
        self.assertIn("paraguas",otro)
        self.assertIn("22 %",ia.conversar_correo("¿Lloverá pasado mañana en Nueva York?"))
        self.assertIn("abrigo",ia.conversar_correo("¿Debo llevar abrigo en París?"))
        self.assertIn("Hoy es",ia.conversar_correo("¿Qué día es hoy?"))
        self.modelo.assert_not_called()

    def test_clima_sin_ciudad(self):
        for q in ("¿Cómo está el clima?", "¿Va a llover?", "¿Necesito paraguas hoy?", "¿Hace calor?"):
            with self.subTest(q=q):
                self.assertIn("zona configurada",ia.conversar_correo(q))
        self.assertIn("qué ciudad",ia.conversar_correo("¿Cómo está el clima en mi ciudad?"))

    def test_hora_externa(self):
        ahora=datetime(2026,1,2,17,23,tzinfo=timezone.utc)
        self.assertIn("17:23",datos.consultar("hora","¿Qué hora es en Madrid?",[],ahora))

    def test_datos_por_modelo(self):
        self.modelo.return_value='{"dato":"clima","ciudad":"Lima","texto":"No lo sé."}'
        self.assertIn("Lima",ia.conversar_correo("¿Cómo pinta el cielo sobre Lima?"))
        self.assertNotIn("Lima",ia.conversar_correo("¿Cómo pinta el cielo?"))

    def test_preguntas_no_son_ordenes(self):
        for q in ("¿Por qué se apaga una PC?", "¿Cómo se abre una carpeta?", "¿Qué es un token?",
                  "¿Cómo se envía una carta?", "¿Por qué se borra la caché?", "¿Qué es el clima?",
                  "¿Qué diferencia hay entre clima y tiempo?", "¿Qué te gusta de la lluvia?",
                  "¿Qué tiempo tarda la luz en llegar a la Tierra?", "Dame una lluvia de ideas",
                  "¿Qué temperatura soporta un procesador?"):
            with self.subTest(q=q):
                m=EmailMessage()
                m["From"]="a@example.org"
                m["To"]="b@example.org"
                m["Subject"]="Sora"
                m["Message-ID"]="<prueba@example.org>"
                m["Authentication-Results"]="mx.google.com; dmarc=pass header.from=example.org"
                m.set_content(q)
                texto=correo.pregunta(m,"b@example.org",{"a@example.org"})[-1]
                self.assertEqual(ia.conversar_correo(texto),"Una explicación.")
        self.red.assert_not_called()

    def test_sin_datos_no_inventa(self):
        self.red.side_effect=requests.Timeout
        self.assertIn("No conseguí",ia.conversar_correo("¿Cómo está el clima?"))
        self.modelo.assert_not_called()

    def test_datos_recientes_sin_chatgpt(self):
        self.modelo.side_effect=['{"dato":"actualidad","texto":"Sin confirmar."}', '{"texto":"Resumen confirmado."}']
        with patch.object(ia.modulo_cerebro,"investigar",return_value="Datos públicos") as busqueda, patch("modulo_ia_web.fuente_correo") as web:
            self.assertEqual(ia.conversar_correo("¿Cuáles son las noticias de hoy?",chatgpt=False),"Resumen confirmado.")
        busqueda.assert_called_once()
        web.assert_not_called()

    def test_ciudades_homonimas(self):
        def lugares(url, **params):
            if "geocoding" in url:
                return {"results":[dict(name="Nueva York",country=pais,country_code=iso,
                    timezone="UTC",latitude=1.2,longitude=2.3) for iso,pais in
                    [("US","Estados Unidos"),("MX","México")]]}
            return self.datos(url, **params)
        self.red.side_effect=lugares
        self.assertIn("Estados Unidos",ia.conversar_correo("Clima en Nueva York"))
        self.assertIn("México",ia.conversar_correo("Clima en Nueva York, México"))
