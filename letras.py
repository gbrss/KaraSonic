"""Letra: LRCLIB, sincronización por palabra y subtítulos ASS."""
import difflib
import json
import re
import statistics
import unicodedata
import urllib.parse
import urllib.request

LINEA = re.compile(r"^\s*\[(\d+):(\d+(?:\.\d+)?)\]\s*(.*)$")


# Varias voces: la línea empieza con {2}, {4} o {5} si la canta la segunda, tercera o cuarta persona,
# y con {3} si cantan todos (se numeró así cuando solo había dúos, y se respeta)
VOZ = re.compile(r"^\{([2-5])\}\s*")
PERSONA = {1: 0, 2: 1, 4: 2, 5: 3}  # marca → cantante


def separar_voz(texto):
    m = VOZ.match(texto)
    return (int(m[1]), texto[m.end():]) if m else (1, texto)


def norm(p):
    p = unicodedata.normalize("NFD", p.lower())
    return "".join(c for c in p if c.isalnum() and not unicodedata.combining(c))


def leer_lrc(texto):
    """Devuelve [(segundos, texto)]. Las líneas vacías marcan el fin de la anterior."""
    filas = []
    for l in (texto or "").splitlines():
        m = LINEA.match(l)
        if m:
            filas.append((int(m[1]) * 60 + float(m[2]), m[3].strip()))
    return sorted(filas, key=lambda f: f[0])


def marca(t):
    cs = max(0, round(t * 100))
    return f"[{cs // 6000:02d}:{cs % 6000 / 100:05.2f}]"


def buscar(titulo, duracion):
    limpio = re.sub(r"[\(\[].*?[\)\]]", "", titulo)
    limpio = re.sub(r"(?i)official|video|oficial|lyrics?|letra|\|.*$", "", limpio).strip(" -")
    url = "https://lrclib.net/api/search?q=" + urllib.parse.quote(limpio.replace(" - ", " "))
    req = urllib.request.Request(url, headers={"User-Agent": "karaoke-local/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            res = [x for x in json.load(r) if x.get("syncedLyrics")]
    except Exception as e:
        print("LRCLIB no disponible:", e)
        return None
    # Un video puede durar algo más que el disco, pero si la diferencia es enorme es otra canción
    res = [x for x in res if not duracion or abs((x.get("duration") or 0) - duracion) <= max(60, duracion * 0.4)]
    if not res:
        return None
    return min(res, key=lambda x: abs((x.get("duration") or 0) - duracion))["syncedLyrics"]


def emparejar(filas, oidas):
    """Cruza las palabras de la letra con las que escuchó Whisper: {(línea, i): (ini, fin)}."""
    letra = [(n, i, norm(p)) for n, (_, t) in enumerate(filas) for i, p in enumerate(separar_voz(t)[1].split())]
    sm = difflib.SequenceMatcher(None, [x[2] for x in letra], [norm(o[2]) for o in oidas], autojunk=False)
    res = {}
    for a, b, k in sm.get_matching_blocks():
        for j in range(k):
            n, i, _ = letra[a + j]
            res[(n, i)] = (oidas[b + j][0], oidas[b + j][1])
    return res


def desfase(filas, oidas):
    """Los videos suelen tener introducción: calcula cuánto correr la letra."""
    pares = emparejar(filas, oidas)
    difs = [ini - filas[n][0] for (n, i), (ini, _) in pares.items() if i == 0]
    return statistics.median(difs) if len(difs) >= 3 else 0.0


def cronometrar(filas, oidas):
    """Devuelve líneas [{ini, fin, palabras: [(ini, fin, texto)]}]."""
    pares = emparejar(filas, oidas)
    lineas = []
    for n, (ini, texto) in enumerate(filas):
        voz, texto = separar_voz(texto)
        ps = texto.split()
        if not ps:
            continue
        tope = filas[n + 1][0] if n + 1 < len(filas) else ini + 6
        fin = min(tope, ini + max(2.0, len(texto) * 0.18))
        oido = [pares.get((n, i)) for i in range(len(ps))]
        validos = [o for o in oido if o and ini - 1 <= o[0] < tope + 0.5]
        if validos:
            fin = min(tope, max(o[1] for o in validos) + (0 if oido[-1] else 1.0))
        fin = max(fin, ini + 0.3)
        # Puntos de partida conocidos; el resto se reparte según el largo de cada palabra
        anclas = {0: ini}
        previo = ini
        for i in range(1, len(ps)):
            if oido[i] and previo < oido[i][0] < fin:
                previo = anclas[i] = oido[i][0]
        anclas[len(ps)] = fin
        idx = sorted(anclas)
        palabras = []
        for a, b in zip(idx, idx[1:]):
            t, total = anclas[a], sum(len(p) for p in ps[a:b])
            for p in ps[a:b]:
                d = (anclas[b] - anclas[a]) * len(p) / total
                palabras.append((t, t + d, p))
                t += d
        lineas.append({"ini": ini, "fin": fin, "voz": voz, "palabras": palabras})
    return lineas


def coincidencia(lrc, oidas):
    """Qué parte de las palabras de la letra se escuchan en la canción (0 a 1)."""
    filas = leer_lrc(lrc)
    total = sum(len(separar_voz(t)[1].split()) for _, t in filas)
    return len(emparejar(filas, oidas)) / total if total else 0.0


def desde_youtube(datos):
    """Convierte subtítulos json3 de YouTube en líneas con tiempo."""
    filas = []
    for e in datos.get("events", []):
        texto = "".join(s.get("utf8", "") for s in e.get("segs") or [])
        texto = " ".join(re.sub(r"\[[^\]]*\]|\([^)]*\)|[♪♫]|>>", " ", texto).split())
        if texto:
            ini = e.get("tStartMs", 0) / 1000
            filas.append((ini, ini + e.get("dDurationMs", 0) / 1000, texto))
    salida = []
    for n, (ini, fin, texto) in enumerate(filas):
        salida.append(f"{marca(ini)} {texto}")
        if n + 1 == len(filas) or filas[n + 1][0] - fin > 1.5:  # silencio: la línea termina aquí
            salida.append(marca(fin))
    return "\n".join(salida)


def sincronizar_texto(texto, oidas, duracion):
    """Pone tiempos a una letra pegada, guiándose por las palabras que se escuchan."""
    lineas = [" ".join(l.split()) for l in texto.splitlines() if l.strip()]
    if not lineas:
        return ""
    pares = emparejar([(0, l) for l in lineas], oidas)
    anclas, previo = {}, -1.0
    for n, l in enumerate(lineas):
        hallados = sorted(i for linea, i in pares if linea == n)
        # Una sola palabra suelta puede ser casualidad
        if len(hallados) >= min(2, len(separar_voz(l)[1].split())):
            t = max(0.0, pares[(n, hallados[0])][0] - 0.35 * hallados[0])
            if t > previo:
                anclas[n] = previo = t
    # Las líneas sin coincidencia se reparten entre las conocidas según su largo
    pesos = [len(l) + 5 for l in lineas]
    if not anclas:
        anclas[0] = oidas[0][0] if oidas else 0.0
    primera, ultima = min(anclas), max(anclas)
    paso = 0.12  # segundos por letra, para los extremos
    for n in range(primera - 1, -1, -1):
        anclas[n] = max(0.0, anclas[n + 1] - pesos[n] * paso)
    fin = max(duracion, anclas[ultima] + 1)
    if ultima + 1 < len(lineas):
        paso = min(0.25, (fin - anclas[ultima]) / sum(pesos[ultima:]))
        for n in range(ultima + 1, len(lineas)):
            anclas[n] = anclas[n - 1] + pesos[n - 1] * paso
    conocidas = sorted(anclas)
    for a, b in zip(conocidas, conocidas[1:]):
        total, t = sum(pesos[a:b]), anclas[a]
        for n in range(a + 1, b):
            t += pesos[n - 1] * (anclas[b] - anclas[a]) / total
            anclas[n] = t
    return "\n".join(f"{marca(anclas[n])} {l}" for n, l in enumerate(lineas))


def completar(lrc, oidas, duracion):
    """Pone tiempo a las líneas escritas sin él, usando la voz y las líneas vecinas."""
    filas = []  # [tiempo o None, texto]
    for l in (lrc or "").splitlines():
        m = LINEA.match(l)
        if m:
            filas.append([int(m[1]) * 60 + float(m[2]), m[3].strip()])
        elif l.strip():
            filas.append([None, " ".join(l.split())])
    n = 0
    while n < len(filas):
        if filas[n][0] is not None:
            n += 1
            continue
        fin = n
        while fin < len(filas) and filas[fin][0] is None:
            fin += 1
        previa = filas[n - 1] if n else None
        desde = previa[0] if previa else 0.0
        hasta = filas[fin][0] if fin < len(filas) else max(duracion, desde + 1)
        hasta = max(hasta, desde)
        nuevas = filas[n:fin]
        # Si la voz se reconoce en ese tramo, manda lo que se oye
        tramo = [o for o in oidas if desde + 0.5 <= o[0] < hasta]
        pares = emparejar([(0, t) for _, t in nuevas], tramo)
        pesos = [len(t) + 5 for _, t in nuevas]
        antes = len(previa[1]) + 5 if previa and previa[1] else 0
        if previa is None:  # al comienzo: justo antes de la primera línea conocida
            t = max(0.0, hasta - sum(pesos) * 0.12)
            paso = (hasta - t) / sum(pesos)
        else:
            paso = min(0.25, (hasta - desde) / (antes + sum(pesos)))
            t = desde + antes * paso
        ultimo = desde
        for k, fila in enumerate(nuevas):
            hallados = sorted(i for linea, i in pares if linea == k)
            if len(hallados) >= min(2, len(separar_voz(fila[1])[1].split())):
                oido = pares[(k, hallados[0])][0] - 0.35 * hallados[0]
                if ultimo < oido < hasta:
                    t = oido
            t = min(max(t, ultimo + 0.01 if previa or k else 0.0), max(desde, hasta - 0.01))
            fila[0] = ultimo = t
            t += pesos[k] * paso
        n = fin
    return "\n".join(f"{marca(t)} {x}".rstrip() for t, x in filas)


def desde_whisper(segmentos):
    """Arma un LRC editable cuando no hay letra publicada."""
    filas, actual = [], []
    for o in segmentos:
        # Whisper pone mayúscula o puntuación donde parte una frase: ahí también se corta la línea
        frase = len(actual) >= 3 and (o[2][:1].isupper() or actual[-1][2].endswith((".", "?", "!", ",")))
        if actual and (o[0] - actual[-1][1] > 0.8 or len(actual) >= 8 or frase):
            filas.append(actual)
            actual = []
        actual.append(o)
    if actual:
        filas.append(actual)
    return "\n".join(f"{marca(f[0][0])} {' '.join(x[2] for x in f)}" for f in filas)


def _t(s):
    cs = max(0, round(s * 100))
    return f"{cs // 360000}:{cs // 6000 % 60:02d}:{cs % 6000 / 100:05.2f}"


# Color de la sílaba cantada, en el orden azul-verde-rojo de ASS
COLORES = {"amarillo": "00E5FF", "calipso": "BFD42D", "violeta": "F65C8B", "rosa": "B469FF", "verde": "66E64A",
           "naranja": "008AFF", "rojo": "4D4DFF", "azul": "FF8D4D"}  # en ASS van al revés: azul, verde, rojo
TAMANOS = {"pequeña": 46, "mediana": 56, "grande": 68}
ALTURAS = {"abajo": (150, 60), "centro": (370, 285), "arriba": (590, 515)}  # (línea actual, siguiente)


# En el video vertical (720 × 1280): altura donde termina la línea actual; la siguiente va debajo
ALTURAS_V = {"abajo": 1040, "centro": 690, "arriba": 330}


LIBRES = ("verde", "violeta", "amarillo", "naranja", "rojo", "azul", "calipso", "rosa")


def paleta(*elegidos):
    """El color de cada cantante, sin repetir: si dos coinciden, el segundo toma uno libre."""
    res = []
    for c in elegidos:
        res.append(c if c in COLORES and c not in res else next(x for x in LIBRES if x not in res and x not in elegidos))
    return res


def color_juntos(*usados):
    """El color de lo que cantan todos: uno que no esté usando nadie."""
    return next(c for c in LIBRES if c not in usados)


def ass(lineas, color="amarillo", tam="mediana", pos="abajo", formato="h", color2="rosa", color3="verde", color4="violeta", nombres=()):
    grande = TAMANOS.get(tam, 56)
    vertical = formato == "v"
    ancho, alto, margen = (720, 1280, 36) if vertical else (1280, 720, 60)
    if vertical:  # la siguiente cuelga desde arriba, para que una línea larga no tape a la otra
        corte = ALTURAS_V.get(pos, ALTURAS_V["abajo"])
        canta, sigue, alinea = alto - corte, corte + 22, 8
        cuenta = canta + grande * 3 + 14
    else:
        canta, sigue = ALTURAS.get(pos, ALTURAS["abajo"])
        cuenta, alinea = canta + grande + 14, 2
    cab = """[Script Info]
ScriptType: v4.00+
PlayResX: @W
PlayResY: @H
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Canta,Arial,@G,&H00@C,&H00FFFFFF,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,4,2,2,@M,@M,@A,1
Style: Cuenta,Arial,@N,&H00@C,&H00@C,&H00101010,&H80000000,-1,0,0,0,100,100,0,0,1,3,1,2,@M,@M,@D,1
Style: Sigue,Arial,@P,&H60FFFFFF,&H60FFFFFF,&H00101010,&H80000000,0,0,0,0,100,100,0,0,1,3,1,@L,@M,@M,@B,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    for marca_, valor in (("@W", ancho), ("@H", alto), ("@M", margen), ("@L", alinea), ("@G", grande),
                          ("@C", COLORES.get(color, COLORES["amarillo"])), ("@P", round(grande * 0.64)),
                          ("@A", canta), ("@B", sigue), ("@N", round(grande * 0.7)), ("@D", cuenta)):
        cab = cab.replace(marca_, str(valor))
    limpia = lambda p: p.replace("{", "(").replace("}", ")").replace("\\", "/")
    duo = any(l.get("voz", 1) != 1 for l in lineas)
    colores = paleta(color if color in COLORES else "amarillo", color2, color3, color4)
    cuantos = max([PERSONA.get(l.get("voz", 1), 0) + 1 for l in lineas] + [2])
    todos = color_juntos(*colores[:cuantos])
    nombres = [limpia(str(n)).strip()[:14] for n in nombres][:4]
    nombres += [""] * (4 - len(nombres))
    # Con varias voces cada línea lleva el color de quien la canta, y su nombre si lo tiene
    tinte = lambda l: f"{{\\1c&H{COLORES[todos if l.get('voz') == 3 else colores[PERSONA[l.get('voz', 1)]]]}&}}" if duo else ""

    def punto(l, medida):
        if not duo:
            return ""
        junto = l.get("voz") == 3
        nombre = ("Todos" if any(nombres) else "") if junto else nombres[PERSONA[l.get("voz", 1)]]
        if nombre:
            return f"{{\\fs{round(medida * 0.7)}}}{nombre} · {{\\fs{medida}}}"
        return "●● " if junto else "● "
    ev, anterior = [], 0.0
    for n, l in enumerate(lineas):
        # La línea aparece hasta 2 s antes para alcanzar a leerla
        entra = max(anterior, l["ini"] - 2.0)
        # Tras la introducción o un solo, tres puntos avisan cuándo entrar
        if l["ini"] - (lineas[n - 1]["fin"] if n else 0.0) >= 5:
            entra = max(anterior, l["ini"] - 3.0)
            for quedan in (3, 2, 1):
                ev.append(f"Dialogue: 2,{_t(l['ini'] - quedan)},{_t(l['ini'] - quedan + 1)},Cuenta,,0,0,0,,{tinte(l)}{' '.join('●' * quedan)}")
        cursor, txt = entra, ""
        for ini, fin, p in l["palabras"]:
            pausa = round((ini - cursor) * 100)
            if pausa > 0:
                txt += f"{{\\k{pausa}}}"
            txt += f"{{\\kf{max(1, round((fin - ini) * 100))}}}{limpia(p)} "
            cursor = fin
        sale = l["fin"] + 0.2
        if n + 1 < len(lineas):
            sig = lineas[n + 1]
            sale = min(sale, sig["ini"])
            frase = " ".join(limpia(p[2]) for p in sig["palabras"])
            ev.append(f"Dialogue: 0,{_t(entra)},{_t(sale)},Sigue,,0,0,0,,{tinte(sig)}{'{' + chr(92) + '1a&H20&}' if duo else ''}{punto(sig, round(grande * 0.64))}{frase}")
        ev.append(f"Dialogue: 1,{_t(entra)},{_t(sale)},Canta,,0,0,0,,{tinte(l)}{punto(l, grande)}{txt.strip()}")
        anterior = sale
    return cab + "\n".join(ev) + "\n"
