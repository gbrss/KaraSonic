#!/usr/bin/env bash
# En GitHub Actions: instala con linux/instalar.sh (en la máquina o dentro de un contenedor) y maneja la app.
set -x
mkdir -p r; exec > >(tee r/salida.txt) 2>&1
sudo apt-get update -qq; sudo apt-get install -y -qq espeak-ng ffmpeg xvfb >/dev/null
espeak-ng -s 110 -w /tmp/voz.wav "it always seems like time stands still. never gonna give you up. never gonna let you down."
ffmpeg -v error -y -f lavfi -i testsrc=size=640x360:rate=30 -i /tmp/voz.wav -f lavfi -i "sine=frequency=220" \
  -filter_complex "[1:a][2:a]amix=inputs=2:duration=first:weights=1 0.2[a]" -map 0:v -map "[a]" -shortest -pix_fmt yuv420p /tmp/prueba.mp4
NAV="--remote-debugging-port=9222 --remote-allow-origins=*"

if [ -z "$IMAGEN" ]; then
  # Ubuntu como llega a casa de alguien: sin Chrome. El instalador pone Chromium (snap)
  sudo apt-get purge -y -qq google-chrome-stable chromium chromium-browser microsoft-edge-stable >/dev/null 2>&1
  sudo snap remove chromium 2>/dev/null
  for n in google-chrome-stable google-chrome chromium chromium-browser brave-browser microsoft-edge-stable; do
    while r=$(command -v $n); do sudo rm -f "$r"; hash -r; done
  done
  cp /tmp/prueba.mp4 "$HOME/prueba.mp4"; ARCHIVO="$HOME/prueba.mp4"; CASA="$HOME/KaraSonic"
  correr() { bash -c "$1"; }
  KARASONIC_FUENTE="file://$PWD/release/" bash linux/instalar.sh || exit 1
  SRC="$PWD"
else
  docker run -d --name ks --network host --shm-size=1g -v "$PWD:/src" "$IMAGEN" sleep infinity
  case "$IMAGEN" in
    debian*) docker exec ks sh -c "apt-get update -qq && apt-get install -y -qq sudo curl xvfb xauth >/dev/null" ;;
    fedora*) docker exec ks sh -c "dnf install -y -q sudo curl xorg-x11-server-Xvfb xorg-x11-xauth procps-ng" ;;
    arch*)   docker exec ks sh -c "pacman -Syu --noconfirm --needed sudo curl xorg-server-xvfb xorg-xauth procps-ng >/dev/null" ;;
  esac
  docker exec ks sh -c "useradd -m u && echo 'u ALL=(ALL) NOPASSWD: ALL' >> /etc/sudoers"
  docker cp /tmp/prueba.mp4 ks:/home/u/prueba.mp4; docker exec ks chmod 644 /home/u/prueba.mp4
  ARCHIVO=/home/u/prueba.mp4; CASA=/home/u/KaraSonic; SRC=/src
  correr() { docker exec -u u -e HOME=/home/u ks bash -c "$1"; }
  correr "KARASONIC_FUENTE=file:///src/release/ bash /src/linux/instalar.sh" || exit 1
  NAV="$NAV --no-sandbox"
fi

# Una versión "más nueva" para probar la actualización desde la app
mkdir -p /tmp/nueva && mkdir -p /tmp/nueva/x && tar -xzf release/KaraSonic-linux.tar.gz -C /tmp/nueva/x && echo 9.9 > /tmp/nueva/x/version.txt
tar -czf /tmp/nueva/KaraSonic-linux.tar.gz -C /tmp/nueva/x .
echo "{\"version\":\"9.9\",\"sha256\":\"$(sha256sum /tmp/nueva/KaraSonic-linux.tar.gz | cut -d' ' -f1)\"}" > /tmp/nueva/linux.json
rm -rf /tmp/nueva/x; chmod -R 755 /tmp/nueva
if [ -z "$IMAGEN" ]; then cp -r /tmp/nueva "$HOME/nueva"; FUENTE="file://$HOME/nueva/"; else docker cp /tmp/nueva ks:/home/u/nueva; docker exec ks chmod -R 755 /home/u/nueva; FUENTE=file:///home/u/nueva/; fi

correr "cat \$HOME/.local/share/applications/karasonic.desktop; (KARASONIC_FUENTE=$FUENTE KARASONIC_NAVEGADOR='$NAV' KARASONIC_NAVEGADOR_PANTALLA='${NAV/9222/9223}' setsid xvfb-run -a -s '-screen 0 1366x768x24' $CASA/karasonic </dev/null >/dev/null 2>&1 &)"
if [ -z "$IMAGEN" ]; then
  sleep 45; ps -eo args | grep -i "[c]hrom" | head -3 | cut -c1-600; curl -s -m 5 http://127.0.0.1:9222/json/version; ss -ltnp | grep -i chrom
  X=$(ps -eo args | grep -o "[X]vfb :[0-9]*" | grep -o ":[0-9]*" | head -1); A=$(ps -eo args | grep -o "\-auth /tmp/xvfb-run[^ ]*" | head -1 | cut -d" " -f2)
  XAUTHORITY=$A ffmpeg -v error -y -f x11grab -video_size 1366x768 -i $X -frames:v 1 r/00-escritorio.png
fi
node pruebas/linux.js "$ARCHIVO"
correr "$CASA/python/bin/python $SRC/pruebas/letras_reales.py $CASA/app; echo letras reales: \$?"
correr 'for o in "--multiple --file-filter=Audio|*.mp3" "--save --confirm-overwrite --filename=$HOME/a.lrc"; do timeout 6 xvfb-run -a zenity --file-selection $o 2>/dev/null; echo "zenity $? (124 = abrió)"; done'
sleep 8
correr "pgrep -af 'anfitrion.py|demucs|ffmpeg' | grep -v pgrep || echo 'nada quedó abierto'; echo REGISTRO; grep -v '\" 200 -' $CASA/registro.txt | tail -40"
