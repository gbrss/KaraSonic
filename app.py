import os
import re
import shutil
import sys
import subprocess
import threading
import uuid
import webbrowser
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file

import motor
import movil

app = Flask(__name__, static_folder="static")
TRABAJOS = Path(__file__).parent / "trabajos"
estados = {}
cancelaciones = {}
turno = threading.Lock()  # una canción a la vez: la tarjeta no da para más


def lanzar(job, funcion, al_cancelar=None, prioridad=1):
    cancelar = threading.Event()

    def tarea():
        motor.control.cancelar = cancelar
        motor.control.prioridad = prioridad  # solo la usa la cola del teléfono
        try:
            with turno:
                motor.revisar()
                resultado = funcion() or {}
            estados[job].update(resultado, ocupado=False)
        except motor.Cancelado:
            if al_cancelar:
                al_cancelar()
            estados[job].update(ocupado=False, error="cancelado")
        except Exception as e:
            estados[job].update(ocupado=False, error=str(e))

    cancelaciones[job] = cancelar
    estados[job].update(ocupado=True, error=None, paso="En espera", pct=0)
    threading.Thread(target=tarea, daemon=True).start()


def aviso(job):
    return lambda paso, pct=None: estados[job].update(paso=paso, pct=pct)


def carpeta_de(job):
    if job not in estados:
        abort(404)
    return TRABAJOS / job


def guardada(job):
    if not re.fullmatch(r"[0-9a-f]{10}", job) or not (TRABAJOS / job).is_dir():
        abort(404)
    return TRABAJOS / job


@app.before_request
def solo_local():
    if request.host.split(":")[0] not in ("127.0.0.1", "localhost"):
        abort(403)


@app.get("/")
def inicio():
    return app.send_static_file("pc.html")


@app.post("/preparar")
def preparar():
    d = request.get_json()
    archivo = d.get("archivo")
    if archivo:
        fuente = archivo
        if not os.path.isfile(fuente):
            return jsonify(error="No encuentro ese archivo"), 400
    else:
        fuente = d.get("url", "").strip()
        if not re.match(r"https://(www\.|m\.|music\.)?(youtube\.com|youtu\.be)/", fuente):
            return jsonify(error="Pega un enlace de YouTube que empiece con https://"), 400
    return jsonify(job=nuevo(fuente, bool(archivo)))


def nuevo(fuente, es_archivo):
    """Empieza a preparar una canción y devuelve su identificador."""
    job = uuid.uuid4().hex[:10]
    carpeta = TRABAJOS / job
    carpeta.mkdir(parents=True)
    estados[job] = {}
    lanzar(job, lambda: motor.preparar(fuente, carpeta, aviso(job), es_archivo),
           lambda: shutil.rmtree(carpeta, ignore_errors=True))
    return job


@app.post("/armar/<job>")
def armar(job):
    carpeta_de(job)
    armado(job, request.get_json())
    return jsonify(job=job)


def armado(job, d):
    carpeta = TRABAJOS / job

    def tarea():
        aviso(job)("Armando el video", 0)
        nombre = motor.armar(carpeta, d, aviso(job))
        return {"listo": True, "archivo": nombre}

    estados[job]["listo"] = False
    lanzar(job, tarea, prioridad=0)


@app.post("/cancelar/<job>")
def cancelar(job):
    carpeta_de(job)
    if job in cancelaciones:
        cancelaciones[job].set()
    return jsonify(ok=True)


@app.get("/biblioteca")
def biblioteca():
    return jsonify(canciones=motor.biblioteca(TRABAJOS))


@app.post("/abrir/<job>")
def abrir(job):
    info = motor.leer_info(guardada(job))
    estados[job] = {"ocupado": False, "error": None, **info}
    return jsonify(estados[job])


@app.post("/guardar/<job>")
def guardar(job):
    """Guarda lo editado sin crear el video."""
    carpeta = carpeta_de(job)
    d = request.get_json()
    datos = {k: d[k] for k in ("fondo", "voz", "adelanto", "tono", "color", "tam", "pos", "color2", "color3", "color4", "nombres", "formato", "calidad",
                               "escena", "efectos", "imagen", "mover", "oscuro", "visual") if k in d}
    if d.get("letra"):
        info = motor.leer_info(carpeta)
        datos.update(letra=d["letra"], fuentes={**info.get("fuentes", {}), info.get("letra_fuente", "propia"): d["letra"]})
    motor.guardar_info(carpeta, **datos)
    return jsonify(ok=True)


@app.post("/fuente/<job>")
def fuente(job):
    carpeta = carpeta_de(job)
    d = request.get_json()
    try:
        info = motor.cambiar_fuente(carpeta, d["fuente"], d.get("letra", ""), d.get("texto", ""))
    except Exception as e:
        return jsonify(error=str(e)), 400
    estados[job].update(letra=info["letra"], origen=info["origen"], letra_fuente=info["letra_fuente"])
    return jsonify(info)


@app.post("/completar/<job>")
def completar(job):
    try:
        return jsonify(letra=motor.completar(carpeta_de(job), request.get_json()["letra"]))
    except RuntimeError as e:
        return jsonify(error=str(e)), 400


@app.get("/equipo")
def equipo():
    # en un proceso aparte, para que PyTorch no quede ocupando memoria
    r = subprocess.run([sys.executable, "-c", "import torch; print(torch.cuda.is_available())"],
                       capture_output=True, text=True)
    if r.returncode:
        return jsonify(error=r.stderr[-500:]), 500
    return jsonify(nvidia=r.stdout.strip().endswith("True"))


@app.post("/celular")
def celular():
    try:
        if request.get_json().get("activo"):
            return jsonify(movil.activar(sys.modules[__name__]))
        return jsonify(movil.desactivar())
    except (OSError, SystemExit):  # werkzeug sale así si el puerto está ocupado
        return jsonify(error=f"No pude abrir el puerto {movil.PUERTO}. Cierra otro programa que lo use e intenta de nuevo."), 400


@app.post("/lista")
def lista():
    url = request.get_json()["url"].strip()
    if not re.match(r"https://(www\.|m\.|music\.)?(youtube\.com|youtu\.be)/", url):
        return jsonify(error="No es un enlace de YouTube: " + url), 400
    try:
        return jsonify(videos=motor.leer_lista(url))
    except Exception as e:
        return jsonify(error=str(e)), 400


@app.post("/restaurar/<job>")
def restaurar(job):
    d = request.get_json()
    info = motor.restaurar(carpeta_de(job), d["fuente"], d["letra"])
    estados[job].update(letra=info["letra"], origen=info["origen"], letra_fuente=info["letra_fuente"])
    return jsonify(info)


@app.post("/borrar/<job>")
def borrar(job):
    carpeta = guardada(job)
    try:
        shutil.rmtree(carpeta)
    except OSError:
        return jsonify(error="No pude borrarla: cierra el reproductor e inténtalo de nuevo"), 400
    estados.pop(job, None)
    return jsonify(ok=True)


@app.post("/pista/<job>")
def pista(job):
    tono = max(-6, min(6, int(request.get_json().get("tono", 0))))
    try:
        return jsonify(archivo=motor.pista_en_tono(carpeta_de(job), tono))
    except RuntimeError as e:
        return jsonify(error=str(e)), 400


@app.get("/estado/<job>")
def estado(job):
    carpeta_de(job)
    return jsonify(estados[job])


@app.get("/audio/<job>")
def audio(job):
    return send_file(carpeta_de(job) / "pista.wav")


@app.get("/video/<job>")
def video(job):
    nombre = re.sub(r'[\\/:*?"<>|]', "", estados.get(job, {}).get("titulo", "karaoke"))
    return send_file(carpeta_de(job) / estados[job].get("archivo", "karaoke.mp4"),
                     download_name=f"{nombre} (karaoke).mp4")


if __name__ == "__main__":
    puerto = int(os.environ.get("KARAOKE_PUERTO", "5000"))
    if "KARAOKE_PUERTO" not in os.environ:
        threading.Timer(1, lambda: webbrowser.open(f"http://127.0.0.1:{puerto}")).start()
    app.run(host="127.0.0.1", port=puerto)
