"""Control desde el celular por la red de casa. Solo existe mientras se activa desde KaraSonic.

Es un servidor aparte del local, con clave y con menos funciones: no abre archivos del PC ni borra nada.
La pantalla de karaoke que se ve en el PC también la sirve él, solo para el propio equipo.
"""
import hmac
import json
import logging
import re
import secrets
import socket
import threading
import time
from pathlib import Path

from flask import Flask, abort, jsonify, request, send_file
from werkzeug.serving import make_server

import sala

PUERTO = 8765
DATOS = Path(__file__).parent / "celular.json"
MAX_FALLOS = 10
YOUTUBE = r"https://(www\.|m\.|music\.)?(youtube\.com|youtu\.be)/"
AJUSTES = ("letra", "fondo", "voz", "adelanto", "tono", "color", "tam", "pos")
ESTADO = ("ocupado", "error", "paso", "pct", "titulo", "letra", "origen", "listo")

activo = None  # (servidor http, socket de búsqueda, hilo de búsqueda)
visto = -1e9   # última vez que un celular pidió algo


def credenciales():
    """La clave se conserva entre sesiones para no volver a escribirla en el celular."""
    try:
        return json.loads(DATOS.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        d = {"clave": f"{secrets.randbelow(10 ** 6):06d}", "token": secrets.token_urlsafe(32)}
        DATOS.write_text(json.dumps(d), encoding="utf-8")
        return d


def direcciones():
    """Direcciones de este PC en la red local, la principal primero."""
    ips = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))  # no envía nada: solo elige la tarjeta de red
            ips.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        ips += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    privada = re.compile(r"(192\.168\.|10\.|172\.(1[6-9]|2\d|3[01])\.)")
    return [ip for i, ip in enumerate(ips) if privada.match(ip) and ip not in ips[:i]]


def crear_app(nucleo):
    app = Flask("celular", static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 1_000_000
    datos = credenciales()
    fallos = [0]
    # el programa de Windows ya tiene su sala: así el celular y el PC manejan la misma cola
    escenario = getattr(nucleo, "escenario", None) or sala.Sala(f"http://127.0.0.1:{PUERTO}/pantalla")
    encargos = getattr(nucleo, "encargos", None) or sala.Encargos(nucleo, escenario)
    locales = ("pantalla", "latido", "video_pantalla")

    def autorizado():
        return hmac.compare_digest(request.cookies.get("ks", "").encode(), datos["token"].encode())

    @app.before_request
    def proteger():
        # Solo por dirección IP: así una web ajena no puede llegar aquí usando un nombre de dominio
        if not re.fullmatch(r"(\d{1,3}\.){3}\d{1,3}", request.host.split(":")[0]):
            abort(403)
        if request.endpoint in locales:  # la pantalla solo se abre en este mismo PC
            if request.remote_addr != "127.0.0.1":
                abort(403)
        elif request.endpoint not in ("inicio", "entrar"):
            if not autorizado():
                abort(401)
            global visto
            visto = time.monotonic()

    def carpeta(job):
        if not re.fullmatch(r"[0-9a-f]{10}", job) or not (nucleo.TRABAJOS / job).is_dir():
            abort(404)
        if job not in nucleo.estados:
            info = nucleo.motor.leer_info(nucleo.TRABAJOS / job)
            nucleo.estados[job] = {"ocupado": False, "error": None, **info}
        return nucleo.TRABAJOS / job

    def nombre_video(job):
        return nucleo.estados[job].get("archivo") or nucleo.motor.leer_info(nucleo.TRABAJOS / job).get("video") or "karaoke.mp4"

    def resumen(job):
        e = nucleo.estados[job]
        r = {k: e[k] for k in ESTADO if k in e}
        r["video"] = (nucleo.TRABAJOS / job / nombre_video(job)).is_file()
        info = nucleo.motor.leer_info(nucleo.TRABAJOS / job)
        r["ajustes"] = {k: info[k] for k in AJUSTES if k != "letra" and k in info}
        r["fuente"] = info.get("letra_fuente")
        return r

    def terminado(job):
        """El video guardado de la canción (no una vista previa), o None."""
        ruta = carpeta(job) / nucleo.motor.leer_info(nucleo.TRABAJOS / job).get("video", "karaoke.mp4")
        return ruta if ruta.is_file() else None

    @app.get("/")
    def inicio():
        return send_file(Path(__file__).parent / "static" / "movil.html")

    @app.post("/entrar")
    def entrar():
        if fallos[0] >= MAX_FALLOS:
            return jsonify(error="Demasiados intentos. Desactiva y activa de nuevo en el PC."), 429
        clave = str((request.get_json(silent=True) or {}).get("clave", ""))
        if not hmac.compare_digest(clave.encode(), datos["clave"].encode()):
            fallos[0] += 1
            return jsonify(error="Clave incorrecta"), 401
        fallos[0] = 0
        r = jsonify(ok=True)
        r.set_cookie("ks", datos["token"], max_age=365 * 86400, httponly=True, samesite="Strict")
        return r

    @app.post("/preparar")
    def preparar():
        url = str(request.get_json().get("url", "")).strip()
        if not re.match(YOUTUBE, url):
            return jsonify(error="Pega un enlace de YouTube que empiece con https://"), 400
        return jsonify(job=nucleo.nuevo(url, False))

    @app.get("/biblioteca")
    def biblioteca():
        return jsonify(canciones=nucleo.motor.biblioteca(nucleo.TRABAJOS))

    @app.get("/estado/<job>")
    def estado(job):
        carpeta(job)
        return jsonify(resumen(job))

    @app.post("/cancelar/<job>")
    def cancelar(job):
        carpeta(job)
        if job in nucleo.cancelaciones:
            nucleo.cancelaciones[job].set()
        return jsonify(ok=True)

    @app.post("/armar/<job>")
    def armar(job):
        carpeta(job)
        if nucleo.estados[job].get("ocupado"):
            return jsonify(error="Esa canción todavía se está procesando"), 409
        d = request.get_json()
        nucleo.armado(job, {k: d[k] for k in AJUSTES if k in d})
        return jsonify(job=job)

    @app.post("/lista")
    def lista():
        url = str(request.get_json().get("url", "")).strip()
        if not re.match(YOUTUBE, url):
            return jsonify(error="Pega un enlace de YouTube que empiece con https://"), 400
        try:
            return jsonify(videos=nucleo.motor.leer_lista(url))
        except Exception as e:
            return jsonify(error=str(e)), 400

    @app.post("/encargos")
    def encargar():
        d = request.get_json()
        videos = [{"url": str(v["url"]), "titulo": str(v["titulo"])[:200]} for v in d.get("videos", [])[:200]
                  if re.match(YOUTUBE, str(v.get("url", "")))]
        if not videos:
            return jsonify(error="Elige al menos una canción"), 400
        estilo = {"fondo": "video", **{k: d["estilo"][k] for k in AJUSTES if k != "letra" and k in d.get("estilo", {})}}
        encargos.agregar(videos, estilo, bool(d.get("cola")))
        return jsonify(ok=True)

    @app.post("/encargos/quitar")
    def quitar_encargo():
        encargos.quitar(request.get_json().get("id"))
        return jsonify(ok=True)

    @app.get("/sala")
    def ver_sala():
        return jsonify(**escenario.estado(), encargos=encargos.resumen())

    @app.post("/sala/sumar/<job>")
    def sumar(job):
        if not terminado(job):
            return jsonify(error="Primero crea el video de esa canción"), 409
        titulo = nucleo.motor.leer_info(nucleo.TRABAJOS / job).get("titulo", "Canción")
        escenario.sumar(job, titulo, bool(request.get_json().get("ya")))
        return jsonify(ok=True)

    @app.post("/sala/<que>")
    def orden(que):
        escenario.orden(que, request.get_json().get("valor"))
        return jsonify(ok=True)

    @app.get("/pantalla")
    def pantalla():
        return send_file(Path(__file__).parent / "static" / "pantalla.html")

    @app.post("/pantalla/latido")
    def latido():
        # exige JSON: así una página ajena abierta en el PC no puede saltar canciones
        d = request.get_json()
        return jsonify(escenario.latido(d.get("vez"), float(d.get("pos") or 0), float(d.get("dur") or 0),
                                        bool(d.get("terminado"))))

    @app.get("/pantalla/video/<job>")
    def video_pantalla(job):
        ruta = terminado(job)
        if not ruta:
            abort(404)
        return send_file(ruta, conditional=True)

    @app.post("/fuente/<job>")
    def fuente(job):
        c = carpeta(job)
        if nucleo.estados[job].get("ocupado"):
            return jsonify(error="Esa canción todavía se está procesando"), 409
        d = request.get_json()
        try:
            info = nucleo.motor.cambiar_fuente(c, str(d.get("fuente", "")), str(d.get("letra", "")),
                                               str(d.get("texto", "")))
        except Exception as e:
            return jsonify(error=str(e)), 400
        nucleo.estados[job].update(letra=info["letra"], origen=info["origen"], letra_fuente=info["letra_fuente"])
        return jsonify(letra=info["letra"], origen=info["origen"])

    @app.get("/mp3/<job>")
    def mp3(job):
        c = carpeta(job)
        try:
            tono = max(-6, min(6, int(request.args.get("tono", 0))))
            nombre = nucleo.motor.pista_en_tono(c, tono)
        except (RuntimeError, ValueError) as e:
            return jsonify(error=str(e)), 400
        return send_file(c / nombre, as_attachment=True, download_name=nombre)

    @app.get("/audio/<job>")
    def audio(job):
        return send_file(carpeta(job) / "pista.wav", conditional=True)

    @app.get("/video/<job>")
    def video(job):
        c = carpeta(job)
        e = nucleo.estados[job]
        archivo = nombre_video(job)
        if not (c / archivo).is_file():
            abort(404)
        nombre = re.sub(r'[\\/:*?"<>|]', "", e.get("titulo", "karaoke"))
        return send_file(c / archivo, conditional=True, download_name=f"{nombre} (karaoke).mp4",
                         as_attachment="bajar" in request.args)

    return app


def responder_busquedas(udp):
    """La app del celular pregunta en la red quién es KaraSonic; así no hay que escribir la dirección."""
    while True:
        try:
            mensaje, origen = udp.recvfrom(64)
            if mensaje == b"KARASONIC?":
                udp.sendto(f"KARASONIC {PUERTO}".encode(), origen)
        except (socket.timeout, ConnectionResetError):
            continue  # Windows avisa así de un envío anterior que nadie recibió
        except OSError:
            return  # se desactivó


def activar(nucleo):
    global activo
    if not activo:
        logging.getLogger("werkzeug").setLevel(logging.WARNING)
        servidor = make_server("0.0.0.0", PUERTO, crear_app(nucleo), threaded=True)
        udp = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        udp.settimeout(0.5)
        hilo = threading.Thread(target=responder_busquedas, args=(udp,), daemon=True)
        try:
            udp.bind(("0.0.0.0", PUERTO))
            hilo.start()
        except OSError as e:
            print("Sin búsqueda automática:", e)
        threading.Thread(target=servidor.serve_forever, daemon=True).start()
        activo = servidor, udp, hilo
    return {"activo": True, "clave": credenciales()["clave"],
            "direcciones": [f"http://{ip}:{PUERTO}" for ip in direcciones()]}


def desactivar():
    global activo
    if activo:
        servidor, udp, hilo = activo
        servidor.shutdown()
        servidor.server_close()
        udp.close()
        if hilo.is_alive():
            hilo.join(2)
        activo = None
    return {"activo": False}
