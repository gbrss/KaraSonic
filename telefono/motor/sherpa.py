"""Lo justo de la API en C de sherpa-onnx 2.0.3, sin NumPy ni compilador.

Las posiciones de los campos salen de offsetof() sobre su c-api.h; en 64 bits son iguales en ARM y x86.
Si se cambia la versión de la biblioteca hay que volver a calcularlas.
"""
import ctypes as c
import os
import tempfile

lib = c.CDLL(os.environ.get("KS_SHERPA", "libsherpa-onnx-c-api.so"))
FLOTANTES = c.POINTER(c.c_float)


class Pista(c.Structure):
    _fields_ = [("samples", c.POINTER(FLOTANTES)), ("canales", c.c_int32), ("n", c.c_int32)]


class Separado(c.Structure):
    _fields_ = [("pistas", c.POINTER(Pista)), ("cuantas", c.c_int32), ("hz", c.c_int32)]


def _fn(nombre, devuelve, *args):
    f = getattr(lib, "SherpaOnnx" + nombre)
    f.restype, f.argtypes = devuelve, args
    return f


_crear_sep = _fn("CreateOfflineSourceSeparation", c.c_void_p, c.c_void_p)
_cerrar_sep = _fn("DestroyOfflineSourceSeparation", None, c.c_void_p)
_procesar = _fn("OfflineSourceSeparationProcess", c.POINTER(Separado), c.c_void_p, c.POINTER(FLOTANTES),
                c.c_int32, c.c_int32, c.c_int32)
_soltar_sep = _fn("DestroySourceSeparationOutput", None, c.POINTER(Separado))
_crear_rec = _fn("CreateOfflineRecognizer", c.c_void_p, c.c_void_p)
_crear_flujo = _fn("CreateOfflineStream", c.c_void_p, c.c_void_p)
_cerrar_flujo = _fn("DestroyOfflineStream", None, c.c_void_p)
_dar_audio = _fn("AcceptWaveformOffline", None, c.c_void_p, c.c_int32, FLOTANTES, c.c_int32)
_decodificar = _fn("DecodeOfflineStream", None, c.c_void_p, c.c_void_p)
_resultado = _fn("GetOfflineStreamResult", c.c_void_p, c.c_void_p)
_soltar_res = _fn("DestroyOfflineRecognizerResult", None, c.c_void_p)


def _procesador():
    """Sin estas dos opciones, la biblioteca reserva el doble de memoria desde el segundo bloque."""
    ruta = os.path.join(tempfile.gettempdir(), "sherpa.conf")
    with open(ruta, "w") as f:
        f.write("EnableMemPattern=0\nEnableCpuMemArena=0\n")
    return "cpu:" + ruta


class _Config:
    """Bloque de memoria en cero donde se escriben solo los campos que se usan."""

    def __init__(self, largo):
        self.memoria, self.textos = c.create_string_buffer(largo), []

    def entero(self, pos, valor):
        c.c_int32.from_buffer(self.memoria, pos).value = valor

    def texto(self, pos, valor):
        t = c.create_string_buffer(str(valor).encode())
        self.textos.append(t)  # que no se libere mientras se usa
        c.c_void_p.from_buffer(self.memoria, pos).value = c.addressof(t)


class Separador:
    def __init__(self, modelo, hilos):
        cfg = _Config(40)
        cfg.texto(16, modelo)
        cfg.entero(24, hilos)
        cfg.texto(32, _procesador())
        self.h = _crear_sep(cfg.memoria)
        if not self.h:
            raise RuntimeError("No se pudo cargar el modelo que quita la voz")

    def separar(self, izq, der, n):
        """Recibe dos canales a 44100 Hz; devuelve [voz izq, voz der, pista izq, pista der] en bytes."""
        canales = (FLOTANTES * 2)(c.cast(izq, FLOTANTES), c.cast(der, FLOTANTES))
        r = _procesar(self.h, canales, 2, n, 44100)
        if not r:
            raise RuntimeError("El modelo no devolvió audio")
        try:
            return [c.string_at(r.contents.pistas[p].samples[k], r.contents.pistas[p].n * 4)
                    for p in (0, 1) for k in (0, 1)]
        finally:
            _soltar_sep(r)

    def cerrar(self):
        _cerrar_sep(self.h)


class Oidor:
    """Reconocimiento de voz con el tiempo de cada fragmento."""

    def __init__(self, carpeta, hilos):
        cfg = _Config(624)
        cfg.entero(0, 16000)
        cfg.entero(4, 80)
        for pos, nombre in ((8, "encoder.int8.onnx"), (16, "decoder.int8.onnx"), (24, "joiner.int8.onnx"),
                            (104, "tokens.txt")):
            cfg.texto(pos, carpeta / nombre)
        cfg.entero(112, hilos)
        cfg.texto(120, _procesador())
        cfg.texto(128, "nemo_transducer")
        cfg.texto(528, "greedy_search")
        cfg.entero(536, 4)
        self.h = _crear_rec(cfg.memoria)
        if not self.h:
            raise RuntimeError("No se pudo cargar el modelo que escucha la letra")

    def oir(self, muestras, n):
        """[(segundo, duración o 0, fragmento)]"""
        flujo = _crear_flujo(self.h)
        try:
            _dar_audio(flujo, 16000, muestras, n)
            _decodificar(self.h, flujo)
            r = _resultado(flujo)
            if not r:
                return []
            try:
                cuantos = c.c_int32.from_address(r + 16).value
                tiempos = FLOTANTES.from_address(r + 8)
                textos = c.POINTER(c.c_char_p).from_address(r + 32)
                duran = FLOTANTES.from_address(r + 72)
                if not tiempos:
                    return []
                return [(tiempos[i], duran[i] if duran else 0.0, textos[i].decode("utf-8", "replace"))
                        for i in range(cuantos)]
            finally:
                _soltar_res(r)
        finally:
            _cerrar_flujo(flujo)
