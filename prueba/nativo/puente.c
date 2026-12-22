/* Une Java con la separación de voz de sherpa-onnx (API en C). */
#include <jni.h>
#include <stdint.h>
#include "c-api.h"

/* sin libc: el compilador puede pedir memset por su cuenta */
__attribute__((visibility("hidden"))) void *memset(void *d, int v, __SIZE_TYPE__ n) {
    volatile unsigned char *p = d;
    while (n--) *p++ = (unsigned char)v;
    return d;
}

#define F(nombre) Java_cl_kadmiel_karasonic_prueba_Motor_##nombre

JNIEXPORT jlong JNICALL F(crear)(JNIEnv *env, jclass c, jstring modelo, jint hilos) {
    const char *ruta = (*env)->GetStringUTFChars(env, modelo, 0);
    SherpaOnnxOfflineSourceSeparationConfig cfg;
    memset(&cfg, 0, sizeof cfg);
    cfg.model.uvr.model = ruta;
    cfg.model.num_threads = hilos;
    cfg.model.provider = "cpu";
    const SherpaOnnxOfflineSourceSeparation *s = SherpaOnnxCreateOfflineSourceSeparation(&cfg);
    (*env)->ReleaseStringUTFChars(env, modelo, ruta);
    return (jlong)(intptr_t)s;
}

/* Devuelve la pista sin voz a 44100 Hz: primero todo el canal izquierdo, después el derecho. */
JNIEXPORT jfloatArray JNICALL F(separar)(JNIEnv *env, jclass c, jlong h, jfloatArray izq, jfloatArray der, jint hz) {
    jsize n = (*env)->GetArrayLength(env, izq);
    jfloat *l = (*env)->GetFloatArrayElements(env, izq, 0);
    jfloat *r = (*env)->GetFloatArrayElements(env, der, 0);
    const float *canales[2] = {l, r};
    const SherpaOnnxSourceSeparationOutput *o = SherpaOnnxOfflineSourceSeparationProcess(
        (const SherpaOnnxOfflineSourceSeparation *)(intptr_t)h, canales, 2, n, hz);
    (*env)->ReleaseFloatArrayElements(env, izq, l, JNI_ABORT);
    (*env)->ReleaseFloatArrayElements(env, der, r, JNI_ABORT);
    if (!o) return 0;
    jfloatArray salida = 0;
    if (o->num_stems >= 2 && o->stems[1].num_channels >= 2) { /* 0 es la voz, 1 es el resto */
        const SherpaOnnxSourceSeparationStem *s = &o->stems[1];
        salida = (*env)->NewFloatArray(env, s->n * 2);
        if (salida) {
            (*env)->SetFloatArrayRegion(env, salida, 0, s->n, s->samples[0]);
            (*env)->SetFloatArrayRegion(env, salida, s->n, s->n, s->samples[1]);
        }
    }
    SherpaOnnxDestroySourceSeparationOutput(o);
    return salida;
}

JNIEXPORT void JNICALL F(cerrar)(JNIEnv *env, jclass c, jlong h) {
    SherpaOnnxDestroyOfflineSourceSeparation((const SherpaOnnxOfflineSourceSeparation *)(intptr_t)h);
}
