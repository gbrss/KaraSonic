#!/bin/sh
# Compila y deja en release/ el .exe y su version.json. Uso: sh publicar.sh "notas"
set -e
cd "$(dirname "$0")"
sh compilar.sh
cp KaraSonic.exe release/
python3 - "$1" <<'PY'
import hashlib, json, re, sys
v = re.search(r'Version = "([\d.]+)"', open("gui/Karaoke.cs", encoding="utf-8").read())[1]
h = hashlib.sha256(open("release/KaraSonic.exe", "rb").read()).hexdigest()
json.dump({"version": v, "sha256": h, "notas": sys.argv[1]}, open("release/version.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
sh linux/empaquetar.sh "$1"
