"""Pista sin voz por partes, con un modelo liviano: se puede cantar mientras el resto se va haciendo.

Usa UVR_MDXNET_KARA_2, de Ultimate Vocal Remover (licencia MIT), hecho para karaoke: saca la voz principal y
deja los coros. Corre en el procesador con onnxruntime, que ya viene con faster-whisper.
"""
import hashlib
import os
import subprocess
import threading
import time
import urllib.request
import wave
from pathlib import Path

import numpy as np

URL = "https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/UVR_MDXNET_KARA_2.onnx"
HUELLA = "bf32e15105a09c0f7dddd2b67346146334d6f3ecb399ed7638eba2ab07cbf5f4"
HZ, N, SALTO, CUADROS, BANDAS = 44100, 5120, 1024, 256, 2048
VOLUMEN = 1.065          # el modelo entrega un poco menos de lo que recibe
MARGEN = N // 2          # los bordes de cada parte se descartan, para que no se noten las uniones
ENTRA = SALTO * (CUADROS - 1)
PARTE = ENTRA - 2 * MARGEN
CABECERA = 44
VENTANA = np.hanning(N + 1)[:-1].astype(np.float32)

candado = threading.Lock()
sesion = None
actual = None            # solo se trabaja en una canción a la vez


def carpeta_modelos():
    casa = os.environ.get("TORCH_HOME")
    return (Path(casa).parent if casa else Path.home() / ".cache" / "karasonic") / "uvr"


def cargar():
    """Deja listo el modelo; la primera vez lo descarga (50 MB)."""
    global sesion
    with candado:
        if sesion:
            return sesion
        ruta = carpeta_modelos() / "UVR_MDXNET_KARA_2.onnx"
        if not ruta.is_file():
            ruta.parent.mkdir(parents=True, exist_ok=True)
            temporal = ruta.with_suffix(".tmp")
            suma = hashlib.sha256()
            with urllib.request.urlopen(URL, timeout=30) as r, open(temporal, "wb") as f:
                while trozo := r.read(1 << 18):
                    suma.update(trozo)
                    f.write(trozo)
            if suma.hexdigest() != HUELLA:
                temporal.unlink()
                raise RuntimeError("La descarga del modelo llegó incompleta. Intenta de nuevo.")
            os.replace(temporal, ruta)
        import onnxruntime
        o = onnxruntime.SessionOptions()
        o.add_session_config_entry("session.intra_op.allow_spinning", "0")  # deja aire para el video
        sesion = onnxruntime.InferenceSession(str(ruta), o, providers=["CPUExecutionProvider"])
        return sesion


def quitar_voz(red, x):
    """x: 2 × ENTRA muestras. Devuelve lo mismo sin la voz principal (los bordes no sirven)."""
    p = np.pad(x, ((0, 0), (MARGEN, MARGEN)), mode="reflect")
    cuadros = np.lib.stride_tricks.sliding_window_view(p, N, axis=1)[:, ::SALTO] * VENTANA
    esp = np.fft.rfft(cuadros, axis=2)[:, :, :BANDAS]
    entra = np.zeros((1, 4, BANDAS, CUADROS), np.float32)
    for c in (0, 1):
        entra[0, 2 * c], entra[0, 2 * c + 1] = esp[c].real.T, esp[c].imag.T
    entra[:, :, :3] = 0
    sale = red.run(None, {red.get_inputs()[0].name: entra})[0][0]
    esp = np.zeros((2, CUADROS, N // 2 + 1), np.complex64)
    for c in (0, 1):
        esp[c, :, :BANDAS] = (sale[2 * c] + 1j * sale[2 * c + 1]).T
    trozos = np.fft.irfft(esp, n=N, axis=2).astype(np.float32) * VENTANA
    y, peso = np.zeros((2, ENTRA + N), np.float32), np.zeros(ENTRA + N, np.float32)
    for k in range(CUADROS):
        y[:, k * SALTO:k * SALTO + N] += trozos[:, k]
        peso[k * SALTO:k * SALTO + N] += VENTANA ** 2
    return (y / np.maximum(peso, 1e-6))[:, MARGEN:MARGEN + ENTRA] * VOLUMEN


class Trabajo:
    """Va llenando un WAV del tamaño final. Empieza por donde se está escuchando."""

    def __init__(self, job, entrada, salida, oculta):
        self.job, self.salida, self.parcial = job, Path(salida), Path(salida).with_suffix(".parcial")
        self.cambio, self.error, self.parar, self.desde = threading.Condition(), "", False, 0
        self.tiempo = self.sonido = 0.0
        r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(entrada), "-vn", "-ac", "2", "-ar", str(HZ), "-f", "s16le", "-"],
                           capture_output=True, **(oculta or {}))
        self.x = np.frombuffer(r.stdout[:len(r.stdout) // 4 * 4], np.int16).reshape(-1, 2)
        if r.returncode or not len(self.x):
            raise RuntimeError("No pude leer el audio: " + r.stderr.decode(errors="replace")[-300:])
        self.listas = [False] * -(-len(self.x) // PARTE)
        with wave.open(str(self.parcial), "wb") as f:
            f.setnchannels(2), f.setsampwidth(2), f.setframerate(HZ)
            f.writeframes(bytes(len(self.x) * 4))
        self.bytes = CABECERA + len(self.x) * 4
        threading.Thread(target=self.correr, daemon=True).start()

    def correr(self):
        try:
            red = cargar()
            with open(self.parcial, "r+b") as f:
                while not self.parar and not all(self.listas):
                    n = len(self.listas)
                    k = next(i % n for i in range(self.desde, self.desde + n) if not self.listas[i % n])
                    t = time.monotonic()
                    x = np.zeros((2, ENTRA), np.float32)
                    a = k * PARTE - MARGEN
                    trozo = self.x[max(0, a):a + ENTRA].T / np.float32(32768)
                    x[:, max(0, -a):max(0, -a) + trozo.shape[1]] = trozo
                    y = quitar_voz(red, x)[:, MARGEN:MARGEN + PARTE][:, :len(self.x) - k * PARTE]
                    f.seek(CABECERA + k * PARTE * 4)
                    f.write((np.clip(y.T, -1, 1) * 32767).astype("<i2").tobytes())
                    f.flush()
                    self.tiempo += time.monotonic() - t
                    self.sonido += y.shape[1] / HZ
                    with self.cambio:
                        self.listas[k] = True
                        self.cambio.notify_all()
            self.x = None
        except Exception as e:
            self.error = str(e) or type(e).__name__
            print("Pista rápida:", self.error, flush=True)
        with self.cambio:
            self.cambio.notify_all()

    def esperar(self, k):
        """Hasta que esa parte esté lista. False si ya no va a estarlo."""
        with self.cambio:
            while not self.listas[k] and not self.parar and not self.error:
                self.cambio.wait(1)
        return self.listas[k]

    def leer(self, ini, fin):
        """Los bytes pedidos por el reproductor, a medida que existen."""
        self.desde = min(len(self.listas) - 1, max(0, ini - CABECERA) // 4 // PARTE)
        with open(self.parcial, "rb") as f:
            while ini < fin:
                k = max(0, ini - CABECERA) // 4 // PARTE
                if not self.esperar(min(k, len(self.listas) - 1)):
                    return
                f.seek(ini)
                trozo = f.read(min(1 << 16, fin - ini, CABECERA + (k + 1) * PARTE * 4 - ini))
                if not trozo:
                    return
                ini += len(trozo)
                yield trozo

    def estado(self):
        return {"pct": round(100 * sum(self.listas) / len(self.listas)), "error": self.error,
                "veces": round(self.sonido / self.tiempo, 1) if self.tiempo else 0}


def abrir(job, entrada, salida, oculta=None):
    """El trabajo de esa canción: el que ya está en marcha o uno nuevo."""
    global actual
    if actual and actual.job == job and not actual.error and actual.parcial.is_file():
        return actual
    cerrar()
    actual = Trabajo(job, entrada, salida, oculta)
    return actual


def cerrar():
    global actual
    if actual:
        actual.parar = True
    actual = None
