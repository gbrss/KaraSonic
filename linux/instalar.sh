#!/usr/bin/env bash
# Instalador de KaraSonic para Linux (64 bits). Todo queda en ~/KaraSonic.
#   curl -fsSL https://raw.githubusercontent.com/gbrss/KaraSonic/main/linux/instalar.sh | bash
set -euo pipefail

principal() {
  local CASA="${KARASONIC_CASA:-$HOME/KaraSonic}"
  local FUENTE="${KARASONIC_FUENTE:-https://raw.githubusercontent.com/gbrss/KaraSonic/main/release/}"

  decir() { printf '\n\033[1;35m▸ %s\033[0m\n' "$*"; }
  morir() { printf '\n\033[1;31m%s\033[0m\n' "$*" >&2; exit 1; }
  hay() { command -v "$1" >/dev/null 2>&1; }
  navegador() { local n; for n in google-chrome-stable google-chrome chromium chromium-browser brave-browser brave microsoft-edge-stable vivaldi-stable; do hay "$n" && return 0; done; return 1; }

  [ "$(uname -s)" = Linux ] && [ "$(uname -m)" = x86_64 ] || morir "KaraSonic necesita Linux de 64 bits (x86_64)."
  [ "$(id -u)" != 0 ] || [ -n "${KARASONIC_ROOT:-}" ] || morir "Ejecútalo con tu usuario, sin sudo: pide la clave solo cuando la necesita."
  local SUDO=""; [ "$(id -u)" = 0 ] || SUDO=sudo

  # ---------- Lo que se le pide al sistema ----------
  local pm=""; for p in apt-get dnf pacman zypper; do hay $p && { pm=$p; break; }; done
  instalar() {
    case "$pm" in
      apt-get) $SUDO apt-get install -y "$@" ;;
      dnf) $SUDO dnf install -y "$@" ;;
      pacman) $SUDO pacman -S --needed --noconfirm "$@" ;;
      zypper) $SUDO zypper --non-interactive install "$@" ;;
    esac
  }
  local faltan=()
  falta() { hay "$1" || faltan+=("$2"); }
  falta curl curl; falta tar tar; falta unzip unzip
  falta xz "$([ "$pm" = apt-get ] && echo xz-utils || echo xz)"
  falta zenity zenity; falta xdg-open xdg-utils; falta xclip xclip; falta wl-paste wl-clipboard
  falta notify-send "$(case $pm in apt-get) echo libnotify-bin ;; zypper) echo libnotify-tools ;; *) echo libnotify ;; esac)"
  if [ ${#faltan[@]} -gt 0 ]; then
    [ -n "$pm" ] || morir "Instala primero: ${faltan[*]}"
    decir "Instalando lo que falta en el sistema: ${faltan[*]}"
    [ "$pm" != apt-get ] || $SUDO apt-get update
    instalar "${faltan[@]}"
  fi
  if ! navegador; then
    decir "Instalando Chromium, que muestra la ventana de KaraSonic"
    instalar chromium || instalar chromium-browser || echo "No pude instalarlo: KaraSonic se abrirá en tu navegador normal."
  fi

  # ---------- KaraSonic ----------
  mkdir -p "$CASA/app" "$CASA/bin"
  local tmp; tmp=$(mktemp -d); trap "rm -rf '$tmp'" EXIT
  bajar() { decir "Descargando $1"; curl -fL --retry 3 --progress-bar -o "$3" "$2"; }

  bajar "KaraSonic" "${FUENTE}KaraSonic-linux.tar.gz" "$tmp/k.tar.gz"
  local esperada; esperada=$(curl -fsSL "${FUENTE}linux.json" | sed -n 's/.*"sha256": *"\([0-9a-f]*\)".*/\1/p')
  [ "$(sha256sum "$tmp/k.tar.gz" | cut -d' ' -f1)" = "$esperada" ] || morir "La descarga no coincide con la versión publicada. Intenta de nuevo en unos minutos."
  tar -xzf "$tmp/k.tar.gz" -C "$CASA/app"

  [ -x "$CASA/bin/uv" ] || {
    bajar "uv (instala Python)" https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-unknown-linux-gnu.tar.gz "$tmp/uv.tar.gz"
    tar -xzf "$tmp/uv.tar.gz" -C "$tmp"; cp "$tmp"/uv-x86_64-unknown-linux-gnu/uv "$CASA/bin/"; }
  [ -x "$CASA/bin/ffmpeg" ] || {
    bajar "FFmpeg" https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-linux64-gpl.tar.xz "$tmp/ff.tar.xz"
    tar -xJf "$tmp/ff.tar.xz" -C "$tmp"; cp "$tmp"/ffmpeg-*/bin/ff{mpeg,probe} "$CASA/bin/"; }
  [ -x "$CASA/bin/deno" ] || {
    bajar "Deno" https://github.com/denoland/deno/releases/latest/download/deno-x86_64-unknown-linux-gnu.zip "$tmp/deno.zip"
    unzip -oq "$tmp/deno.zip" -d "$CASA/bin"; }

  decir "Preparando Python"
  export UV_PYTHON_INSTALL_DIR="$CASA/uv-python" UV_CACHE_DIR="$CASA/uv-cache" UV_PYTHON_PREFERENCE=only-managed
  [ -x "$CASA/python/bin/python" ] || "$CASA/bin/uv" venv --python 3.11 "$CASA/python"
  local indice=https://download.pytorch.org/whl/cpu tipo="para el procesador"
  if hay nvidia-smi && nvidia-smi -L >/dev/null 2>&1; then indice=https://download.pytorch.org/whl/cu126; tipo="para tu tarjeta NVIDIA"; fi
  decir "Instalando la inteligencia artificial $tipo (es lo que más pesa)"
  "$CASA/bin/uv" pip install --python "$CASA/python/bin/python" torch==2.6.0 torchaudio==2.6.0 --index-url "$indice"
  "$CASA/bin/uv" pip install --python "$CASA/python/bin/python" -r "$CASA/app/requirements.txt"

  cat > "$CASA/karasonic" <<'LANZADOR'
#!/usr/bin/env bash
CASA="$(dirname "$(readlink -f "$0")")"
export PATH="$CASA/bin:$PATH" TORCH_HOME="$CASA/modelos/torch" HF_HOME="$CASA/modelos/hf" PYTHONNOUSERSITE=1 PYTHONUTF8=1
export UV_CACHE_DIR="$CASA/uv-cache" KARAOKE_VENTANA=1
[ -f "$CASA/registro.txt" ] && [ "$(stat -c %s "$CASA/registro.txt")" -gt 2000000 ] && rm "$CASA/registro.txt"
exec "$CASA/python/bin/python" -u "$CASA/app/anfitrion.py" "$@" >> "$CASA/registro.txt" 2>&1
LANZADOR
  chmod +x "$CASA/karasonic"

  decir "Descargando los modelos de voz y de letra"
  TORCH_HOME="$CASA/modelos/torch" HF_HOME="$CASA/modelos/hf" "$CASA/python/bin/python" -c \
    "from demucs.pretrained import get_model; get_model('htdemucs'); from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')"

  cat > "$CASA/desinstalar.sh" <<DESINSTALAR
#!/usr/bin/env bash
read -rp "¿Borrar KaraSonic y todas sus canciones? (s/N) " r
[ "\$r" = s ] || exit 0
rm -f "$HOME/.local/bin/karasonic" "$HOME/.local/share/applications/karasonic.desktop"
rm -rf "$CASA"
DESINSTALAR
  chmod +x "$CASA/desinstalar.sh"

  mkdir -p "$HOME/.local/bin" "$HOME/.local/share/applications"
  ln -sf "$CASA/karasonic" "$HOME/.local/bin/karasonic"
  cat > "$HOME/.local/share/applications/karasonic.desktop" <<ENTRADA
[Desktop Entry]
Type=Application
Name=KaraSonic
Comment=Crea videos de karaoke
Exec="$CASA/karasonic"
Icon=$CASA/app/static/icono.png
Terminal=false
Categories=AudioVideo;Audio;Video;
StartupWMClass=KaraSonic
ENTRADA
  hay update-desktop-database && update-desktop-database "$HOME/.local/share/applications" || true

  decir "¡Listo! Abre KaraSonic desde el menú de aplicaciones o escribe: $CASA/karasonic"
}

# Todo dentro de una función: si la descarga del instalador se corta, no se ejecuta a medias
principal "$@"
