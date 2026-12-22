"""Quita la voz de audio.wav y deja pista.wav y voz.wav. Se ejecuta en la carpeta de la canción.

    python separar.py modelo.onnx

Trabaja por bloques para no llenar la memoria, y si se corta sigue desde el último bloque.
"""
import ctypes as c
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import sherpa

# El modelo procesa 123904 muestras por pasada; una menos evita que agregue otra pasada vacía
BLOQUE = 123903
CONTEXTO = 11025  # audio de sobra a cada lado: el modelo falla un poco en los bordes
CRUCE = 1024      # muestras en que un bloque se funde con el siguiente
SALIDAS = ("voz_i", "voz_d", "pista_i", "pista_d")
ESTADO = Path("separando.json")


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-y", "-v", "error", *args], check=True)


def fundir(cola, nuevo):
    """Mezcla el final del bloque anterior con el comienzo del nuevo."""
    a, b = (c.c_float * CRUCE).from_buffer_copy(cola), (c.c_float * CRUCE).from_buffer_copy(nuevo[:CRUCE * 4])
    for i in range(CRUCE):
        p = (i + 0.5) / CRUCE
        a[i] = a[i] * (1 - p) + b[i] * p
    return bytes(a) + nuevo[CRUCE * 4:]


class Hilos:
    """Prueba con distintos hilos en los primeros bloques y se queda con lo más rápido en este teléfono."""

    def __init__(self, modelo):
        self.modelo, self.recuerdo = modelo, Path(modelo).with_name("hilos.json")
        n = os.cpu_count() or 4
        try:
            self.probar, self.mejor = [], json.loads(self.recuerdo.read_text())
        except (OSError, ValueError):
            self.probar, self.mejor = [h for h in (4, 2, 6) if h <= n] or [n], None
        self.tiempos, self.motor, self.actual = {}, None, None

    def separar(self, izq, der, n):
        hilos = self.probar[0] if self.probar else self.mejor
        if hilos != self.actual:
            if self.motor:
                self.motor.cerrar()  # antes de abrir otro: los dos juntos no caben en memoria
            self.motor, self.actual = sherpa.Separador(self.modelo, hilos), hilos
        inicio = time.monotonic()
        r = self.motor.separar(izq, der, n)
        if self.probar and n == BLOQUE:
            self.tiempos[self.probar.pop(0)] = time.monotonic() - inicio
            if not self.probar:
                self.mejor = min(self.tiempos, key=self.tiempos.get)
                self.recuerdo.write_text(json.dumps(self.mejor))
                print("Segundos por bloque según hilos:", self.tiempos, flush=True)
        return r


def main():
    if not ESTADO.exists():
        ffmpeg("-i", "audio.wav", "-filter_complex", "[0:a]aresample=44100,channelsplit=channel_layout=stereo[i][d]",
               "-map", "[i]", "-f", "f32le", "entra_i.f32", "-map", "[d]", "-f", "f32le", "entra_d.f32")
        for s in SALIDAS:
            open(s + ".f32", "wb").close()
        ESTADO.write_text("0")
    total = min(os.path.getsize("entra_i.f32"), os.path.getsize("entra_d.f32")) // 4
    if not total:
        raise RuntimeError("La canción no tiene audio")
    paso = BLOQUE - 2 * CONTEXTO
    bloques = max(1, -(-total // paso))
    hecho = int(ESTADO.read_text())
    motor, colas = Hilos(sys.argv[1]), None
    with open("entra_i.f32", "rb") as ei, open("entra_d.f32", "rb") as ed:
        salidas = [open(s + ".f32", "r+b") for s in SALIDAS]
        for f in salidas:
            f.truncate(min(total, hecho * paso) * 4)
            f.seek(0, 2)
        for b in range(hecho, bloques):
            print(f"{100 * b // bloques}%|", flush=True)
            desde, hasta = b * paso, min(total, (b + 1) * paso)
            # siempre el mismo largo, salvo en canciones muy cortas
            a = max(0, min(desde - CONTEXTO, total - BLOQUE))
            z = min(total, a + BLOQUE)
            izq, der = (c.c_float * (z - a))(), (c.c_float * (z - a))()
            for f, destino in ((ei, izq), (ed, der)):
                f.seek(a * 4)
                f.readinto(destino)
            partes = motor.separar(izq, der, z - a)
            nuevas = []
            for k, datos in enumerate(partes):
                trozo = datos[(desde - a) * 4:(hasta - a) * 4]
                if colas and len(colas[k]) == CRUCE * 4 and len(trozo) >= CRUCE * 4:
                    trozo = fundir(colas[k], trozo)
                salidas[k].write(trozo)
                salidas[k].flush()
                nuevas.append(datos[(hasta - a) * 4:(hasta - a + CRUCE) * 4])
            colas = nuevas
            ESTADO.write_text(str(b + 1))
        for f in salidas:
            f.close()
    print("100%|", flush=True)
    for nombre in ("voz", "pista"):
        ffmpeg("-f", "f32le", "-ar", "44100", "-ac", "1", "-i", f"{nombre}_i.f32",
               "-f", "f32le", "-ar", "44100", "-ac", "1", "-i", f"{nombre}_d.f32",
               "-filter_complex", "[0:a][1:a]join=inputs=2:channel_layout=stereo[a]", "-map", "[a]",
               "-c:a", "pcm_s16le", f"{nombre}.tmp.wav")
    os.replace("voz.tmp.wav", "voz.wav")
    os.replace("pista.tmp.wav", "pista.wav")  # la última: su presencia indica que todo terminó
    for s in ("entra_i", "entra_d", *SALIDAS):
        os.unlink(s + ".f32")
    ESTADO.unlink()


if __name__ == "__main__":
    main()
