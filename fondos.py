"""Fondos animados: pantallas, imagen propia y efectos, dibujados como un video que se repite sin cortes.

El mismo dibujo sirve para la vista previa y para el video final. Todo movimiento completa un número entero
de vueltas en DURA segundos; por eso el final empalma con el principio.
"""
import hashlib
import json
import math
import os
import subprocess

import numpy as np

DURA, FPS = 12, 30
ESCENAS = {"aurora": "Aurora", "estrellas": "Noche estrellada", "escenario": "Escenario", "synthwave": "Synthwave",
           "oceano": "Mar profundo", "brasas": "Brasas", "ciudad": "Luces de ciudad", "neon": "Túnel de neón"}
EFECTOS = {"destellos": "Destellos", "confeti": "Confeti", "nieve": "Nieve", "lluvia": "Lluvia", "burbujas": "Burbujas",
           "corazones": "Corazones", "notas": "Notas musicales", "luciernagas": "Luciérnagas"}
VERSION = 1  # al cambiar un dibujo, se descartan los guardados
OCULTA = {"creationflags": 0x08000000} if os.name == "nt" else {}
TAU = 2 * math.pi


def color(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], np.float32)


def degradado(an, al, *paradas):
    """Degradado vertical. paradas: (posición 0..1, "rrggbb")."""
    y = np.linspace(0, 1, al)
    canales = [np.interp(y, [p for p, _ in paradas], [color(c)[i] for _, c in paradas]) for i in range(3)]
    return np.repeat(np.stack(canales, -1).astype(np.float32)[:, None, :], an, 1)


def ampliar(img, an, al):
    """Agranda con interpolación lineal: lo suave se calcula en pequeño, que es mucho más rápido."""
    h, w = img.shape[:2]
    y, x = np.linspace(0, h - 1, al), np.linspace(0, w - 1, an)
    y0, x0 = y.astype(int), x.astype(int)
    y1, x1 = np.minimum(y0 + 1, h - 1), np.minimum(x0 + 1, w - 1)
    fy, fx = (y - y0).astype(np.float32)[:, None, None], (x - x0).astype(np.float32)[None, :, None]
    filas = img[y0] * (1 - fy) + img[y1] * fy
    return filas[:, x0] * (1 - fx) + filas[:, x1] * fx


def malla(an, al):
    y, x = np.mgrid[0:al, 0:an].astype(np.float32)
    return x, y


def luz(cuadro, capa):
    """Suma luz sin quemar (pantalla)."""
    cuadro += capa * (1 - cuadro)


def pintar(cuadro, x, y, mascara, tono, fuerza=1.0):
    """Estampa una forma (máscara 0..1) centrada en x, y."""
    h, w = mascara.shape
    x0, y0 = int(x - w / 2), int(y - h / 2)
    ax, ay = max(0, -x0), max(0, -y0)
    bx, by = min(w, cuadro.shape[1] - x0), min(h, cuadro.shape[0] - y0)
    if bx <= ax or by <= ay:
        return
    zona = cuadro[y0 + ay:y0 + by, x0 + ax:x0 + bx]
    a = mascara[ay:by, ax:bx, None] * fuerza
    zona += (tono - zona) * a


def disco(r, suave=1.0):
    r = max(1.0, r)
    lado = int(r * 2 + 3)
    x, y = malla(lado, lado)
    d = np.hypot(x - lado / 2, y - lado / 2)
    return np.clip((r - d) / max(1.0, r * suave) + (0.5 if suave < 0.2 else 0), 0, 1)


def forma(nombre, r):
    lado = int(r * 2.6) | 1
    x, y = malla(lado, lado)
    u, v = (x - lado / 2) / r, (y - lado / 2) / r
    borde = lambda d: np.clip(0.5 - d * r, 0, 1)
    if nombre == "corazon":
        a, b = u * 1.15, -v * 1.15 + 0.12
        return borde(((a * a + b * b - 1) ** 3 - a * a * b ** 3) * 0.6)
    if nombre == "nota":
        cabeza = borde(np.hypot((u + 0.35 + (v - 0.6) * 0.35) / 1.3, v - 0.6) - 0.36)
        palo = borde(np.maximum(np.abs(u - 0.06) - 0.09, np.abs(v + 0.18) - 0.82))
        bandera = borde(np.maximum(np.abs(v + 0.78 - (u - 0.1) * 0.75) - 0.17, np.abs(u - 0.4) - 0.34))
        return np.maximum(np.maximum(cabeza, palo), bandera)
    if nombre == "destello":
        rayos = np.clip(1 - np.abs(u) * 9 - np.abs(v), 0, 1) + np.clip(1 - np.abs(v) * 9 - np.abs(u), 0, 1)
        return np.clip(rayos + np.clip(0.28 - np.hypot(u, v), 0, 1) * 3, 0, 1).astype(np.float32)
    if nombre == "burbuja":
        d = np.hypot(u, v)
        aro = np.clip(1 - np.abs(d - 0.9) * r * 0.5, 0, 1) * 0.8
        brillo = np.clip(0.28 - np.hypot(u + 0.35, v + 0.38), 0, 1) * 4
        return np.clip(aro + brillo + (d < 0.9) * 0.08, 0, 1).astype(np.float32)
    raise ValueError(nombre)


def azar(semilla):
    return np.random.default_rng(semilla)


# ---------- Efectos: cada uno devuelve una función dibujar(cuadro, t) con t de 0 a 1 ----------

def densidad(an, al):
    """Cuántas piezas por pantalla: depende de la forma, no del tamaño, para que la vista previa sea igual al video."""
    return max(an, al) / min(an, al) * 9 / 16


def efecto(nombre, an, al):
    k = min(an, al) / 720  # medidas pensadas para 720
    r = azar(100 + list(EFECTOS).index(nombre))

    def cuantos(n):
        return max(6, int(n * densidad(an, al)))

    if nombre in ("nieve", "burbujas", "corazones", "notas"):
        n, radios, vueltas, sube = {"nieve": (170, (2, 7), (1, 3), False), "burbujas": (38, (8, 34), (1, 3), True),
                                    "corazones": (24, (10, 24), (1, 2), True), "notas": (22, (14, 28), (1, 2), True)}[nombre]
        tonos = {"nieve": ["ffffff"], "burbujas": ["bfe9ff", "ffffff", "9ffcff"], "corazones": ["ff4d7d", "ff8fb1", "e0245e"],
                 "notas": ["ffd166", "7ae7ff", "c59bff", "ff8fab"]}[nombre]
        piezas = []
        for _ in range(cuantos(n)):
            radio = r.uniform(*radios) * k
            mascara = disco(radio, 0.7) if nombre == "nieve" else forma({"burbujas": "burbuja", "corazones": "corazon", "notas": "nota"}[nombre], radio)
            piezas.append((r.uniform(0, an), r.uniform(0, 1), int(r.integers(vueltas[0], vueltas[1] + 1)), mascara, color(r.choice(tonos)),
                           r.uniform(10, 45) * k, int(r.integers(1, 4)), r.uniform(0, TAU), r.uniform(0.55, 0.95)))

        def dibujar(c, t):
            for x, y0, v, m, tono, vaiven, f, fase, a in piezas:
                p = (y0 + t * v) % 1
                if sube:
                    p = 1 - p
                alto = m.shape[0]
                pintar(c, x + vaiven * math.sin(TAU * f * t + fase), p * (al + 2 * alto) - alto, m, tono, a)
    elif nombre == "lluvia":
        gotas = [(r.uniform(0, an * 1.2), r.uniform(0, 1), int(r.integers(9, 16)), int(r.uniform(14, 34) * k), r.uniform(0.4, 0.85))
                 for _ in range(cuantos(220))]
        trazos = {}
        for *_, largo, _a in gotas:
            if largo not in trazos:
                m = np.zeros((largo, largo // 4 + 2), np.float32)
                for i in range(largo):
                    j = int((1 - i / largo) * (largo // 4))
                    m[i, j:j + 2] = i / largo
                trazos[largo] = m
        tono = color("cfe6ff")

        def dibujar(c, t):
            for x, y0, v, largo, a in gotas:
                p = (y0 + t * v) % 1
                pintar(c, x - p * al * 0.25, p * (al + 2 * largo) - largo, trazos[largo], tono, a)
    elif nombre == "confeti":
        tonos = [color(h) for h in ("ff3b6b", "ffd60a", "2dd4bf", "8b5cf6", "38bdf8", "ff8a00")]
        giros = []
        for g in range(24):  # el papelito girando: se calcula una vez
            lado = int(22 * k) | 1
            x, y = malla(lado, lado)
            u, v = x - lado / 2, y - lado / 2
            ang = TAU * g / 24
            a, b = u * math.cos(ang) + v * math.sin(ang), -u * math.sin(ang) + v * math.cos(ang)
            ancho = max(1.2, 8 * k * abs(math.cos(ang * 2)))
            giros.append(np.clip(ancho - np.abs(a), 0, 1) * np.clip(4.5 * k - np.abs(b), 0, 1))
        piezas = [(r.uniform(0, an), r.uniform(0, 1), int(r.integers(1, 4)), tonos[int(r.integers(len(tonos)))],
                   int(r.integers(2, 7)), int(r.integers(24)), r.uniform(10, 50) * k) for _ in range(cuantos(120))]

        def dibujar(c, t):
            for x, y0, v, tono, gira, fase, vaiven in piezas:
                p = (y0 + t * v) % 1
                pintar(c, x + vaiven * math.sin(TAU * 2 * t + fase), p * (al + 40) - 20, giros[(int(t * gira * 24) + fase) % 24], tono)
    elif nombre == "destellos":
        piezas = [(r.uniform(0, an), r.uniform(0, al), forma("destello", r.uniform(9, 26) * k), int(r.integers(3, 9)), r.uniform(0, 1),
                   color(r.choice(["ffffff", "fff3b0", "bde0ff"]))) for _ in range(cuantos(60))]

        def dibujar(c, t):
            for x, y, m, f, fase, tono in piezas:
                a = max(0.0, math.sin(TAU * (f * t + fase))) ** 3
                if a > 0.03:
                    pintar(c, x, y, m, tono, a)
    else:  # luciernagas
        punto, halo = disco(3.5 * k, 0.6), disco(18 * k, 1.0) ** 2
        tono, resplandor = color("fff7a8"), color("c8ff3d")
        piezas = [(r.uniform(0, an), r.uniform(0, al), r.uniform(30, 120) * k, int(r.integers(1, 3)), int(r.integers(1, 4)),
                   r.uniform(0, TAU), int(r.integers(2, 6))) for _ in range(cuantos(45))]

        def dibujar(c, t):
            for x, y, amp, fx, fy, fase, f in piezas:
                px, py = x + amp * math.sin(TAU * fx * t + fase), y + amp * 0.6 * math.cos(TAU * fy * t + fase * 2)
                a = 0.55 + 0.45 * math.sin(TAU * f * t + fase)
                pintar(c, px, py, halo, resplandor, a * 0.55)
                pintar(c, px, py, punto, tono, a)
    return dibujar


# ---------- Pantallas: cada una devuelve cuadro(t) ----------

def manchas(an, al, fondo, focos):
    """Nubes de color que se mueven despacio."""
    w, h = an // 10, al // 10
    x, y = malla(w, h)
    base = np.ones((h, w, 3), np.float32) * color(fondo)

    def en(t):
        img = base.copy()
        for i, (tono, cx, cy, radio) in enumerate(focos):
            px = (cx + 0.18 * math.sin(TAU * t + i * 1.9)) * w
            py = (cy + 0.2 * math.cos(TAU * t * (1 + i % 2) + i * 2.6)) * h
            peso = np.exp(-(((x - px) / (radio * w)) ** 2 + ((y - py) / (radio * h * 1.6)) ** 2))[..., None]
            img += (color(tono) - img) * peso * 0.85
        return ampliar(img, an, al)
    return en


def pantalla(nombre, an, al):
    k = min(an, al) / 720
    r = azar(list(ESCENAS).index(nombre))
    if nombre == "aurora":
        return manchas(an, al, "0b132b", [("7b1fa2", .2, .35, .3), ("006d77", .75, .3, .28), ("1b0b3a", .5, .8, .4), ("2b4bd8", .85, .75, .22)])

    if nombre == "estrellas":
        base = degradado(an, al, (0, "030519"), (0.6, "101a4a"), (1, "2a2760"))
        for _ in range(int(500 * densidad(an, al))):
            pintar(base, r.uniform(0, an), r.uniform(0, al * .85), disco(r.uniform(.6, 1.4) * k, .4), color("ffffff"), r.uniform(.2, .8))
        xs = np.arange(an) / an
        _, y = malla(an, al)
        for alto, onda, fase, tono in ((.82, .05, 1.0, "0c1030"), (.89, .04, 4.0, "05071a")):  # colinas, de atrás hacia delante
            borde = al * (alto + onda * np.sin(xs * 7 + fase) + onda * .5 * np.sin(xs * 17 + fase * 2))
            base[y > borde[None, :].astype(np.float32)] = color(tono)
        brillan = [(r.uniform(0, an), r.uniform(0, al * .7), forma("destello", r.uniform(5, 13) * k), int(r.integers(2, 7)), r.uniform(0, 1))
                   for _ in range(int(45 * densidad(an, al)) + 8)]
        cabeza = disco(3 * k, .8)

        def en(t):
            c = base.copy()
            for px, py, m, f, fase in brillan:
                pintar(c, px, py, m, color("ffffff"), 0.25 + 0.75 * abs(math.sin(math.pi * (f * t + fase))))
            for inicio, x0, y0 in ((0.12, .15, .08), (0.62, .55, .14)):  # estrellas fugaces
                p = (t - inicio) / 0.09
                if 0 <= p <= 1:
                    for i in range(26):
                        q = p - i * 0.012
                        if q >= 0:
                            pintar(c, (x0 + q * .3) * an, (y0 + q * .22) * al, cabeza, color("e8f0ff"), (1 - i / 26) * math.sin(math.pi * p))
            return c
        return en

    if nombre == "escenario":
        w, h = an // 4, al // 4
        x, y = malla(w, h)
        base = degradado(w, h, (0, "0a0612"), (.75, "170d2a"), (1, "2a1640"))
        focos = [("ff2d95", .12, 1, 0.0), ("2de2e6", .37, 2, 2.0), ("ffd60a", .63, 1, 4.0), ("8b5cf6", .88, 2, 1.0)]
        motas = [(r.uniform(0, an), r.uniform(0, 1), disco(r.uniform(1, 2.6) * k, .7), r.uniform(.1, .45)) for _ in range(int(90 * densidad(an, al)) + 10)]

        def en(t):
            img = base.copy()
            for tono, fx, v, fase in focos:
                ang = 0.42 * math.sin(TAU * v * t + fase)
                dx, dy = x - fx * w, y + h * .08
                a = np.arctan2(dx, dy) - ang
                haz = np.exp(-(a / 0.085) ** 2) * np.clip(1.15 - dy / h, 0, 1)
                luz(img, haz[..., None] * color(tono) * 0.8)
                piso = np.exp(-(((x - (fx * w + math.tan(ang) * h)) / (w * .09)) ** 2 + ((y - h * .95) / (h * .06)) ** 2))
                luz(img, piso[..., None] * color(tono) * 0.55)
            c = ampliar(img, an, al)
            for px, y0, m, a in motas:
                pintar(c, px + 12 * k * math.sin(TAU * t + y0 * 9), ((y0 - t) % 1) * al, m, color("ffffff"), a)
            return c
        return en

    if nombre == "synthwave":
        horizonte = int(al * .58)
        cielo = degradado(an, horizonte, (0, "12062e"), (.55, "3d0f63"), (.85, "a3246f"), (1, "ff6a3d"))
        x, y = malla(an, horizonte)
        cx, cy, radio = an / 2, horizonte - min(an, al) * .12, min(an, al) * .24
        d = np.hypot(x - cx, y - cy)
        resplandor = np.exp(-((d - radio).clip(0) / (radio * .55)) ** 2)[..., None]
        luz(cielo, resplandor * color("ff4fa0") * .45)
        rel = ((y - (cy - radio)) / (2 * radio)).clip(0, 1)
        sol = color("fff275") * (1 - rel[..., None]) + color("ff2d95") * rel[..., None]
        disco_sol = np.clip(radio - d, 0, 1)
        for _ in range(int(120 * densidad(an, al))):
            pintar(cielo, r.uniform(0, an), r.uniform(0, horizonte * .55), disco(r.uniform(.7, 1.3) * k, .4), color("ffffff"), r.uniform(.2, .8))
        suelo = al - horizonte
        gx, gy = malla(an, suelo)
        prof = 1 / (gy / suelo + 0.045)  # distancia a la que está cada fila
        carril = (gx - an / 2) / (min(an, al) * .2) * prof
        verticales = np.clip(1.4 - np.abs(((carril + .5) % 1) - .5) / (prof / (min(an, al) * .2)).clip(1e-4), 0, 1)
        base_suelo = degradado(an, suelo, (0, "ff2d95"), (.06, "2a0a45"), (1, "0a0318"))
        linea = color("2de2e6")

        def en(t):
            c = np.empty((al, an, 3), np.float32)
            arriba = c[:horizonte]
            arriba[:] = cielo
            franjas = np.where((rel > .48) & ((((y - cy) / (radio * .16) - t * 8) % 1) < (rel - .4) * .75), 0.0, 1.0).astype(np.float32)
            arriba += (sol - arriba) * (disco_sol * franjas)[..., None]
            avance = (prof * 1.6 + t * 16) % 1
            horizontales = np.clip(1 - np.minimum(avance, 1 - avance) / (prof ** 2 * 1.6 / suelo).clip(1e-4), 0, 1)
            rejilla = np.maximum(verticales, horizontales) * np.clip(gy / suelo * 4, 0, 1)
            c[horizonte:] = base_suelo
            c[horizonte:] += (linea - c[horizonte:]) * (rejilla * .85).astype(np.float32)[..., None]
            return c
        return en

    if nombre == "oceano":
        w, h = an // 4, al // 4
        x, y = malla(w, h)
        base = degradado(w, h, (0, "0a7ea4"), (.45, "05446b"), (1, "01101f"))
        burbujas = efecto("burbujas", an, al)

        def en(t):
            img = base.copy()
            a = np.arctan2(x - w * .5, y + h * .35)
            rayos = (np.sin(a * 17 + TAU * t) * np.sin(a * 29 - TAU * 2 * t + 1)).clip(0) * np.clip(1 - y / (h * .95), 0, 1)
            luz(img, rayos[..., None] * color("9ff3ff") * .55)
            c = ampliar(img, an, al)
            burbujas(c, t)
            return c
        return en

    if nombre == "brasas":
        fondo = manchas(an, al, "12040a", [("8a1c0e", .3, .95, .28), ("d2540a", .7, 1.05, .22), ("3b0a2a", .5, .2, .4)])
        halo, punto = disco(9 * k, 1.0) ** 2, disco(2.6 * k, .6)
        chispas = [(r.uniform(0, an), r.uniform(0, 1), int(r.integers(1, 4)), r.uniform(8, 60) * k, int(r.integers(1, 4)),
                    r.uniform(0, TAU), r.uniform(.5, 1.6)) for _ in range(int(130 * densidad(an, al)) + 20)]

        def en(t):
            c = fondo(t)
            for px, y0, v, amp, f, fase, s in chispas:
                p = (y0 + t * v) % 1
                xx, yy = px + amp * math.sin(TAU * f * t + fase), al * (1.03 - p * 1.06)
                a = (1 - p) ** 1.3
                pintar(c, xx, yy, halo, color("ff6a00"), min(1, a * .5 * s))
                pintar(c, xx, yy, punto, color("ffe08a"), a)
            return c
        return en

    if nombre == "ciudad":
        fondo = degradado(an, al, (0, "080a1f"), (.6, "1a1440"), (1, "3a1d4f"))
        tonos = ["ff9f43", "ff5e8a", "ffd166", "4cc9f0", "b388ff"]
        luces = []
        for _ in range(int(75 * densidad(an, al)) + 12):
            radio = r.uniform(14, 70) * k
            m = disco(radio, .18) * .75 + np.clip(1 - np.abs(disco(radio, 1.0) * radio - 2) / 2, 0, 1) * .25
            luces.append((r.uniform(0, an), al * (1 - r.uniform(0, 1) ** 1.8 * .85), m.astype(np.float32), color(r.choice(tonos)),
                          r.uniform(.12, .5), int(r.integers(1, 3)), r.uniform(0, TAU)))

        def en(t):
            c = fondo.copy()
            for px, py, m, tono, a, f, fase in luces:
                pintar(c, px + 25 * k * math.sin(TAU * t + fase), py + 14 * k * math.cos(TAU * f * t + fase), m, tono,
                       a * (.75 + .25 * math.sin(TAU * (f + 1) * t + fase)))
            return c
        return en

    # neon: un túnel de hexágonos que avanza
    w, h = an // 2, al // 2
    x, y = malla(w, h)
    x, y = x - w / 2, y - h / 2
    ang, rad = np.arctan2(y, x), np.hypot(x, y) / (min(w, h) / 2) + 1e-3
    tonos = np.stack([color(t) for t in ("ff2d95", "8b5cf6", "2de2e6", "8b5cf6")])

    def en(t):
        giro = ang + TAU / 6 * t
        hexa = rad * np.cos((giro % (TAU / 6)) - TAU / 12)
        z = np.log(hexa + 1e-3) * 2.4 - t * 8
        d = np.abs((z % 1) - .5) * 2
        brillo = (np.clip((d - .86) / .14, 0, 1) + np.exp(-((1 - d) / .22) ** 2) * .45) * np.clip(hexa * 1.6, 0, 1)
        tono = tonos[np.floor(z).astype(int) % 4]
        img = np.array(color("07031a")) * np.ones((h, w, 3), np.float32)
        luz(img, (tono * brillo[..., None]).clip(0, 1).astype(np.float32))
        return ampliar(img, an, al)
    return en


def de_imagen(ruta, an, al, mover):
    """La foto llena la pantalla; si se mueve, se acerca y se aleja muy despacio."""
    g = 1.18 if mover else 1.0
    w, h = int(an * g) // 2 * 2, int(al * g) // 2 * 2
    crudo = subprocess.run(["ffmpeg", "-v", "error", "-i", str(ruta), "-frames:v", "1", "-vf",
                            f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}",
                            "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, **OCULTA)
    if len(crudo.stdout) != w * h * 3:
        raise RuntimeError("No pude abrir esa imagen; prueba con un JPG o PNG")
    foto = np.frombuffer(crudo.stdout, np.uint8).reshape(h, w, 3).astype(np.float32) / 255
    if not mover:
        return lambda t: foto.copy()

    def en(t):
        zoom = 1.02 + .14 * (.5 - .5 * math.cos(TAU * t))  # 1.02 a 1.16
        vw, vh = w / zoom, h / zoom
        x0 = (w - vw) * (.5 + .4 * math.sin(TAU * t))
        y0 = (h - vh) * .5
        x, y = np.linspace(x0, x0 + vw - 1, an), np.linspace(y0, y0 + vh - 1, al)
        xi, yi = x.astype(int), y.astype(int)
        xj, yj = np.minimum(xi + 1, w - 1), np.minimum(yi + 1, h - 1)
        fx, fy = (x - xi).astype(np.float32)[None, :, None], (y - yi).astype(np.float32)[:, None, None]
        filas = foto[yi] * (1 - fy) + foto[yj] * fy
        return filas[:, xi] * (1 - fx) + filas[:, xj] * fx
    return en


def compositor(an, al, escena=None, imagen=None, mover=True, efectos=(), oscuro=0):
    """cuadro(t) con t de 0 a 1. Sin escena ni imagen, los efectos van sobre negro (para mezclar con un video)."""
    if imagen:
        base = de_imagen(imagen, an, al, mover)
    elif escena:
        base = pantalla(escena, an, al)
    else:
        negro = np.zeros((al, an, 3), np.float32)
        base = lambda t: negro.copy()
    capas = [efecto(e, an, al) for e in efectos]
    luz_ = 1 - max(0, min(80, oscuro)) / 100

    def cuadro(t):
        c = base(t)
        if luz_ < 1:
            c *= luz_
        for dibujar in capas:
            dibujar(c, t)
        return (np.clip(c, 0, 1) * 255 + .5).astype(np.uint8)
    return cuadro


def nombre_de(an, al, **que):
    if que.get("imagen"):
        que["sello"] = os.path.getmtime(que["imagen"])
        que["imagen"] = os.path.basename(str(que["imagen"]))
    clave = json.dumps([VERSION, an, al, que], sort_keys=True, default=str)
    return "fondo_" + hashlib.sha1(clave.encode()).hexdigest()[:14] + ".mp4"


def crear(carpeta, an, al, aviso=lambda pct: None, fps=FPS, seguir=lambda: None, **que):
    """Deja en la carpeta el video que se repite y devuelve su nombre. Si ya existe, no lo vuelve a dibujar."""
    carpeta.mkdir(parents=True, exist_ok=True)
    nombre = nombre_de(an, al, **que)
    destino = carpeta / nombre
    if destino.is_file():
        os.utime(destino)
        return nombre
    cuadro = compositor(an, al, **que)
    temporal = carpeta / f"armando_{os.getpid()}_{nombre}"
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{an}x{al}", "-r", str(fps), "-i", "-",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temporal)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, **OCULTA)
    total = DURA * fps
    try:
        for i in range(total):
            seguir()
            p.stdin.write(cuadro(i / total).tobytes())
            if i % 15 == 0:
                aviso(i * 100 // total)
        p.stdin.close()
        if p.wait():
            raise RuntimeError("No se pudo crear el fondo")
        os.replace(temporal, destino)
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()
        temporal.unlink(missing_ok=True)
    return nombre
