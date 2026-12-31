"""Pesos aproximados de aa, ih, ou, ee y oh cada 25 ms de voz."""
import subprocess
import time
import modulo_metricas

PASO_MS = 25
REPOSO = (0.,) * 5


def analizar(ruta, enviar_pcm=None):
    import numpy as np

    audio = subprocess.run(
        ["ffmpeg", "-nostdin", "-v", "error", "-i", str(ruta), "-ac", "1",
         "-ar", "16000", "-f", "s16le", "pipe:1"],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, check=True, timeout=8)
    if enviar_pcm:
        enviar_pcm(audio.stdout)
    muestras = np.frombuffer(audio.stdout, dtype="<i2").astype(np.float32) / 32768
    if not muestras.size:
        return []
    paso = 16 * PASO_MS
    bloques = np.pad(muestras, (0, -len(muestras) % paso)).reshape(-1, paso)
    rms = np.sqrt(np.mean(bloques ** 2, axis=1))
    referencia = max(float(np.percentile(rms, 92)), 0.004)
    apertura = np.clip((rms / referencia - 0.047) * 1.05, 0, 1) ** 0.65

    # Energía alrededor de los formantes. Atenuar las sibilantes y mezclar
    # vocales cercanas evita saltos entre poses de boca completamente abiertas.
    espectro = np.abs(np.fft.rfft(bloques * np.hanning(paso))) ** 2
    graves, medios, altos, ruido = [
        espectro[:, a:b].sum(axis=1) for a, b in ((3, 13), (13, 25), (25, 85), (85, 201))
    ]
    voz = graves + medios + altos + 1e-12
    apertura *= 0.92 * voz / (voz + ruido)
    frontal = np.clip(altos / voz * 2.6, 0, 1)
    abierta = np.clip(medios / voz * 2, 0, 1)
    redonda = (1 - frontal) * (1 - abierta)
    pesos = np.column_stack((
        abierta * (1 - frontal), frontal * (1 - abierta), redonda * 0.55,
        frontal * abierta, redonda * 0.45,
    ))
    return (apertura[:, None] * pesos).round(3).tolist()


def reproducir(ruta, panel, mixer, cancelar=None):
    """Usa el mismo reproductor aunque el análisis de labios no esté disponible."""
    motor = getattr(panel, "movimiento", None)
    pcm = []
    try:
        pista = analizar(ruta, pcm.append) if motor and motor.estado == "activo" else analizar(ruta)
    except (ImportError, OSError, subprocess.SubprocessError, ValueError) as error:
        print(f"[VRM] Voz sin sincronización labial: {error}")
        pista = []
    mixer.music.load(ruta)
    try:
        if cancelar is not None and cancelar.is_set():
            return
        mixer.music.play()
        if pcm:
            motor.audio(pcm[0])
        modulo_metricas.primer_audio()
        while mixer.get_init() and mixer.music.get_busy():
            if cancelar is not None and cancelar.is_set():
                mixer.music.stop()
                break
            indice = mixer.music.get_pos() // PASO_MS
            panel.labios = pista[indice] if 0 <= indice < len(pista) else REPOSO
            time.sleep(0.012)
    finally:
        if pcm and cancelar is not None and cancelar.is_set():
            motor.audio(b"")
        panel.labios = REPOSO
        if mixer.get_init():
            mixer.music.unload()
