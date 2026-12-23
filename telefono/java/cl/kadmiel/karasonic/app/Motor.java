package cl.kadmiel.karasonic.app;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.os.Binder;
import android.os.IBinder;
import android.os.PowerManager;
import android.system.Os;

import org.json.JSONObject;

import java.io.BufferedInputStream;
import java.io.BufferedReader;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.Map;
import java.util.UUID;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

/** Mantiene vivo el motor de Python y muestra el avance mientras hay trabajo, aunque se cierre la pantalla. */
public class Motor extends Service {
    static volatile String direccion, clave, fallo, paso = "";
    static volatile boolean aLaVista;
    private Process proceso;
    private volatile boolean cerrando, trabajando;
    private PowerManager.WakeLock despierto;

    static File datos(Context c) {
        return new File(c.getFilesDir(), "datos");
    }

    static File registro(Context c) {
        return new File(c.getFilesDir(), "registro.txt");
    }

    @Override
    public void onCreate() {
        super.onCreate();
        direccion = null;
        fallo = null;
        NotificationManager n = getSystemService(NotificationManager.class);
        n.createNotificationChannel(new NotificationChannel("trabajo", "Progreso", NotificationManager.IMPORTANCE_LOW));
        n.createNotificationChannel(new NotificationChannel("listo", "Canciones listas", NotificationManager.IMPORTANCE_DEFAULT));
        despierto = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "KaraSonic:motor");
        despierto.setReferenceCounted(false);
        new Thread(new Runnable() {
            public void run() {
                correr();
            }
        }, "motor").start();
    }

    @Override
    public IBinder onBind(Intent i) {
        return new Binder();
    }

    @Override
    public int onStartCommand(Intent i, int marcas, int id) {
        try {
            startForeground(1, aviso("KaraSonic", "Preparando…", 0), ServiceInfo.FOREGROUND_SERVICE_TYPE_DATA_SYNC);
        } catch (IllegalStateException noPermitido) {
            // puede pasar si Android lo reinició con la app cerrada: se avanza lo que se pueda
        }
        if (!trabajando) {
            trabajando = true;
            new Thread(new Runnable() {
                public void run() {
                    acompanar();
                }
            }, "avance").start();
        }
        return START_STICKY; // si Android cierra la app a mitad de una canción, la vuelve a abrir y sigue
    }

    @Override
    public void onDestroy() {
        cerrando = true;
        direccion = null;
        cerrar();
        if (despierto.isHeld()) despierto.release();
        super.onDestroy();
    }

    private void cerrar() {
        Process p = proceso;
        if (p == null) return;
        try {
            p.getOutputStream().close(); // el motor termina solo, con todo lo que tenga abierto
        } catch (IOException yaCerrado) {
            p.destroy();
        }
    }

    // ---------- Motor ----------

    private void correr() {
        try {
            instalar();
        } catch (Exception e) {
            fallo = "No pude instalar el motor: " + e.getMessage() + "\n\nRevisa que quede espacio libre (unos 300 MB).";
            return;
        }
        for (int intento = 0; intento < 4 && !cerrando; intento++) {
            try {
                arrancar();
            } catch (Exception e) {
                fallo = "El motor no arrancó: " + e.getMessage();
            }
            direccion = null;
        }
        if (!cerrando && fallo == null) fallo = "El motor se cerró varias veces seguidas.";
    }

    private void arrancar() throws Exception {
        File motor = new File(getFilesDir(), "motor"), usr = new File(motor, "usr"), nativo = new File(getApplicationInfo().nativeLibraryDir);
        File bin = new File(getFilesDir(), "bin");
        bin.mkdirs();
        // Android cambia esta ruta en cada actualización
        for (String n : new String[]{"ffmpeg", "ffprobe", "qjs"}) {
            File enlace = new File(bin, n);
            enlace.delete();
            Os.symlink(new File(nativo, "lib" + n + ".so").getPath(), enlace.getPath());
        }
        File cache = new File(getCacheDir(), "tmp");
        borrar(cache);
        cache.mkdirs();
        datos(this).mkdirs();
        try (FileOutputStream f = new FileOutputStream(new File(motor, "fonts.conf"))) {
            f.write(("<?xml version=\"1.0\"?><!DOCTYPE fontconfig SYSTEM \"fonts.dtd\"><fontconfig><dir>/system/fonts</dir><cachedir>"
                    + new File(getFilesDir(), "fuentes") + "</cachedir><alias binding=\"same\"><family>Arial</family><prefer><family>Roboto</family>"
                    + "</prefer></alias></fontconfig>").getBytes("UTF-8"));
        }
        clave = UUID.randomUUID().toString();
        ProcessBuilder b = new ProcessBuilder(new File(nativo, "libpython.so").getPath(), "-u", new File(motor, "motor/servidor.py").getPath());
        b.directory(datos(this)).redirectErrorStream(true);
        Map<String, String> e = b.environment();
        e.put("PYTHONHOME", usr.getPath());
        e.put("PYTHONPATH", new File(motor, "motor") + ":" + new File(motor, "paquetes"));
        e.put("PYTHONUTF8", "1");
        e.put("LD_LIBRARY_PATH", new File(usr, "lib") + ":" + nativo);
        e.put("SSL_CERT_FILE", new File(usr, "etc/tls/cert.pem").getPath());
        e.put("PATH", bin + ":/system/bin");
        e.put("HOME", getFilesDir().getPath());
        e.put("TMPDIR", cache.getPath());
        e.put("FONTCONFIG_FILE", new File(motor, "fonts.conf").getPath());
        e.put("KS_SHERPA", new File(nativo, "libsherpa-onnx-c-api.so").getPath());
        e.put("KS_DATOS", datos(this).getPath());
        e.put("KS_TOKEN", clave);
        e.put("KS_BIN", bin.getPath());
        proceso = b.start();
        if (cerrando) cerrar();
        File r = registro(this);
        if (r.length() > 300000) r.delete();
        try (BufferedReader salida = new BufferedReader(new InputStreamReader(proceso.getInputStream(), "UTF-8"));
             FileOutputStream f = new FileOutputStream(r, true)) {
            for (String linea; (linea = salida.readLine()) != null; ) {
                if (linea.startsWith("PUERTO ")) direccion = "http://127.0.0.1:" + linea.substring(7).trim();
                else if (!linea.contains("\"GET /") || linea.contains("\" 5")) f.write((linea + "\n").getBytes("UTF-8"));
            }
            f.write(("El motor terminó con código " + proceso.waitFor() + "\n").getBytes("UTF-8"));
        }
    }

    /** Copia el motor a la carpeta de la app la primera vez y en cada actualización. */
    private void instalar() throws Exception {
        SharedPreferences p = getSharedPreferences("motor", MODE_PRIVATE);
        long version = getPackageManager().getPackageInfo(getPackageName(), 0).lastUpdateTime;
        File destino = new File(getFilesDir(), "motor");
        if (p.getLong("version", 0) == version && destino.isDirectory()) return;
        paso = "Instalando el motor. Es solo la primera vez…";
        File nuevo = new File(getFilesDir(), "motor.tmp");
        borrar(nuevo);
        String raiz = nuevo.getCanonicalPath() + File.separator;
        String enlaces = "";
        byte[] trozo = new byte[1 << 16];
        try (ZipInputStream z = new ZipInputStream(new BufferedInputStream(getAssets().open("motor.zip"), 1 << 16))) {
            for (ZipEntry i; (i = z.getNextEntry()) != null; ) {
                File f = new File(nuevo, i.getName());
                if (!f.getCanonicalPath().startsWith(raiz)) throw new IOException("ruta no válida");
                if (i.getName().equals("ENLACES.txt")) {
                    ByteArrayOutputStream t = new ByteArrayOutputStream();
                    for (int n; (n = z.read(trozo)) > 0; ) t.write(trozo, 0, n);
                    enlaces = t.toString("UTF-8");
                    continue;
                }
                f.getParentFile().mkdirs();
                try (OutputStream s = new FileOutputStream(f)) {
                    for (int n; (n = z.read(trozo)) > 0; ) s.write(trozo, 0, n);
                }
            }
        }
        for (String linea : enlaces.split("\n")) {
            String[] par = linea.split("\t");
            if (par.length == 2) Os.symlink(par[1], new File(nuevo, par[0]).getPath());
        }
        borrar(destino);
        if (!nuevo.renameTo(destino)) throw new IOException("no se pudo copiar");
        p.edit().putLong("version", version).commit();
        paso = "";
    }

    private static void borrar(File f) {
        File[] hijos = f.listFiles();
        // un enlace a una carpeta no se recorre: se borra el enlace
        if (hijos != null && !java.nio.file.Files.isSymbolicLink(f.toPath())) for (File h : hijos) borrar(h);
        f.delete();
    }

    // ---------- Avance ----------

    private void acompanar() {
        despierto.acquire(10 * 60 * 60 * 1000L);
        int quietos = 0, fallas = 0;
        String ultimo = "";
        boolean huboCancion = false;
        while (!cerrando && quietos < 3 && fallas < 60) {
            try {
                Thread.sleep(2000);
                if (direccion == null) {
                    fallas++;
                    continue;
                }
                JSONObject a = new JSONObject(leer(direccion + "/actividad?t=" + clave));
                fallas = 0;
                if (!a.getBoolean("ocupado")) {
                    quietos++;
                    continue;
                }
                quietos = 0;
                huboCancion = true;
                int faltan = a.getInt("faltan");
                String titulo = a.getString("titulo") + (faltan > 1 ? " · quedan " + faltan : "");
                String detalle = a.getString("paso").replaceAll("^Paso \\d de \\d · | · Total$", "");
                if (!(titulo + detalle).equals(ultimo)) {
                    ultimo = titulo + detalle;
                    getSystemService(NotificationManager.class).notify(1, aviso(titulo, detalle, a.getInt("pct")));
                }
            } catch (Exception e) {
                fallas++;
            }
        }
        if (cerrando) return;
        trabajando = false;
        if (despierto.isHeld()) despierto.release();
        stopForeground(true);
        if (huboCancion && !aLaVista) {
            getSystemService(NotificationManager.class).notify(2, new Notification.Builder(this, "listo").setSmallIcon(R.drawable.aviso)
                    .setColor(0xff8b5cf6).setContentTitle("KaraSonic terminó").setContentText("Toca para ver tus canciones")
                    .setAutoCancel(true).setContentIntent(alAbrir()).build());
        }
        stopSelf(); // si la pantalla sigue abierta, el servicio continúa unido a ella
    }

    static String leer(String url) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(url).openConnection();
        c.setConnectTimeout(5000);
        c.setReadTimeout(20000);
        try (InputStream in = c.getInputStream()) {
            ByteArrayOutputStream t = new ByteArrayOutputStream();
            byte[] b = new byte[8192];
            for (int n; (n = in.read(b)) > 0; ) t.write(b, 0, n);
            return t.toString("UTF-8");
        }
    }

    private PendingIntent alAbrir() {
        return PendingIntent.getActivity(this, 0, new Intent(this, Principal.class), PendingIntent.FLAG_IMMUTABLE);
    }

    private Notification aviso(String titulo, String detalle, int pct) {
        return new Notification.Builder(this, "trabajo").setSmallIcon(R.drawable.aviso).setColor(0xff8b5cf6)
                .setContentTitle(titulo).setContentText(detalle).setProgress(100, pct, pct == 0)
                .setOngoing(true).setOnlyAlertOnce(true).setContentIntent(alAbrir()).build();
    }
}
