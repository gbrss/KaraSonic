package cl.kadmiel.karasonic.app;

import android.Manifest;
import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.ComponentName;
import android.content.ContentValues;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.content.pm.PackageManager;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.webkit.JavascriptInterface;
import android.webkit.ValueCallback;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

import org.json.JSONObject;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** La pantalla: muestra la página del motor y le presta lo que solo Android puede hacer. */
public class Principal extends Activity {
    private static final int CANCION = 1, LETRA = 2;
    private static final String APK = "https://github.com/gbrss/KaraSonic/raw/apk/KaraSonic.apk";
    private final Handler hilo = new Handler(Looper.getMainLooper());
    private FrameLayout raiz;
    private WebView web;
    private LinearLayout carga;
    private TextView mensaje;
    private View completa;
    private WebChromeClient.CustomViewCallback alSalir;
    private String cargada, enlace;

    private final ServiceConnection union = new ServiceConnection() {
        public void onServiceConnected(ComponentName n, IBinder b) {
        }

        public void onServiceDisconnected(ComponentName n) {
        }
    };

    @Override
    protected void onCreate(Bundle guardado) {
        super.onCreate(guardado);
        raiz = new FrameLayout(this);
        raiz.setBackgroundColor(0xff000000);
        web = new WebView(this);
        web.setBackgroundColor(0xff000000);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setMediaPlaybackRequiresUserGesture(false);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setTextZoom(100);
        web.addJavascriptInterface(new Puente(), "Android");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest p) {
                return !esMotor(p.getUrl()); // la app solo navega por su propio motor
            }

            @Override
            public void onReceivedHttpError(WebView v, WebResourceRequest p, android.webkit.WebResourceResponse r) {
                // sin esto, un error se ve como texto negro sobre negro
                if (p.isForMainFrame())
                    v.loadDataWithBaseURL(null, "<body style='background:#000;color:#eceaf6;font:18px sans-serif;padding:24px'>"
                            + "<h3>KaraSonic no pudo abrir (" + r.getStatusCode() + ")</h3><p>Ciérrala desde las apps recientes y ábrela de nuevo.</p>",
                            "text/html", "UTF-8", null);
            }

            @Override
            public void onPageFinished(WebView v, String url) {
                if (esMotor(Uri.parse(url))) carga.setVisibility(View.GONE);
            }
        });
        web.setWebChromeClient(new Video());
        raiz.addView(web);
        raiz.addView(crearCarga());
        raiz.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override
            public WindowInsets onApplyWindowInsets(View v, WindowInsets i) {
                v.setPadding(i.getSystemWindowInsetLeft(), i.getSystemWindowInsetTop(), i.getSystemWindowInsetRight(), i.getSystemWindowInsetBottom());
                return i.consumeSystemWindowInsets();
            }
        });
        setContentView(raiz);
        enlace = compartido(getIntent());
        bindService(new Intent(this, Motor.class), union, BIND_AUTO_CREATE);
        hilo.post(vigilar);
    }

    private static boolean esMotor(Uri u) {
        return Motor.direccion != null && u.toString().startsWith(Motor.direccion + "/");
    }

    private View crearCarga() {
        carga = new LinearLayout(this);
        carga.setOrientation(LinearLayout.VERTICAL);
        carga.setGravity(Gravity.CENTER);
        carga.setBackgroundColor(0xff000000);
        float d = getResources().getDisplayMetrics().density;
        ImageView icono = new ImageView(this);
        icono.setImageResource(R.mipmap.icono);
        carga.addView(icono, new LinearLayout.LayoutParams((int) (112 * d), (int) (112 * d)));
        ProgressBar rueda = new ProgressBar(this);
        LinearLayout.LayoutParams m = new LinearLayout.LayoutParams((int) (36 * d), (int) (36 * d));
        m.topMargin = (int) (28 * d);
        carga.addView(rueda, m);
        mensaje = new TextView(this);
        mensaje.setTextColor(0xff8f8caa);
        mensaje.setTextSize(15);
        mensaje.setGravity(Gravity.CENTER);
        mensaje.setPadding((int) (32 * d), (int) (20 * d), (int) (32 * d), 0);
        carga.addView(mensaje);
        return carga;
    }

    /** Espera al motor, y si se reinicia vuelve a cargar la página con su nueva dirección. */
    private final Runnable vigilar = new Runnable() {
        @Override
        public void run() {
            String d = Motor.direccion;
            if (d != null && !d.equals(cargada)) {
                cargada = d;
                web.loadUrl(d + "/?t=" + Motor.clave + (enlace == null ? "" : "&url=" + Uri.encode(enlace)));
                enlace = null;
            } else if (d == null) {
                carga.setVisibility(View.VISIBLE);
                carga.getChildAt(1).setVisibility(Motor.fallo == null ? View.VISIBLE : View.GONE);
                mensaje.setText(Motor.fallo != null ? Motor.fallo : Motor.paso.isEmpty() ? "Abriendo KaraSonic…" : Motor.paso);
            }
            hilo.postDelayed(this, 300);
        }
    };

    @Override
    protected void onNewIntent(Intent i) {
        super.onNewIntent(i);
        String nuevo = compartido(i);
        if (nuevo == null) return;
        if (cargada != null && cargada.equals(Motor.direccion)) js("alCompartir(" + JSONObject.quote(nuevo) + ")");
        else enlace = nuevo;
    }

    private static String compartido(Intent i) {
        if (i == null || !Intent.ACTION_SEND.equals(i.getAction())) return null;
        String t = i.getStringExtra(Intent.EXTRA_TEXT);
        if (t == null) return null;
        i.setAction(Intent.ACTION_MAIN); // que no se repita si Android vuelve a crear la pantalla
        Matcher m = Pattern.compile("https://(www\\.|m\\.|music\\.)?(youtube\\.com|youtu\\.be)/\\S+").matcher(t);
        return m.find() ? m.group() : null;
    }

    @Override
    protected void onStart() {
        super.onStart();
        Motor.aLaVista = true;
        getSystemService(android.app.NotificationManager.class).cancel(2);
        Instalador.confirmar(this);
        if (esperaPermiso) {
            esperaPermiso = false;
            if (getPackageManager().canRequestPackageInstalls()) pedirActualizacion();
        }
    }

    @Override
    protected void onStop() {
        Motor.aLaVista = false;
        js("document.querySelectorAll('video,audio').forEach(function(m){m.pause()})");
        super.onStop();
    }

    @Override
    protected void onDestroy() {
        hilo.removeCallbacks(vigilar);
        unbindService(union);
        web.destroy();
        super.onDestroy();
    }

    @Override
    public void onBackPressed() {
        if (completa != null) {
            new Video().onHideCustomView();
            return;
        }
        web.evaluateJavascript("window.atras ? atras() : false", new ValueCallback<String>() {
            @Override
            public void onReceiveValue(String usado) {
                if (!"true".equals(usado)) moveTaskToBack(true);
            }
        });
    }

    private void js(final String codigo) {
        hilo.post(new Runnable() {
            public void run() {
                web.evaluateJavascript(codigo, null);
            }
        });
    }

    private void decir(String t) {
        js("aviso(" + JSONObject.quote(t) + ")");
    }

    // ---------- Actualización ----------

    private volatile boolean actualizando;
    private boolean esperaPermiso;

    /** Sin el permiso de instalar, Android descarta la confirmación: se pide antes de descargar. */
    private void pedirActualizacion() {
        if (actualizando) return;
        if (!getPackageManager().canRequestPackageInstalls()) {
            esperaPermiso = true;
            js("alActualizar(-2)");
            startActivity(new Intent(android.provider.Settings.ACTION_MANAGE_UNKNOWN_APP_SOURCES, Uri.parse("package:" + getPackageName())));
            return;
        }
        actualizando = true;
        new Thread(new Runnable() {
            public void run() {
                instalarNueva();
            }
        }).start();
    }

    /** Baja el APK directo a una sesión de instalación; Android comprueba la firma y pide confirmar. */
    private void instalarNueva() {
        android.content.pm.PackageInstaller instalador = getPackageManager().getPackageInstaller();
        int sesion = -1;
        try {
            for (android.content.pm.PackageInstaller.SessionInfo vieja : instalador.getMySessions()) {
                try {
                    instalador.abandonSession(vieja.getSessionId());
                } catch (SecurityException yaNoEsta) {
                    // nada que limpiar
                }
            }
            java.net.HttpURLConnection c = (java.net.HttpURLConnection) new java.net.URL(APK).openConnection();
            c.setConnectTimeout(15000);
            c.setReadTimeout(30000);
            if (c.getResponseCode() != 200) throw new IOException("la descarga respondió " + c.getResponseCode());
            long total = c.getContentLength(), van = 0;
            android.content.pm.PackageInstaller.SessionParams p = new android.content.pm.PackageInstaller.SessionParams(
                    android.content.pm.PackageInstaller.SessionParams.MODE_FULL_INSTALL);
            p.setAppPackageName(getPackageName());
            sesion = instalador.createSession(p);
            try (android.content.pm.PackageInstaller.Session s = instalador.openSession(sesion)) {
                try (InputStream in = c.getInputStream(); OutputStream out = s.openWrite("app.apk", 0, total > 0 ? total : -1)) {
                    byte[] b = new byte[1 << 16];
                    int antes = -1;
                    for (int n; (n = in.read(b)) > 0; ) {
                        out.write(b, 0, n);
                        van += n;
                        int pct = total > 0 ? (int) (van * 100 / total) : 0;
                        if (pct != antes && pct < 100) js("alActualizar(" + (antes = pct) + ")");
                    }
                    s.fsync(out);
                }
                if (total > 0 && van != total) throw new IOException("la descarga se cortó");
                int cambiable = Build.VERSION.SDK_INT >= 31 ? android.app.PendingIntent.FLAG_MUTABLE : 0;
                s.commit(android.app.PendingIntent.getBroadcast(getApplicationContext(), sesion, new Intent(getApplicationContext(), Instalador.class),
                        android.app.PendingIntent.FLAG_UPDATE_CURRENT | cambiable).getIntentSender());
            }
            js("alActualizar(100)");
        } catch (Exception e) {
            if (sesion >= 0) {
                try {
                    instalador.abandonSession(sesion);
                } catch (SecurityException yaNoEsta) {
                    // nada que limpiar
                }
            }
            js("alActualizar(-1, " + JSONObject.quote(String.valueOf(e.getMessage())) + ")");
        }
        actualizando = false;
    }

    // ---------- Archivos ----------

    @Override
    protected void onActivityResult(final int pedido, int respuesta, Intent datos) {
        if (respuesta != RESULT_OK || datos == null || datos.getData() == null) return;
        final Uri u = datos.getData();
        if (pedido == CANCION) decir("Copiando el archivo…");
        new Thread(new Runnable() {
            public void run() {
                try {
                    if (pedido == LETRA) js("alImportar(" + JSONObject.quote(texto(u)) + ")");
                    else js("alElegir(" + JSONObject.quote(importar(u)) + ")");
                } catch (Exception e) {
                    decir("No pude leer ese archivo: " + e.getMessage());
                }
            }
        }).start();
    }

    private String importar(Uri u) throws IOException {
        String nombre = null;
        try (Cursor c = getContentResolver().query(u, new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (c != null && c.moveToFirst()) nombre = c.getString(0);
        }
        nombre = nombre == null ? "Canción" : nombre.replaceAll("[\\\\/:*?\"<>|\\p{Cntrl}]", " ").trim();
        if (nombre.isEmpty() || nombre.startsWith(".")) nombre = "Canción" + nombre;
        File carpeta = new File(Motor.datos(this), "importar");
        carpeta.mkdirs();
        File f = new File(carpeta, nombre);
        try (InputStream in = getContentResolver().openInputStream(u); OutputStream out = new FileOutputStream(f)) {
            copiar(in, out, Long.MAX_VALUE);
        }
        return f.getName();
    }

    private String texto(Uri u) throws IOException {
        ByteArrayOutputStream t = new ByteArrayOutputStream();
        try (InputStream in = getContentResolver().openInputStream(u)) {
            copiar(in, t, 1000000);
        }
        byte[] b = t.toByteArray();
        try {
            return StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(b)).toString().replace("\ufeff", "");
        } catch (CharacterCodingException antiguo) {
            return new String(b, "windows-1252");
        }
    }

    private static void copiar(InputStream in, OutputStream out, long tope) throws IOException {
        byte[] b = new byte[1 << 16];
        long van = 0;
        for (int n; (n = in.read(b)) > 0; ) {
            if ((van += n) > tope) throw new IOException("es demasiado grande");
            out.write(b, 0, n);
        }
    }

    /** Copia a la carpeta pública KaraSonic, donde lo ven la galería y las demás apps. */
    private void publicar(InputStream origen, String nombre) throws IOException {
        boolean video = nombre.endsWith(".mp4"), audio = nombre.endsWith(".mp3");
        ContentValues v = new ContentValues();
        v.put(MediaStore.MediaColumns.DISPLAY_NAME, nombre);
        v.put(MediaStore.MediaColumns.MIME_TYPE, video ? "video/mp4" : audio ? "audio/mpeg" : "application/octet-stream");
        v.put(MediaStore.MediaColumns.RELATIVE_PATH, (video ? "Movies" : audio ? "Music" : "Download") + "/KaraSonic");
        v.put(MediaStore.MediaColumns.IS_PENDING, 1);
        Uri u = getContentResolver().insert(video ? MediaStore.Video.Media.EXTERNAL_CONTENT_URI : audio
                ? MediaStore.Audio.Media.EXTERNAL_CONTENT_URI : MediaStore.Downloads.EXTERNAL_CONTENT_URI, v);
        if (u == null) throw new IOException("Android no permitió guardarlo");
        try (InputStream in = origen; OutputStream out = getContentResolver().openOutputStream(u)) {
            copiar(in, out, Long.MAX_VALUE);
        } catch (IOException e) {
            getContentResolver().delete(u, null, null);
            throw e;
        }
        v.clear();
        v.put(MediaStore.MediaColumns.IS_PENDING, 0);
        getContentResolver().update(u, v, null, null);
    }

    private void enviar(Uri u, String tipo) {
        Intent i = new Intent(Intent.ACTION_SEND).setType(tipo).putExtra(Intent.EXTRA_STREAM, u).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
        i.setClipData(ClipData.newRawUri("", u));
        startActivity(Intent.createChooser(i, "Compartir"));
    }

    private void elegir(int pedido, String... tipos) {
        Intent i = new Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
        if (tipos.length > 0) i.putExtra(Intent.EXTRA_MIME_TYPES, tipos);
        startActivityForResult(i, pedido);
    }

    /** Lo que la página puede pedirle a Android. */
    private class Puente {
        @JavascriptInterface
        public String version() {
            try {
                return getPackageManager().getPackageInfo(getPackageName(), 0).versionName;
            } catch (PackageManager.NameNotFoundException e) {
                return "";
            }
        }

        @JavascriptInterface
        public void actualizar() {
            hilo.post(new Runnable() {
                public void run() {
                    pedirActualizacion();
                }
            });
        }

        @JavascriptInterface
        public String portapapeles() {
            ClipData c = getSystemService(ClipboardManager.class).getPrimaryClip();
            return c == null || c.getItemCount() == 0 ? "" : String.valueOf(c.getItemAt(0).coerceToText(Principal.this));
        }

        @JavascriptInterface
        public void trabajando() {
            hilo.post(new Runnable() {
                public void run() {
                    if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
                        requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 1);
                    try {
                        startForegroundService(new Intent(Principal.this, Motor.class));
                    } catch (IllegalStateException enSegundoPlano) {
                        // Android no lo permite con la app oculta: el trabajo sigue mientras la pantalla exista
                    }
                }
            });
        }

        /** true si Android ya deja trabajar a la app sin restricciones de batería. */
        @JavascriptInterface
        public boolean bateriaLibre() {
            return getSystemService(android.os.PowerManager.class).isIgnoringBatteryOptimizations(getPackageName());
        }

        @JavascriptInterface
        public void liberarBateria() {
            Uri app = Uri.parse("package:" + getPackageName());
            try {
                startActivity(new Intent(android.provider.Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS, app));
            } catch (android.content.ActivityNotFoundException sinDialogo) {
                startActivity(new Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS, app));
            }
        }

        @JavascriptInterface
        public void elegirArchivo() {
            elegir(CANCION, "audio/*", "video/*");
        }

        @JavascriptInterface
        public void importarLetra() {
            elegir(LETRA);
        }

        @JavascriptInterface
        public void exportarLetra(String nombre, String letra) {
            guardarEn(new ByteArrayInputStream(letra.getBytes(StandardCharsets.UTF_8)), nombre, "Guardada en Descargas › KaraSonic");
        }

        @JavascriptInterface
        public void guardar(String job, String archivo, String nombre) {
            File f = Archivos.archivo(Principal.this, job, archivo);
            try {
                if (f == null) throw new IOException("ya no existe");
                guardarEn(new FileInputStream(f), nombre, nombre.endsWith(".mp4") ? "Guardado en la galería" : "Guardada en Música › KaraSonic");
            } catch (IOException e) {
                decir("No pude guardarlo: " + e.getMessage());
            }
        }

        private void guardarEn(final InputStream origen, final String nombre, final String listo) {
            decir("Guardando…");
            new Thread(new Runnable() {
                public void run() {
                    try {
                        publicar(origen, nombre);
                        decir(listo);
                    } catch (Exception e) {
                        decir("No pude guardarlo: " + e.getMessage());
                    }
                }
            }).start();
        }

        @JavascriptInterface
        public void compartir(String job, String archivo, String nombre) {
            if (Archivos.archivo(Principal.this, job, archivo) != null)
                enviar(Archivos.uri(job, archivo, nombre), nombre.endsWith(".mp4") ? "video/mp4" : "audio/mpeg");
        }

        @JavascriptInterface
        public void compartirRegistro() {
            enviar(Uri.parse("content://cl.kadmiel.karasonic.app.archivos/registro.txt"), "text/plain");
        }

        @JavascriptInterface
        public void abrir(String url) {
            if (url.startsWith("https://")) startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse(url)));
        }
    }

    /** Video a pantalla completa. */
    private class Video extends WebChromeClient {
        @Override
        public void onShowCustomView(View v, CustomViewCallback salir) {
            completa = v;
            alSalir = salir;
            v.setBackgroundColor(0xff000000);
            raiz.addView(v, new ViewGroup.LayoutParams(-1, -1));
            raiz.setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
            setRequestedOrientation(android.content.pm.ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
            getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        }

        @Override
        public void onHideCustomView() {
            if (completa == null) return;
            raiz.removeView(completa);
            completa = null;
            raiz.setSystemUiVisibility(0);
            setRequestedOrientation(android.content.pm.ActivityInfo.SCREEN_ORIENTATION_UNSPECIFIED);
            getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
            alSalir.onCustomViewHidden();
        }
    }
}
