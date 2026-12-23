"""KaraSonic en el teléfono: el mismo motor del PC con otra forma de quitar la voz y de escuchar la letra.

Lo inicia la app de Android con KS_DATOS (carpeta de datos), KS_TOKEN (clave de la sesión) y KS_BIN (programas).
"""
import contextlib
import hashlib
import hmac
import heapq
import io
import json
import os
import re
import shutil
import signal
import sys
import threading
import time
import urllib.request
import uuid
import zipfile
from pathlib import Path

DATOS = Path(os.environ["KS_DATOS"])
TOKEN = os.environ["KS_TOKEN"]
AQUI = Path(__file__).parent
YTDLP = DATOS / "ytdlp"  # versión descargada después; si no hay, se usa la que trae la app


def usar_ytdlp():
    """Pone primero la versión más nueva de yt-dlp y olvida la que estaba cargada."""
    sys.path[:] = [p for p in sys.path if not p.startswith(str(YTDLP))]
    try:
        actual = YTDLP / (YTDLP / "actual").read_text().strip()
        if (actual / "yt_dlp" / "version.py").exists():
            sys.path.insert(0, str(actual))
    except OSError:
        pass
    for m in [m for m in sys.modules if m.split(".")[0] in ("yt_dlp", "yt_dlp_ejs")]:
        del sys.modules[m]


usar_ytdlp()

from flask import jsonify, request, send_file  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

import app as base  # noqa: E402
import letras  # noqa: E402
import modelos  # noqa: E402
import motor  # noqa: E402

app, estados = base.app, base.estados
base.TRABAJOS = TRABAJOS = DATOS / "trabajos"
IMPORTAR = DATOS / "importar"
YOUTUBE = r"https://(www\.|m\.|music\.)?(youtube\.com|youtu\.be)/"
uso_yt, usando_yt = threading.Condition(), [0]


@contextlib.contextmanager
def con_ytdlp():
    """Mientras alguien usa yt-dlp no se cambia de versión."""
    with uso_yt:
        usando_yt[0] += 1
    try:
        yield
    finally:
        with uso_yt:
            usando_yt[0] -= 1
            uso_yt.notify_all()


motor.PRESET = "superfast"
motor.PASOS.update({1: (0, 6), 2: (6, 8), 3: (8, 92), 4: (92, 98), 5: (98, 100)})
motor.ORIGENES["whisper"] = "Letra escuchada de la canción: revísala bien"
motor.ORIGENES["nada"] = "No encontré la letra: pégala tú"
motor.OPCIONES_YT.update({
    # H.264 y AAC se leen más rápido y no hay que convertirlos
    "format": "bv*[height<=720][vcodec^=avc1]+ba[ext=m4a]/bv*[height<=720]+ba/b[height<=720]",
    "js_runtimes": {"quickjs": {"path": str(Path(os.environ.get("KS_BIN", "/usr/bin")) / "qjs")}},
    "cachedir": str(DATOS / "cache"),
    "noprogress": True,
    "retries": 10,
    "fragment_retries": 10,
})


class Turno:
    """Una tarea pesada a la vez. Crear un video pasa antes que las canciones que esperan."""

    def __init__(self):
        self.cambio, self.espera, self.n, self.ocupado = threading.Condition(), [], 0, False

    def __enter__(self):
        with self.cambio:
            self.n += 1
            mio = (getattr(motor.control, "prioridad", 1), self.n)
            heapq.heappush(self.espera, mio)
            try:
                while self.ocupado or self.espera[0] != mio:
                    self.cambio.wait(0.5)
                    motor.revisar()  # se puede cancelar mientras espera
            except BaseException:
                self.espera.remove(mio)
                heapq.heapify(self.espera)
                self.cambio.notify_all()
                raise
            heapq.heappop(self.espera)
            self.ocupado = True

    def __exit__(self, *_):
        with self.cambio:
            self.ocupado = False
            self.cambio.notify_all()


base.turno = Turno()


# ---------- Preparar una canción ----------

def leer(ruta):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def escribir(ruta, datos):
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    os.replace(temporal, ruta)


def automaticos(datos):
    """(letra, palabras con su tiempo) de los subtítulos automáticos de YouTube."""
    url = motor.pista_youtube(datos, True)
    if not url:
        return None, []
    try:
        pedido = urllib.request.Request(url, headers=datos.get("http_headers") or {})
        with urllib.request.urlopen(pedido, timeout=20) as r:
            j = json.load(r)
    except Exception as e:  # sin ellos la canción se prepara igual
        print("Subtítulos automáticos no disponibles:", e)
        return None, []
    palabras = []
    for e in j.get("events", []):
        for s in e.get("segs") or []:
            t = (e.get("tStartMs", 0) + s.get("tOffsetMs", 0)) / 1000
            for p in re.sub(r"\[[^\]]*\]|[♪♫]|>>", " ", s.get("utf8", "")).split():
                palabras.append([t, t + 0.6, p])
    palabras.sort(key=lambda p: p[0])
    for p, sig in zip(palabras, palabras[1:]):
        p[1] = max(p[0] + 0.05, min(p[1], sig[0]))
    return letras.desde_youtube(j) or None, palabras


def bajar_cancion(origen, carpeta, aviso, es_archivo):
    """Deja original.mp4 y bajado.json; si ya están, no repite la descarga."""
    listo = leer(carpeta / "bajado.json")
    if listo:
        return listo
    if es_archivo:
        motor.etapa(aviso, 1, "Leyendo el archivo")
        titulo, duracion, hay_video = motor.importar(origen, carpeta, aviso)
        listo = {"titulo": titulo, "duracion": duracion, "hay_video": hay_video, "fuentes": {}, "palabras": []}
    else:
        motor.etapa(aviso, 1, "Descargando el video")
        with con_ytdlp():
            titulo, duracion, datos = motor.descargar(origen, carpeta, aviso)
        auto, palabras = automaticos(datos)
        listo = {"titulo": titulo, "duracion": duracion, "hay_video": True, "palabras": palabras,
                 "fuentes": {"canal": motor.subtitulos(datos, False), "auto": auto}}
    escribir(carpeta / "bajado.json", listo)
    if es_archivo and Path(origen).parent == IMPORTAR:
        Path(origen).unlink(missing_ok=True)
    return listo


def medidor(aviso, paso, nombre):
    primero = []

    def leer_linea(linea):
        m = re.match(r"(\d+)%\|", linea)
        if m:
            motor.etapa(aviso, paso, nombre + motor.restante(primero, int(m[1]), time.monotonic()), int(m[1]))
        elif linea.strip():
            print(linea.rstrip(), flush=True)
    return leer_linea


def separar(carpeta, duracion, aviso):
    if (carpeta / "pista.wav").exists():
        return
    motor.etapa(aviso, 2, "Extrayendo el audio")
    if not (carpeta / "separando.json").exists():
        motor.seguir(["ffmpeg", "-y", "-v", "error", "-nostats", "-progress", "pipe:1", "-i", "original.mp4", "-vn",
                      "-ac", "2", "-ar", "44100", "audio.wav"], carpeta,
                     motor.avance_ffmpeg(duracion, lambda p: motor.etapa(aviso, 2, "Extrayendo el audio", p)))
    modelos.preparar_voz(lambda p: motor.etapa(aviso, 3, "Descargando el modelo (solo esta vez)", p), motor.revisar)
    motor.etapa(aviso, 3, "Quitando la voz")
    try:
        motor.seguir([sys.executable, AQUI / "separar.py", modelos.voz()], carpeta, medidor(aviso, 3, "Quitando la voz"))
    except RuntimeError as e:
        motor.revisar()
        print(e, flush=True)
        ultima = [x for x in str(e).splitlines() if x.strip()][-1]
        raise RuntimeError("El teléfono detuvo el proceso que quita la voz, casi siempre por falta de memoria. "
                           "Cierra otras apps y pulsa Reintentar: sigue donde quedó.\n\nDetalle: " + ultima) from None
    (carpeta / "audio.wav").unlink(missing_ok=True)


def escuchar(carpeta, aviso, palabras):
    """[(inicio, fin, palabra)] con el modelo si está instalado, o con los subtítulos automáticos."""
    oidas = leer(carpeta / "oidas.json")
    if oidas is None and modelos.letra().exists():
        motor.etapa(aviso, 4, "Escuchando la letra")
        try:
            motor.seguir([sys.executable, AQUI / "oir.py", modelos.letra()], carpeta,
                         medidor(aviso, 4, "Escuchando la letra"))
            oidas = leer(carpeta / "oidas.json")
        except RuntimeError as e:  # se sigue con lo que haya
            motor.revisar()
            print("No se pudo escuchar la letra:", e, flush=True)
    if oidas is None:
        oidas = palabras
        escribir(carpeta / "oidas.json", oidas)
        return oidas, False
    return oidas, True


def preparar(origen, carpeta, aviso, es_archivo=False):
    bajado = bajar_cancion(origen, carpeta, aviso, es_archivo)
    titulo, duracion = bajado["titulo"], bajado["duracion"]
    pendiente = leer(carpeta / "pendiente.json") or {}
    escribir(carpeta / "pendiente.json", {**pendiente, "titulo": titulo})
    estados[carpeta.name]["titulo"] = titulo
    separar(carpeta, duracion, aviso)
    oidas, con_modelo = escuchar(carpeta, aviso, bajado["palabras"])
    motor.etapa(aviso, 5, "Buscando la letra")
    fuentes = {**bajado["fuentes"], "lrclib": motor.de_lrclib(titulo, duracion, oidas),
               "whisper": letras.desde_whisper(oidas) if con_modelo else None}
    fuentes = {k: v for k, v in fuentes.items() if v}
    # Una letra ajena solo manda si coincide con lo que de verdad se canta
    sirve = [f for f in ("canal", "lrclib") if f in fuentes
             and (len(oidas) < 10 or letras.coincidencia(fuentes[f], oidas) >= 0.2)]
    elegida = next((f for f in sirve + ["whisper", "auto", "lrclib"] if f in fuentes), "nada")
    motor.revisar()
    info = motor.guardar_info(
        carpeta, titulo=titulo, letra=fuentes.get(elegida, ""), origen=motor.ORIGENES[elegida],
        letra_fuente=elegida if elegida != "nada" else "propia", fuentes=fuentes, hay_video=bajado["hay_video"],
        fuente=pendiente.get("fuente", ""), miniatura=pendiente.get("miniatura", ""), duracion=duracion, fecha=time.time())
    for resto in ("pendiente.json", "bajado.json"):
        (carpeta / resto).unlink(missing_ok=True)
    return info


# ---------- Cola: sobrevive aunque Android cierre la app ----------

def error_claro(e):
    e = re.sub(r"\x1b\[[0-9;]*m", "", e)
    if "not a bot" in e or "Sign in to confirm" in e and "age" not in e:
        return ("YouTube pidió comprobar que no eres un robot. Suele pasar al descargar mucho seguido: "
                "espera un rato o cambia entre Wi-Fi y datos móviles, y reintenta.")
    if "confirm your age" in e or "age-restricted" in e:
        return "Ese video tiene restricción de edad y no se puede descargar."
    if "Private video" in e:
        return "Ese video es privado."
    if "ideo unavailable" in e or "ideo is unavailable" in e or "not available" in e and "format" not in e:
        return "Ese video no está disponible (puede estar bloqueado en tu país)."
    if any(x in e for x in ("Failed to resolve", "getaddrinfo", "No address associated", "timed out", "Network is unreachable")):
        return "No hay conexión a internet. Reintenta cuando vuelva."
    if "HTTP Error 403" in e or "Requested format" in e or "nsig" in e or "n challenge" in e:
        return "YouTube cambió algo. En Ajustes, pulsa Actualizar YouTube y reintenta.\n\nDetalle: " + e[-300:]
    return re.sub(r"^ERROR: (\[[^\]]+\] \S+: )?", "", e)


def iniciar(job, pendiente):
    carpeta = TRABAJOS / job
    estados[job] = {"titulo": pendiente["titulo"], "miniatura": pendiente.get("miniatura", ""),
                    "preparando": True, "orden": pendiente["orden"]}

    def tarea():
        try:
            info = preparar(pendiente["fuente"], carpeta, base.aviso(job), pendiente["es_archivo"])
        except motor.Cancelado:
            raise
        except Exception as e:
            mensaje = error_claro(str(e) or type(e).__name__)
            print(f"Falló {job}: {e}", flush=True)
            escribir(carpeta / "pendiente.json", {**(leer(carpeta / "pendiente.json") or pendiente), "error": mensaje})
            raise RuntimeError(mensaje) from None
        estados[job]["preparando"] = False
        return info

    base.lanzar(job, tarea, lambda: quitar(job))


def quitar(job):
    shutil.rmtree(TRABAJOS / job, ignore_errors=True)
    estados.get(job, {}).update(preparando=False, borrado=True)


@app.post("/encolar")
def encolar():
    d = request.get_json()
    nuevos = []
    for v in d.get("videos", []):
        url = str(v.get("url", "")).strip()
        if not re.match(YOUTUBE, url):
            return jsonify(error="No es un enlace de YouTube: " + url[:80]), 400
        nuevos.append({"fuente": url, "es_archivo": False, "titulo": str(v.get("titulo") or url)[:200],
                       "miniatura": miniatura(url)})
    archivo = d.get("archivo")
    if archivo:
        ruta = IMPORTAR / os.path.basename(archivo)
        if not ruta.is_file():
            return jsonify(error="No encuentro ese archivo"), 400
        nuevos.append({"fuente": str(ruta), "es_archivo": True, "titulo": ruta.stem, "miniatura": ""})
    if not nuevos:
        return jsonify(error="Pega un enlace de YouTube"), 400
    jobs = []
    for i, p in enumerate(nuevos):
        job = uuid.uuid4().hex[:10]
        (TRABAJOS / job).mkdir(parents=True)
        p["orden"] = time.time() + i / 1000
        escribir(TRABAJOS / job / "pendiente.json", p)
        iniciar(job, p)
        jobs.append(job)
    return jsonify(jobs=jobs)


def miniatura(url):
    m = motor.ID_VIDEO.search(url)
    return f"https://i.ytimg.com/vi/{m[1]}/mqdefault.jpg" if m else ""


@app.post("/reintentar/<job>")
def reintentar(job):
    pendiente = leer(base.guardada(job) / "pendiente.json")
    if not pendiente:
        return jsonify(error="Esa canción ya no está pendiente"), 404
    if estados.get(job, {}).get("ocupado"):
        return jsonify(ok=True)
    pendiente.pop("error", None)
    escribir(TRABAJOS / job / "pendiente.json", pendiente)
    iniciar(job, pendiente)
    return jsonify(ok=True)


@app.get("/cola")
def cola():
    """Lo que se está preparando o falló, y los videos que se están creando."""
    filas = [{"job": j, "titulo": e.get("titulo", ""), "miniatura": e.get("miniatura", ""), "paso": e.get("paso", ""),
              "pct": e.get("pct") or 0, "ocupado": bool(e.get("ocupado")), "error": e.get("error"),
              "preparando": bool(e.get("preparando")), "orden": e.get("orden", 0)}
             for j, e in list(estados.items()) if not e.get("borrado") and (e.get("preparando") or e.get("ocupado"))]
    # lo que avanza va primero; lo demás, en el orden en que se agregó
    filas.sort(key=lambda f: (f["paso"] == "En espera" or not f["ocupado"], f["orden"]))
    return jsonify(cola=filas)


def reanudar():
    """Al abrir la app, sigue con lo que quedó a medias."""
    pendientes = []
    for c in TRABAJOS.glob("*"):
        p = leer(c / "pendiente.json")
        if p:
            pendientes.append((p["orden"], c.name, p))
        elif not (c / "info.json").exists():
            shutil.rmtree(c, ignore_errors=True)
    for _, job, p in sorted(pendientes, key=lambda x: x[0]):
        if p.get("error"):
            estados[job] = {"titulo": p["titulo"], "miniatura": p.get("miniatura", ""), "preparando": True,
                            "orden": p["orden"], "ocupado": False, "error": p["error"], "paso": "", "pct": 0}
        else:
            iniciar(job, p)


# ---------- YouTube ----------

def lista():
    url = str(request.get_json().get("url", "")).strip()
    if not re.match(YOUTUBE, url):
        return jsonify(error="Pega un enlace de YouTube que empiece con https://"), 400
    try:
        with con_ytdlp():
            videos = motor.leer_lista(url)
    except Exception as e:
        return jsonify(error=error_claro(str(e))), 400
    return jsonify(videos=[{**v, "miniatura": miniatura(v["url"])} for v in videos])


def version_ytdlp():
    # se lee del archivo: importar yt-dlp entero tarda varios segundos en un teléfono
    for p in sys.path:
        archivo = Path(p) / "yt_dlp" / "version.py"
        if archivo.is_file():
            return re.search(r"__version__ = '([^']+)'", archivo.read_text(encoding="utf-8"))[1]
    return "0"


def _rueda(nombre, version=None):
    """(versión, contenido) de un paquete puro de PyPI, comprobado con su huella."""
    url = f"https://pypi.org/pypi/{nombre}/{version + '/' if version else ''}json"
    with urllib.request.urlopen(url, timeout=20) as r:
        datos = json.load(r)
    archivo = next(a for a in datos["urls"] if a["filename"].endswith("-py3-none-any.whl"))
    with urllib.request.urlopen(archivo["url"], timeout=60) as r:
        contenido = r.read()
    if hashlib.sha256(contenido).hexdigest() != archivo["digests"]["sha256"]:
        raise RuntimeError("La actualización llegó dañada")
    return datos["info"], contenido


def _numeros(v):
    return [int(x) for x in re.findall(r"\d+", v)]


def actualizar_ytdlp():
    with urllib.request.urlopen("https://pypi.org/pypi/yt-dlp/json", timeout=20) as r:
        nueva = json.load(r)["info"]["version"]
    if _numeros(nueva) <= _numeros(version_ytdlp()):
        return version_ytdlp()
    info, rueda = _rueda("yt-dlp", nueva)
    # yt-dlp dice qué versión exacta necesita del componente que resuelve los desafíos de YouTube
    ejs = next((re.search(r"yt-dlp-ejs==([\w.]+)", d) for d in info["requires_dist"] or [] if "yt-dlp-ejs==" in d), None)
    destino, temporal = YTDLP / nueva, YTDLP / "nueva.tmp"
    shutil.rmtree(temporal, ignore_errors=True)
    for contenido in [rueda] + ([_rueda("yt-dlp-ejs", ejs[1])[1]] if ejs else []):
        with zipfile.ZipFile(io.BytesIO(contenido)) as z:
            z.extractall(temporal)
    with uso_yt:
        uso_yt.wait_for(lambda: not usando_yt[0])
        shutil.rmtree(destino, ignore_errors=True)
        os.replace(temporal, destino)
        (YTDLP / "actual").write_text(nueva)
        usar_ytdlp()
    for vieja in YTDLP.iterdir():
        if vieja.is_dir() and vieja != destino:
            shutil.rmtree(vieja, ignore_errors=True)
    return nueva


def actualizar_a_diario():
    """YouTube cambia seguido y una versión vieja de yt-dlp deja de descargar."""
    marca = DATOS / "revisado"
    try:
        if marca.exists() and time.time() - marca.stat().st_mtime < 86400:
            return
        print("yt-dlp", actualizar_ytdlp(), flush=True)
        marca.touch()
    except Exception as e:
        print("No pude actualizar yt-dlp:", e, flush=True)


@app.post("/actualizar")
def actualizar():
    try:
        return jsonify(version=actualizar_ytdlp())
    except Exception as e:
        return jsonify(error=error_claro(str(e))), 400


# ---------- Modelo que escucha la letra ----------

instalando = {"activo": False, "paso": "", "pct": 0, "error": None}
parar_instalacion = threading.Event()


@app.get("/ajustes")
def ajustes():
    usado = sum(f.stat().st_size for f in TRABAJOS.rglob("*") if f.is_file())
    return jsonify(ytdlp=version_ytdlp(), letra=modelos.letra().exists(), letra_mb=modelos.LETRA["largo"] // 1000000,
                   instalando=instalando, canciones_mb=usado // 1000000, libre_mb=shutil.disk_usage(DATOS).free // 1000000)


@app.post("/letra/instalar")
def instalar_letra():
    if instalando["activo"]:
        return jsonify(ok=True)
    parar_instalacion.clear()
    instalando.update(activo=True, paso="Descargando", pct=0, error=None)

    def tarea():
        motor.control.cancelar = parar_instalacion
        try:
            modelos.preparar_letra(lambda paso, pct: instalando.update(paso=paso, pct=pct), motor.revisar)
        except motor.Cancelado:
            pass
        except Exception as e:
            instalando["error"] = error_claro(str(e))
        instalando["activo"] = False

    threading.Thread(target=tarea, daemon=True).start()
    return jsonify(ok=True)


@app.post("/letra/quitar")
def quitar_letra():
    if instalando["activo"]:
        parar_instalacion.set()
    else:
        modelos.quitar_letra()
    return jsonify(ok=True)


@app.post("/escuchar/<job>")
def escuchar_de_nuevo(job):
    """Escucha una canción que se preparó antes de instalar el modelo."""
    carpeta = base.guardada(job)
    if not modelos.letra().exists():
        return jsonify(error="Primero instala el reconocimiento de letra en Ajustes"), 400

    def tarea():
        aviso = base.aviso(job)
        anterior = leer(carpeta / "oidas.json")
        (carpeta / "oidas.json").unlink()
        try:
            oidas, bien = escuchar(carpeta, lambda paso, pct=None: aviso(paso.replace("Paso 4 de 5 · ", ""), pct), anterior)
            if not bien:
                raise RuntimeError("No se pudo escuchar la letra. Cierra otras apps y reintenta.")
        finally:
            if not (carpeta / "oidas.json").exists():
                escribir(carpeta / "oidas.json", anterior)
        fuentes = {**motor.leer_info(carpeta).get("fuentes", {}), "whisper": letras.desde_whisper(oidas)}
        return motor.guardar_info(carpeta, fuentes=fuentes, letra=fuentes["whisper"], letra_fuente="whisper",
                                  origen=motor.ORIGENES["whisper"])

    base.lanzar(job, tarea, prioridad=0)
    return jsonify(ok=True)


# ---------- Rutas que cambian respecto al PC ----------

def biblioteca():
    filas = []
    for c in TRABAJOS.glob("*"):
        info = motor.leer_info(c)
        if info and not (c / "pendiente.json").exists():
            filas.append({"job": c.name, "titulo": info["titulo"], "fecha": info.get("fecha", 0),
                          "miniatura": info.get("miniatura", ""), "duracion": info.get("duracion", 0),
                          "video": (c / info.get("video", "karaoke.mp4")).exists()})
    return jsonify(canciones=sorted(filas, key=lambda f: -f["fecha"]))


def abrir(job):
    carpeta = base.guardada(job)
    if estados.get(job, {}).get("ocupado"):
        return jsonify(estados[job])
    info = motor.leer_info(carpeta)
    video = info.get("video", "karaoke.mp4")
    estados[job] = {"ocupado": False, "error": None, **info}
    return jsonify({**estados[job], "video": video if (carpeta / video).exists() else "",
                    "oidas": len(leer(carpeta / "oidas.json") or []), "tiene_modelo": modelos.letra().exists()})


@app.get("/original/<job>")
def original(job):
    return send_file(base.guardada(job) / "original.mp4", conditional=True)


@app.get("/archivo/<job>/<nombre>")
def archivo(job, nombre):
    if not re.fullmatch(r"[^/\\]+\.(mp4|mp3)", nombre) or not (base.guardada(job) / nombre).is_file():
        base.abort(404)
    return send_file(TRABAJOS / job / nombre, conditional=True)


@app.get("/actividad")
def actividad():
    """Para la notificación de Android."""
    activos = [e for e in list(estados.values()) if e.get("ocupado")]
    andando = next((e for e in activos if e.get("paso") != "En espera"), None)
    if andando is None and instalando["activo"]:
        andando = {"titulo": "Reconocimiento de letra", "paso": instalando["paso"], "pct": instalando["pct"]}
    return jsonify(ocupado=bool(activos) or instalando["activo"], faltan=len(activos),
                   titulo=(andando or {}).get("titulo", ""), paso=(andando or {}).get("paso", ""),
                   pct=(andando or {}).get("pct") or 0)


@app.get("/icono.png")
def icono():
    return send_file(AQUI / "icono.png", max_age=86400)


def pagina():
    r = send_file(AQUI / "pagina.html")
    if hmac.compare_digest(request.args.get("t", "").encode(), TOKEN.encode()):
        r.set_cookie("ks", TOKEN, httponly=True, samesite="Strict")
    r.headers["Cache-Control"] = "no-store"
    return r


def proteger():
    """Otras apps del teléfono también pueden llegar a 127.0.0.1: hace falta la clave de esta sesión."""
    # La cookie de una apertura anterior trae una clave vieja: no debe tapar a la nueva que viene en la dirección
    dadas = (request.args.get("t", ""), request.cookies.get("ks", ""))
    if not any(hmac.compare_digest(d.encode(), TOKEN.encode()) for d in dadas):
        base.abort(403)


app.before_request(proteger)
app.view_functions.update(inicio=pagina, lista=lista, biblioteca=biblioteca, abrir=abrir)
for sobra in ("preparar", "celular", "equipo"):  # rutas del PC que aquí no corresponden
    app.view_functions[sobra] = lambda **_: base.abort(404)


def vigilar_app():
    """Si Android cierra la app, su extremo de la tubería se corta y el motor termina con todos sus procesos."""
    try:
        while sys.stdin.buffer.read(1):
            pass
    finally:
        os.killpg(0, signal.SIGKILL)


def main():
    if os.getpgrp() != os.getpid():
        os.setpgid(0, 0)  # grupo propio, para poder cerrar todo lo que abra
    threading.Thread(target=vigilar_app, daemon=True).start()
    for c in (TRABAJOS, YTDLP):
        c.mkdir(parents=True, exist_ok=True)
    servidor = make_server("127.0.0.1", int(os.environ.get("KS_PUERTO", "0")), app, threaded=True)
    reanudar()
    threading.Thread(target=actualizar_a_diario, daemon=True).start()
    print(f"PUERTO {servidor.server_port}", flush=True)
    servidor.serve_forever()


if __name__ == "__main__":
    main()
