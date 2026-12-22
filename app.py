import os
import re
import threading
import uuid
import webbrowser
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file

import motor

app = Flask(__name__, static_folder="static")
TRABAJOS = Path(__file__).parent / "trabajos"
estados = {}
turno = threading.Lock()  # una canción a la vez: la tarjeta no da para más


def lanzar(job, funcion):
    def tarea():
        try:
            with turno:
                estados[job].update(funcion() or {})
            estados[job]["ocupado"] = False
        except Exception as e:
            estados[job].update(ocupado=False, error=str(e))

    estados[job].update(ocupado=True, error=None, paso="En espera", pct=0)
    threading.Thread(target=tarea, daemon=True).start()


def aviso(job):
    return lambda paso, pct=None: estados[job].update(paso=paso, pct=pct)


def carpeta_de(job):
    if job not in estados:
        abort(404)
    return TRABAJOS / job


@app.before_request
def solo_local():
    if request.host.split(":")[0] not in ("127.0.0.1", "localhost"):
        abort(403)


@app.get("/")
def inicio():
    return app.send_static_file("index.html")


@app.post("/preparar")
def preparar():
    url = request.get_json()["url"].strip()
    if not re.match(r"https://(www\.|m\.|music\.)?(youtube\.com|youtu\.be)/", url):
        return jsonify(error="Pega un enlace de YouTube que empiece con https://"), 400
    job = uuid.uuid4().hex[:10]
    carpeta = TRABAJOS / job
    carpeta.mkdir(parents=True)
    estados[job] = {}
    lanzar(job, lambda: motor.preparar(url, carpeta, aviso(job)))
    return jsonify(job=job)


@app.post("/armar/<job>")
def armar(job):
    carpeta = carpeta_de(job)
    d = request.get_json()

    def tarea():
        aviso(job)("Armando el video", 0)
        motor.armar(carpeta, d["letra"], d["fondo"], min(1, max(0, float(d["voz"]))), float(d["adelanto"]), aviso(job))
        return {"listo": True}

    estados[job]["listo"] = False
    lanzar(job, tarea)
    return jsonify(job=job)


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
    return send_file(carpeta_de(job) / "karaoke.mp4", download_name=f"{nombre} (karaoke).mp4")


if __name__ == "__main__":
    puerto = int(os.environ.get("KARAOKE_PUERTO", "5000"))
    if "KARAOKE_PUERTO" not in os.environ:
        threading.Timer(1, lambda: webbrowser.open(f"http://127.0.0.1:{puerto}")).start()
    app.run(host="127.0.0.1", port=puerto)
