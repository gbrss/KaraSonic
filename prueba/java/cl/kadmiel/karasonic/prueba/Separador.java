package cl.kadmiel.karasonic.prueba;

import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.io.RandomAccessFile;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;

/** Separa un audio PCM de 16 bits por tramos, para no llenar la memoria y poder mostrar el avance. */
final class Separador {
    static final int HZ_SALIDA = 44100;
    // El modelo trabaja en bloques de 257024 muestras: cada tramo (con su contexto) ocupa justo dos
    private static final int TOTAL = 514000, CONTEXTO = 44100;

    interface Avance {
        /** Devuelve false para cancelar. */
        boolean van(int hechos, int total);
    }

    /** Procesa las muestras [desde, hasta) y escribe un WAV estéreo. Devuelve false si se canceló. */
    static boolean separar(long motor, File pcm, int canales, int hz, long desde, long hasta, File wav, Avance avance)
            throws IOException {
        int contexto = (int) ((long) CONTEXTO * hz / HZ_SALIDA);
        int nucleo = (int) ((long) (TOTAL - 2 * CONTEXTO) * hz / HZ_SALIDA);
        int tramos = (int) ((hasta - desde + nucleo - 1) / nucleo);
        long escritas = 0;
        try (RandomAccessFile entrada = new RandomAccessFile(pcm, "r");
             OutputStream salida = new BufferedOutputStream(new FileOutputStream(wav))) {
            long marcos = entrada.length() / (2L * canales);
            salida.write(cabecera(0));
            for (int t = 0; t < tramos; t++) {
                if (!avance.van(t, tramos)) return false;
                long inicio = desde + (long) t * nucleo;
                long fin = Math.min(hasta, inicio + nucleo);
                long a = Math.max(0, inicio - contexto), b = Math.min(marcos, fin + contexto);
                byte[] bytes = new byte[(int) (b - a) * 2 * canales];
                entrada.seek(a * 2 * canales);
                entrada.readFully(bytes);
                ByteBuffer m = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN);
                float[] izq = new float[(int) (b - a)], der = new float[izq.length];
                for (int i = 0; i < izq.length; i++) {
                    izq[i] = m.getShort(i * 2 * canales) / 32768f;
                    der[i] = canales > 1 ? m.getShort(i * 2 * canales + 2) / 32768f : izq[i];
                }
                float[] r = Motor.separar(motor, izq, der, hz);
                if (r == null) throw new IOException("El modelo no devolvió audio");
                int n = r.length / 2;
                int salto = (int) Math.round((inicio - a) * (double) HZ_SALIDA / hz);
                int largo = (int) Math.round((fin - inicio) * (double) HZ_SALIDA / hz);
                ByteBuffer out = ByteBuffer.allocate(largo * 4).order(ByteOrder.LITTLE_ENDIAN);
                for (int i = 0; i < largo; i++) {
                    int k = Math.min(n - 1, salto + i);
                    out.putShort(corto(r[k]));
                    out.putShort(corto(r[n + k]));
                }
                salida.write(out.array());
                escritas += largo;
            }
        }
        try (RandomAccessFile f = new RandomAccessFile(wav, "rw")) {
            f.write(cabecera(escritas * 4));
        }
        avance.van(tramos, tramos);
        return true;
    }

    private static short corto(float v) {
        return (short) Math.max(-32768, Math.min(32767, Math.round(v * 32768f)));
    }

    private static byte[] cabecera(long datos) {
        ByteBuffer c = ByteBuffer.allocate(44).order(ByteOrder.LITTLE_ENDIAN);
        c.put("RIFF".getBytes()).putInt((int) (36 + datos)).put("WAVEfmt ".getBytes()).putInt(16);
        c.putShort((short) 1).putShort((short) 2).putInt(HZ_SALIDA).putInt(HZ_SALIDA * 4);
        c.putShort((short) 4).putShort((short) 16).put("data".getBytes()).putInt((int) datos);
        return c.array();
    }
}
