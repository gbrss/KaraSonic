"""Descarga, separación de voz, transcripción y armado del video."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import letras


def correr(cmd, cwd=None):
    r = subprocess.run([str(c) for c in cmd], cwd=cwd, capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError(r.stderr[-1500:])


def seguir(cmd, cwd, leer):
    """Como correr(), pero entrega la salida línea a línea para medir el avance."""
    p = subprocess.Popen([str(c) for c in cmd], cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, errors="replace")
    cola = []
    for linea in p.stdout:  # en modo texto, \r también corta líneas
        cola = (cola + [linea])[-20:]
        leer(linea)
    if p.wait():
        raise RuntimeError("".join(cola)[-1500:])


# Tramo de la barra total que ocupa cada paso, según lo que suele tardar
PASOS = {1: (0, 20), 2: (20, 23), 3: (23, 70), 4: (70, 97), 5: (97, 100)}


def etapa(aviso, n, nombre, pct=0):
    ini, fin = PASOS[n]
    pct = max(0, min(100, int(pct)))
    aviso(f"Paso {n} de 5 · {nombre}: {pct} % · Total", ini + (fin - ini) * pct // 100)


def descargar(url, carpeta, aviso):
    def gancho(d):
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
    }
    with yt_dlp.YoutubeDL(op) as y:
        info = y.extract_info(url, download=True)
    titulo = f"{info['artist']} - {info['track']}" if info.get("artist") and info.get("track") else info["title"]
    return titulo, info.get("duration") or 0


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
        def leer(linea):
            m = re.search(r"(\d+)%\|", linea)
            if m:
                etapa(aviso, 3, paso, int(m[1]))
        return leer

    try:
        # Segmento corto para que quepa en una tarjeta de 2 GB
        seguir(base + ["-d", "cuda", "--segment", "5", "audio.wav"], carpeta, medir("Quitando la voz"))
    except RuntimeError as e:
        print(e)
        etapa(aviso, 3, "Quitando la voz (con el procesador)")
        seguir(base + ["-d", "cpu", "audio.wav"], carpeta, medir("Quitando la voz (con el procesador)"))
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
        etapa(aviso, 4, "Analizando la voz", s.end * 100 / info.duration)
        oidas += [(w.start, w.end, w.word.strip()) for w in (s.words or [])]
    return oidas


def preparar(url, carpeta, aviso):
    etapa(aviso, 1, "Descargando el video")
    titulo, duracion = descargar(url, carpeta, aviso)
    separar(carpeta, duracion, aviso)
    etapa(aviso, 4, "Analizando la voz")
    oidas = escuchar(carpeta, aviso)
    (carpeta / "oidas.json").write_text(json.dumps(oidas), encoding="utf-8")
    etapa(aviso, 5, "Buscando la letra")
    lrc = letras.buscar(titulo, duracion)
    if lrc:
        filas = letras.leer_lrc(lrc)
        d = letras.desfase(filas, oidas)
        lrc = "\n".join(f"{letras.marca(t + d)} {x}" for t, x in filas)
        origen = "Letra de LRCLIB"
    else:
        lrc = letras.desde_whisper(oidas)
        origen = "Letra transcrita automáticamente: revísala bien"
    return {"titulo": titulo, "letra": lrc, "origen": origen}


def armar(carpeta, lrc, fondo, voz_guia, adelanto, aviso):
    oidas = json.loads((carpeta / "oidas.json").read_text(encoding="utf-8"))
    filas = [(max(0, t + adelanto), x) for t, x in letras.leer_lrc(lrc)]
    if not any(x for _, x in filas):
        raise RuntimeError("La letra está vacía o le faltan las marcas [mm:ss.xx]")
    oidas = [(a + adelanto, b + adelanto, p) for a, b, p in oidas]
    (carpeta / "letra.ass").write_text(letras.ass(letras.cronometrar(filas, oidas)), encoding="utf-8")

    entradas = ["-i", "original.mp4", "-i", "pista.wav", "-i", "voz.wav"]
    audio = f"[2:a]volume={voz_guia}[g];[1:a][g]amix=inputs=2:duration=first:normalize=0[a]"
    if fondo == "video":
        video = ("[0:v]scale=1280:720:force_original_aspect_ratio=decrease,"
                 "pad=1280:720:(ow-iw)/2:(oh-ih)/2,setsar=1,eq=brightness=-0.25,ass=letra.ass[v]")
    else:
        video = ("gradients=s=1280x720:r=30:c0=0x1b0b3a:c1=0x7b1fa2:c2=0x006d77:c3=0x0b132b:n=4:speed=0.015[bg];"
                 "[1:a]showwaves=s=1280x200:mode=cline:colors=0xffffff@0.35:r=30,format=rgba,"
                 "colorkey=black:0.01[ondas];"
                 "[bg][ondas]overlay=0:180:shortest=1,ass=letra.ass[v]")
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                        "pista.wav"], cwd=carpeta, capture_output=True, text=True, check=True)
    total = float(r.stdout)

    leer = avance_ffmpeg(total, lambda p: aviso("Armando el video", p))
    aviso("Armando el video", 0)

    seguir(["ffmpeg", "-y", "-v", "error", "-nostats", "-progress", "pipe:1", *entradas,
            "-filter_complex", f"{video};{audio}", "-map", "[v]", "-map", "[a]", "-c:v", "libx264",
            "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
            "-shortest", "karaoke.mp4"], carpeta, leer)
