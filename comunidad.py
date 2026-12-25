"""La comunidad KaraSonic: entrar con Google, respaldar trabajos, y usar o compartir preparaciones.

Lo que viaja son tiempos, voces y estilo. Nunca el audio ni el video, y el texto de la letra solo en el respaldo
privado o si la canción es propia: en las demás se manda qué línea de LRCLIB es, y cada equipo la busca ahí.
"""
import base64
import difflib
import hashlib
import json
import os
import platform
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

import letras
import motor

SITIO = os.environ.get("KARASONIC_COMUNIDAD", "https://karasonic.kadmiel.cl").rstrip("/")
CUENTA = Path(__file__).parent / "cuenta.json"
AGENTE = "KaraSonic (+https://kadmiel.cl/KaraSonic)"
ESTILO = ("color", "color2", "color3", "color4", "tam", "pos", "fondo", "escena", "efectos", "visual", "oscuro", "tono", "adelanto")
RESPALDO = ESTILO + ("nombres", "formato", "calidad", "voz", "mover", "letra", "letra_fuente", "origen", "comunidad")

candado = threading.Lock()
ida = {}  # la entrada que está en curso


class Fallo(Exception):
    """Un problema que se le explica a la persona."""


# ---------- Cuenta ----------

def cuenta():
    try:
        return json.loads(CUENTA.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def guardar_cuenta(datos):
    with candado:
        if not datos:
            CUENTA.unlink(missing_ok=True)
            return
        temporal = CUENTA.with_suffix(".tmp")
        temporal.touch(mode=0o600)
        temporal.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")
        os.replace(temporal, CUENTA)


def pedir(ruta, datos=None, metodo=None):
    llave = cuenta().get("token")
    q = urllib.request.Request(f"{SITIO}/api/{ruta}", method=metodo or ("GET" if datos is None else "POST"),
                               data=None if datos is None else json.dumps(datos).encode(),
                               headers={"User-Agent": AGENTE, "Content-Type": "application/json", **({"Authorization": "Bearer " + llave} if llave else {})})
    try:
        with urllib.request.urlopen(q, timeout=20) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            texto = json.load(e)["error"]
        except (ValueError, KeyError, TypeError):
            texto = "La comunidad no está disponible en este momento."
        if e.code == 401 and llave and not ruta.startswith("conectar"):
            guardar_cuenta({})
            texto = "Tu sesión se cerró. Vuelve a entrar."
        raise Fallo(texto) from None
    except (OSError, ValueError):
        raise Fallo("No pude conectar con la comunidad. Revisa tu internet e intenta de nuevo.") from None


def entrar(puerto):
    """Abre el navegador. El verificador se queda aquí: sin él, el código que vuelve no le sirve a nadie."""
    verificador, estado = secrets.token_urlsafe(48), secrets.token_urlsafe(24)
    reto = base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).rstrip(b"=").decode()
    ida.clear()
    ida.update(verificador=verificador, estado=estado, vence=time.monotonic() + 900)
    url = f"{SITIO}/conectar?" + urllib.parse.urlencode({"reto": reto, "puerto": puerto, "estado": estado, "equipo": platform.node()[:60] or "este PC"})
    return {"url": url, "abierto": webbrowser.open(url)}


def volver(codigo, estado):
    if not ida or time.monotonic() > ida["vence"] or not secrets.compare_digest(estado, ida["estado"]):
        raise Fallo("Esa entrada venció. Pulsa Entrar otra vez en KaraSonic.")
    verificador = ida["verificador"]
    ida.clear()
    r = pedir("conectar", {"codigo": codigo, "verificador": verificador, "equipo": platform.node()[:60] or "KaraSonic"})
    guardar_cuenta({"token": r["token"], "apodo": r["apodo"], "respaldo": False})


def salir():
    try:
        pedir("yo", metodo="DELETE")
    except Fallo:
        pass  # sin internet igual se cierra aquí
    guardar_cuenta({})


# ---------- Letra ----------

def lrclib(ruta):
    q = urllib.request.Request("https://lrclib.net/api/" + ruta, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(q, timeout=20) as r:
        return json.load(r)


def lineas_de(registro):
    """Las líneas con texto de una letra de LRCLIB, siempre en el mismo orden: su número es lo que se comparte."""
    if registro.get("syncedLyrics"):
        return [t for _, t in letras.leer_lrc(registro["syncedLyrics"]) if t]
    return [l.strip() for l in (registro.get("plainLyrics") or "").splitlines() if l.strip()]


def palabras(texto):
    return [p for p in (letras.norm(x) for x in texto.split()) if p]


def ubicar(filas, fuente):
    """Busca cada línea propia en la letra de LRCLIB. Devuelve (líneas numeradas, cambiadas, las que no están)."""
    mias = [(t, *letras.separar_voz(x)) for t, x in filas]
    suyas = [palabras(l) for l in fuente]
    unidas = [" ".join(p) for p in suyas]
    res, cambiadas, faltan = [], [], []
    for n, (t, voz, texto) in enumerate(mias):
        t = round(t, 2)
        p = palabras(texto)
        if not p:
            res.append([t, voz, -1])
            continue
        lugar = n / max(1, len(mias)) * len(suyas)  # los estribillos se repiten: gana el más cercano
        cerca = lambda i: abs(i - lugar)
        junto = " ".join(p)
        iguales = [i for i, u in enumerate(unidas) if u == junto]
        if iguales:
            res.append([t, voz, min(iguales, key=cerca)])
            continue
        # Una línea repartida entre voces: es un tramo seguido de otra más larga
        tramos = [(i, a) for i, s in enumerate(suyas) if len(s) > len(p) for a in range(len(s) - len(p) + 1) if s[a:a + len(p)] == p]
        if tramos and len(fuente[(m := min(tramos, key=lambda x: cerca(x[0])))[0]].split()) == len(suyas[m[0]]):
            res.append([t, voz, m[0], m[1], m[1] + len(p)])
            continue
        parecido, i = max(((difflib.SequenceMatcher(None, junto, u, autojunk=False).ratio(), -cerca(k)), k) for k, u in enumerate(unidas)) if unidas else ((0, 0), 0)
        if parecido[0] >= 0.75 and abs(len(p) - len(suyas[i])) <= 2:
            res.append([t, voz, i])
            cambiadas.append(texto)
        else:
            faltan.append(texto)
    return res, cambiadas, faltan


def armar_letra(datos):
    """La letra con sus tiempos, lista para KaraSonic, a partir de lo que llegó de la comunidad."""
    fuente = []
    if datos["lrclib"]:
        try:
            fuente = [l.split() for l in lineas_de(lrclib(f"get/{int(datos['lrclib'])}"))]
        except (OSError, ValueError):
            raise Fallo("No pude traer la letra de LRCLIB. Intenta de nuevo en un rato.") from None
    filas = []
    for l in datos["lineas"]:
        if l[2] < 0:
            texto = str(l[3]) if len(l) == 4 else ""
        elif l[2] < len(fuente):
            texto = " ".join(fuente[l[2]][l[3]:l[4]] if len(l) == 5 else fuente[l[2]])
        else:
            raise Fallo("La letra de LRCLIB cambió y esta preparación ya no calza con ella.")
        texto = texto.replace("{", "(").replace("}", ")")
        filas.append(letras.marca(float(l[0])) + (f" {{{int(l[1])}}} {texto}" if texto and l[1] > 1 else f" {texto}" if texto else ""))
    return "\n".join(filas)


# ---------- Usar ----------

def receta(id_):
    p = pedir("preparaciones/" + urllib.parse.quote(id_, safe=""))
    return {"titulo": f"{p['artista']} - {p['titulo']}", "video": p["video"],
            "cambios": {**{k: v for k, v in p["datos"]["estilo"].items() if k in ESTILO}, "letra": armar_letra(p["datos"]),
                        "origen": f"Preparada por {p['autor']} en la comunidad", "comunidad": {"id": p["id"], "autor": p["autor"]}}}


def receta_trabajo(id_, version=None):
    t = pedir(f"trabajos/{urllib.parse.quote(id_, safe='')}" + (f"?version={int(version)}" if version else ""))
    return {"titulo": t["titulo"], "clave": t["clave"], "video": t["clave"][3:] if t["clave"].startswith("yt:") else "",
            "cambios": {k: v for k, v in t["datos"].items() if k in RESPALDO}}


def aplicar(carpeta, cambios):
    """Pone la letra y el estilo en una canción ya preparada. La letra que tenía queda en sus fuentes."""
    info = motor.leer_info(carpeta)
    cambios = dict(cambios)
    if info.get("hay_video") is False and cambios.get("fondo") == "video":
        cambios["fondo"] = "colores"
    if cambios.get("fondo") == "imagen":
        cambios["fondo"] = "colores"  # la imagen se quedó en el otro equipo
    fuentes = {**info.get("fuentes", {}), "propia": cambios.get("letra") or info.get("letra", "")}
    return motor.guardar_info(carpeta, **{**cambios, "letra_fuente": "propia", "fuentes": fuentes})


# ---------- Compartir ----------

def id_video(info):
    fuente = info.get("fuente") or ""
    m = motor.ID_VIDEO.search(fuente) if fuente.startswith("http") else None
    return m[1] if m else ""


def revisar(carpeta, titulo="", artista=""):
    """Qué se va a compartir y qué no. Elige la letra de LRCLIB que más calza con la de aquí."""
    info = motor.leer_info(carpeta)
    if not id_video(info):
        raise Fallo("Solo se pueden compartir canciones de YouTube: los archivos de tu PC no los tiene nadie más.")
    crudas = [l for l in info.get("letra", "").splitlines() if l.strip()]
    filas = letras.leer_lrc(info.get("letra", ""))
    if len(filas) < len(crudas):
        raise Fallo("Hay líneas sin sincronizar. Termina la letra antes de compartirla.")
    if len([1 for _, t in filas if t]) < 4:
        raise Fallo("La letra es demasiado corta para compartirla.")
    limpio = re.sub(r"[\(\[].*?[\)\]]", "", info.get("titulo", ""))
    limpio = re.sub(r"(?i)\b(official|video|oficial|lyrics?|letra|audio|hd|4k)\b|\|.*$", "", limpio).strip(" -")
    texto = f"{artista} {titulo}".strip() or limpio.replace(" - ", " ")
    try:
        registros = lrclib("search?q=" + urllib.parse.quote(texto))
    except (OSError, ValueError):
        raise Fallo("LRCLIB no responde. Intenta de nuevo en un rato.") from None
    mejor = None
    for r in registros[:12]:
        lineas, cambiadas, faltan = ubicar(filas, lineas_de(r))
        nota = (len(faltan), len(cambiadas), abs((r.get("duration") or 0) - (info.get("duracion") or 0)))
        if mejor is None or nota < mejor[0]:
            mejor = nota, r, lineas, cambiadas, faltan
    partes = limpio.split(" - ", 1)
    res = {"titulo": titulo or partes[-1].strip(), "artista": artista or (partes[0].strip() if len(partes) > 1 else ""),
           "lrclib": 0, "lineas": [], "cambiadas": [], "faltan": [], "total": len([1 for _, t in filas if t])}
    if mejor and len(mejor[4]) <= res["total"] * 0.4:
        _, r, lineas, cambiadas, faltan = mejor
        res.update(titulo=titulo or r.get("trackName") or res["titulo"], artista=artista or r.get("artistName") or res["artista"],
                   lrclib=r["id"], lineas=lineas, cambiadas=cambiadas, faltan=faltan)
    # Se puede compartir si casi toda la letra está en LRCLIB
    res["puede"] = bool(res["lrclib"]) and len(res["faltan"]) <= res["total"] * 0.15
    return res


def compartir(carpeta, d):
    info = motor.leer_info(carpeta)
    r = revisar(carpeta, str(d.get("titulo", ""))[:120], str(d.get("artista", ""))[:120])
    propia = d.get("propia") is True
    if propia:
        lineas = [[round(t, 2), *(lambda v, x: (v, -1, x))(*letras.separar_voz(x))] for t, x in letras.leer_lrc(info["letra"])]
    elif r["puede"]:
        lineas = r["lineas"]
    else:
        raise Fallo("Esta letra no está completa en LRCLIB, y por derechos de autor no se puede publicar su texto.")
    estilo = {k: info[k] for k in ESTILO if info.get(k) not in (None, "")}
    if estilo.get("fondo") == "imagen":
        estilo["fondo"] = "colores"
    res = pedir("preparaciones", {"titulo": r["titulo"], "artista": r["artista"], "video": id_video(info), "duracion": info.get("duracion") or 0,
                                  "grabacion": d.get("grabacion"), "propia": propia, "lrclib": r["lrclib"], "lineas": lineas, "estilo": estilo,
                                  "origen": (info.get("comunidad") or {}).get("id")})
    if res.get("ruta"):
        res["url"] = f"{SITIO}/c/{res['ruta']}"
    return res


# ---------- Respaldo ----------

def clave(info):
    v = id_video(info)
    return "yt:" + v if v else "archivo:" + info.get("titulo", "")[:180]


class Respaldo(threading.Thread):
    """Sube los cambios un momento después de guardarlos. Si no hay internet, insiste más tarde."""

    def __init__(self, trabajos):
        super().__init__(daemon=True)
        self.trabajos, self.cambio, self.pendientes, self.error = trabajos, threading.Condition(), {}, ""

    def anotar(self, job, espera=6):
        if cuenta().get("respaldo"):
            with self.cambio:
                self.pendientes[job] = time.monotonic() + espera
                self.cambio.notify()

    def todo(self):
        for c in self.trabajos.glob("*/info.json"):
            self.anotar(c.parent.name, 0)

    def run(self):
        while True:
            with self.cambio:
                while not self.pendientes or min(self.pendientes.values()) > time.monotonic():
                    self.cambio.wait(max(0.1, min(self.pendientes.values()) - time.monotonic()) if self.pendientes else None)
                job = min(self.pendientes, key=self.pendientes.get)
                del self.pendientes[job]
            if not cuenta().get("respaldo"):
                self.pendientes.clear()
                continue
            info = motor.leer_info(self.trabajos / job)
            if not info.get("letra"):
                continue
            envio = {"clave": clave(info), "titulo": info.get("titulo", ""), "duracion": info.get("duracion") or 0,
                     "datos": {k: info[k] for k in RESPALDO if k in info}}
            huella = hashlib.sha256(json.dumps(envio, sort_keys=True).encode()).hexdigest()[:16]
            if cuenta().get("subidos", {}).get(job) == huella:
                continue
            try:
                pedir("trabajos", envio)
                c = cuenta()
                if c:
                    guardar_cuenta({**c, "subidos": {**c.get("subidos", {}), job: huella}})
                self.error = ""
            except Fallo as e:
                self.error = str(e)
                self.anotar(job, 120)
                time.sleep(2)
