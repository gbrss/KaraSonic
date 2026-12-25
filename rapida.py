"""Voz atenuada al instante, sin inteligencia artificial.

Casi siempre la voz va al centro de la mezcla (igual en los dos lados) y buena parte de los instrumentos no.
Aquí se baja lo que está al centro en la zona de la voz, y se dejan los graves, los agudos y los golpes.
Tarda segundos en cualquier PC, pero suena peor que la separación con IA y no sirve si el audio es mono.
"""
import subprocess
import wave

import numpy as np

HZ, N, SALTO = 44100, 4096, 1024
BLOQUE = 512  # tramos por vuelta: así una canción larga no llena la memoria


def suavizar(x, ancho):
    """Promedio móvil sobre las frecuencias."""
    s = np.cumsum(np.pad(x, ((0, 0), (ancho // 2 + 1, ancho // 2)), mode="edge"), axis=1)
    return (s[:, ancho:] - s[:, :-ancho]) / ancho


def crear(entrada, salida, aviso=None, oculta=None):
    """Escribe la pista con la voz atenuada. Devuelve cuánto estéreo tiene: con menos de 0.02 el filtro no sirve."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(entrada), "-vn", "-ac", "2", "-ar", str(HZ), "-f", "s16le", "-"],
                       capture_output=True, **(oculta or {}))
    x = np.frombuffer(r.stdout[:len(r.stdout) // 4 * 4], np.int16).reshape(-1, 2)
    if r.returncode or len(x) < N:
        raise RuntimeError("No pude leer el audio: " + r.stderr.decode(errors="replace")[-300:])
    muestra = x[::7].astype(np.float32)
    medio, lado = muestra.sum(1), muestra[:, 0] - muestra[:, 1]
    estereo = float(np.sqrt((lado ** 2).mean() / max(1.0, (medio ** 2).mean())))

    hz = np.fft.rfftfreq(N, 1 / HZ)
    # Cuánto actúa en cada frecuencia: nada en los graves, todo en la zona de la voz, menos en los agudos
    zona = np.interp(hz, [0, 110, 190, 7000, 12000, HZ / 2], [0, 0, 1, 1, .35, .35]).astype(np.float32)
    golpe = (hz > 1800) & (hz < 9000)
    ventana = np.hanning(N + 1)[:-1].astype(np.float32)
    escala = 1 / (32768 * 1.5)  # cuatro ventanas de Hann al cuadrado suman 1.5

    total = 1 + (len(x) + N - 1) // SALTO + 3
    relleno = N - SALTO
    cola = np.zeros((N, 2), np.float32)
    previo = antes = None
    suma, tope = 0.0, 1e-6
    with wave.open(str(salida), "wb") as f:
        f.setnchannels(2), f.setsampwidth(2), f.setframerate(HZ)
        escritas = -relleno
        for i in range(0, total, BLOQUE):
            n = min(BLOQUE, total - i)
            ini = i * SALTO - relleno
            trozo = np.zeros(((n - 1) * SALTO + N, 2), np.float32)
            a, b = max(0, ini), min(len(x), ini + len(trozo))
            if b > a:
                trozo[a - ini:b - ini] = x[a:b]
            cuadros = np.lib.stride_tricks.sliding_window_view(trozo, N, axis=0)[::SALTO] * ventana
            esp = np.fft.rfft(cuadros * escala, axis=2).astype(np.complex64)
            izq, der = esp[:, 0], esp[:, 1]
            cruce = suavizar((izq * der.conj()).real, 5)
            potencia = suavizar(izq.real ** 2 + izq.imag ** 2 + der.real ** 2 + der.imag ** 2, 5)
            # Promedio en el tiempo, para que la voz no «burbujee»
            for k in range(n):
                if previo is not None:
                    cruce[k] = .55 * previo[0] + .45 * cruce[k]
                    potencia[k] = .55 * previo[1] + .45 * potencia[k]
                previo = cruce[k], potencia[k]
            centro = np.clip(2 * cruce / (potencia + 1e-12), 0, 1)  # 1: idéntico en ambos lados
            ganancia = np.clip(1 - centro ** 4, 0, 1) ** 1.5
            # Un golpe de batería es un salto brusco en muchas frecuencias a la vez: ese tramo se deja pasar
            nivel = np.log(potencia_media(izq, der, golpe) + 1e-9)
            salto = np.diff(nivel, axis=0, prepend=nivel[:1] if antes is None else antes)
            antes = nivel[-1:]
            fuerza = np.clip((np.median(salto, axis=1) - .7) / 1.6, 0, .55)[:, None]
            ganancia = np.maximum(ganancia, fuerza * (hz > 1200))
            ganancia = 1 - zona * (1 - ganancia)
            sale = np.fft.irfft(esp * ganancia[:, None, :], n=N, axis=2).astype(np.float32) * ventana
            mezcla = np.zeros(((n - 1) * SALTO + N, 2), np.float32)
            mezcla[:N] += cola
            for k in range(n):
                mezcla[k * SALTO:k * SALTO + N] += sale[k].T
            listo, cola = mezcla[:n * SALTO], np.zeros((N, 2), np.float32)
            resto = mezcla[n * SALTO:]
            cola[:len(resto)] = resto
            quita = max(0, -escritas)
            escritas += len(listo)
            listo = listo[quita:]
            sobra = max(0, escritas - len(x))
            if sobra:
                listo = listo[:max(0, len(listo) - sobra)]
            if len(listo):
                suma, tope = suma + float((listo ** 2).sum()), max(tope, float(np.abs(listo).max()))
            f.writeframes((np.clip(listo, -1, 1) * 32767).astype(np.int16).tobytes())
            if aviso:
                aviso(min(1, (i + n) / total))
    # Al sacar la voz queda más bajo: se sube hasta el volumen de antes, sin saturar
    antes_ = float(np.sqrt((muestra ** 2).mean())) / 32768
    sube = min(2.0, antes_ / max(1e-6, np.sqrt(suma / (2 * len(x)))), .98 / tope)
    if sube > 1.05:
        datos = np.memmap(str(salida), np.int16, "r+", offset=44)
        for i in range(0, len(datos), 1 << 20):
            datos[i:i + (1 << 20)] = np.clip(datos[i:i + (1 << 20)] * sube, -32767, 32767).astype(np.int16)
        datos.flush()
        del datos
    return estereo


def potencia_media(izq, der, banda):
    return np.abs(izq[:, banda]) + np.abs(der[:, banda])
