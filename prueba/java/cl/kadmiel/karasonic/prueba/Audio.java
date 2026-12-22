package cl.kadmiel.karasonic.prueba;

import android.content.Context;
import android.media.MediaCodec;
import android.media.MediaExtractor;
import android.media.MediaFormat;
import android.net.Uri;

import java.io.BufferedOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.nio.ByteBuffer;

/** Convierte cualquier audio que Android entienda a PCM de 16 bits en un archivo. */
final class Audio {
    int canales, hz;

    static Audio decodificar(Context contexto, Uri origen, File pcm) throws IOException {
        Audio a = new Audio();
        MediaExtractor lector = new MediaExtractor();
        MediaCodec codec = null;
        try (OutputStream salida = new BufferedOutputStream(new FileOutputStream(pcm))) {
            lector.setDataSource(contexto, origen, null);
            MediaFormat formato = null;
            for (int i = 0; i < lector.getTrackCount(); i++) {
                MediaFormat f = lector.getTrackFormat(i);
                if (f.getString(MediaFormat.KEY_MIME).startsWith("audio/")) {
                    lector.selectTrack(i);
                    formato = f;
                    break;
                }
            }
            if (formato == null) throw new IOException("Ese archivo no tiene audio");
            a.canales = formato.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
            a.hz = formato.getInteger(MediaFormat.KEY_SAMPLE_RATE);
            codec = MediaCodec.createDecoderByType(formato.getString(MediaFormat.KEY_MIME));
            codec.configure(formato, null, null, 0);
            codec.start();
            MediaCodec.BufferInfo info = new MediaCodec.BufferInfo();
            boolean fin = false, flotante = false;
            while (true) {
                if (!fin) {
                    int e = codec.dequeueInputBuffer(10000);
                    if (e >= 0) {
                        int n = lector.readSampleData(codec.getInputBuffer(e), 0);
                        if (n < 0) {
                            codec.queueInputBuffer(e, 0, 0, 0, MediaCodec.BUFFER_FLAG_END_OF_STREAM);
                            fin = true;
                        } else {
                            codec.queueInputBuffer(e, 0, n, lector.getSampleTime(), 0);
                            lector.advance();
                        }
                    }
                }
                int s = codec.dequeueOutputBuffer(info, 10000);
                if (s == MediaCodec.INFO_OUTPUT_FORMAT_CHANGED) {
                    MediaFormat f = codec.getOutputFormat();
                    a.canales = f.getInteger(MediaFormat.KEY_CHANNEL_COUNT);
                    a.hz = f.getInteger(MediaFormat.KEY_SAMPLE_RATE);
                    flotante = f.containsKey("pcm-encoding") && f.getInteger("pcm-encoding") == 4;
                } else if (s >= 0) {
                    ByteBuffer b = codec.getOutputBuffer(s);
                    b.position(info.offset).limit(info.offset + info.size);
                    byte[] bytes;
                    if (flotante) {
                        java.nio.FloatBuffer v = b.order(java.nio.ByteOrder.nativeOrder()).asFloatBuffer();
                        bytes = new byte[v.remaining() * 2];
                        for (int i = 0; v.hasRemaining(); i += 2) {
                            int x = Math.max(-32768, Math.min(32767, Math.round(v.get() * 32768f)));
                            bytes[i] = (byte) x;
                            bytes[i + 1] = (byte) (x >> 8);
                        }
                    } else {
                        bytes = new byte[info.size];
                        b.get(bytes);
                    }
                    salida.write(bytes);
                    codec.releaseOutputBuffer(s, false);
                    if ((info.flags & MediaCodec.BUFFER_FLAG_END_OF_STREAM) != 0) break;
                }
            }
        } finally {
            if (codec != null) codec.release();
            lector.release();
        }
        return a;
    }
}
