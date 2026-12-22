#!/bin/sh
# Genera KaraSonic.apk para Android 10 o superior.
#   CLAVE=ruta.jks CLAVE_PASS=... [ABI=arm64-v8a] SALIDA=ruta.apk sh telefono/compilar.sh
# Necesita: git, curl, unzip, python3 con pip, javac, aapt, dalvik-exchange, zipalign y apksigner.
set -e
cd "$(dirname "$0")"
SALIDA="$(realpath -m "${SALIDA:-KaraSonic.apk}")"
ABI="${ABI:-arm64-v8a}"
SHERPA=2.0.3
# Python, FFmpeg y QuickJS para Android, del proyecto youtubedl-android 0.18.1 (GPL-3.0)
YDA=d725d5c9a18c3a99a13ee0308bf78275dc310760
C="${CACHE:-$HOME/.cache/karasonic}"
mkdir -p "$C"
if [ ! -d "$C/yda" ]; then
    git init -q "$C/yda.tmp"
    git -C "$C/yda.tmp" fetch -q --depth 1 https://github.com/yausername/youtubedl-android $YDA
    git -C "$C/yda.tmp" checkout -q FETCH_HEAD
    mv "$C/yda.tmp" "$C/yda"
fi
[ -f "$C/sherpa-$SHERPA.aar" ] || { curl -fsSL -o "$C/s.tmp" "https://github.com/k2-fsa/sherpa-onnx/releases/download/v$SHERPA/sherpa-onnx-$SHERPA.aar"; mv "$C/s.tmp" "$C/sherpa-$SHERPA.aar"; }
if [ -z "$ANDROID_JAR" ]; then
    ANDROID_JAR="$C/android-34.jar"
    [ -f "$ANDROID_JAR" ] || { curl -fsSL -o "$C/a.tmp" https://raw.githubusercontent.com/Sable/android-platforms/master/android-34/android.jar; mv "$C/a.tmp" "$ANDROID_JAR"; }
fi
T=$(mktemp -d)
mkdir -p "$T/clases" "$T/gen" "$T/assets"
# Paquetes de Python: todos puros, sirven en cualquier procesador
python3 -m pip install -q --no-deps --target "$T/paquetes" --python-version 3.12 --implementation py --abi none --platform any \
    --only-binary=:all: flask==3.1.3 werkzeug==3.1.9 jinja2==3.1.6 click==8.5.1 itsdangerous==2.2.0 blinker==1.9.0 yt-dlp yt-dlp-ejs
python3 -m pip download -q --no-deps --no-binary :all: --no-build-isolation markupsafe==3.0.4 -d "$T/ms" || python3 -m pip download -q --no-deps --no-binary :all: markupsafe==3.0.4 -d "$T/ms"
tar xzf "$T"/ms/*.tar.gz -C "$T/ms"
cp -r "$T"/ms/*/src/markupsafe "$T/paquetes/"
aapt package -f -m -J "$T/gen" -M AndroidManifest.xml -S res -I "$ANDROID_JAR"
javac -nowarn --release 8 -cp "$ANDROID_JAR" -d "$T/clases" $(find java "$T/gen" -name '*.java')
dalvik-exchange --dex --min-sdk-version=26 --output="$T/classes.dex" "$T/clases"
mkdir -p "$T/lib/$ABI"
L="$C/yda/library/src/main/jniLibs/$ABI"; F="$C/yda/ffmpeg/src/main/jniLibs/$ABI"
cp "$L/libpython.so" "$L/libqjs.so" "$F/libffmpeg.so" "$F/libffprobe.so" "$T/lib/$ABI/"
unzip -q -j "$C/sherpa-$SHERPA.aar" "jni/$ABI/libonnxruntime.so" "jni/$ABI/libsherpa-onnx-c-api.so" -d "$T/lib/$ABI"
python3 empaquetar.py "$T/assets/motor.zip" "$L/libpython.zip.so" "$F/libffmpeg.zip.so" "$T/paquetes"
aapt package $DEPURAR -f -M AndroidManifest.xml -S res -A "$T/assets" -0 zip -I "$ANDROID_JAR" -F "$T/sin-firmar.apk"
(cd "$T" && aapt add sin-firmar.apk classes.dex lib/*/*.so >/dev/null)
zipalign -f 4 "$T/sin-firmar.apk" "$T/alineado.apk"
apksigner sign --ks "$CLAVE" --ks-pass env:CLAVE_PASS --out "$SALIDA" "$T/alineado.apk"
rm -rf "$T" "$SALIDA.idsig"
ls -l "$SALIDA"
