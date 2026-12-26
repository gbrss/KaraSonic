"""Con letras reales de LRCLIB: las corta en otros lugares, les cambia palabras y revisa que se reconozcan igual."""
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, sys.argv[1] if len(sys.argv) > 1 else ".")
import comunidad
import letras
import motor

random.seed(7)
CANCIONES = ["Queen - Bohemian Rhapsody (Official Video)", "Soda Stereo - De Música Ligera (Video Oficial)", "Los Prisioneros - Tren al Sur",
             "a-ha - Take On Me (Official Video) [4K]", "Shakira - Antología (En vivo)", "Los Bunkers - Llueve sobre la ciudad"]
mal = 0
for titulo in CANCIONES:
    artista, cancion = titulo.split("(")[0].split("[")[0].strip().split(" - ")
    r = next((x for x in comunidad.lrclib("search?q=" + comunidad.urllib.parse.quote(f"{artista} {cancion}")) if x.get("syncedLyrics")), None)
    if not r:
        print("sin letra en LRCLIB:", titulo)
        continue
    filas = [f for f in letras.leer_lrc(r["syncedLyrics"]) if f[1]]
    # Como un subtítulo: 6 palabras por línea, sin importar dónde corta la letra, y una de cada 12 mal oída
    todas = [(t + k * 0.4, p) for t, x in filas for k, p in enumerate(x.split())]
    todas = [(t, "algo" if random.random() < 1 / 12 else p) for t, p in todas]
    corte, antes = [], 0
    for k in range(0, len(todas), 6):
        antes = max(antes, todas[k][0])
        corte.append(letras.marca(antes) + " " + " ".join(p for _, p in todas[k:k + 6]))
    with tempfile.TemporaryDirectory() as d:
        motor.guardar_info(Path(d), titulo=titulo, fuente="https://youtu.be/dQw4w9WgXcQ", letra="\n".join(corte), duracion=r["duration"])
        v = comunidad.revisar(Path(d))
    tiempos = [l[0] for l in v["lineas"]]
    junta = lambda x: "".join(comunidad.palabras(x))
    bien = v["puede"] and tiempos == sorted(tiempos) and junta(v["artista"]) == junta(artista) and junta(cancion) in junta(v["titulo"]) and junta(artista) not in junta(v["titulo"])
    mal += not bien
    print("✓" if bien else "✗", titulo, "→", v["artista"], "-", v["titulo"], f"· faltan {len(v['faltan'])} de {v['total']}, {len(v['lineas'])} tramos · {v['grabacion']}")
sys.exit(bool(mal))
