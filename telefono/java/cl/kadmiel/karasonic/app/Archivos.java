package cl.kadmiel.karasonic.app;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;
import java.util.List;

/** Presta a otras apps solo el archivo que el usuario comparte, en modo lectura. */
public class Archivos extends ContentProvider {
    static File archivo(Context c, String job, String nombre) {
        if (!job.matches("[0-9a-f]{10}") || nombre.contains("/") || !nombre.matches(".+\\.(mp4|mp3)")) return null;
        File f = new File(Motor.datos(c), "trabajos/" + job + "/" + nombre);
        return f.isFile() ? f : null;
    }

    static Uri uri(String job, String archivo, String nombre) {
        return new Uri.Builder().scheme("content").authority("cl.kadmiel.karasonic.app.archivos").appendPath(job)
                .appendPath(archivo).appendQueryParameter("nombre", nombre).build();
    }

    private File de(Uri u) {
        List<String> p = u.getPathSegments();
        if (p.size() == 1 && p.get(0).equals("registro.txt")) return Motor.registro(getContext());
        return p.size() == 2 ? archivo(getContext(), p.get(0), p.get(1)) : null;
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri u, String modo) throws FileNotFoundException {
        File f = de(u);
        if (f == null || !"r".equals(modo)) throw new FileNotFoundException();
        return ParcelFileDescriptor.open(f, ParcelFileDescriptor.MODE_READ_ONLY);
    }

    @Override
    public Cursor query(Uri u, String[] columnas, String s, String[] a, String o) {
        File f = de(u);
        if (columnas == null) columnas = new String[]{OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE};
        MatrixCursor c = new MatrixCursor(columnas);
        if (f == null) return c;
        Object[] fila = new Object[columnas.length];
        for (int i = 0; i < fila.length; i++) {
            String nombre = u.getQueryParameter("nombre");
            if (OpenableColumns.DISPLAY_NAME.equals(columnas[i])) fila[i] = nombre == null ? f.getName() : nombre;
            else if (OpenableColumns.SIZE.equals(columnas[i])) fila[i] = f.length();
        }
        c.addRow(fila);
        return c;
    }

    @Override
    public String getType(Uri u) {
        String n = u.getLastPathSegment();
        return n.endsWith(".mp4") ? "video/mp4" : n.endsWith(".mp3") ? "audio/mpeg" : "text/plain";
    }

    @Override
    public Uri insert(Uri u, ContentValues v) {
        return null;
    }

    @Override
    public int delete(Uri u, String s, String[] a) {
        return 0;
    }

    @Override
    public int update(Uri u, ContentValues v, String s, String[] a) {
        return 0;
    }
}
