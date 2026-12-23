"""La sala de karaoke: cola para cantar, pantalla del PC y preparación de varias canciones."""
import itertools
import os
import shutil
import subprocess
import threading
import time
import webbrowser
from pathlib import Path

PERFIL = Path(__file__).parent / "pantalla"  # perfil aparte, para que el navegador acepte partir solo


def abrir_pantalla(url):
    """Ventana a pantalla completa con Edge (viene con Windows) o Chrome."""
    rutas = [Path(os.environ.get(v, "")) / r for r in (r"Microsoft\Edge\Application\msedge.exe",
                                                       r"Google\Chrome\Application\chrome.exe")
             for v in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA") if os.environ.get(v)]
    exe = next((str(r) for r in rutas if r.is_file()), None) or shutil.which("msedge") or shutil.which("chrome")
    if not exe:
        webbrowser.open(url)  # la página pide un clic para partir
        return
    subprocess.Popen([exe, f"--app={url}", "--start-fullscreen", "--autoplay-policy=no-user-gesture-required",
                      f"--user-data-dir={PERFIL}", "--no-first-run", "--no-default-browser-check"])


class Sala:
    """Qué suena en la pantalla del PC y qué viene después."""

    def __init__(self, url_pantalla):
        self.url = url_pantalla
        self.candado = threading.Lock()
        self.numero = itertools.count(1)
        self.cola, self.actual = [], None
        self.vez = 0  # cambia cada vez que la pantalla debe partir una canción desde el principio
        self.pausado, self.volumen = False, 100
        self.pos = self.dur = 0.0
        self.visto = self.abierta = -1e9

    def _partir(self, item):
        self.actual, self.pausado, self.pos, self.dur = item, False, 0.0, 0.0
        self.vez += 1

    def _siguiente(self):
        self._partir(self.cola.pop(0) if self.cola else None)

    def _asegurar_pantalla(self):
        ahora = time.monotonic()
        if ahora - self.visto > 4 and ahora - self.abierta > 15:
            self.abierta = ahora
            abrir_pantalla(self.url)

    def sumar(self, job, titulo, ya=False):
        with self.candado:
            item = {"id": next(self.numero), "job": job, "titulo": titulo}
            if ya or not self.actual:
                self._partir(item)
            elif len(self.cola) < 100:
                self.cola.append(item)
            self._asegurar_pantalla()

    def orden(self, que, valor=None):
        with self.candado:
            if que == "pausa":
                self.pausado = not self.pausado
            elif que == "siguiente":
                self._siguiente()
                if self.actual:
                    self._asegurar_pantalla()
            elif que == "reiniciar" and self.actual:
                self._partir(self.actual)
            elif que == "parar":
                self.cola.clear()
                self._partir(None)
            elif que == "volumen":
                self.volumen = max(0, min(100, int(valor)))
            elif que in ("quitar", "subir"):
                i = next((i for i, x in enumerate(self.cola) if x["id"] == valor), None)
                if i is not None:
                    item = self.cola.pop(i)
                    if que == "subir":
                        self.cola.insert(max(0, i - 1), item)
            elif que == "cerrada":  # se cerró la ventana de la pantalla: la próxima canción la vuelve a abrir
                self._partir(None)
                self.visto = self.abierta = -1e9
            elif que == "abrir":
                self.abierta = -1e9
                self._asegurar_pantalla()

    def latido(self, vez, pos, dur, terminado):
        """La pantalla cuenta por dónde va y recibe lo que debe hacer."""
        with self.candado:
            self.visto = time.monotonic()
            if vez == self.vez:
                self.pos, self.dur = pos, dur
                if terminado and self.actual:
                    self._siguiente()
            return self._estado()

    def estado(self):
        with self.candado:
            return self._estado()

    def _estado(self):
        return {"vez": self.vez, "actual": self.actual, "cola": list(self.cola), "pausado": self.pausado,
                "volumen": self.volumen, "pos": self.pos, "dur": self.dur,
                "pantalla": time.monotonic() - self.visto < 4}


class Encargos:
    """Prepara varias canciones de una lista, en orden, y les crea el video."""

    def __init__(self, nucleo, sala):
        self.nucleo, self.sala = nucleo, sala
        self.candado = threading.Lock()
        self.lista, self.numero, self.trabajando = [], itertools.count(1), False

    def agregar(self, videos, estilo, a_la_cola):
        with self.candado:
            for v in videos:
                self.lista.append({"id": next(self.numero), "url": v["url"], "titulo": v["titulo"], "estado": "espera",
                                   "job": None, "error": None, "estilo": estilo, "cola": a_la_cola})
            if not self.trabajando:
                self.trabajando = True
                threading.Thread(target=self._trabajar, daemon=True).start()

    def quitar(self, numero):
        """Cancela uno; sin número, cancela todo y limpia la lista."""
        with self.candado:
            for e in self.lista:
                if numero in (None, e["id"]):
                    if e["estado"] == "haciendo" and e["job"] in self.nucleo.cancelaciones:
                        self.nucleo.cancelaciones[e["job"]].set()
                    e["estado"] = "quitado"
            self.lista = [e for e in self.lista if e["estado"] != "quitado"]

    def resumen(self):
        with self.candado:
            res = []
            for e in self.lista:
                r = {k: e[k] for k in ("id", "titulo", "estado", "error", "job")}
                if e["estado"] == "haciendo" and e["job"]:
                    r["paso"] = self.nucleo.estados[e["job"]].get("paso")
                    r["pct"] = self.nucleo.estados[e["job"]].get("pct")
                res.append(r)
            return res

    def _esperar(self, job):
        while self.nucleo.estados[job].get("ocupado"):
            time.sleep(0.5)
        if self.nucleo.estados[job].get("error"):
            raise RuntimeError(self.nucleo.estados[job]["error"])

    def _trabajar(self):
        while True:
            with self.candado:
                e = next((x for x in self.lista if x["estado"] == "espera"), None)
                if not e:
                    self.trabajando = False
                    return
                e["estado"] = "haciendo"
            try:
                e["job"] = self.nucleo.nuevo(e["url"], False)
                if e["estado"] == "quitado":  # se canceló justo al empezar
                    self.nucleo.cancelaciones[e["job"]].set()
                self._esperar(e["job"])
                if e["estado"] == "quitado":
                    continue
                info = self.nucleo.motor.leer_info(self.nucleo.TRABAJOS / e["job"])
                self.nucleo.armado(e["job"], {**e["estilo"], "letra": info["letra"]})
                self._esperar(e["job"])
                if e["estado"] == "quitado":
                    continue
                e["titulo"], e["estado"] = info["titulo"], "listo"
                if e["cola"]:
                    self.sala.sumar(e["job"], info["titulo"])
            except Exception as x:
                if e["estado"] != "quitado":
                    e["estado"], e["error"] = "error", str(x)
