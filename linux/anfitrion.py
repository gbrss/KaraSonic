"""KaraSonic para Linux: el mismo motor de Windows (pc.py) y la misma página, en una ventana del navegador.

Hace lo que en Windows hace KaraSonic.exe: ventana, elegir archivos, avisos, que el equipo no se suspenda
y actualizaciones. La página le habla por /anfitrion.
"""
import fcntl
import hashlib
import json
import logging
import os
import re
import shutil
import signal
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

APP = Path(__file__).resolve().parent  # aquí quedan también pc.py, motor.py, static/ y trabajos/
CASA = APP.parent                      # ~/KaraSonic
if not (APP / "pc.py").is_file():
    APP = APP.parent                   # desde el código fuente, sin instalar
    CASA = APP
sys.path.insert(0, str(APP))
FUENTE = os.environ.get("KARASONIC_FUENTE", "https://raw.githubusercontent.com/gbrss/KaraSonic/main/release/")
YOUTUBE = r"^https?://(www\.|music\.|m\.)?(youtube\.com/|youtu\.be/)\S+$"

from flask import abort, jsonify, request  # noqa: E402
from werkzeug.serving import make_server  # noqa: E402

import pc  # noqa: E402

app, base, motor, sala = pc.app, pc.base, pc.motor, pc.sala
VERSION = (APP / "version.txt").read_text().strip() if (APP / "version.txt").is_file() else "0.0"
visto = time.monotonic()
nueva = None
ultimo_copiado = ""
servidor = None
reabrir = False


def correr(*orden, **mas):
    try:
        return subprocess.run(orden, capture_output=True, text=True, errors="replace", **mas)
    except (OSError, subprocess.TimeoutExpired):
        return subprocess.CompletedProcess(orden, 1, "", "")


def suelto(*orden):
    """Abre otro programa sin quedarse esperando."""
    try:
        subprocess.Popen(orden, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError:
        raise RuntimeError("Falta " + orden[0] + " en este equipo") from None


def avisar(titulo, texto):
    if shutil.which("notify-send"):
        suelto("notify-send", "-a", "KaraSonic", "-i", str(APP / "static" / "icono.png"), titulo, " ".join(texto.split()))


pc.avisar_windows = avisar


# ---------- Que el equipo no se suspenda ----------

def sin_dormir():
    pedido = None
    while True:
        ocupado = any(e.get("ocupado") for e in list(pc.estados.values()))
        if ocupado and pedido is None and shutil.which("systemd-inhibit"):
            pedido = subprocess.Popen(["systemd-inhibit", "--what=sleep:idle", "--who=KaraSonic",
                                       "--why=Preparando canciones", "sleep", "infinity"],
                                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        elif not ocupado and pedido:
            os.killpg(pedido.pid, signal.SIGTERM)
            pedido.wait()
            pedido = None
        time.sleep(3)


# ---------- Navegador ----------

def navegador():
    """Uno basado en Chromium, que permite una ventana propia sin pestañas ni barra de direcciones."""
    for n in ("google-chrome-stable", "google-chrome", "chromium", "chromium-browser", "brave-browser",
              "brave", "microsoft-edge-stable", "vivaldi-stable"):
        if shutil.which(n):
            return shutil.which(n)
    return None


def ventana(url, perfil, *mas, extra="KARASONIC_NAVEGADOR"):
    return subprocess.Popen([navegador(), f"--app={url}", f"--user-data-dir={CASA / perfil}", "--class=KaraSonic",
                             "--no-first-run", "--no-default-browser-check", "--password-store=basic", "--disable-features=Translate",
                             "--autoplay-policy=no-user-gesture-required",
                             *os.environ.get(extra, "").split(), *mas],
                            start_new_session=True)  # lo que diga el navegador queda en registro.txt


pantalla = None


def abrir_pantalla(url):
    global pantalla
    if not navegador():
        webbrowser.open(url)
        return
    if pantalla and pantalla.poll() is None:
        return
    pantalla = ventana(url + "?cerrar", "pantalla", "--start-fullscreen", extra="KARASONIC_NAVEGADOR_PANTALLA")

    def al_cerrar(p):
        p.wait()
        base.escenario.orden("cerrada")

    threading.Thread(target=al_cerrar, args=(pantalla,), daemon=True).start()


# ---------- Lo que la página le pide ----------

def elegir(*opciones):
    """Cuadro de archivos del escritorio. Devuelve la lista elegida (vacía si se canceló)."""
    if shutil.which("zenity"):
        r = correr("zenity", "--file-selection", "--separator=\n", *opciones)
    elif shutil.which("kdialog"):
        inicio = next((o.split("=", 1)[1] for o in opciones if o.startswith("--filename=")), str(Path.home()))
        if "--save" in opciones:
            r = correr("kdialog", "--getsavefilename", inicio)
        else:
            r = correr("kdialog", "--getopenfilename", inicio, *(["--multiple", "--separate-output"] if "--multiple" in opciones else []))
    else:
        raise RuntimeError("Instala zenity para poder elegir archivos")
    return [x for x in r.stdout.split("\n") if x] if r.returncode == 0 else []


def de_cancion(job, nombre=""):
    if not re.fullmatch(r"[0-9a-f]{10}", job or "") or nombre != os.path.basename(nombre) or nombre == "..":
        raise RuntimeError("No encuentro ese archivo.")
    return base.TRABAJOS / job / nombre


def copiado():
    for orden in (["wl-paste", "-n"], ["xclip", "-selection", "clipboard", "-o"]):
        if shutil.which(orden[0]):
            r = correr(*orden, timeout=2)
            if r.returncode == 0:
                return r.stdout.strip()
    return ""


def destino(nombre, carpeta):
    r = elegir("--save", "--confirm-overwrite", f"--filename={carpeta / re.sub(r'[/]', '-', nombre)}")
    return Path(r[0]) if r else None


def carpeta_usuario(tipo):
    r = correr("xdg-user-dir", tipo)
    return Path(r.stdout.strip()) if r.stdout.strip() else Path.home()


def direccion(archivo):
    return FUENTE + archivo + (f"?t={time.time()}" if FUENTE.startswith("http") else "")  # que no llegue una copia vieja


def publicada():
    with urllib.request.urlopen(direccion("linux.json"), timeout=20) as r:
        d = json.load(r)
    numero = lambda v: tuple(int(x) for x in v.split("."))
    return d if numero(d["version"]) > numero(VERSION) else None


def version(**mas):
    return {"evento": "version", "actual": VERSION, **mas}


def buscar(pedida):
    global nueva
    try:
        nueva = publicada()
    except (OSError, ValueError, KeyError):
        return [version(error="No pude revisar. Comprueba tu conexión.")] if pedida else [version()]
    return [version(nueva=nueva, buscada=pedida)]


def actualizar():
    global reabrir
    if not nueva:
        raise RuntimeError("No hay una versión nueva")
    with tempfile.TemporaryDirectory() as t:
        paquete = Path(t) / "karasonic.tar.gz"
        urllib.request.urlretrieve(direccion("KaraSonic-linux.tar.gz"), paquete)
        if hashlib.sha256(paquete.read_bytes()).hexdigest() != nueva["sha256"]:
            raise RuntimeError("La descarga no coincide con la versión publicada. Intenta de nuevo en unos minutos.")
        antes = (APP / "requirements.txt").read_text()
        with tarfile.open(paquete) as a:
            a.extractall(APP, filter="data") if hasattr(tarfile, "data_filter") else a.extractall(APP)
        if (APP / "requirements.txt").read_text() != antes:
            pip("-r", str(APP / "requirements.txt"))
    reabrir = True
    threading.Timer(0.5, cerrar_todo).start()


def pip(*args):
    uv = shutil.which("uv")
    orden = [uv, "pip", "install", "--python", sys.executable] if uv else [sys.executable, "-m", "pip", "install"]
    r = correr(*orden, "--upgrade", *args)
    if r.returncode:
        raise RuntimeError("No se pudo actualizar:\n" + r.stderr[-400:])


principal = None


def cerrar_todo():
    if principal and principal.poll() is None:
        principal.terminate()
    elif not principal:
        servidor.shutdown()


def atender(que, d):
    global ultimo_copiado
    if que == "listo":
        return [version()] + buscar(False)
    if que == "mirar":
        texto = copiado()
        if texto != ultimo_copiado and len(texto) < 300 and re.match(YOUTUBE, texto):
            ultimo_copiado = texto
            return [{"evento": "enlace", "texto": texto}]
        ultimo_copiado = texto
    elif que == "archivo":
        rutas = elegir("--multiple", "--file-filter=Audio y video | *.mp3 *.mp4 *.m4a *.wav *.flac *.ogg *.opus *.aac *.wma *.mkv *.webm *.avi *.mov",
                       "--file-filter=Todos los archivos | *")
        if rutas:
            return [{"evento": "archivos", "rutas": rutas}]
    elif que == "importar":
        r = elegir("--file-filter=Letra | *.lrc *.txt")
        if r:
            b = Path(r[0])
            if b.stat().st_size > 1000000:
                raise RuntimeError("Ese archivo es demasiado grande para ser una letra.")
            try:
                t = b.read_text(encoding="utf-8-sig")
            except UnicodeDecodeError:
                t = b.read_text(encoding="latin-1")
            return [{"evento": "letra", "texto": t}]
    elif que == "exportar":
        a = destino(d.get("nombre", "letra.lrc"), carpeta_usuario("DOCUMENTS"))
        if a:
            a.write_text(d.get("texto", ""), encoding="utf-8")
            return [{"evento": "aviso", "texto": "Letra guardada"}]
    elif que == "copiar":
        origen = de_cancion(d.get("job"), d.get("archivo", ""))
        a = destino(d.get("nombre", "karaoke.mp4"), carpeta_usuario("VIDEOS"))
        if a:
            shutil.copyfile(origen, a)
            return [{"evento": "aviso", "texto": "Video guardado"}]
    elif que == "mostrar":
        suelto("xdg-open", str(de_cancion(d.get("job"), d.get("archivo", "")).parent))
    elif que == "carpeta":
        suelto("xdg-open", str(de_cancion(d["job"]) if d.get("job") else base.TRABAJOS))
    elif que == "registro":
        suelto("xdg-open", str(CASA / "registro.txt"))
    elif que == "web":
        suelto("xdg-open", "https://kadmiel.cl/KaraSonic")
    elif que == "firewall":
        if not shutil.which("ufw"):
            return [{"evento": "aviso", "texto": "Si el celular no conecta, permite el puerto 8765 (TCP y UDP) en tu firewall"}]
        ok = correr("pkexec", "ufw", "allow", "8765").returncode == 0
        return [{"evento": "aviso", "texto": "Listo: el firewall permite conectar el celular" if ok else "No se cambió el firewall"}]
    elif que in ("buscar", "revisar"):
        return buscar(que == "buscar")
    elif que == "actualizar":
        actualizar()
    elif que == "ytdlp":
        global reabrir
        pip("yt-dlp[default]")
        reabrir = True
        threading.Timer(0.5, cerrar_todo).start()
    return []


@app.post("/anfitrion")
def anfitrion():
    global visto
    if request.origin and request.origin != request.host_url.rstrip("/"):
        abort(403)
    visto = time.monotonic()
    d = request.get_json()
    try:
        return jsonify(eventos=atender(str(d.get("que", "")), d))
    except Exception as e:
        return jsonify(eventos=[{"evento": "aviso", "texto": str(e)}])


def pagina():
    html = (APP / "static" / "pc.html").read_text(encoding="utf-8")
    html = html.replace("<script>", "<script>window.ANFITRION=true</script>\n<script>", 1)
    return app.response_class(html, mimetype="text/html", headers={"Cache-Control": "no-store"})


app.view_functions["inicio"] = pagina


@app.before_request
def anotar_visita():
    global visto
    visto = time.monotonic()


def vigilar_pestana():
    """Sin un navegador tipo Chrome no se sabe cuándo se cerró la pestaña: se apaga tras un rato sin noticias."""
    while True:
        time.sleep(10)
        if time.monotonic() - visto > 120 and not any(e.get("ocupado") for e in list(pc.estados.values())):
            servidor.shutdown()
            return


def matar_hijos(de):
    """Todo lo que el motor haya lanzado. No se usa Cancelar, porque eso borraría la canción a medias."""
    for tarea in Path(f"/proc/{de}/task").glob("*/children"):
        try:
            hijos = tarea.read_text().split()
        except OSError:
            continue
        for h in map(int, hijos):
            if (principal and h == principal.pid) or (pantalla and h == pantalla.pid):
                continue
            matar_hijos(h)
            try:
                os.kill(h, signal.SIGKILL)
            except OSError:
                pass


def main():
    global servidor, principal
    candado = open(CASA / ".abierto", "w")
    try:
        fcntl.flock(candado, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        avisar("KaraSonic", "Ya está abierto")
        print("KaraSonic ya está abierto")
        return
    base.TRABAJOS.mkdir(parents=True, exist_ok=True)
    logging.getLogger("werkzeug").setLevel(logging.WARNING)
    servidor = make_server("127.0.0.1", int(os.environ.get("KARAOKE_PUERTO", "0")), app, threaded=True)
    url = f"http://127.0.0.1:{servidor.server_port}"
    pc.preparar_sala(servidor.server_port)
    sala.abrir_pantalla = abrir_pantalla
    if (pc.leer(pc.DATOS) or {}).get("celular"):
        try:
            pc.movil.activar(base)
        except (OSError, SystemExit) as e:
            print("No pude activar el control desde el celular:", e, flush=True)
    pc.reanudar()
    threading.Thread(target=sin_dormir, daemon=True).start()
    hilo = threading.Thread(target=servidor.serve_forever, daemon=True)
    hilo.start()
    print(f"KaraSonic {VERSION} en {url}", flush=True)
    abierta = False
    if navegador():
        principal = ventana(url + "/", "perfil", "--window-size=1100,760")
        desde = time.monotonic()
        codigo = principal.wait()
        abierta = codigo == 0 or time.monotonic() - desde > 15  # si no llegó a abrirse, queda la pestaña normal
        if abierta:
            time.sleep(2)  # lo último que la página alcanza a guardar
            servidor.shutdown()
        else:
            print(f"El navegador no abrió la ventana (código {codigo})", flush=True)
            principal = None
    if not abierta:
        webbrowser.open(url + "/")
        threading.Thread(target=vigilar_pestana, daemon=True).start()
        hilo.join()
    if pantalla and pantalla.poll() is None:
        pantalla.terminate()
    matar_hijos(os.getpid())  # que no queden Demucs ni FFmpeg sueltos; al abrir se retoma
    candado.close()
    if reabrir:
        os.execv(sys.executable, [sys.executable, str(Path(__file__).resolve())])
    os._exit(0)


if __name__ == "__main__":
    main()
