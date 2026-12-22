package cl.kadmiel.karasonic.prueba;

/** Funciones nativas (nativo/puente.c). Las bibliotecas se cargan desde quien la use. */
final class Motor {
    static native long crear(String modelo, int hilos);
    static native float[] separar(long motor, float[] izquierdo, float[] derecho, int hz);
    static native void cerrar(long motor);
}
