#!/bin/sh
# Deja en release/ el paquete para Linux y su linux.json. Uso: sh linux/empaquetar.sh "notas"
set -e
cd "$(dirname "$0")/.."
version=$(sed -n 's/.*Version = "\([0-9.]*\)".*/\1/p' gui/Karaoke.cs | head -1)
t=$(mktemp -d)
cp app.py pc.py motor.py letras.py movil.py sala.py fondos.py rapida.py comunidad.py requirements.txt linux/anfitrion.py "$t/"
mkdir "$t/static"
cp static/pc.html static/movil.html static/pantalla.html static/icono.png "$t/static/"
echo "$version" > "$t/version.txt"
tar -czf release/KaraSonic-linux.tar.gz --owner=0 --group=0 -C "$t" .
rm -rf "$t"
python3 - "$version" "$1" <<'PY'
import hashlib, json, sys
h = hashlib.sha256(open("release/KaraSonic-linux.tar.gz", "rb").read()).hexdigest()
json.dump({"version": sys.argv[1], "sha256": h, "notas": sys.argv[2]}, open("release/linux.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
