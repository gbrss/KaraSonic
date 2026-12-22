package cl.kadmiel.karasonic.prueba;

import android.app.Activity;
import android.app.ActivityManager;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.content.Intent;
import android.media.MediaPlayer;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.View;
import android.view.WindowManager;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.Locale;

/** Mide cuánto tarda este teléfono en quitar la voz de una canción. */
public class Principal extends Activity {
    private static final String MODELO_URL =
            "https://github.com/k2-fsa/sherpa-onnx/releases/download/source-separation-models/UVR_MDXNET_9482.onnx";
    private static final String MODELO_SHA = "9d78f8566fa8198065214ab628be1de966a500c57786695aa4b13e2b27a7727d";

    private Button corta, completa, sinVoz, original, copiar, cancelar;
    private TextView estado, resultado;
    private ProgressBar barra;
    private MediaPlayer sonando;
    private Uri cancion;
    private volatile boolean cancelado, ocupado;
    private boolean soloMinuto;

    @Override
    protected void onCreate(Bundle guardado) {
        super.onCreate(guardado);
        LinearLayout v = new LinearLayout(this);
        v.setOrientation(LinearLayout.VERTICAL);
        v.setPadding(48, 64, 48, 48);
        texto(v, "KaraSonic · prueba", 24, 0xff2dd4bf);
        texto(v, "Quita la voz de una canción usando solo este teléfono y mide cuánto tarda. "
                + "Deja la app abierta y, si puedes, enchufado.", 15, 0xffc9c6dd);
        corta = boton(v, "Probar con 1 minuto");
        completa = boton(v, "Canción completa");
        barra = new ProgressBar(this, null, android.R.attr.progressBarStyleHorizontal);
        v.addView(barra);
        estado = texto(v, "", 15, 0xffe8e6f5);
        cancelar = boton(v, "Cancelar");
        resultado = texto(v, "", 16, 0xffe8e6f5);
        sinVoz = boton(v, "Escuchar sin voz");
        original = boton(v, "Escuchar original");
        copiar = boton(v, "Copiar resultado");
        for (View b : new View[]{barra, cancelar, sinVoz, original, copiar}) b.setVisibility(View.GONE);
        ScrollView s = new ScrollView(this);
        s.setBackgroundColor(0xff05040a);
        s.setFitsSystemWindows(true);
        s.addView(v);
        setContentView(s);

        corta.setOnClickListener(new View.OnClickListener() {
            public void onClick(View x) { elegir(true); }
        });
        completa.setOnClickListener(new View.OnClickListener() {
            public void onClick(View x) { elegir(false); }
        });
        cancelar.setOnClickListener(new View.OnClickListener() {
            public void onClick(View x) { cancelado = true; estado.setText("Cancelando al terminar el tramo…"); }
        });
        sinVoz.setOnClickListener(new View.OnClickListener() {
            public void onClick(View x) { tocar(Uri.fromFile(salida()), sinVoz, "Escuchar sin voz"); }
        });
        original.setOnClickListener(new View.OnClickListener() {
            public void onClick(View x) { tocar(cancion, original, "Escuchar original"); }
        });
        copiar.setOnClickListener(new View.OnClickListener() {
            public void onClick(View x) {
                ((ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE))
                        .setPrimaryClip(ClipData.newPlainText("KaraSonic", resultado.getText()));
                Toast.makeText(Principal.this, "Copiado", Toast.LENGTH_SHORT).show();
            }
        });
    }

    private TextView texto(LinearLayout v, String t, int tam, int color) {
        TextView x = new TextView(this);
        x.setText(t);
        x.setTextSize(tam);
        x.setTextColor(color);
        x.setPadding(0, 16, 0, 16);
        v.addView(x);
        return x;
    }

    private Button boton(LinearLayout v, String t) {
        Button b = new Button(this);
        b.setText(t);
        v.addView(b);
        return b;
    }

    private File salida() {
        return new File(getCacheDir(), "sin-voz.wav");
    }

    private void elegir(boolean minuto) {
        soloMinuto = minuto;
        callar();
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT);
        i.addCategory(Intent.CATEGORY_OPENABLE);
        i.setType("audio/*");
        startActivityForResult(i, 1);
    }

    @Override
    protected void onActivityResult(int pedido, int respuesta, Intent datos) {
        if (respuesta != RESULT_OK || datos == null || ocupado) return;
        cancion = datos.getData();
        ocupado = true;
        cancelado = false;
        corta.setEnabled(false);
        completa.setEnabled(false);
        for (View b : new View[]{sinVoz, original, copiar}) b.setVisibility(View.GONE);
        resultado.setText("");
        barra.setProgress(0);
        barra.setVisibility(View.VISIBLE);
        cancelar.setVisibility(View.VISIBLE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        new Thread(new Runnable() {
            public void run() { procesar(cancion, soloMinuto); }
        }).start();
    }

    private void decir(final String t, final int pct) {
        runOnUiThread(new Runnable() {
            public void run() {
                if (!cancelado) estado.setText(t);
                if (pct >= 0) barra.setProgress(pct);
            }
        });
    }

    private void procesar(Uri origen, boolean minuto) {
        String fin = null, error = null;
        File pcm = new File(getCacheDir(), "original.pcm");
        long motor = 0;
        try {
            System.loadLibrary("onnxruntime");
            System.loadLibrary("sherpa-onnx-c-api");
            System.loadLibrary("puente");
            File modelo = modelo();
            decir("Leyendo la canción…", 0);
            final Audio a = Audio.decodificar(this, origen, pcm);
            long marcos = pcm.length() / (2L * a.canales);
            long desde = 0, hasta = marcos;
            if (minuto && marcos > 60L * a.hz) {
                // desde el segundo 45, donde casi siempre ya se canta
                desde = Math.min(45L * a.hz, marcos - 60L * a.hz);
                hasta = desde + 60L * a.hz;
            }
            if (hasta <= desde) throw new IOException("La canción está vacía");
            decir("Cargando el modelo…", 0);
            int hilos = Math.min(4, Runtime.getRuntime().availableProcessors());
            motor = Motor.crear(modelo.getAbsolutePath(), hilos);
            if (motor == 0) throw new IOException("No se pudo cargar el modelo");
            final long inicio = System.nanoTime();
            boolean listo = Separador.separar(motor, pcm, a.canales, a.hz, desde, hasta, salida(),
                    new Separador.Avance() {
                        public boolean van(int hechos, int total) {
                            long s = (System.nanoTime() - inicio) / 1000000000L;
                            String queda = hechos == 0 ? "" : " · quedan unos " + reloj(s * (total - hechos) / hechos);
                            decir("Quitando la voz… " + reloj(s) + queda, 100 * hechos / total);
                            return !cancelado;
                        }
                    });
            if (listo) {
                double tardo = (System.nanoTime() - inicio) / 1e9;
                double audio = (hasta - desde) / (double) a.hz;
                double veces = tardo / audio;
                ActivityManager.MemoryInfo ram = new ActivityManager.MemoryInfo();
                ((ActivityManager) getSystemService(Context.ACTIVITY_SERVICE)).getMemoryInfo(ram);
                fin = String.format(Locale.US,
                        "Audio procesado: %s\nTardó: %s (%.1f veces la duración)\n"
                                + "Una canción de 3:30 tardaría unos %s\n\n%s %s · Android %s · %d núcleos · %.1f GB de RAM",
                        reloj(Math.round(audio)), reloj(Math.round(tardo)), veces, reloj(Math.round(veces * 210)),
                        Build.MANUFACTURER, Build.MODEL, Build.VERSION.RELEASE,
                        Runtime.getRuntime().availableProcessors(), ram.totalMem / 1073741824.0);
            }
        } catch (Throwable e) { // también falta de memoria o una biblioteca que no carga
            error = e.getMessage() == null ? e.toString() : e.getMessage();
        } finally {
            if (motor != 0) Motor.cerrar(motor);
            pcm.delete();
        }
        terminar(fin, error);
    }

    private void terminar(final String fin, final String error) {
        runOnUiThread(new Runnable() {
            public void run() {
                ocupado = false;
                corta.setEnabled(true);
                completa.setEnabled(true);
                cancelar.setVisibility(View.GONE);
                getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
                if (fin != null) {
                    estado.setText("¡Listo!");
                    resultado.setText(fin);
                    sinVoz.setVisibility(View.VISIBLE);
                    original.setVisibility(View.VISIBLE);
                    copiar.setVisibility(View.VISIBLE);
                } else {
                    barra.setVisibility(View.GONE);
                    estado.setText(error == null ? "Cancelado." : "Falló: " + error);
                }
            }
        });
    }

    /** El modelo se descarga una sola vez y se comprueba antes de usarlo. */
    private File modelo() throws Exception {
        File f = new File(getFilesDir(), "modelo.onnx");
        if (f.isFile()) return f;
        File parte = new File(getFilesDir(), "modelo.parte");
        HttpURLConnection c = (HttpURLConnection) new URL(MODELO_URL).openConnection();
        c.setConnectTimeout(20000);
        c.setReadTimeout(30000);
        if (c.getResponseCode() != 200) throw new IOException("No pude descargar el modelo (" + c.getResponseCode() + ")");
        long total = c.getContentLength(), van = 0;
        MessageDigest sha = MessageDigest.getInstance("SHA-256");
        try (InputStream in = c.getInputStream(); OutputStream out = new FileOutputStream(parte)) {
            byte[] b = new byte[65536];
            for (int n; (n = in.read(b)) > 0; ) {
                if (cancelado) throw new IOException("Descarga cancelada");
                out.write(b, 0, n);
                sha.update(b, 0, n);
                van += n;
                if (total > 0) decir("Descargando el modelo (solo la primera vez)…", (int) (100 * van / total));
            }
        }
        StringBuilder h = new StringBuilder();
        for (byte x : sha.digest()) h.append(String.format("%02x", x & 255));
        if (!h.toString().equals(MODELO_SHA) || !parte.renameTo(f)) {
            parte.delete();
            throw new IOException("La descarga del modelo llegó incompleta, vuelve a intentarlo");
        }
        return f;
    }

    private static String reloj(long s) {
        return String.format(Locale.US, "%d:%02d", s / 60, s % 60);
    }

    private void tocar(Uri que, Button b, String nombre) {
        boolean parar = "Detener".contentEquals(b.getText());
        callar();
        if (parar) return;
        sonando = MediaPlayer.create(this, que);
        if (sonando == null) return;
        sonando.start();
        b.setText("Detener");
    }

    private void callar() {
        if (sonando != null) sonando.release();
        sonando = null;
        sinVoz.setText("Escuchar sin voz");
        original.setText("Escuchar original");
    }

    @Override
    protected void onDestroy() {
        cancelado = true;
        if (sonando != null) sonando.release();
        super.onDestroy();
    }
}
