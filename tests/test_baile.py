import unittest
from unittest.mock import patch

import modulo_musica as musica


class Baile(unittest.TestCase):
    def test_mpv(self):
        with patch.object(musica, "_mpv_activo", return_value=True), \
             patch.object(musica, "_mpv_cmd") as ipc, patch.object(musica.subprocess, "run") as externo:
            externo.return_value.stdout = ""
            for valores, esperado in [([False, 0., False], True), ([True], False),
                                      ([False, None], False), ([False, 3., True], False)]:
                ipc.side_effect = valores
                self.assertEqual(musica.musica_sonando(), esperado)

    def test_sesiones(self):
        with patch.object(musica, "_mpv_activo", return_value=False), \
             patch.object(musica.subprocess, "run") as externo:
            pausa = "Paused\tspotify\tspotify:track:a\ta\tb\tc\n"
            video = "Playing\tchromium\thttps://youtube.com/watch?v=a\tcanal\t\tTutorial\n"
            externo.return_value.stdout = pausa + video
            self.assertFalse(musica.musica_sonando())
            for sesion in ["spotify\tspotify:track:a", "chromium\thttps://music.youtube.com/watch?v=b",
                           "vlc\tfile:///mi-tema.flac"]:
                externo.return_value.stdout = pausa + video + "Playing\t" + sesion + "\t\t\tTema\n"
                self.assertTrue(musica.musica_sonando())
            externo.side_effect = FileNotFoundError()
            self.assertFalse(musica.musica_sonando())

    @patch("sora_comun.ventanas", return_value=[])
    def test_brave_sin_url_ni_album(self, ventanas):
        pista = "Playing\tbrave\t\tCanal\t\tUn día en la ciudad"
        self.assertFalse(musica._pista_musical(pista))
        self.assertFalse(musica._pista_musical("Playing\tbrave\t\t\t\t"))
        ventanas.return_value = [{"class": "brave-browser", "title": "Otra pista - YouTube Music"}]
        self.assertFalse(musica._pista_musical(pista))
        ventanas.return_value = [{"class": "brave-browser", "title": "Un día en la ciudad - YouTube Music - Brave"}]
        self.assertTrue(musica._pista_musical(pista))
        self.assertFalse(musica._pista_musical(pista.replace("Playing", "Paused")))

    def test_youtube_normal(self):
        pista = "Playing\tbrave\thttps://www.youtube.com/watch?v=1\tCanal\t\t"
        for titulo in ["Mi viaje a Japón", "Tutorial de dibujo", "Podcast semanal",
                       "Reacción a Tema (Official Music Video)", "La historia de un videojuego"]:
            self.assertFalse(musica._pista_musical(pista + titulo), titulo)
        for titulo in ["Tema (Official Music Video)", "Tema (Audio oficial)", "Tema | Lyrics"]:
            self.assertTrue(musica._pista_musical(pista + titulo), titulo)
        for canal in ["ArtistaVEVO", "Artista - Topic"]:
            self.assertTrue(musica._pista_musical(pista.replace("Canal", canal) + "Tema"))

    def test_youtube_music(self):
        pista = "Playing\tbrave\thttps://music.youtube.com/watch?v=1\tArtista\t\t"
        self.assertTrue(musica._pista_musical(pista + "Tema"))
        self.assertFalse(musica._pista_musical(pista + "Podcast semanal"))
