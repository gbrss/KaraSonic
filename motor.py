"""Descarga, separación de voz, transcripción y armado del video."""
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import urllib.request

import letras


OPCIONES_YT = {}  # ajustes de yt-dlp que dependen del equipo (los llena la app de Android)
PRESET = "veryfast"  # equilibrio entre velocidad y tamaño al crear el video

control = threading.local()  # cada tarea trae su propia señal de cancelar


class Cancelado(Exception):
    pass


def revisar():
    e = getattr(control, "cancelar", None)
    if e is not None and e.is_set():
        raise Cancelado()


def matar(p):
    if os.name == "nt":  # /T también cierra los procesos hijos
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(p.pid)], capture_output=True)
    else:
        p.kill()


def vigilar(p, evento):
    while p.poll() is None:
        if evento.wait(0.3):
            matar(p)
            return


def seguir(cmd, cwd, leer=lambda linea: None):
    """Ejecuta un comando entregando su salida línea a línea; se puede cancelar."""
    revisar()
    p = subprocess.Popen([str(c) for c in cmd], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, errors="replace")
    evento = getattr(control, "cancelar", None)
    if evento is not None:
        threading.Thread(target=vigilar, args=(p, evento), daemon=True).start()
    cola = []
    for linea in p.stdout:  # en modo texto, \r también corta líneas
        cola = (cola + [linea])[-20:]
        leer(linea)
    codigo = p.wait()
    revisar()
    if codigo:
        raise RuntimeError(f"Código de salida {codigo}\n" + "".join(cola)[-1500:])


def sondear(ruta, cwd=None):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_format", "-show_streams", "-of", "json", str(ruta)],
                       cwd=cwd, capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError("No pude leer el archivo:\n" + r.stderr[-500:])
    return json.loads(r.stdout)


def leer_info(carpeta):
    try:
        return json.loads((carpeta / "info.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


escribiendo = threading.Lock()


def guardar_info(carpeta, **datos):
    """Se escribe aparte y se reemplaza de una vez: nadie puede leerlo a medias."""
    with escribiendo:
        info = leer_info(carpeta)
        info.update(datos)
        temporal = carpeta / "info.json.tmp"
        temporal.write_text(json.dumps(info, ensure_ascii=False), encoding="utf-8")
        for intento in range(20):
            try:
                os.replace(temporal, carpeta / "info.json")
                break
            except PermissionError:  # en Windows falla si justo alguien lo está leyendo
                if intento == 19:
                    raise
                time.sleep(0.05)
        return info


# Tramo de la barra total que ocupa cada paso, según lo que suele tardar
PASOS = {1: (0, 20), 2: (20, 23), 3: (23, 70), 4: (70, 97), 5: (97, 100)}


def restante(primero, pct, ahora):
    """Texto con el tiempo que falta, a partir del ritmo observado."""
    if pct <= 0:
        return ""
    if not primero:
        primero.extend((ahora, pct))
    inicio, base = primero
    if pct - base < 2 or ahora - inicio < 20:  # aún no hay un ritmo confiable
        return ""
    minutos = (ahora - inicio) * (100 - pct) / (pct - base) / 60
    if minutos < 1:
        return " (queda menos de 1 min)"
    return f" (quedan unos {round(minutos)} min)"


def etapa(aviso, n, nombre, pct=0):
    ini, fin = PASOS[n]
    pct = max(0, min(100, int(pct)))
    aviso(f"Paso {n} de 5 · {nombre}: {pct} % · Total", ini + (fin - ini) * pct // 100)


def descargar(url, carpeta, aviso):
    import yt_dlp

    def gancho(d):
        revisar()
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        if d["status"] == "downloading" and total:
            pct = d["downloaded_bytes"] * 100 / total
            if d.get("info_dict", {}).get("vcodec") == "none":
                etapa(aviso, 1, "Descargando el audio", pct)
            else:
                etapa(aviso, 1, "Descargando el video", pct)

    op = {
        "format": "bv*[height<=720]+ba/b[height<=720]",
        "merge_output_format": "mp4",
        "outtmpl": str(carpeta / "original.%(ext)s"),
        "noplaylist": True,
        "progress_hooks": [gancho],
        **OPCIONES_YT,
    }
    try:
        with yt_dlp.YoutubeDL(op) as y:
            info = y.extract_info(url, download=True)
    except Exception:
        revisar()  # yt-dlp puede envolver la cancelación en su propio error
        raise
    titulo = f"{info['artist']} - {info['track']}" if info.get("artist") and info.get("track") else info["title"]
    return titulo, info.get("duration") or 0, info


ORIGENES = {
    "canal": "Subtítulos del canal",
    "lrclib": "Letra de LRCLIB",
    "whisper": "Letra transcrita automáticamente: revísala bien",
    "auto": "Subtítulos automáticos de YouTube: revísalos bien",
    "propia": "Tu letra, sincronizada con la voz",
}


def pista_youtube(info, automaticos):
    """URL json3 de los subtítulos en el idioma de la canción, o None. Nunca traducciones."""
    idioma = (info.get("language") or "").split("-")[0]
    subs = info.get("automatic_captions" if automaticos else "subtitles") or {}
    claves = [k for k in subs if k != "live_chat"]
    if automaticos:  # YouTube ofrece traducciones a todo: solo sirve la original
        elegidas = [k for k in claves if k.endswith("-orig")] + [k for k in claves if k == idioma]
    elif idioma:
        elegidas = [k for k in claves if k.split("-")[0] == idioma]
    else:
        elegidas = sorted(claves, key=lambda k: (k.split("-")[0] != "es", k.split("-")[0] != "en"))
    for k in elegidas:
        for formato in subs[k]:
            if formato.get("ext") == "json3":
                return formato["url"]
    return None


def subtitulos(info, automaticos):
    url = pista_youtube(info, automaticos)
    if not url:
        return None
    try:
        req = urllib.request.Request(url, headers=info.get("http_headers") or {})
        with urllib.request.urlopen(req, timeout=20) as r:
            return letras.desde_youtube(json.load(r)) or None
    except Exception as e:  # sin subtítulos la canción se prepara igual
        print("Subtítulos no disponibles:", e)
        return None


def de_lrclib(titulo, duracion, oidas):
    lrc = letras.buscar(titulo, duracion)
    if not lrc:
        return None
    filas = letras.leer_lrc(lrc)
    d = letras.desfase(filas, oidas)
    return "\n".join(f"{letras.marca(t + d)} {x}" for t, x in filas)


def completar(carpeta, lrc):
    oidas = json.loads((carpeta / "oidas.json").read_text(encoding="utf-8"))
    duracion = float(sondear("pista.wav", carpeta)["format"]["duration"])
    if not letras.leer_lrc(lrc):  # ninguna línea tiene tiempo
        return letras.sincronizar_texto(lrc, oidas, duracion)
    return letras.completar(lrc, oidas, duracion)


def restaurar(carpeta, fuente, lrc):
    """Deshace un cambio de fuente: vuelve a la anterior sin pisar la nueva."""
    info = leer_info(carpeta)
    fuentes = info.get("fuentes", {})
    fuentes[fuente] = lrc
    return guardar_info(carpeta, fuentes=fuentes, letra=lrc, letra_fuente=fuente,
                        origen=ORIGENES.get(fuente, info.get("origen", "")))


ID_VIDEO = re.compile(r"(?:youtu\.be/|[?&]v=|/shorts/|/live/|/embed/)([A-Za-z0-9_-]{11})")


def buscar_youtube(texto, cuantos=15):
    """Los primeros videos que YouTube encuentra con ese nombre."""
    import yt_dlp
    with yt_dlp.YoutubeDL({"extract_flat": True, "quiet": True, **OPCIONES_YT}) as y:
        datos = y.extract_info(f"ytsearch{cuantos}:{texto}", download=False)
    return [{"url": "https://youtu.be/" + e["id"], "titulo": e.get("title") or e["id"],
             "canal": e.get("channel") or e.get("uploader") or "", "duracion": e.get("duration") or 0}
            for e in datos.get("entries") or [] if e and len(e.get("id") or "") == 11]


def leer_lista(url):
    """Videos de un enlace: los de la lista de reproducción, o solo ese."""
    mezcla = re.search(r"[?&]list=RD", url)  # los Mix de YouTube no terminan nunca
    if "list=" not in url:
        m = ID_VIDEO.search(url)
        if not m:
            raise RuntimeError("No reconozco ese enlace: " + url)
        titulo = url
        try:
            consulta = "https://www.youtube.com/oembed?format=json&url=https://youtu.be/" + m[1]
            with urllib.request.urlopen(consulta, timeout=15) as r:
                titulo = json.load(r)["title"]
        except Exception as e:
            print("Sin título:", e)
        return [{"url": "https://youtu.be/" + m[1], "titulo": titulo}]
    import yt_dlp
    with yt_dlp.YoutubeDL({"extract_flat": "in_playlist", "playlistend": 25 if mezcla else 200, "quiet": True,
                            **OPCIONES_YT}) as y:
        datos = y.extract_info(url, download=False)
    videos = [{"url": "https://youtu.be/" + e["id"], "titulo": e.get("title") or e["id"]}
              for e in datos.get("entries") or []
              if e and e.get("id") and e.get("title") not in ("[Private video]", "[Deleted video]")]
    if not videos:
        raise RuntimeError("Esa lista está vacía o es privada")
    return videos


def buscar_fuente(carpeta, info, fuente):
    """Obtiene una fuente que no se guardó al preparar la canción."""
    oidas = json.loads((carpeta / "oidas.json").read_text(encoding="utf-8"))
    if fuente == "whisper":
        return letras.desde_whisper(oidas)
    duracion = float(sondear("pista.wav", carpeta)["format"]["duration"])
    if fuente == "lrclib":
        lrc = de_lrclib(info["titulo"], duracion, oidas)
        if not lrc:
            raise RuntimeError("LRCLIB no tiene la letra de esta canción")
        return lrc
    url = info.get("fuente", "")
    if not url.startswith("http"):
        raise RuntimeError("Solo las canciones preparadas desde un enlace tienen subtítulos de YouTube")
    import yt_dlp
    with yt_dlp.YoutubeDL({"noplaylist": True, **OPCIONES_YT}) as y:
        datos = y.extract_info(url, download=False)
    lrc = subtitulos(datos, fuente == "auto")
    if not lrc:
        tipo = "automáticos" if fuente == "auto" else "del canal en el idioma de la canción"
        raise RuntimeError(f"Este video no tiene subtítulos {tipo}")
    return lrc


def cambiar_fuente(carpeta, fuente, actual="", texto=""):
    """Cambia la letra de fuente sin perder lo que se haya corregido en la anterior."""
    info = leer_info(carpeta)
    fuentes = info.get("fuentes", {})
    if actual:
        fuentes[info.get("letra_fuente", "propia")] = actual
        info = guardar_info(carpeta, fuentes=fuentes, letra=actual)
    if fuente == "propia" and texto.strip():
        oidas = json.loads((carpeta / "oidas.json").read_text(encoding="utf-8"))
        if letras.leer_lrc(texto):  # ya trae marcas de tiempo
            lrc = texto.strip()
        else:
            lrc = letras.sincronizar_texto(texto, oidas, float(sondear("pista.wav", carpeta)["format"]["duration"]))
    elif fuente in fuentes:
        lrc = fuentes[fuente]
    elif fuente in ("canal", "lrclib", "whisper", "auto"):
        lrc = buscar_fuente(carpeta, info, fuente)
    else:
        raise RuntimeError("Pega primero tu letra")
    fuentes[fuente] = lrc
    return guardar_info(carpeta, fuentes=fuentes, letra=lrc, letra_fuente=fuente, origen=ORIGENES[fuente])


def importar(ruta, carpeta, aviso):
    """Convierte un archivo del equipo (audio o video) al original.mp4 que usa el resto."""
    datos = sondear(ruta)
    pistas = datos.get("streams", [])
    if not any(s["codec_type"] == "audio" for s in pistas):
        raise RuntimeError("Ese archivo no tiene audio")
    # La carátula de un MP3 figura como video, pero no lo es
    hay_video = any(s["codec_type"] == "video" and not s.get("disposition", {}).get("attached_pic") for s in pistas)
    duracion = float(datos["format"].get("duration") or 0)
    etiquetas = {k.lower(): v for k, v in datos["format"].get("tags", {}).items()}
    if etiquetas.get("artist") and etiquetas.get("title"):
        titulo = f"{etiquetas['artist']} - {etiquetas['title']}"
    else:
        titulo = os.path.splitext(os.path.basename(ruta))[0]
    video = ["-map", "0:V:0", "-vf", "scale=-2:'trunc(min(720,ih)/2)*2'", "-c:v", "libx264", "-preset",
             PRESET, "-crf", "20", "-pix_fmt", "yuv420p"] if hay_video else ["-vn"]
    seguir(["ffmpeg", "-y", "-v", "error", "-nostats", "-progress", "pipe:1", "-i", ruta, *video,
            "-map", "0:a:0", "-c:a", "aac", "-b:a", "192k", "original.mp4"], carpeta,
           avance_ffmpeg(duracion, lambda p: etapa(aviso, 1, "Leyendo el archivo", p)))
    return titulo, duracion, hay_video


def avance_ffmpeg(total, informar):
    def leer(linea):
        m = re.match(r"out_time_us=(\d+)", linea)
        if m and total:
            informar(min(100, int(int(m[1]) / total / 10000)))
    return leer


def separar(carpeta, duracion, aviso):
    etapa(aviso, 2, "Extrayendo el audio")
    seguir(["ffmpeg", "-y", "-v", "error", "-nostats", "-progress", "pipe:1", "-i", "original.mp4", "-vn",
            "-ac", "2", "-ar", "44100", "audio.wav"], carpeta,
           avance_ffmpeg(duracion, lambda p: etapa(aviso, 2, "Extrayendo el audio", p)))
    etapa(aviso, 3, "Quitando la voz")
    base = [sys.executable, "-m", "demucs", "--two-stems", "vocals", "-n", "htdemucs", "-o", "sep"]
    def medir(paso):
        primero = []  # momento y porcentaje del primer avance, para estimar lo que falta
        def leer(linea):
            m = re.search(r"(\d+)%\|", linea)
            if m:
                pct = int(m[1])
                etapa(aviso, 3, paso + restante(primero, pct, time.monotonic()), pct)
        return leer

    try:
        # Segmento corto para que quepa en una tarjeta de 2 GB; si aun así no cabe, uno más corto
        try:
            seguir(base + ["-d", "cuda", "--segment", "5", "audio.wav"], carpeta, medir("Quitando la voz"))
        except RuntimeError as e:
            if "out of memory" not in str(e):
                raise
            print("Sin memoria en la tarjeta: se reintenta con segmentos más cortos", flush=True)
            seguir(base + ["-d", "cuda", "--segment", "2", "audio.wav"], carpeta, medir("Quitando la voz"))
    except RuntimeError as e:
        revisar()
        print(e)
        etapa(aviso, 3, "Quitando la voz (con el procesador)")
        try:
            # Segmento corto también aquí: gasta menos memoria en equipos modestos
            seguir(base + ["-d", "cpu", "--segment", "5", "audio.wav"], carpeta, medir("Quitando la voz (con el procesador)"))
        except RuntimeError as fallo:
            revisar()
            print(fallo)  # el detalle completo queda en registro.txt
            lineas = [x for x in str(fallo).splitlines() if x.strip()]
            causa = lineas[-1] if "Error" in lineas[-1] else lineas[0]
            raise RuntimeError("No se pudo separar la voz: el proceso se cerró antes de terminar. "
                               "Suele ser por falta de memoria; cierra el navegador y otros programas y reintenta."
                               f"\n\nDetalle: {causa}") from None
    salida = carpeta / "sep" / "htdemucs" / "audio"
    shutil.move(salida / "no_vocals.wav", carpeta / "pista.wav")
    shutil.move(salida / "vocals.wav", carpeta / "voz.wav")


def escuchar(carpeta, aviso):
    from faster_whisper import WhisperModel

    modelo = WhisperModel("small", device="cpu", compute_type="int8")
    segs, info = modelo.transcribe(str(carpeta / "voz.wav"), word_timestamps=True,
                                vad_filter=True, condition_on_previous_text=False)
    oidas = []
    for s in segs:
        revisar()
        etapa(aviso, 4, "Analizando la voz", s.end * 100 / info.duration)
        oidas += [(w.start, w.end, w.word.strip()) for w in (s.words or [])]
    return oidas


def preparar(origen_cancion, carpeta, aviso, es_archivo=False):
    if es_archivo:
        etapa(aviso, 1, "Leyendo el archivo")
        titulo, duracion, hay_video = importar(origen_cancion, carpeta, aviso)
        datos = {}
    else:
        etapa(aviso, 1, "Descargando el video")
        titulo, duracion, datos = descargar(origen_cancion, carpeta, aviso)
        hay_video = True
    separar(carpeta, duracion, aviso)
    etapa(aviso, 4, "Analizando la voz")
    oidas = escuchar(carpeta, aviso)
    (carpeta / "oidas.json").write_text(json.dumps(oidas), encoding="utf-8")
    etapa(aviso, 5, "Buscando la letra")
    fuentes = {"canal": subtitulos(datos, False), "lrclib": de_lrclib(titulo, duracion, oidas),
               "whisper": letras.desde_whisper(oidas), "auto": subtitulos(datos, True)}
    fuentes = {k: v for k, v in fuentes.items() if v}
    # Los subtítulos del canal solo mandan si de verdad coinciden con lo que se canta
    if "canal" in fuentes and (len(oidas) < 10 or letras.coincidencia(fuentes["canal"], oidas) >= 0.2):
        elegida = "canal"
    else:
        elegida = "lrclib" if "lrclib" in fuentes else "whisper"
    revisar()
    return guardar_info(carpeta, titulo=titulo, letra=fuentes.get(elegida, ""), origen=ORIGENES[elegida],
                        letra_fuente=elegida, fuentes=fuentes, hay_video=hay_video, fuente=origen_cancion,
                        fecha=time.time())


def biblioteca(trabajos):
    """Canciones ya preparadas, la más reciente primero."""
    lista = []
    for c in trabajos.glob("*"):
        if not (c / "pista.wav").exists() or not (c / "oidas.json").exists():
            continue
        info = leer_info(c)
        if not info:  # preparadas con una versión anterior
            fecha = (c / "pista.wav").stat().st_mtime
            oidas = json.loads((c / "oidas.json").read_text(encoding="utf-8"))
            info = guardar_info(c, titulo="Canción del " + time.strftime("%d-%m %H:%M", time.localtime(fecha)),
                                letra=letras.desde_whisper(oidas), origen=ORIGENES["whisper"],
                                letra_fuente="whisper", hay_video=True, fecha=fecha)
        lista.append({"job": c.name, "titulo": info["titulo"], "fecha": info.get("fecha", 0),
                      "video": (c / info.get("video", "karaoke.mp4")).exists()})
    return sorted(lista, key=lambda x: -x["fecha"])


def filtro_tono(tono):
    return f"rubberband=pitch={2 ** (tono / 12):.6f}" if tono else "anull"


def pista_en_tono(carpeta, tono):
    """MP3 sin voz, con el nombre de la canción. El WAV se conserva para armar el video sin perder calidad."""
    titulo = leer_info(carpeta).get("titulo", "Canción")
    limpio = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", titulo)[:80].strip(" .") or "Canción"
    nombre = f"{limpio} (pista{f' {tono:+d}' if tono else ''}).mp3"
    if not (carpeta / nombre).exists():
        seguir(["ffmpeg", "-y", "-v", "error", "-i", "pista.wav", "-af", filtro_tono(tono), "-metadata",
                f"title={titulo} (pista)", "-c:a", "libmp3lame", "-b:a", "320k", "tono.tmp.mp3"], carpeta)
        os.replace(carpeta / "tono.tmp.mp3", carpeta / nombre)
    return nombre


DURA_VISTA = 12


def video_hd(carpeta, info, aviso):
    """El video original en 1080p, o None para usar el de 720p que ya está."""
    fuente = info.get("fuente") or ""
    if not fuente.startswith("http"):  # un archivo del PC: sirve directo, si sigue en su lugar
        return fuente if os.path.isfile(fuente) else None

    def bajado():
        return next((p.name for p in carpeta.glob("original_hd.*") if p.suffix in (".mp4", ".webm", ".mkv")), None)

    if not bajado():
        import yt_dlp

        def gancho(d):
            revisar()
            total = d.get("total_bytes") or d.get("total_bytes_estimate")
            if d["status"] == "downloading" and total:
                aviso("Descargando en 1080p", int(d["downloaded_bytes"] * 100 / total))

        aviso("Descargando en 1080p", 0)
        try:
            with yt_dlp.YoutubeDL({"format": "bv*[height<=1080]", "outtmpl": str(carpeta / "original_hd.%(ext)s"),
                                   "noplaylist": True, "progress_hooks": [gancho], **OPCIONES_YT}) as y:
                y.download([fuente])
        except Exception as e:
            revisar()
            print("No se pudo bajar en 1080p; se usa el video que ya estaba:", e, flush=True)
    return bajado()


def armar(carpeta, ajustes, aviso):
    """Crea el video completo, o unos segundos si ajustes["vista"] es verdadero."""
    lrc, fondo = ajustes["letra"], ajustes["fondo"]
    voz_guia = min(1.0, max(0.0, float(ajustes.get("voz", 0))))
    adelanto = float(ajustes.get("adelanto", 0))
    tono = max(-6, min(6, int(ajustes.get("tono", 0))))
    estilo = {k: ajustes.get(k, v) for k, v in (("color", "amarillo"), ("tam", "mediana"), ("pos", "abajo"))}
    vista = bool(ajustes.get("vista"))
    # Lo que un control remoto no conoce se toma de lo guardado
    previo = leer_info(carpeta)
    salida = {k: ajustes.get(k) or previo.get(k) or v for k, v in (("color2", "rosa"), ("color3", "verde"), ("color4", "violeta"),
                                                                        ("formato", "h"), ("calidad", "720"))}
    salida["nombres"] = [str(n).strip()[:14] for n in (ajustes.get("nombres") or previo.get("nombres") or [])][:4]
    lrc = completar(carpeta, lrc)

    fuentes = leer_info(carpeta).get("fuentes", {})
    fuentes[leer_info(carpeta).get("letra_fuente", "propia")] = lrc
    mira = apariencia(ajustes, previo)
    info = guardar_info(carpeta, fuentes=fuentes, letra=lrc, fondo=fondo, voz=voz_guia, adelanto=adelanto, tono=tono,
                        **estilo, **salida, **mira)
    oidas = json.loads((carpeta / "oidas.json").read_text(encoding="utf-8"))
    filas = [(max(0, t + adelanto), x) for t, x in letras.leer_lrc(lrc)]
    if not any(x for _, x in filas):
        raise RuntimeError("La letra está vacía o le faltan las marcas [mm:ss.xx]")
    oidas = [(a + adelanto, b + adelanto, p) for a, b, p in oidas]
    (carpeta / "letra.ass").write_text(letras.ass(letras.cronometrar(filas, oidas), **estilo, formato=salida["formato"],
                                                **{k: salida[k] for k in ("color2", "color3", "color4", "nombres")}), encoding="utf-8")

    total = float(sondear("pista.wav", carpeta)["format"]["duration"])
    inicio = 0.0
    if vista:
        primera = next(t for t, x in filas if x)
        desde = ajustes.get("desde")
        desde = primera if desde is None else float(desde) + adelanto
        inicio = max(0.0, min(desde - 2, total - DURA_VISTA))
    salto = ["-ss", f"{inicio:.2f}"] if inicio else []
    vertical, hd = salida["formato"] == "v", str(salida["calidad"]) == "1080" and not vista
    corto, largo_ = (1080, 1920) if hd else (720, 1280)
    ancho, alto = (corto, largo_) if vertical else (largo_, corto)
    con_video = fondo == "video" and info.get("hay_video", True)
    origen = (video_hd(carpeta, info, aviso) if hd and con_video else None) or "original.mp4"
    entradas = [*salto, "-i", origen, *salto, "-i", "pista.wav", *salto, "-i", "voz.wav"]
    capa = capa_fondo(carpeta, fondo, con_video, vertical, mira, aviso)
    if capa:
        entradas += ["-stream_loop", "-1", "-i", capa]
    # La letra se dibuja con los tiempos de la canción aunque la vista parta a la mitad
    ass = f"setpts=PTS+{inicio:.2f}/TB,ass=letra.ass,setpts=PTS-{inicio:.2f}/TB"
    audio = (f"[2:a]volume={voz_guia}[g];[1:a][g]amix=inputs=2:duration=first:normalize=0,"
             f"{filtro_tono(tono)}[a]")
    if con_video and vertical:  # el video al centro y, detrás, una copia ampliada y difuminada
        video = ("[0:v]split[d][c];[d]scale=180:320:force_original_aspect_ratio=increase,crop=180:320,"
                 f"boxblur=5:2,scale={ancho}:{alto},eq=brightness=-0.15[atras];"
                 f"[c]scale={ancho}:{alto}:force_original_aspect_ratio=decrease[fg];"
                 "[atras][fg]overlay=(W-w)/2:(H-h)/2,setsar=1")
    elif con_video:
        video = (f"[0:v]scale={ancho}:{alto}:force_original_aspect_ratio=decrease,"
                 f"pad={ancho}:{alto}:(ow-iw)/2:(oh-ih)/2,setsar=1")
    elif capa:
        video = f"[3:v]scale={ancho}:{alto},setsar=1"
    else:
        video = f"gradients=s={ancho}x{alto}:r=30:c0=0x1b0b3a:c1=0x7b1fa2:c2=0x006d77:c3=0x0b132b:n=4:speed=0.015"
    if con_video:
        if mira["oscuro"]:
            luz = 1 - mira["oscuro"] / 100
            video += f",format=rgb24,lutrgb=r=val*{luz:.2f}:g=val*{luz:.2f}:b=val*{luz:.2f}"
        if capa:  # los efectos vienen sobre negro: en modo pantalla, el negro no se ve
            video += (f",format=gbrp[base];[3:v]scale={ancho}:{alto},setsar=1,format=gbrp[efectos];"
                      "[base][efectos]blend=all_mode=screen:shortest=1,format=yuv420p")
    video += "[bg];"
    visual = mira["visual"] or ("ninguno" if con_video or fondo == "imagen" else "onda")
    if visual == "ninguno":
        video += f"[bg]{ass}[v]"
    else:
        video += visualizador(visual, ancho, alto, corto, estilo["pos"]) + f";[bg2]{ass}[v]"

    nombre = "Creando la vista previa" if vista else "Armando el video"
    largo = min(DURA_VISTA, total) if vista else total
    leer = avance_ffmpeg(largo, lambda p: aviso(nombre, p))
    aviso(nombre, 0)
    temporal = carpeta / "armando.mp4"
    try:
        seguir(["ffmpeg", "-y", "-v", "error", "-nostats", "-progress", "pipe:1", *entradas,
                "-filter_complex", f"{video};{audio}", "-map", "[v]", "-map", "[a]", "-c:v", "libx264",
                "-preset", PRESET, "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                "-t", f"{largo:.2f}", "-shortest", temporal.name], carpeta, leer)
    except Exception:
        temporal.unlink(missing_ok=True)
        raise
    nombre = publicar_video(carpeta, temporal, vista, "vertical" if vertical else "karaoke")
    if not vista:  # con qué se hizo, para saber si después se cambió algo
        guardar_info(carpeta, hecho={"letra": lrc, "fondo": fondo, "voz": voz_guia, "adelanto": adelanto, "tono": tono,
                                     **estilo, **salida, **mira})
    return nombre


VISUALES = ("onda", "barras", "lineas", "ninguno")


def carpeta_imagenes(carpeta):
    """Las imágenes propias sirven para todas las canciones: van junto a la carpeta de trabajos."""
    return carpeta.parent.parent / "fondos"


def apariencia(ajustes, previo):
    """Pantalla, efectos y visualizador elegidos. Lo que un control remoto no manda se toma de lo guardado."""
    def v(clave, defecto):
        x = ajustes.get(clave, previo.get(clave))
        return defecto if x is None else x

    visual = v("visual", "")
    return {"escena": str(v("escena", "aurora")), "efectos": [str(e) for e in v("efectos", [])][:4],
            "imagen": os.path.basename(str(v("imagen", ""))), "mover": bool(v("mover", True)),
            "oscuro": max(0, min(70, int(v("oscuro", 0)))), "visual": visual if visual in VISUALES else ""}


def capa_fondo(carpeta, fondo, con_video, vertical, mira, aviso):
    """El video que se repite detrás de la letra (o encima del original), o None si no hace falta."""
    if con_video and not mira["efectos"]:
        return None
    try:
        import fondos
    except ImportError:  # en el teléfono no hay numpy: queda el degradado de siempre
        return None
    que = {"efectos": [e for e in mira["efectos"] if e in fondos.EFECTOS]}
    if not con_video:
        que["oscuro"] = mira["oscuro"]
        foto = carpeta_imagenes(carpeta) / mira["imagen"]
        if fondo == "imagen":
            if not mira["imagen"] or not foto.is_file():
                raise RuntimeError("Elige una imagen para el fondo")
            que.update(imagen=foto, mover=mira["mover"])
        else:
            que["escena"] = mira["escena"] if mira["escena"] in fondos.ESCENAS else "aurora"
    an, al = (720, 1280) if vertical else (1280, 720)
    nombre = fondos.crear(carpeta, an, al, lambda p: aviso("Dibujando el fondo", p), seguir=revisar, **que)
    for viejo in sorted(carpeta.glob("fondo_*.mp4"), key=os.path.getmtime)[:-4]:
        viejo.unlink(missing_ok=True)
    return nombre


def visualizador(tipo, an, al, corto, pos):
    """Filtros que dibujan la música sobre [bg] y dejan el resultado en [bg2]."""
    alto = round(200 * corto / 720)
    y = int(al * .55) if pos == "arriba" else al // 4
    if tipo == "barras":
        dibujo = f"showfreqs=s={an}x{alto}:mode=bar:ascale=sqrt:fscale=log:win_size=1024:rate=30:colors=0x2dd4bf|0x2dd4bf"
        claro = .65
    elif tipo == "lineas":
        dibujo = f"showwaves=s={an}x{alto}:mode=p2p:colors=0x7ae7ff:r=30:scale=sqrt"
        claro = .9
    else:
        dibujo = f"showwaves=s={an}x{alto}:mode=cline:colors=0xffffff:r=30"
        claro = .35
    return (f"[1:a]{dibujo},format=rgba,colorkey=black:0.01,colorchannelmixer=aa={claro}[ondas];"
            f"[bg][ondas]overlay=0:{y}:shortest=1[bg2]")


def publicar_video(carpeta, temporal, vista, tipo="karaoke"):
    """Deja el video terminado. Si el anterior está abierto en el reproductor, usa otro nombre."""
    base = "vista" if vista else tipo
    for viejo in carpeta.glob("vista*.mp4"):
        try:
            viejo.unlink()
        except OSError:
            pass
    for i in range(1, 100):
        nombre = f"{base}.mp4" if i == 1 else f"{base}_{i}.mp4"
        try:
            os.replace(temporal, carpeta / nombre)
        except PermissionError:
            continue
        if not vista:
            guardar_info(carpeta, video=nombre)
        return nombre
    raise RuntimeError("Cierra el reproductor de video e inténtalo de nuevo")
