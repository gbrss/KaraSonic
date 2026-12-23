"""Junta en un solo zip lo que el motor necesita dentro del teléfono.

    python empaquetar.py salida.zip python.zip ffmpeg.zip carpeta_de_paquetes_de_python

Los enlaces simbólicos van aparte, en ENLACES.txt, porque Java no los lee de un zip.
"""
import re
import stat
import sys
import zipfile
from pathlib import Path

AQUI = Path(__file__).parent
SOBRA = re.compile(r"/(girepository-1\.0|glib-2\.0|engines-3|lib2to3|idlelib|ensurepip|pydoc_data|turtledemo|tkinter|test|tests|"
                   r"__pycache__)/|\.(a|la|pyc)$|_test|_xx|/(turtle|pydoc)\.py$|libaria2|/inputrc$|/terminfo/")


def main(salida, python, ffmpeg, paquetes):
    enlaces, puestos = [], set()
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        def poner(nombre, datos):
            if nombre not in puestos:  # las dos partes comparten algunas bibliotecas
                puestos.add(nombre)
                z.writestr(zipfile.ZipInfo(nombre, (2026, 1, 1, 0, 0, 0)), datos, zipfile.ZIP_DEFLATED)

        for origen in (python, ffmpeg):
            with zipfile.ZipFile(origen) as o:
                for i in o.infolist():
                    nombre = i.filename.lstrip("./")
                    if i.is_dir() or SOBRA.search("/" + nombre):
                        continue
                    if stat.S_ISLNK(i.external_attr >> 16):
                        if nombre not in puestos:
                            puestos.add(nombre)
                            enlaces.append(f"{nombre}\t{o.read(i).decode()}")
                    else:
                        poner(nombre, o.read(i))
        for p in sorted(Path(paquetes).rglob("*")):
            relativo = p.relative_to(paquetes).as_posix()
            if p.is_file() and not re.search(r"__pycache__|^(bin|share)/|\.(pyi|c)$", relativo):
                poner("paquetes/" + relativo, p.read_bytes())
        for p in [AQUI.parent / n for n in ("app.py", "motor.py", "letras.py", "movil.py", "sala.py")] + sorted((AQUI / "motor").iterdir()):
            if p.is_file():
                poner("motor/" + p.name, p.read_bytes())
        poner("ENLACES.txt", "\n".join(enlaces))


if __name__ == "__main__":
    main(*sys.argv[1:])
