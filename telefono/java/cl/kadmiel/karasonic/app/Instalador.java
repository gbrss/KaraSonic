package cl.kadmiel.karasonic.app;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageInstaller;
import android.widget.Toast;

/** Recibe la respuesta de Android al instalar una actualización. */
public class Instalador extends BroadcastReceiver {
    /** La confirmación de Android que espera a que la app esté a la vista. */
    static Intent pendiente;

    @Override
    public void onReceive(Context c, Intent i) {
        int estado = i.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (estado == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            pendiente = (Intent) i.getParcelableExtra(Intent.EXTRA_INTENT);
            if (Motor.aLaVista) confirmar(c);
        } else if (estado != PackageInstaller.STATUS_SUCCESS && estado != PackageInstaller.STATUS_FAILURE_ABORTED) {
            Toast.makeText(c, "No se pudo actualizar: " + i.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE), Toast.LENGTH_LONG).show();
        }
    }

    static void confirmar(Context c) {
        if (pendiente == null) return;
        c.startActivity(pendiente.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        pendiente = null;
    }
}
