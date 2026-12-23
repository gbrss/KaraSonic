"""Modelos que se descargan una sola vez. Se comprueban con su huella y la descarga se puede reanudar."""
import hashlib
import os
import shutil
import tarfile
import urllib.error
import urllib.request
from pathlib import Path

BASE = "https://github.com/k2-fsa/sherpa-onnx/releases/download/"
VOZ = {"url": BASE + "source-separation-models/UVR-MDX-NET-Voc_FT.onnx", "largo": 66762795,
       "sha": "e411182ce2c53541fefdcc99a8f46f2fe03978eb22038b9497c1d9d95a00fad4"}
LETRA = {"url": BASE + "asr-models/sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8.tar.bz2", "largo": 488251891,
         "sha": "a2bc508667e1016024d4a335627c1f3d866a0b9e70a2279fed299b18e756e3d1"}
ARCHIVOS_LETRA = ("encoder.int8.onnx", "decoder.int8.onnx", "joiner.int8.onnx", "tokens.txt")

CARPETA = Path(os.environ.get("KS_DATOS", ".")) / "modelos"


def voz():
    return CARPETA / "voz.onnx"


def letra():
    return CARPETA / "letra"


def _huella(ruta):
    with open(ruta, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def bajar(modelo, destino, avance, revisar):
    """Descarga a destino, siguiendo donde quedó si se cortó antes."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    parte = destino.with_name(destino.name + ".parte")
    van = parte.stat().st_size if parte.exists() else 0
    if van > modelo["largo"]:
        parte.unlink()
        van = 0
    if shutil.disk_usage(destino.parent).free < (modelo["largo"] - van) * 1.1:
        raise RuntimeError("No hay espacio suficiente en el teléfono para descargar el modelo")
    if van < modelo["largo"]:
        pedido = urllib.request.Request(modelo["url"], headers={"Range": f"bytes={van}-"} if van else {})
        try:
            with urllib.request.urlopen(pedido, timeout=30) as r:
                if van and r.status != 206:
                    van = 0
                with open(parte, "ab" if van else "wb") as f:
                    while trozo := r.read(1 << 18):
                        revisar()
                        f.write(trozo)
                        van += len(trozo)
                        avance(100 * van // modelo["largo"])
        except OSError as e:
            raise RuntimeError(f"Se cortó la descarga del modelo. Revisa tu conexión y reintenta: seguirá donde quedó.\n({e})") from None
    if van != modelo["largo"]:
        raise RuntimeError("Se cortó la descarga del modelo. Reintenta: seguirá donde quedó.")
    if _huella(parte) != modelo["sha"]:
        parte.unlink()
        raise RuntimeError("El modelo descargado llegó dañado. Vuelve a intentarlo.")
    os.replace(parte, destino)


def _acortar(datos):
    """Hace que el modelo trabaje con 128 cuadros en vez de 256: la mitad de memoria y casi igual calidad.

    La red es convolucional en el tiempo, así que basta con cambiar el largo que declara al final del archivo.
    """
    corte = len(datos) - 1024
    cola = datos[corte:]
    forma, dato = b"\x08\x80\x02", b"dim_t\x12\x03256"
    if cola.count(forma) != 2 or cola.count(dato) != 1:
        raise RuntimeError("El modelo no tiene el formato esperado")
    return datos[:corte] + cola.replace(forma, b"\x08\x80\x01").replace(dato, b"dim_t\x12\x03128")


def preparar_voz(avance, revisar):
    if voz().exists():
        return
    original = CARPETA / "voz_original.onnx"
    bajar(VOZ, original, avance, revisar)
    temporal = CARPETA / "voz.tmp"
    temporal.write_bytes(_acortar(original.read_bytes()))
    os.replace(temporal, voz())
    original.unlink()


def preparar_letra(avance, revisar):
    if letra().exists():
        return
    paquete = CARPETA / "letra.tar.bz2"
    bajar(LETRA, paquete, lambda p: avance("Descargando", p), revisar)
    temporal = CARPETA / "letra.tmp"
    shutil.rmtree(temporal, ignore_errors=True)
    temporal.mkdir()
    if shutil.disk_usage(CARPETA).free < 750_000_000:
        raise RuntimeError("Libera al menos 750 MB en el teléfono para instalar el modelo")
    faltan = set(ARCHIVOS_LETRA)
    with open(paquete, "rb") as crudo, tarfile.open(fileobj=crudo, mode="r|bz2") as tar:
        for m in tar:
            nombre = os.path.basename(m.name)
            if not m.isfile() or nombre not in faltan:
                continue
            with tar.extractfile(m) as origen, open(temporal / nombre, "wb") as f:
                while trozo := origen.read(1 << 20):
                    revisar()
                    f.write(trozo)
                    avance("Instalando", min(99, 100 * crudo.tell() // LETRA["largo"]))
            faltan.discard(nombre)
            if not faltan:
                break
    if faltan:
        raise RuntimeError("Al modelo le faltan archivos")
    os.replace(temporal, letra())
    paquete.unlink()


def quitar_letra():
    shutil.rmtree(letra(), ignore_errors=True)
    for resto in ("letra.tar.bz2", "letra.tar.bz2.parte"):
        (CARPETA / resto).unlink(missing_ok=True)
