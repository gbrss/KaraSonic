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

candado = threading.RLock()
ida = {}  # la entrada que está en curso


class Fallo(Exception):
    """Un problema que se le explica a la persona. Sin código es pasajero: conviene intentarlo otra vez."""

    def __init__(self, texto, codigo=400):
        super().__init__(texto)
        self.codigo = codigo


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


def cambiar_cuenta(hacer):
    """Varios hilos anotan cosas en la cuenta: se lee y se escribe de una vez."""
    with candado:
        c = cuenta()
        if c:
            hacer(c)
            guardar_cuenta(c)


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
        raise Fallo(texto, 0 if e.code >= 500 else e.code) from None
    except (OSError, ValueError):
        raise Fallo("No pude conectar con la comunidad. Revisa tu internet e intenta de nuevo.", 0) from None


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


def alinear(mias, fuente):
    """Para letras cortadas distinto: compara las dos palabra por palabra y dice, por cada línea propia, qué tramo es."""
    suyas = [(i, a, p) for i, l in enumerate(fuente) for a, x in enumerate(l.split()) if (p := letras.norm(x))]
    propias = [(n, p) for n, (_, _, texto) in enumerate(mias) for p in palabras(texto)]
    par = {}
    for a, b, largo in difflib.SequenceMatcher(None, [p for _, p in propias], [p for *_, p in suyas], autojunk=False).get_matching_blocks():
        par.update((a + k, b + k) for k in range(largo))
    donde = {}
    for k, (n, _) in enumerate(propias):
        donde.setdefault(n, []).append(k)
    res = {}
    for n, ks in donde.items():
        dan = [k for k in ks if k in par]
        if len(dan) < max(2, len(ks) * 0.55):
            continue
        # Las palabras mal oídas de los bordes también cuentan, sin pisar lo que es de las líneas vecinas
        ini = max(par[dan[0]] - (dan[0] - ks[0]), max((j for k, j in par.items() if k < ks[0]), default=-1) + 1)
        fin = min(par[dan[-1]] + (ks[-1] - dan[-1]), min((j for k, j in par.items() if k > ks[-1]), default=len(suyas)) - 1)
        if not 0.6 <= (fin - ini + 1) / len(ks) <= 1.6:
            continue
        tramos = {}
        for i, a, _ in suyas[ini:fin + 1]:
            tramos.setdefault(i, []).append(a)
        res[n] = ([[i, min(a), max(a) + 1] if min(a) or max(a) + 1 < len(fuente[i].split()) else [i] for i, a in tramos.items()],
                  [len(a) for a in tramos.values()], [p for *_, p in suyas[ini:fin + 1]])
    return res


def ubicar(filas, fuente):
    """Busca cada línea propia en la letra de LRCLIB. Devuelve (líneas numeradas, cambiadas, las que no están)."""
    mias = [(t, *letras.separar_voz(x)) for t, x in filas]
    suyas = [palabras(l) for l in fuente]
    unidas = [" ".join(p) for p in suyas]
    res, cambiadas, faltan, alineadas = [], [], [], None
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
        if alineadas is None:
            alineadas = alinear(mias, fuente)
        if parecido[0] >= 0.75 and abs(len(p) - len(suyas[i])) <= (0 if n in alineadas else 2):
            res.append([t, voz, i])
            cambiadas.append(texto)
            continue
        if n not in alineadas:
            faltan.append(texto)
            continue
        # Una línea propia puede ser el final de una y el comienzo de otra: el tiempo se reparte según sus palabras
        partes, largos, suenan = alineadas[n]
        sigue = mias[n + 1][0] if n + 1 < len(mias) else t + 60
        dura, van = min(sigue - t, 0.6 * sum(largos)), 0
        for parte, largo in zip(partes, largos):
            res.append([round(t + dura * van / sum(largos), 2), voz, *parte])
            van += largo
        if suenan != p:
            cambiadas.append(texto)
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
    if cambios.get("comunidad"):
        cambios["comunidad"] = {**cambios["comunidad"], "letra": huella_letra(cambios)}  # para saber si después la mejoran
    fuentes = {**info.get("fuentes", {}), "propia": cambios.get("letra") or info.get("letra", "")}
    return motor.guardar_info(carpeta, **{**cambios, "letra_fuente": "propia", "fuentes": fuentes})


# ---------- Compartir ----------

def id_video(info):
    fuente = info.get("fuente") or ""
    m = motor.ID_VIDEO.search(fuente) if fuente.startswith("http") else None
    return m[1] if m else ""


def huella(que):
    return hashlib.sha256(json.dumps(que, sort_keys=True).encode()).hexdigest()[:16]


def huella_letra(info):
    return huella([(round(t, 2), x) for t, x in letras.leer_lrc(info.get("letra") or "")])


def huella_de(info):
    return huella([huella_letra(info)] + [info.get(k) for k in ESTILO])


def ajena(info):
    """Vino de la comunidad y sigue igual: compartirla otra vez no aporta nada."""
    c = info.get("comunidad") or {}
    return bool(c.get("letra")) and c["letra"] == huella_letra(info)


def grabacion(info):
    t = info.get("titulo", "").lower()
    return "en vivo" if re.search(r"en vivo|en directo|\blive\b", t) else "acústica" if re.search(r"ac[uú]stic", t) else "estudio"


def apta(info):
    """Lo que se puede saber sin internet. Devuelve las líneas con su tiempo, o explica qué le falta."""
    if not id_video(info):
        raise Fallo("Solo se pueden compartir canciones de YouTube: los archivos de tu PC no los tiene nadie más.")
    crudas = [l for l in info.get("letra", "").splitlines() if l.strip()]
    filas = letras.leer_lrc(info.get("letra", ""))
    if len(filas) < len(crudas):
        raise Fallo("Hay líneas sin sincronizar. Termina la letra antes de compartirla.")
    if len([1 for _, t in filas if t]) < 4:
        raise Fallo("La letra es demasiado corta para compartirla.")
    return filas


def nombres(r, partes):
    """Artista y canción. En LRCLIB a veces vienen juntos en los dos campos, como «Take On Me - A-Ha»."""
    trozos = lambda x: [t.strip() for t in re.split(r"\s+[-–—|]\s+", x or "") if t.strip()]
    igual = lambda a, b: "".join(palabras(a)) == "".join(palabras(b))
    artista, cancion = trozos(r.get("artistName")), trozos(r.get("trackName"))
    if len(artista) > 1:  # el título del video dice cuál de los dos es el artista
        artista = [a for a in artista if len(partes) > 1 and igual(a, partes[0])] or [a for a in artista if not any(igual(a, c) for c in cancion)] or artista
    artista = artista[0] if artista else ""
    if len(cancion) > 1:
        cancion = [c for c in cancion if not igual(c, artista)] or cancion
    cancion = " - ".join(cancion)
    return artista, re.sub(r"(?i)\s*[\(\[][^\)\]]*\b(audio|video|lyrics?|letra|official|oficial|hd|4k)\b[^\)\]]*[\)\]]", "", cancion).strip() or cancion


def revisar(carpeta, titulo="", artista=""):
    """Qué se va a compartir y qué no. Elige la letra de LRCLIB que más calza con la de aquí."""
    info = motor.leer_info(carpeta)
    filas = apta(info)
    total = len([1 for _, t in filas if t])
    limpio = re.sub(r"[\(\[].*?[\)\]]", "", info.get("titulo", ""))
    limpio = re.sub(r"(?i)\b(official|video|oficial|lyrics?|letra|audio|hd|4k)\b|\|.*$", "", limpio).strip(" -")
    partes = limpio.split(" - ", 1)
    dice = set(palabras(f"{artista} {info.get('titulo', '')}"))
    escrito = f"{artista} {titulo}".strip()
    mejor = None
    # Si con el nombre completo no aparece, se prueba solo con el de la canción, pero entonces el artista tiene que calzar
    for solo, texto in enumerate([escrito] if escrito else dict.fromkeys([limpio.replace(" - ", " "), partes[-1]])):
        try:
            registros = lrclib("search?q=" + urllib.parse.quote(texto))
        except (OSError, ValueError):
            raise Fallo("LRCLIB no responde. Intenta de nuevo en un rato.", 0) from None
        for r in registros[:12]:
            conocido = bool(dice & set(palabras(r.get("artistName") or "")))
            if solo and not conocido:
                continue
            lineas, cambiadas, faltan = ubicar(filas, lineas_de(r))
            nota = (len(faltan), not conocido, " - " in f"{r.get('artistName')} {r.get('trackName')}", len(cambiadas), abs((r.get("duration") or 0) - (info.get("duracion") or 0)))
            if mejor is None or nota < mejor[0]:
                mejor = nota, r, lineas, cambiadas, faltan
        if mejor and len(mejor[4]) <= total * 0.15:
            break
    res = {"titulo": titulo or partes[-1].strip(), "artista": artista or (partes[0].strip() if len(partes) > 1 else ""),
           "lrclib": 0, "lineas": [], "cambiadas": [], "faltan": [], "total": total, "grabacion": grabacion(info)}
    if mejor and len(mejor[4]) <= res["total"] * 0.4:
        _, r, lineas, cambiadas, faltan = mejor
        suyo, nombre = nombres(r, partes)
        res.update(titulo=titulo or nombre or res["titulo"], artista=artista or suyo or res["artista"],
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
        raise Fallo(f"Faltan {len(r['faltan'])} de {r['total']} líneas en LRCLIB, y su texto no se puede publicar por derechos de autor." if r["lrclib"]
                    else "No encontré su letra en LRCLIB.")
    estilo = {k: info[k] for k in ESTILO if info.get(k) not in (None, "")}
    if estilo.get("fondo") == "imagen":
        estilo["fondo"] = "colores"
    res = pedir("preparaciones", {"titulo": r["titulo"], "artista": r["artista"], "video": id_video(info), "duracion": info.get("duracion") or 0,
                                  "grabacion": d.get("grabacion") or r["grabacion"], "propia": propia, "lrclib": r["lrclib"], "lineas": lineas, "estilo": estilo,
                                  "origen": (info.get("comunidad") or {}).get("id")})
    if res.get("ruta"):
        res["url"] = f"{SITIO}/c/{res['ruta']}"

    def anotar(c):
        c.setdefault("compartidas", {})[carpeta.name] = huella_de(info)
        c["no_compartir"] = [v for v in c.get("no_compartir", []) if v != id_video(info)]
    cambiar_cuenta(anotar)
    return res


def dejar(id_, video=""):
    """Deja de compartir una. Si estaba activado compartir solas, esta ya no vuelve a subir."""
    r = pedir("preparaciones/" + urllib.parse.quote(id_, safe=""), metodo="DELETE")
    if video:
        cambiar_cuenta(lambda c: c.update(no_compartir=[*c.get("no_compartir", []), video]))
    return r


def propias(canciones, trabajos):
    """Cada canción de aquí y cómo está frente a la comunidad."""
    subidas = {p["video"]: p for p in pedir("mias")["preparaciones"]}
    hechas, res = cuenta().get("compartidas", {}), []
    for c in canciones:
        info = motor.leer_info(trabajos / c["job"])
        subida = subidas.get(id_video(info))
        try:
            if subida and subida.get("estado") == "oculta":
                raise Fallo("Fue retirada por moderación.")
            if subida and hechas.get(c["job"], huella_de(info)) == huella_de(info):
                estado, detalle = "compartida", ""
            else:
                apta(info)
                estado, detalle = ("ajena", "") if ajena(info) else ("cambiada" if subida else "lista", "")
        except Fallo as e:
            estado, detalle = "no", str(e)
        res.append({**c, "estado": estado, "detalle": detalle})
    return res


class Compartidor(threading.Thread):
    """Comparte de a una, en segundo plano: las que se eligen y, si está activado, las que se van terminando."""

    def __init__(self, trabajos):
        super().__init__(daemon=True)
        self.trabajos, self.cambio, self.fila = trabajos, threading.Condition(), []
        self.estados, self.noticias, self.actual = {}, [], None

    def sumar(self, jobs):
        with self.cambio:
            if not self.fila and not self.actual:
                self.estados = {}
            for j in jobs:
                if j != self.actual and j not in [x for x, _ in self.fila]:
                    self.fila.append((j, False))
                    self.estados[j] = {"estado": "espera", "detalle": ""}
            self.cambio.notify()

    def terminada(self, job):
        """Al crear su video, una canción está lista."""
        if cuenta().get("solas"):
            cambiar_cuenta(lambda c: c.update(por_compartir=[*(j for j in c.get("por_compartir", []) if j != job), job]))
            with self.cambio:
                self.fila.append((job, True))
                self.cambio.notify()

    def avance(self):
        with self.cambio:
            return {"estados": dict(self.estados), "quedan": len([1 for _, sola in self.fila if not sola]) + (self.actual in self.estados)}

    def novedades(self):
        with self.cambio:
            n, self.noticias = self.noticias, []
            return n

    def compartir(self, job, sola):
        info = motor.leer_info(self.trabajos / job)
        if sola and (ajena(info) or id_video(info) in cuenta().get("no_compartir", []) or cuenta().get("compartidas", {}).get(job) == huella_de(info)):
            return None
        for intento in range(2):
            try:
                return compartir(self.trabajos / job, {})
            except Fallo as e:
                if e.codigo or intento:
                    raise
                time.sleep(4)

    def run(self):
        for j in cuenta().get("por_compartir", []):  # quedaron de la vez anterior
            self.fila.append((j, True))
        while True:
            with self.cambio:
                while not self.fila:
                    self.cambio.wait()
                job, sola = self.fila.pop(0)
                self.actual = job
                if not sola:
                    self.estados[job] = {"estado": "subiendo", "detalle": ""}
            if sola and not cuenta():
                continue
            titulo = motor.leer_info(self.trabajos / job).get("titulo", "")
            seguir = True
            try:
                if not cuenta():
                    raise Fallo("Tu sesión se cerró. Vuelve a entrar.", 401)
                r = self.compartir(job, sola)
                fin = {"estado": "votada" if r and r.get("igual") else "compartida", "detalle": f"Ya estaba igual, hecha por {r['igual']}: sumamos tu voto" if r and r.get("igual") else ""}
                if sola and r and not r.get("igual"):
                    self.noticias.append({"job": job, "texto": f"«{titulo}» ya está en la comunidad", "ruta": r.get("ruta", "")})
            except Fallo as e:
                fin = {"estado": "no", "detalle": str(e)}
                seguir = e.codigo not in (0, 401, 429)
                if sola and seguir:
                    self.noticias.append({"job": job, "texto": f"«{titulo}» no se compartió: {str(e)[0].lower()}{str(e)[1:]}", "ruta": ""})
            except Exception as e:  # una canción con problemas no detiene a las demás
                print(f"No se pudo compartir {job}: {e!r}", flush=True)
                fin = {"estado": "no", "detalle": "Algo falló al revisarla."}
            with self.cambio:
                self.actual = None
                if not sola:
                    self.estados[job] = fin
                if not seguir:  # sin conexión, sin sesión o sin cupo: las demás fallarían igual
                    for j, _ in [x for x in self.fila if not x[1]]:
                        self.estados[j] = dict(fin)
                    self.fila = [x for x in self.fila if x[1]] + ([(job, True)] if sola else [])
            if sola and seguir:
                cambiar_cuenta(lambda c: c.update(por_compartir=[j for j in c.get("por_compartir", []) if j != job]))
            if not seguir and self.fila:
                with self.cambio:
                    self.cambio.wait(600)
            time.sleep(0.4)  # LRCLIB es un servicio gratuito: sin apuro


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
            marca = huella(envio)
            if cuenta().get("subidos", {}).get(job) == marca:
                continue
            try:
                pedir("trabajos", envio)
                cambiar_cuenta(lambda c: c.setdefault("subidos", {}).update({job: marca}))
                self.error = ""
            except Fallo as e:
                self.error = str(e)
                self.anotar(job, 120)
                time.sleep(2)
