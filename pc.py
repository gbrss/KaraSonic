"""KaraSonic para Windows: el motor de app.py con cola de canciones, letra en vivo y la pantalla para cantar.

Lo abre KaraSonic.exe, que muestra static/pc.html en su ventana. Para desarrollar: python pc.py
"""
import hashlib
import heapq
import importlib.metadata
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import uuid
import wave
import webbrowser
from pathlib import Path

from flask import abort, jsonify, request, send_file
from werkzeug.serving import make_server

import app as base
import comunidad
import letras
import motor
import movil
import sala

app, TRABAJOS, estados = base.app, base.TRABAJOS, base.estados
AQUI = Path(__file__).parent
DATOS = AQUI / "pc.json"
YOUTUBE = r"https://(www\.|m\.|music\.)?(youtube\.com|youtu\.be)/"
OCULTA = {"creationflags": subprocess.CREATE_NO_WINDOW} if os.name == "nt" else {}


def leer(ruta):
    try:
        return json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def escribir(ruta, datos):
    temporal = ruta.with_name(ruta.name + ".tmp")
    temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
    os.replace(temporal, ruta)


# ---------- Turnos ----------

class Fila:
    """Una tarea a la vez, en orden de llegada. Se puede cancelar mientras espera."""

    def __init__(self):
        self.cambio, self.espera, self.n, self.ocupado = threading.Condition(), [], 0, False

    def entrar(self):
        with self.cambio:
            self.n += 1
            mio = self.n
            heapq.heappush(self.espera, mio)
            try:
                while self.ocupado or self.espera[0] != mio:
                    self.cambio.wait(0.5)
                    motor.revisar()
            except BaseException:
                self.espera.remove(mio)
                heapq.heapify(self.espera)
                self.cambio.notify_all()
                raise
            heapq.heappop(self.espera)
            self.ocupado = True

    def salir(self):
        with self.cambio:
            self.ocupado = False
            self.cambio.notify_all()


class Turnos:
    """Preparar canciones usa la tarjeta gráfica y crear videos, el procesador: cada cosa tiene su fila,
    así se puede crear un video mientras otra canción se prepara."""

    def __init__(self):
        self.filas = {0: Fila(), 1: Fila()}

    def __enter__(self):
        self.filas[motor.control.prioridad].entrar()

    def __exit__(self, *_):
        self.filas[motor.control.prioridad].salir()


base.turno = Turnos()


# ---------- Avisos de Windows y que el PC no se duerma ----------

def avisar_windows(titulo, texto):
    print("@AVISO " + titulo + "|" + " ".join(texto.split()), flush=True)  # KaraSonic.exe muestra la notificación


armar_solo = motor.armar


def armar_avisando(carpeta, ajustes, aviso):
    try:
        nombre = armar_solo(carpeta, ajustes, aviso)
    except motor.Cancelado:
        raise
    except Exception:
        avisar_windows("No se pudo crear el video", motor.leer_info(carpeta).get("titulo", ""))
        raise
    if not ajustes.get("vista"):
        avisar_windows("Video listo", motor.leer_info(carpeta).get("titulo", ""))
        compartidor.terminada(carpeta.name)
    return nombre


motor.armar = armar_avisando


def sin_dormir():
    """Mientras haya algo en proceso, Windows no suspende el PC. La pantalla sí puede apagarse."""
    import ctypes
    antes = False
    while True:
        ocupado = any(e.get("ocupado") for e in list(estados.values()))
        if ocupado != antes:  # el pedido vale para este hilo hasta que él mismo lo quite
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if ocupado else 0x80000000)
            print("Suspensión " + ("bloqueada" if ocupado else "permitida"), flush=True)
            antes = ocupado
        time.sleep(3)


# ---------- Cola de canciones: sigue donde quedó si se cierra el programa ----------

def error_claro(e):
    e = re.sub(r"\x1b\[[0-9;]*m", "", e)
    if "not a bot" in e or "Sign in to confirm" in e and "age" not in e:
        return ("YouTube pidió comprobar que no eres un robot. Suele pasar al descargar mucho seguido: "
                "espera un rato y reintenta.")
    if "confirm your age" in e or "age-restricted" in e:
        return "Ese video tiene restricción de edad y no se puede descargar."
    if "Private video" in e:
        return "Ese video es privado."
    if "ideo unavailable" in e or "ideo is unavailable" in e or "not available" in e and "format" not in e:
        return "Ese video no está disponible (puede estar bloqueado en tu país)."
    if any(x in e for x in ("Failed to resolve", "getaddrinfo", "timed out", "Network is unreachable")):
        return "No hay conexión a internet. Reintenta cuando vuelva."
    if "HTTP Error 403" in e or "Requested format" in e or "nsig" in e or "n challenge" in e:
        return "YouTube cambió algo. En Ajustes, pulsa Actualizar en «Descargador de YouTube» y reintenta.\n\nDetalle: " + e[-300:]
    return re.sub(r"^ERROR: (\[[^\]]+\] \S+: )?", "", e)


def id_yt(url):
    m = motor.ID_VIDEO.search(url or "")
    return m[1] if m else ""


def miniatura_yt(url):
    return f"https://i.ytimg.com/vi/{id_yt(url)}/mqdefault.jpg" if id_yt(url) else ""


def iniciar(job, pendiente):
    carpeta = TRABAJOS / job
    estados[job] = {"titulo": pendiente["titulo"], "miniatura": pendiente.get("miniatura", ""),
                    "preparando": True, "orden": pendiente["orden"]}

    def tarea():
        try:
            if pendiente["titulo"].startswith("http"):  # llegó desde el celular, sin título
                try:
                    estados[job]["titulo"] = pendiente["titulo"] = motor.leer_lista("https://youtu.be/" + id_yt(pendiente["fuente"]))[0]["titulo"]
                    escribir(carpeta / "pendiente.json", pendiente)
                except Exception:
                    pass  # el título definitivo llega con la descarga
            info = motor.preparar(pendiente["fuente"], carpeta, base.aviso(job), pendiente["es_archivo"])
        except motor.Cancelado:
            raise
        except Exception as e:
            mensaje = error_claro(str(e) or type(e).__name__)
            print(f"Falló {job}: {e}", flush=True)
            escribir(carpeta / "pendiente.json", {**pendiente, "error": mensaje})
            avisar_windows("No se pudo preparar", pendiente["titulo"])
            raise RuntimeError(mensaje) from None
        if pendiente.get("receta"):
            info = comunidad.aplicar(carpeta, pendiente["receta"])
        (carpeta / "pendiente.json").unlink(missing_ok=True)
        respaldo.anotar(job)
        for resto in ("sep", "audio.wav"):  # copias intermedias
            borrar_ruta(carpeta / resto)
        estados[job]["preparando"] = False
        avisar_windows("Canción lista", info.get("titulo", ""))
        return info

    base.lanzar(job, tarea, lambda: quitar(job))


def borrar_ruta(ruta):
    if ruta.is_dir():
        shutil.rmtree(ruta, ignore_errors=True)
    else:
        try:
            ruta.unlink(missing_ok=True)
        except OSError:
            pass


def quitar(job):
    shutil.rmtree(TRABAJOS / job, ignore_errors=True)
    estados.get(job, {}).update(preparando=False, borrado=True)


def agregar(fuente, es_archivo, titulo=None, orden=None, receta=None):
    job = uuid.uuid4().hex[:10]
    (TRABAJOS / job).mkdir(parents=True)
    pendiente = {"fuente": fuente, "es_archivo": es_archivo, "orden": orden or time.time(),
                 "titulo": titulo or (Path(fuente).stem if es_archivo else fuente),
                 "miniatura": "" if es_archivo else miniatura_yt(fuente)}
    if receta:  # la letra y el estilo de otra preparación, para ponerlos cuando esté lista
        pendiente["receta"] = receta
    escribir(TRABAJOS / job / "pendiente.json", pendiente)
    iniciar(job, pendiente)
    return job


base.nuevo = agregar  # lo que llega desde el celular pasa por la misma cola


@app.post("/encolar")
def encolar():
    d = request.get_json()
    videos = d.get("videos", [])
    for v in videos:
        if not re.match(YOUTUBE, str(v.get("url", ""))):
            return jsonify(error="No es un enlace de YouTube: " + str(v.get("url", ""))[:80]), 400
    archivos = d.get("archivos", [])
    for a in archivos:
        if not os.path.isfile(a):
            return jsonify(error="No encuentro ese archivo: " + os.path.basename(a)), 400
    ahora = time.time()
    jobs = [agregar(str(v["url"]).strip(), False, str(v.get("titulo") or v["url"])[:200], ahora + i / 1000)
            for i, v in enumerate(videos)]
    jobs += [agregar(a, True, orden=ahora + 1 + i / 1000) for i, a in enumerate(archivos)]
    if not jobs:
        return jsonify(error="Pega un enlace de YouTube"), 400
    return jsonify(jobs=jobs)


@app.post("/reintentar/<job>")
def reintentar(job):
    pendiente = leer(base.guardada(job) / "pendiente.json")
    if not pendiente:
        return jsonify(error="Esa canción ya no está pendiente"), 404
    if not estados.get(job, {}).get("ocupado"):
        pendiente.pop("error", None)
        escribir(TRABAJOS / job / "pendiente.json", pendiente)
        iniciar(job, pendiente)
    return jsonify(ok=True)


@app.get("/cola")
def cola():
    """Todo lo que la ventana muestra en movimiento: lo que se prepara, lo que falló y lo que suena."""
    filas = [{"job": j, "titulo": e.get("titulo", ""), "miniatura": e.get("miniatura", ""), "paso": e.get("paso") or "",
              "pct": e.get("pct") or 0, "ocupado": bool(e.get("ocupado")), "error": e.get("error"),
              "preparando": bool(e.get("preparando")), "orden": e.get("orden", 0)}
             for j, e in list(estados.items()) if not e.get("borrado") and (e.get("preparando") or e.get("ocupado"))]
    filas.sort(key=lambda f: (f["paso"] == "En espera" or not f["ocupado"], f["orden"]))
    return jsonify(cola=filas, sala=base.escenario.estado(), comunidad=compartidor.novedades())


def reanudar():
    """Al abrir el programa sigue con lo que quedó a medias."""
    pendientes = []
    for c in TRABAJOS.glob("*"):
        p = leer(c / "pendiente.json")
        if p:
            pendientes.append((p["orden"], c.name, p))
    for _, job, p in sorted(pendientes, key=lambda x: x[0]):
        if p.get("error"):
            estados[job] = {"titulo": p["titulo"], "miniatura": p.get("miniatura", ""), "preparando": True,
                            "orden": p["orden"], "ocupado": False, "error": p["error"], "paso": "", "pct": 0}
        else:
            iniciar(job, p)


def lista():
    url = str(request.get_json().get("url", "")).strip()
    if not re.match(YOUTUBE, url):
        return jsonify(error="Pega un enlace de YouTube que empiece con https://"), 400
    try:
        videos = motor.leer_lista(url)
    except Exception as e:
        return jsonify(error=error_claro(str(e))), 400
    return jsonify(videos=[{**v, "miniatura": miniatura_yt(v["url"])} for v in videos])


@app.post("/buscar")
def buscar():
    texto = str(request.get_json().get("texto", "")).strip()[:200]
    if not texto:
        return jsonify(error="Escribe el nombre de la canción"), 400
    try:
        cuantos = max(15, min(90, int(request.get_json().get("cuantos") or 15)))  # «Cargar más» pide de a 15
        videos = motor.buscar_youtube(texto, cuantos)
    except Exception as e:
        return jsonify(error=error_claro(str(e))), 400
    return jsonify(videos=[{**v, "miniatura": miniatura_yt(v["url"])} for v in videos])


# ---------- Canciones ----------

def duracion_de(carpeta):
    try:
        with wave.open(str(carpeta / "pista.wav")) as w:
            return w.getnframes() / w.getframerate()
    except (OSError, EOFError, wave.Error):
        return 0


def mis_canciones():
    filas = []
    for f in motor.biblioteca(TRABAJOS):
        carpeta = TRABAJOS / f["job"]
        if (carpeta / "pendiente.json").exists():
            continue
        info = motor.leer_info(carpeta)
        if "duracion" not in info:
            info = motor.guardar_info(carpeta, duracion=duracion_de(carpeta))
        filas.append({**f, "duracion": info["duracion"], "hay_video": info.get("hay_video", True), "yt": id_yt(info.get("fuente"))})
    return filas


def biblioteca():
    return jsonify(canciones=mis_canciones())


@app.get("/miniatura/<job>")
def miniatura(job):
    """Un cuadro del propio video, para que se vea también sin internet."""
    carpeta = base.guardada(job)
    foto = carpeta / "miniatura.jpg"
    if not foto.is_file():
        info = motor.leer_info(carpeta)
        if info.get("hay_video", True) and (carpeta / "original.mp4").is_file():
            en = min(40, (info.get("duracion") or duracion_de(carpeta) or 30) * 0.3)
            temporal = f"mini_{uuid.uuid4().hex[:6]}.jpg"
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", f"{en:.1f}", "-i", "original.mp4", "-frames:v", "1",
                            "-vf", "scale=480:270:force_original_aspect_ratio=increase,crop=480:270", temporal],
                           cwd=carpeta, capture_output=True, **OCULTA)
            if (carpeta / temporal).is_file():
                try:
                    os.replace(carpeta / temporal, foto)
                except OSError:
                    borrar_ruta(carpeta / temporal)
    if not foto.is_file():
        abort(404)
    return send_file(foto, max_age=86400)


def abrir(job):
    carpeta = base.guardada(job)
    info = motor.leer_info(carpeta)
    if not info:
        return jsonify(error="Esa canción todavía se está preparando"), 409
    if estados.get(job, {}).get("ocupado"):
        estados[job].update({k: v for k, v in info.items() if k not in estados[job]})
    else:
        estados[job] = {"ocupado": False, "error": None, **info}
    video = info.get("video", "karaoke.mp4")
    # Videos de versiones anteriores, sin registro de cómo se hicieron: cambió si se guardó algo después
    cambiado = "hecho" not in info and (carpeta / video).is_file() and \
        (carpeta / "info.json").stat().st_mtime - (carpeta / video).stat().st_mtime > 5
    e = estados[job]
    return jsonify({**info, "ocupado": bool(e.get("ocupado")), "paso": e.get("paso"), "pct": e.get("pct"),
                    "video": video if (carpeta / video).is_file() else "", "cambiado": cambiado,
                    "duracion": info.get("duracion") or duracion_de(carpeta)})


@app.get("/medio/<job>/<que>")
def medio(job, que):
    """Lo que suena en el editor: original, pista sin voz, voz, o un video o MP3 ya creado."""
    carpeta = base.guardada(job)
    ruta = {"original": "original.mp4", "pista": "pista.wav", "voz": "voz.wav"}.get(que, que)
    if not re.fullmatch(r"[^/\\]+\.(mp4|mp3|wav)", ruta) or not (carpeta / ruta).is_file():
        abort(404)
    r = send_file(carpeta / ruta, conditional=True)
    r.headers["Cache-Control"] = "no-store"
    return r


@app.post("/tiempos/<job>")
def tiempos(job):
    """La letra palabra por palabra, para dibujarla en vivo igual que en el video final."""
    carpeta = base.guardada(job)
    lrc = request.get_json().get("letra", "")
    oidas = leer(carpeta / "oidas.json") or []
    filas = letras.leer_lrc(lrc)
    return jsonify(lineas=letras.cronometrar(filas, oidas) if filas else [])


@app.post("/tono/<job>")
def en_tono(job):
    """La pista (y la voz guía) en otro tono, para oírla antes de crear el video."""
    carpeta = base.guardada(job)
    tono = max(-6, min(6, int(request.get_json().get("tono", 0))))
    nombres = {q: f"oir_{q}_{tono}.mp3" for q in ("pista", "voz")}
    if not all((carpeta / n).is_file() for n in nombres.values()):
        for viejo in carpeta.glob("oir_*.mp3"):
            borrar_ruta(viejo)
        for q, n in nombres.items():
            temporal = f"oir_{uuid.uuid4().hex[:6]}.tmp.mp3"
            r = subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", q + ".wav", "-af", motor.filtro_tono(tono),
                                "-c:a", "libmp3lame", "-q:a", "3", temporal], cwd=carpeta, capture_output=True,
                               text=True, errors="replace", **OCULTA)
            if r.returncode:
                borrar_ruta(carpeta / temporal)
                return jsonify(error="No pude cambiar el tono: " + r.stderr[-300:]), 400
            os.replace(carpeta / temporal, carpeta / n)
    return jsonify(nombres)


@app.post("/rapida/<job>")
def pista_rapida(job):
    """Parte a quitar la voz por trozos y responde cuando ya hay algo que escuchar."""
    import rapida  # usa numpy y onnxruntime: se carga solo si hace falta
    carpeta = base.guardada(job)
    borrar_ruta(carpeta / "rapida.wav")  # la de la versión 2.10, hecha con otro filtro
    if (leer(carpeta / "rapida.json") or {}).get("ia") and (carpeta / "rapida.parcial").is_file():
        return jsonify(pct=100, veces=0)
    try:
        t = rapida.abrir(job, carpeta / "original.mp4", carpeta / "rapida.wav", OCULTA)
    except Exception as e:
        return jsonify(error=f"No pude quitar la voz: {e}"), 400
    parte = max(0, float((request.get_json(silent=True) or {}).get("desde") or 0)) * rapida.HZ // rapida.PARTE
    t.desde = min(len(t.listas) - 1, int(parte))
    if not t.esperar(t.desde):
        return jsonify(error=f"No pude quitar la voz: {t.error or 'se canceló'}"), 400
    return jsonify(t.estado())


@app.get("/rapida/<job>")
def avance_rapida(job):
    import rapida
    t = rapida.actual
    if not t or t.job != job:
        return jsonify(pct=100, veces=0)
    e = t.estado()
    if e["pct"] == 100 and all(t.listas):
        (base.guardada(job) / "rapida.json").write_text(json.dumps({"ia": True}), encoding="utf-8")
    return jsonify(e)


@app.post("/rapida/parar")
def parar_rapida():
    if "rapida" in sys.modules:
        sys.modules["rapida"].cerrar()
    return jsonify(ok=True)


@app.get("/rapida/<job>/pista.wav")
def oir_rapida(job):
    """El WAV se entrega a medida que existe: si el reproductor pide una parte que falta, espera."""
    import rapida
    carpeta = base.guardada(job)
    t = rapida.actual
    if not t or t.job != job or all(t.listas):
        if not (carpeta / "rapida.parcial").is_file():
            abort(404)
        r = send_file(carpeta / "rapida.parcial", mimetype="audio/wav", conditional=True)
        r.headers["Cache-Control"] = "no-store"
        return r
    m = re.fullmatch(r"bytes=(\d+)-(\d*)", request.headers.get("Range", ""))
    ini = int(m[1]) if m else 0
    fin = min(t.bytes, int(m[2]) + 1) if m and m[2] else t.bytes
    if ini >= fin:
        abort(416)
    r = app.response_class(t.leer(ini, fin), 206 if m else 200, mimetype="audio/wav")
    r.headers["Accept-Ranges"] = "bytes"
    r.headers["Content-Length"] = str(fin - ini)
    if m:
        r.headers["Content-Range"] = f"bytes {ini}-{fin - 1}/{t.bytes}"
    r.headers["Cache-Control"] = "no-store"
    return r


# ---------- Comunidad ----------

respaldo = comunidad.Respaldo(TRABAJOS)
compartidor = comunidad.Compartidor(TRABAJOS)


@app.errorhandler(comunidad.Fallo)
def fallo_comunidad(e):
    return jsonify(error=str(e)), 400


@app.after_request
def respaldar(r):
    if request.endpoint in ("guardar", "fuente", "restaurar") and r.status_code == 200:
        respaldo.anotar(request.view_args["job"])
    return r


@app.get("/comunidad/cuenta")
def ver_cuenta():
    c = comunidad.cuenta()
    return jsonify(dentro=bool(c), apodo=c.get("apodo", ""), respaldo=bool(c.get("respaldo")), solas=bool(c.get("solas")), sitio=comunidad.SITIO, error=respaldo.error)


@app.post("/comunidad/entrar")
def entrar_comunidad():
    return jsonify(comunidad.entrar(request.host.split(":")[1]))


@app.get("/comunidad/vuelta")
def vuelta_comunidad():
    try:
        comunidad.volver(request.args.get("codigo", ""), request.args.get("estado", ""))
        titulo, texto = "Listo, ya entraste", "Puedes cerrar esta pestaña y volver a KaraSonic."
    except comunidad.Fallo as e:
        titulo, texto = "No se pudo entrar", str(e)
    return ('<!doctype html><html lang="es"><meta charset="utf-8"><title>KaraSonic</title><style>body{margin:0;height:100vh;display:grid;place-items:center;text-align:center;'
            'background:radial-gradient(900px 500px at 50% 0,#241a4d,#0b0916 70%);color:#eceaf6;font:17px "Segoe UI",system-ui,sans-serif}img{width:96px;border-radius:22px}</style>'
            f'<div><img src="/icono.png" alt=""><h1>{titulo}</h1><p>{texto}</p></div>'), 200, {"Cache-Control": "no-store", "Referrer-Policy": "no-referrer"}


@app.post("/comunidad/salir")
def salir_comunidad():
    comunidad.salir()
    return jsonify(ok=True)


@app.post("/comunidad/activar/<que>")
def activar_comunidad(que):
    if que not in ("respaldo", "solas"):
        abort(404)
    if not comunidad.cuenta():
        raise comunidad.Fallo("Primero entra con tu cuenta")
    activo = bool(request.get_json().get("activo"))
    comunidad.cambiar_cuenta(lambda c: c.update({que: activo, **({"por_compartir": []} if que == "solas" else {})}))
    if que == "respaldo":
        respaldo.todo()
    return jsonify(ok=True)


@app.get("/comunidad/propias")
def propias_comunidad():
    return jsonify(canciones=comunidad.propias(mis_canciones(), TRABAJOS), **compartidor.avance())


@app.get("/comunidad/tanda")
def ver_tanda():
    return jsonify(compartidor.avance())


@app.post("/comunidad/tanda")
def empezar_tanda():
    if not comunidad.cuenta():
        raise comunidad.Fallo("Primero entra con tu cuenta")
    compartidor.sumar([base.guardada(j).name for j in request.get_json().get("jobs", [])[:500]])
    return jsonify(compartidor.avance())


@app.get("/comunidad/lista/<que>")
def lista_comunidad(que):
    q = request.args
    if que == "trabajos":
        mios = {comunidad.clave(motor.leer_info(c.parent)): c.parent.name for c in TRABAJOS.glob("*/info.json")}
        return jsonify(trabajos=[{**t, "job": mios.get(t["clave"], "")} for t in comunidad.pedir("trabajos")["trabajos"]])
    rutas = {"buscar": "buscar?" + urllib.parse.urlencode({"q": q.get("q", ""), "orden": q.get("orden", "")}), "guardadas": "mias?favoritas=1", "mias": "mias",
             "video": "buscar?" + urllib.parse.urlencode({"video": q.get("id", "")}), "cancion": "buscar?" + urllib.parse.urlencode({"cancion": q.get("id", "")})}
    if que == "versiones":
        return jsonify(comunidad.pedir(f"trabajos/{urllib.parse.quote(q.get('id', ''), safe='')}?versiones=1"))
    if que not in rutas:
        abort(404)
    return jsonify(comunidad.pedir(rutas[que]))


@app.post("/comunidad/usar")
def usar_preparacion():
    """Una preparación de la comunidad o un trabajo respaldado. Si la canción ya está aquí, se le puede aplicar."""
    d = request.get_json()
    r = comunidad.receta_trabajo(str(d["trabajo"]), d.get("version")) if d.get("trabajo") else comunidad.receta(str(d.get("id", "")))
    if d.get("job"):
        carpeta = base.guardada(d["job"])
        if estados.get(d["job"], {}).get("ocupado"):
            raise comunidad.Fallo("Esa canción está en proceso. Espera a que termine.")
        comunidad.aplicar(carpeta, r["cambios"])
        res = {"job": d["job"]}
    elif r["video"]:
        res = {"nuevo": agregar("https://youtu.be/" + r["video"], False, r["titulo"], receta=r["cambios"])}
    else:
        raise comunidad.Fallo("Esa canción es un archivo de otro equipo. Agrégalo aquí primero, con el mismo nombre.")
    if d.get("id") and comunidad.cuenta():
        try:
            comunidad.pedir(f"preparaciones/{urllib.parse.quote(str(d['id']), safe='')}/uso", {})
        except comunidad.Fallo:
            pass  # solo es para el conteo
    return jsonify(res)


@app.post("/comunidad/marcar/<que>")
def marcar_preparacion(que):
    if que not in ("voto", "favorito", "reporte"):
        abort(404)
    d = request.get_json()
    return jsonify(comunidad.pedir(f"preparaciones/{urllib.parse.quote(str(d['id']), safe='')}/{que}", {k: d[k] for k in ("si", "motivo", "detalle") if k in d}))


@app.post("/comunidad/borrar/<que>")
def borrar_comunidad(que):
    if que not in ("trabajos", "preparaciones"):
        abort(404)
    d = request.get_json()
    if que == "preparaciones":
        return jsonify(comunidad.dejar(str(d["id"]), str(d.get("video", ""))))
    return jsonify(comunidad.pedir(f"{que}/{urllib.parse.quote(str(d['id']), safe='')}", metodo="DELETE"))


@app.post("/comunidad/revisar/<job>")
def revisar_compartir(job):
    d = request.get_json()
    r = comunidad.revisar(base.guardada(job), str(d.get("titulo", ""))[:120], str(d.get("artista", ""))[:120])
    r.pop("lineas")
    return jsonify(r)


@app.post("/comunidad/compartir/<job>")
def compartir(job):
    return jsonify(comunidad.compartir(base.guardada(job), request.get_json()))


@app.post("/comunidad/web")
def abrir_comunidad():
    ruta = str(request.get_json().get("ruta", "/"))
    webbrowser.open(comunidad.SITIO + (ruta if re.fullmatch(r"/[\w/.-]*", ruta) else "/"))
    return jsonify(ok=True)


# ---------- Cantar en la pantalla ----------

def pedir_ventana(_):
    print("@PANTALLA", flush=True)  # KaraSonic.exe lee esta línea y abre la ventana


def preparar_sala(puerto):
    if os.environ.get("KARAOKE_VENTANA"):
        sala.abrir_pantalla = pedir_ventana
    base.escenario = sala.Sala(f"http://127.0.0.1:{puerto}/pantalla")
    base.encargos = sala.Encargos(base, base.escenario)


def terminado(job):
    ruta = base.guardada(job) / motor.leer_info(TRABAJOS / job).get("video", "karaoke.mp4")
    return ruta if ruta.is_file() else None


@app.post("/sala/sumar/<job>")
def sumar(job):
    if not terminado(job):
        return jsonify(error="Primero crea el video de esa canción"), 409
    base.escenario.sumar(job, motor.leer_info(TRABAJOS / job).get("titulo", "Canción"), bool(request.get_json().get("ya")))
    return jsonify(ok=True)


@app.post("/sala/<que>")
def orden(que):
    base.escenario.orden(que, request.get_json().get("valor"))
    return jsonify(ok=True)


@app.get("/pantalla")
def pantalla():
    return send_file(AQUI / "static" / "pantalla.html")


@app.post("/pantalla/latido")
def latido():
    d = request.get_json()
    return jsonify(base.escenario.latido(d.get("vez"), float(d.get("pos") or 0), float(d.get("dur") or 0),
                                         bool(d.get("terminado"))))


@app.get("/pantalla/video/<job>")
def video_pantalla(job):
    ruta = terminado(job)
    if not ruta:
        abort(404)
    return send_file(ruta, conditional=True)


# ---------- Fondos: pantallas animadas, imagen propia y efectos ----------

FONDOS = TRABAJOS.parent / "fondos"
PREVIAS = FONDOS / "previas"
IMAGEN = re.compile(r"[\w-]{1,60}\.(jpg|jpeg|png|webp|bmp)", re.I)
dibujando = threading.Lock()


def imagenes():
    lista = [p for p in FONDOS.glob("*") if p.is_file() and IMAGEN.fullmatch(p.name)]
    return [p.name for p in sorted(lista, key=lambda p: -p.stat().st_mtime)]


@app.get("/fondo/catalogo")
def catalogo():
    import fondos
    return jsonify(escenas=fondos.ESCENAS, efectos=fondos.EFECTOS, imagenes=imagenes())


@app.get("/fondo/miniatura/<escena>")
def miniatura_fondo(escena):
    import fondos
    if escena not in fondos.ESCENAS:
        abort(404)
    ruta = PREVIAS / f"mini_{escena}_{fondos.VERSION}.jpg"
    with dibujando:
        if not ruta.is_file():
            PREVIAS.mkdir(parents=True, exist_ok=True)
            cuadro = fondos.compositor(320, 180, escena=escena)(0.17)
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "320x180", "-i", "-",
                            "-frames:v", "1", str(ruta)], input=cuadro.tobytes(), check=True, **OCULTA)
    return send_file(ruta, max_age=86400)


@app.post("/fondo/imagen")
def subir_imagen():
    """La imagen llega tal cual en el cuerpo; el nombre, en una cabecera."""
    original = Path(urllib.parse.unquote(request.headers.get("X-Nombre", ""))).name
    extension = Path(original).suffix.lower()
    if extension not in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
        return jsonify(error="Usa una imagen JPG, PNG o WEBP"), 400
    datos = request.get_data()
    if not 100 < len(datos) <= 30_000_000:
        return jsonify(error="La imagen está vacía o pesa más de 30 MB"), 400
    limpio = re.sub(r"[^\w-]+", "_", Path(original).stem)[:40].strip("_") or "imagen"
    nombre = f"{limpio}-{hashlib.sha1(datos).hexdigest()[:6]}{extension}"
    FONDOS.mkdir(parents=True, exist_ok=True)
    (FONDOS / nombre).write_bytes(datos)
    return jsonify(nombre=nombre, imagenes=imagenes())


@app.get("/fondo/imagen/<nombre>")
def ver_imagen(nombre):
    if not IMAGEN.fullmatch(nombre) or not (FONDOS / nombre).is_file():
        abort(404)
    return send_file(FONDOS / nombre, max_age=86400)


@app.post("/fondo/borrar")
def borrar_imagen():
    nombre = request.get_json().get("nombre", "")
    if IMAGEN.fullmatch(nombre):
        borrar_ruta(FONDOS / nombre)
    return jsonify(imagenes=imagenes())


@app.post("/fondo/previa")
def previa_fondo():
    """El mismo dibujo del video final, en pequeño, para verlo antes en el editor."""
    import fondos
    d = request.get_json()
    mira = motor.apariencia(d, {})
    que = {"efectos": [e for e in mira["efectos"] if e in fondos.EFECTOS]}
    if d.get("fondo") == "imagen":
        if not IMAGEN.fullmatch(mira["imagen"]) or not (FONDOS / mira["imagen"]).is_file():
            return jsonify(error="Elige una imagen para el fondo"), 400
        que.update(imagen=FONDOS / mira["imagen"], mover=mira["mover"], oscuro=mira["oscuro"])
    elif d.get("fondo") == "colores":
        que.update(escena=mira["escena"] if mira["escena"] in fondos.ESCENAS else "aurora", oscuro=mira["oscuro"])
    elif not que["efectos"]:
        return jsonify(url="")
    an, al = (360, 640) if d.get("formato") == "v" else (640, 360)
    try:
        with dibujando:
            nombre = fondos.crear(PREVIAS, an, al, fps=24, **que)
    except (RuntimeError, OSError) as e:
        return jsonify(error=str(e)), 400
    for viejo in sorted(PREVIAS.glob("fondo_*.mp4"), key=os.path.getmtime)[:-24]:
        borrar_ruta(viejo)
    return jsonify(url="/fondo/bucle/" + nombre)


@app.get("/fondo/bucle/<nombre>")
def bucle_fondo(nombre):
    if not re.fullmatch(r"fondo_[0-9a-f]+\.mp4", nombre) or not (PREVIAS / nombre).is_file():
        abort(404)
    return send_file(PREVIAS / nombre, conditional=True)


# ---------- Ajustes ----------

tarjeta = {}


def equipo():
    if not tarjeta:  # en un proceso aparte, para que PyTorch no quede ocupando memoria
        r = subprocess.run([sys.executable, "-c", "import torch; print(torch.cuda.get_device_name(0) if torch.cuda.is_available() else '')"],
                           capture_output=True, text=True, errors="replace", **OCULTA)
        if r.returncode:
            return jsonify(error=r.stderr[-500:]), 500
        tarjeta["nombre"] = r.stdout.strip().splitlines()[-1].strip() if r.stdout.strip() else ""
    return jsonify(nvidia=bool(tarjeta["nombre"]), nombre=tarjeta["nombre"])


@app.get("/ajustes")
def ajustes():
    usado = sum(f.stat().st_size for f in TRABAJOS.rglob("*") if f.is_file())
    try:
        ytdlp = importlib.metadata.version("yt-dlp")
    except importlib.metadata.PackageNotFoundError:
        ytdlp = ""
    return jsonify(ytdlp=ytdlp, canciones_mb=usado // 1000000, libre_mb=shutil.disk_usage(AQUI).free // 1000000)


@app.post("/preferencias")
def preferencias():
    """Volumen y último estilo. En el navegador se perderían: la dirección cambia en cada inicio."""
    escribir(DATOS, {**(leer(DATOS) or {}), "preferencias": request.get_json()})
    return jsonify(ok=True)


@app.get("/preferencias")
def ver_preferencias():
    return jsonify((leer(DATOS) or {}).get("preferencias", {}))


@app.get("/celular")
def ver_celular():
    return jsonify(estado_celular())


def estado_celular():
    if not movil.activo:
        return {"activo": False}
    return {**movil.activar(base), "conectado": time.monotonic() - movil.visto < 15}


def celular():
    d = request.get_json()
    try:
        if d.get("nueva"):
            movil.desactivar()
            borrar_ruta(movil.DATOS)
        if d.get("activo") or d.get("nueva"):
            movil.activar(base)
        else:
            movil.desactivar()
    except (OSError, SystemExit):
        return jsonify(error=f"No pude abrir el puerto {movil.PUERTO}. Cierra otro programa que lo use e intenta de nuevo."), 400
    escribir(DATOS, {**(leer(DATOS) or {}), "celular": bool(movil.activo)})
    return jsonify(estado_celular())


@app.get("/icono.png")
def icono():
    return send_file(AQUI / "static" / "icono.png", max_age=86400)


def pagina():
    r = send_file(AQUI / "static" / "pc.html")
    r.headers["Cache-Control"] = "no-store"
    return r


app.view_functions.update(inicio=pagina, lista=lista, biblioteca=biblioteca, abrir=abrir, celular=celular, equipo=equipo)


def main():
    TRABAJOS.mkdir(parents=True, exist_ok=True)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    puerto = int(os.environ.get("KARAOKE_PUERTO", "5000"))
    servidor = make_server("127.0.0.1", puerto, app, threaded=True)
    preparar_sala(puerto)
    if (leer(DATOS) or {}).get("celular"):
        try:
            movil.activar(base)
        except (OSError, SystemExit) as e:
            print("No pude activar el control desde el celular:", e, flush=True)
    respaldo.start()
    respaldo.todo()
    compartidor.start()
    reanudar()
    if os.name == "nt":
        threading.Thread(target=sin_dormir, daemon=True).start()
    print(f"KaraSonic en http://127.0.0.1:{puerto}", flush=True)
    servidor.serve_forever()


if __name__ == "__main__":
    main()
