"""Escucha voz.wav y escribe oidas.json: [[inicio, fin, palabra]].

    python oir.py carpeta_del_modelo
"""
import array
import ctypes as c
import json
import os
import subprocess
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore", category=DeprecationWarning)
import audioop  # noqa: E402

import sherpa  # noqa: E402

HZ = 16000
VENTANA = HZ // 50       # 20 ms
CORTO, LARGO = 8, 18     # cada trozo se corta en el punto más callado entre estos segundos


def trozos(pcm):
    """[(inicio, fin)] en muestras, sin los tramos donde nadie canta."""
    n = len(pcm) // 2
    fuerza = [audioop.rms(pcm[i * 2:(i + VENTANA) * 2], 2) for i in range(0, max(1, n - VENTANA + 1), VENTANA)]
    umbral = max(120, sorted(fuerza)[int(len(fuerza) * 0.95)] * 0.08)
    salida, a, por_s = [], 0, HZ // VENTANA
    while a < len(fuerza):
        if fuerza[a] < umbral:  # salta el silencio, dejando un poco de aire
            a += 1
            continue
        a0 = max(salida[-1][1] if salida else 0, a - por_s // 4)
        z = min(len(fuerza), a0 + LARGO * por_s)
        if z < len(fuerza):
            medio = 5
            z = min(range(a0 + CORTO * por_s, z - medio), key=lambda i: sum(fuerza[i - medio:i + medio + 1]))
        salida.append((a0, z))
        a = z
    return [(a * VENTANA, min(n, z * VENTANA)) for a, z in salida]


def palabras(fragmentos, desde):
    """Une los fragmentos del modelo: los que empiezan con espacio abren palabra."""
    res = []
    for t, dura, texto in fragmentos:
        t += desde
        fin = t + (dura or 0.12)
        if texto[:1] in (" ", "▁") or not res:
            res.append([t, fin, texto.strip(" ▁")])
        else:
            res[-1][1], res[-1][2] = fin, res[-1][2] + texto
    return res


def main():
    pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", "voz.wav", "-ac", "1", "-ar", str(HZ), "-f", "s16le", "-"],
                         check=True, capture_output=True).stdout
    partes, oidas = trozos(pcm), []
    oidor = sherpa.Oidor(Path(sys.argv[1]), max(2, min(4, os.cpu_count() or 4)))
    for k, (a, z) in enumerate(partes):
        print(f"{100 * k // len(partes)}%|", flush=True)
        muestras = array.array("h", pcm[a * 2:z * 2])
        flotantes = (c.c_float * len(muestras))(*[m / 32768 for m in muestras])
        oidas += palabras(oidor.oir(flotantes, len(muestras)), a / HZ)
    oidas = [p for p in oidas if any(x.isalnum() for x in p[2])]
    for p, sig in zip(oidas, oidas[1:]):
        # el modelo marca cuándo empieza cada palabra; cantando, suele durar hasta la siguiente
        p[1] = max(p[1], min(sig[0], p[0] + 0.6))
    Path("oidas.tmp").write_text(json.dumps([[round(a, 2), round(b, 2), t] for a, b, t in oidas]), encoding="utf-8")
    os.replace("oidas.tmp", "oidas.json")
    print("100%|", flush=True)


if __name__ == "__main__":
    main()
