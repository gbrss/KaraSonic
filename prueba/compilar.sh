#!/bin/sh
# Genera la app de prueba (solo arm64). Necesita clang, lld, aapt, dalvik-exchange, zipalign, apksigner y android.jar.
#   CLAVE=ruta.jks CLAVE_PASS=... SALIDA=ruta.apk sh prueba/compilar.sh
set -e
cd "$(dirname "$0")"
V=2.0.3
JAR="${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}"
JNI="${JNI_INCLUDE:-$(dirname "$(find /usr/lib/jvm -name jni.h | head -1)")}"
SALIDA="$(realpath -m "${SALIDA:-KaraSonicPrueba.apk}")"
T=$(mktemp -d)
mkdir -p "$T/clases" "$T/lib/arm64-v8a"
curl -fsSL -o "$T/s.aar" "https://github.com/k2-fsa/sherpa-onnx/releases/download/v$V/sherpa-onnx-$V.aar"
curl -fsSL -o "$T/c-api.h" "https://raw.githubusercontent.com/k2-fsa/sherpa-onnx/v$V/sherpa-onnx/c-api/c-api.h"
unzip -q -j "$T/s.aar" jni/arm64-v8a/libonnxruntime.so jni/arm64-v8a/libsherpa-onnx-c-api.so -d "$T/lib/arm64-v8a"
clang --target=aarch64-linux-android24 -shared -fPIC -O2 -ffreestanding -nostdlib -fuse-ld=lld \
    -Wl,-z,max-page-size=16384 -Wl,--no-undefined -Wl,-soname,libpuente.so \
    -Inativo/incluir -I"$JNI" -I"$JNI/linux" -I"$T" nativo/puente.c \
    "$T/lib/arm64-v8a/libsherpa-onnx-c-api.so" -o "$T/lib/arm64-v8a/libpuente.so"
javac -nowarn --release 8 -cp "$JAR" -d "$T/clases" java/cl/kadmiel/karasonic/prueba/*.java
dalvik-exchange --dex --min-sdk-version=24 --output="$T/classes.dex" "$T/clases"
aapt package -f -M AndroidManifest.xml -S res -I "$JAR" -F "$T/sin-firmar.apk"
(cd "$T" && aapt add sin-firmar.apk classes.dex lib/arm64-v8a/*.so >/dev/null)
zipalign -f 4 "$T/sin-firmar.apk" "$T/alineado.apk"
apksigner sign --ks "$CLAVE" --ks-pass env:CLAVE_PASS --out "$SALIDA" "$T/alineado.apk"
rm -rf "$T" "$SALIDA.idsig"
