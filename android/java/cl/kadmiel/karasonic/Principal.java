package cl.kadmiel.karasonic;

import android.app.Activity;
import android.app.AlertDialog;
import android.app.DownloadManager;
import android.content.Context;
import android.content.DialogInterface;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.Environment;
import android.text.TextUtils;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.webkit.CookieManager;
import android.webkit.DownloadListener;
import android.webkit.URLUtil;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.Toast;

import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InterfaceAddress;
import java.net.NetworkInterface;
import java.util.ArrayList;
import java.util.Collections;
import java.util.List;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Muestra la página de KaraSonic que sirve el PC, lo busca en la red y recibe enlaces compartidos. */
public class Principal extends Activity {
    private static final int PUERTO = 8765;
    private FrameLayout raiz;
    private WebView web;
    private View completa;
    private WebChromeClient.CustomViewCallback alSalir;
    private String enlace;
    private AlertDialog aviso;

    @Override
    protected void onCreate(Bundle estado) {
        super.onCreate(estado);
        raiz = new FrameLayout(this);
        web = new WebView(this);
        raiz.addView(web);
        setContentView(raiz);
        // Android 15 dibuja bajo las barras del sistema: se deja el espacio
        raiz.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override
            public WindowInsets onApplyWindowInsets(View v, WindowInsets i) {
                v.setPadding(i.getSystemWindowInsetLeft(), i.getSystemWindowInsetTop(),
                        i.getSystemWindowInsetRight(), i.getSystemWindowInsetBottom());
                return i;
            }
        });
        web.setBackgroundColor(0xff05040a);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        // al elegir una canción el video parte solo, sin tocar "reproducir"
        web.getSettings().setMediaPlaybackRequiresUserGesture(false);
        web.setWebViewClient(new Paginas());
        web.setWebChromeClient(new Video());
        web.setDownloadListener(new Descargas());
        enlace = compartido(getIntent());
        conectar();
    }

    @Override
    protected void onNewIntent(Intent intento) {
        super.onNewIntent(intento);
        String nuevo = compartido(intento);
        if (nuevo != null) {
            enlace = nuevo;
            conectar();
        }
    }

    /** El enlace de YouTube que llegó con "Compartir", si lo hay. */
    private String compartido(Intent intento) {
        if (intento == null || !Intent.ACTION_SEND.equals(intento.getAction())) return null;
        String texto = intento.getStringExtra(Intent.EXTRA_TEXT);
        if (texto == null) return null;
        Matcher m = Pattern.compile("https://(www\\.|m\\.|music\\.)?(youtube\\.com|youtu\\.be)/\\S+").matcher(texto);
        return m.find() ? m.group() : null;
    }

    private String guardada() {
        return getPreferences(MODE_PRIVATE).getString("direccion", null);
    }

    private void abrir(String direccion) {
        getPreferences(MODE_PRIVATE).edit().putString("direccion", direccion).apply();
        web.loadUrl(direccion + "/" + (enlace == null ? "" : "?url=" + Uri.encode(enlace)));
        enlace = null;
    }

    private void conectar() {
        if (guardada() != null) abrir(guardada());
        else buscar();
    }

    /** Pregunta a toda la red quién es KaraSonic. */
    private void buscar() {
        Toast.makeText(this, "Buscando tu PC…", Toast.LENGTH_SHORT).show();
        new Thread(new Runnable() {
            @Override
            public void run() {
                String hallada = null;
                try (DatagramSocket s = new DatagramSocket()) {
                    s.setBroadcast(true);
                    s.setSoTimeout(1500);
                    byte[] pregunta = "KARASONIC?".getBytes("UTF-8");
                    for (int i = 0; i < 3 && hallada == null; i++) {
                        for (InetAddress destino : difusiones()) {
                            try {
                                s.send(new DatagramPacket(pregunta, pregunta.length, destino, PUERTO));
                            } catch (java.io.IOException sinRuta) {
                                // esa red no admite difusión: se sigue con las demás
                            }
                        }
                        DatagramPacket r = new DatagramPacket(new byte[64], 64);
                        try {
                            s.receive(r);
                            if (new String(r.getData(), 0, r.getLength(), "UTF-8").startsWith("KARASONIC "))
                                hallada = "http://" + r.getAddress().getHostAddress() + ":" + PUERTO;
                        } catch (java.net.SocketTimeoutException sinRespuesta) {
                            // se vuelve a preguntar
                        }
                    }
                } catch (Exception e) {
                    // sin red: se pide la dirección
                }
                final String direccion = hallada;
                runOnUiThread(new Runnable() {
                    @Override
                    public void run() {
                        if (direccion != null) abrir(direccion);
                        else preguntar();
                    }
                });
            }
        }).start();
    }

    /** Al compartir internet, la difusión general no sale hacia el PC: se pregunta en cada red. */
    private List<InetAddress> difusiones() throws java.io.IOException {
        List<InetAddress> destinos = new ArrayList<>();
        destinos.add(InetAddress.getByName("255.255.255.255"));
        for (NetworkInterface red : Collections.list(NetworkInterface.getNetworkInterfaces())) {
            if (!red.isUp() || red.isLoopback()) continue;
            for (InterfaceAddress d : red.getInterfaceAddresses()) {
                if (d.getBroadcast() != null) destinos.add(d.getBroadcast());
            }
        }
        return destinos;
    }

    private void preguntar() {
        if (isFinishing() || (aviso != null && aviso.isShowing())) return;
        final EditText campo = new EditText(this);
        campo.setHint("192.168.1.10");
        if (guardada() != null) campo.setText(guardada().replace("http://", "").replace(":" + PUERTO, ""));
        aviso = new AlertDialog.Builder(this)
                .setTitle("No encontré tu PC")
                .setMessage("En el PC abre KaraSonic y pulsa Celular. Ambos deben estar en el mismo Wi-Fi.\n\nO escribe la dirección que muestra:")
                .setView(campo)
                .setCancelable(false)
                .setPositiveButton("Conectar", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface d, int b) {
                        String ip = campo.getText().toString().trim().replace("http://", "").replace("/", "").split(":")[0];
                        if (ip.matches("(\\d{1,3}\\.){3}\\d{1,3}")) abrir("http://" + ip + ":" + PUERTO);
                        else preguntar();
                    }
                })
                .setNeutralButton("Buscar otra vez", new DialogInterface.OnClickListener() {
                    @Override
                    public void onClick(DialogInterface d, int b) {
                        buscar();
                    }
                })
                .create();
        aviso.show();
    }

    private class Paginas extends WebViewClient {
        // Sin @Override: se compila con android-23, y este método existe desde Android 7
        public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest pedido) {
            // dentro de la app solo se navega por la página del PC
            return !pedido.getUrl().toString().startsWith(guardada() + "/");
        }

        @Override
        public void onReceivedError(WebView v, WebResourceRequest pedido, WebResourceError error) {
            if (!pedido.isForMainFrame()) return;
            Uri u = pedido.getUrl();
            if (u.getQueryParameter("url") != null) enlace = u.getQueryParameter("url"); // no perder lo compartido
            // la página de error de Android no se lee sobre el fondo oscuro: se muestra una propia
            v.loadDataWithBaseURL(null, "<body style='background:#05040a;color:#e8e6f5;font:18px sans-serif;padding:24px'>"
                    + "<h3>No pude conectar con el PC</h3><p>" + TextUtils.htmlEncode(u.getAuthority()) + "</p><p>"
                    + TextUtils.htmlEncode(String.valueOf(error.getDescription())) + "</p>", "text/html", "UTF-8", null);
            preguntar();
        }
    }

    /** Video a pantalla completa. */
    private class Video extends WebChromeClient {
        @Override
        public void onShowCustomView(View v, CustomViewCallback salir) {
            completa = v;
            alSalir = salir;
            raiz.addView(v, new ViewGroup.LayoutParams(-1, -1));
            web.setVisibility(View.GONE);
        }

        @Override
        public void onHideCustomView() {
            if (completa == null) return;
            raiz.removeView(completa);
            completa = null;
            web.setVisibility(View.VISIBLE);
            alSalir.onCustomViewHidden();
        }
    }

    private class Descargas implements DownloadListener {
        @Override
        public void onDownloadStart(String url, String agente, String disposicion, String tipo, long bytes) {
            String nombre = URLUtil.guessFileName(url, disposicion, tipo);
            DownloadManager.Request r = new DownloadManager.Request(Uri.parse(url));
            r.addRequestHeader("Cookie", CookieManager.getInstance().getCookie(url));
            r.setTitle(nombre);
            r.setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED);
            // Antes de Android 10, escribir en Descargas exige un permiso: se usa la carpeta de la app
            if (Build.VERSION.SDK_INT >= 29) r.setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, nombre);
            else r.setDestinationInExternalFilesDir(Principal.this, Environment.DIRECTORY_DOWNLOADS, nombre);
            ((DownloadManager) getSystemService(Context.DOWNLOAD_SERVICE)).enqueue(r);
            Toast.makeText(Principal.this, "Descargando " + nombre, Toast.LENGTH_LONG).show();
        }
    }

    @Override
    public void onBackPressed() {
        if (completa != null) new Video().onHideCustomView();
        else super.onBackPressed();
    }
}
