using System;
using System.Linq;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Globalization;
using System.IO;
using System.IO.Compression;
using System.Net;
using System.Net.Sockets;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;

// Todo lo que no se ve: instala el motor de Python, lo enciende y actualiza el programa
partial class Ventana
{
    // Si la app se cerró mal pueden quedar procesos del motor abiertos, que bloquean la carpeta.
    // Solo se cierran los que se ejecutan desde nuestras carpetas; como hay una sola ventana abierta, sobran.
    static void CerrarRestos(params string[] carpetas)
    {
        foreach (var nombre in new[] { "python", "ffmpeg", "ffprobe", "deno" })
            foreach (var p in Process.GetProcessesByName(nombre))
                try
                {
                    var ruta = p.MainModule.FileName;
                    foreach (var c in carpetas)
                        if (ruta.StartsWith(Path.GetFullPath(c) + Path.DirectorySeparatorChar, StringComparison.OrdinalIgnoreCase))
                        {
                            p.Kill(); p.WaitForExit(5000);
                            break;
                        }
                }
                catch (Exception) { } // de otro usuario o ya terminado
    }

    // Desde la 1.9 la carpeta se llama KaraSonic; la de versiones anteriores se renombra sin volver a descargar nada
    static string CarpetaDatos(string junto)
    {
        var nueva_ = Path.Combine(junto, "KaraSonic");
        var vieja = Path.Combine(junto, "herramientas");
        CerrarRestos(vieja, nueva_);
        bool nuestra = File.Exists(Path.Combine(vieja, "instalado.txt")) || Directory.Exists(Path.Combine(vieja, "motor"));
        if (!nuestra || File.Exists(Path.Combine(nueva_, "instalado.txt")) || Directory.Exists(Path.Combine(nueva_, "motor"))) return nueva_;
        // justo después de actualizar, el motor anterior puede tardar unos segundos en soltar la carpeta
        for (int i = 0; i < 20; i++)
        {
            try
            {
                if (Directory.Exists(nueva_)) Directory.Delete(nueva_); // solo si está vacía
                Directory.Move(vieja, nueva_);
                return nueva_;
            }
            catch (Exception) { System.Threading.Thread.Sleep(500); }
        }
        return vieja; // se sigue usando la anterior y se reintenta la próxima vez
    }

    static WebClient Web()
    {
        ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
        var w = new WebClient { Encoding = Encoding.UTF8 };
        w.Headers[HttpRequestHeader.UserAgent] = "KaraSonic/" + Version;
        return w;
    }

    // Devuelve los datos de la versión publicada solo si es más nueva que esta
    async Task<Dictionary<string, object>> Publicada()
    {
        using (var w = Web())
        {
            var json = await w.DownloadStringTaskAsync(Fuente + "version.json?t=" + DateTime.Now.Ticks);
            var d = new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(json);
            return new System.Version((string)d["version"]) > new System.Version(Version) ? d : null;
        }
    }

    async Task Reemplazar()
    {
        var actual = Assembly.GetExecutingAssembly().Location;
        var bajada = actual + ".nueva";
        using (var w = Web())
        {
            w.DownloadProgressChanged += (s, e) => Enviar(new { evento = "avance", texto = "Descargando " + e.ProgressPercentage + " %" });
            await w.DownloadFileTaskAsync(new Uri(Fuente + "KaraSonic.exe?t=" + DateTime.Now.Ticks), bajada);
        }
        string huella;
        using (var sha = System.Security.Cryptography.SHA256.Create())
        using (var f = File.OpenRead(bajada)) huella = BitConverter.ToString(sha.ComputeHash(f)).Replace("-", "").ToLowerInvariant();
        if (huella != (string)nueva["sha256"])
        {
            File.Delete(bajada);
            throw new Exception("La descarga no coincide con la versión publicada. Intenta de nuevo en unos minutos.");
        }
        // Windows permite renombrar un .exe abierto, pero no sobrescribirlo
        File.Delete(actual + ".anterior");
        File.Move(actual, actual + ".anterior");
        try { File.Move(bajada, actual); }
        catch (Exception) { File.Move(actual + ".anterior", actual); throw; }
        Reabrir = actual;
        Salir();
    }

    // El motor viaja dentro del .exe
    void Extraer()
    {
        Directory.CreateDirectory(Path.Combine(motor, "static"));
        foreach (var n in new[] { "app.py", "pc.py", "motor.py", "letras.py", "movil.py", "sala.py", "fondos.py", "rapida.py", "comunidad.py", "requirements.txt", "pc.html", "movil.html", "pantalla.html", "icono.png" })
        {
            var destino = Path.Combine(motor, n.EndsWith(".html") || n.EndsWith(".png") ? "static" : "", n);
            using (var origen_ = Assembly.GetExecutingAssembly().GetManifestResourceStream(n))
            using (var f = File.Create(destino)) origen_.CopyTo(f);
        }
    }

    void Instalar()
    {
        ServicePointManager.SecurityProtocol = SecurityProtocolType.Tls12;
        var bin = Path.Combine(H, "bin"); Directory.CreateDirectory(bin);
        var pyDir = Path.Combine(H, "python");
        var zip = Bajar("Python (1 de 4)", "https://www.nuget.org/api/v2/package/python/3.11.9", "python.zip");
        if (Directory.Exists(pyDir)) Directory.Delete(pyDir, true);
        Descomprimir(zip, pyDir);
        Sacar(Bajar("FFmpeg (2 de 4)", "https://github.com/BtbN/FFmpeg-Builds/releases/download/latest/ffmpeg-master-latest-win64-gpl.zip", "ffmpeg.zip"), bin);
        Sacar(Bajar("Deno (3 de 4)", "https://github.com/denoland/deno/releases/latest/download/deno-x86_64-pc-windows-msvc.zip", "deno.zip"), bin);
        Pip("-m ensurepip");
        // pip 24.1 o superior informa los bytes descargados
        Pip("-m pip install --no-warn-script-location --upgrade pip");
        Pip("-m pip install --progress-bar raw --no-warn-script-location torch==2.6.0 torchaudio==2.6.0 --index-url https://download.pytorch.org/whl/cu126");
        Pip("-m pip install --progress-bar raw --no-warn-script-location -r requirements.txt");
        Pip("-c \"from demucs.pretrained import get_model; get_model('htdemucs'); from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8')\"");
        foreach (var z in Directory.GetFiles(H, "*.zip")) File.Delete(z);
        File.WriteAllText(Path.Combine(H, "instalado.txt"), "ok");
    }

    string Bajar(string nombre, string url, string archivo)
    {
        var destino = Path.Combine(H, archivo);
        var texto = "Primera vez: descargando " + nombre;
        Progreso(texto, -1);
        using (var w = new WebClient())
        {
            int ultimo = -1;
            w.DownloadProgressChanged += (s, e) =>
            {
                if (e.TotalBytesToReceive > 0 && e.ProgressPercentage != ultimo)
                    Progreso(texto, ultimo = e.ProgressPercentage);
            };
            w.DownloadFileTaskAsync(new Uri(url), destino).GetAwaiter().GetResult();
        }
        return destino;
    }

    void Descomprimir(string zip, string destino)
    {
        using (var z = ZipFile.OpenRead(zip))
        {
            int n = 0, antes = -1;
            var raiz = Path.GetFullPath(destino) + Path.DirectorySeparatorChar;
            foreach (var e in z.Entries)
            {
                var ruta = Path.GetFullPath(Path.Combine(destino, Uri.UnescapeDataString(e.FullName)));
                if (ruta.StartsWith(raiz) && e.Name != "")
                {
                    Directory.CreateDirectory(Path.GetDirectoryName(ruta));
                    e.ExtractToFile(ruta, true);
                }
                int pct = ++n * 100 / z.Entries.Count;
                if (pct != antes) Progreso("Primera vez: descomprimiendo Python", antes = pct);
            }
        }
    }

    void Sacar(string zip, string bin)
    {
        using (var z = ZipFile.OpenRead(zip))
        {
            var utiles = new List<ZipArchiveEntry>();
            foreach (var e in z.Entries)
                if (e.Name.EndsWith(".exe")) utiles.Add(e);
            for (int i = 0; i < utiles.Count; i++)
            {
                Progreso("Primera vez: descomprimiendo " + utiles[i].Name, i * 100 / utiles.Count);
                utiles[i].ExtractToFile(Path.Combine(bin, utiles[i].Name), true);
            }
        }
    }

    ProcessStartInfo Info(string args)
    {
        var i = new ProcessStartInfo(py, args) { WorkingDirectory = motor, UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true,
            StandardOutputEncoding = new UTF8Encoding(false), StandardErrorEncoding = new UTF8Encoding(false) };
        i.EnvironmentVariables["PATH"] = Path.Combine(H, "bin") + ";" + Environment.GetEnvironmentVariable("PATH");
        i.EnvironmentVariables["TORCH_HOME"] = Path.Combine(H, "modelos", "torch");
        i.EnvironmentVariables["HF_HOME"] = Path.Combine(H, "modelos", "hf");
        i.EnvironmentVariables["PYTHONNOUSERSITE"] = "1";
        i.EnvironmentVariables["PYTHONUTF8"] = "1";
        return i;
    }

    Process Lanzar(ProcessStartInfo i, StringBuilder cola, bool mostrar)
    {
        var p = new Process { StartInfo = i };
        var log = Path.Combine(H, "registro.txt");
        DataReceivedEventHandler leer = (s, e) =>
        {
            if (e.Data == null) return;
            if (e.Data == "@PANTALLA") { BeginInvoke((Action)AbrirPantalla); return; }
            if (e.Data.StartsWith("@AVISO "))
            {
                var partes = e.Data.Substring(7).Split(new[] { '|' }, 2);
                if (partes.Length == 2) BeginInvoke((Action)(() => Avisar(partes[0], partes[1])));
            }
            if (mostrar && Medir(e.Data)) return;
            lock (this) { try { File.AppendAllText(log, e.Data + Environment.NewLine); } catch (IOException) { } if (cola != null) { cola.AppendLine(e.Data); if (cola.Length > 1500) cola.Remove(0, cola.Length - 1500); } }
            if (mostrar)
            {
                if (e.Data.Trim().StartsWith("Downloading ")) archivo = e.Data.Trim().Split(new[] { ' ' })[1];
                Progreso("Instalando (4 de 4): " + e.Data.Trim(), -1);
            }
        };
        p.OutputDataReceived += leer; p.ErrorDataReceived += leer;
        p.Start(); p.BeginOutputReadLine(); p.BeginErrorReadLine();
        return p;
    }

    string archivo = "";
    int anterior = -1;

    bool Medir(string linea)
    {
        var pip = Regex.Match(linea, @"^Progress (\d+) of (\d+)");
        var modelo = Regex.Match(linea, @"(\d+)%\|");
        int pct;
        string texto;
        if (pip.Success && long.Parse(pip.Groups[2].Value) > 0)
        {
            long hecho = long.Parse(pip.Groups[1].Value), total = long.Parse(pip.Groups[2].Value);
            pct = (int)(hecho * 100 / total);
            var nombre = Uri.UnescapeDataString(Path.GetFileName(archivo)).Split('-')[0];
            texto = string.Format("Instalando (4 de 4): descargando {0} ({1} de {2} MB)", nombre, hecho / 1000000, total / 1000000);
        }
        else if (modelo.Success) { pct = int.Parse(modelo.Groups[1].Value); texto = "Descargando los modelos de IA"; }
        else return false;
        if (pct != anterior || pct == 100) { anterior = pct; Progreso(texto, Math.Min(100, pct)); }
        return true;
    }

    void Pip(string args)
    {
        var cola = new StringBuilder();
        using (var p = Lanzar(Info(args), cola, true))
        {
            instalador = p;
            p.WaitForExit();
            instalador = null;
            if (p.ExitCode != 0) throw new Exception("La instalación falló:\n\n" + cola);
        }
    }

    async Task Arrancar()
    {
        var l = new TcpListener(IPAddress.Loopback, 0); l.Start();
        int puerto = ((IPEndPoint)l.LocalEndpoint).Port; l.Stop();
        url0 = "http://127.0.0.1:" + puerto;
        var i = Info("pc.py"); i.EnvironmentVariables["KARAOKE_PUERTO"] = puerto.ToString(); i.EnvironmentVariables["KARAOKE_VENTANA"] = "1";
        servidor = Lanzar(i, null, false);
        for (int n = 0; n < 120; n++)
        {
            try { using (var w = new WebClient { Proxy = null }) await w.DownloadStringTaskAsync(url0 + "/"); return; }
            catch (WebException) { }
            if (servidor.HasExited) break;
            await Task.Delay(500);
        }
        throw new Exception("El motor no respondió. Revisa " + Path.GetFileName(H) + "\\registro.txt");
    }

    async Task<Dictionary<string, object>> Pedir(string ruta, object datos)
    {
        var json = new JavaScriptSerializer { MaxJsonLength = int.MaxValue };
        using (var w = new WebClient { Proxy = null, Encoding = Encoding.UTF8 })
        {
            try
            {
                string r;
                if (datos == null) r = await w.DownloadStringTaskAsync(url0 + ruta);
                else { w.Headers[HttpRequestHeader.ContentType] = "application/json"; r = await w.UploadStringTaskAsync(url0 + ruta, json.Serialize(datos)); }
                return json.Deserialize<Dictionary<string, object>>(r);
            }
            catch (WebException ex)
            {
                if (ex.Response == null) throw;
                using (var s = new StreamReader(ex.Response.GetResponseStream()))
                    throw new Exception(Convert.ToString(json.Deserialize<Dictionary<string, object>>(s.ReadToEnd())["error"]));
            }
        }
    }

    void Cerrar() { Matar(instalador); Matar(servidor); }

    static void Matar(Process p)
    {
        try
        {
            if (p != null && !p.HasExited) // /T también cierra lo que haya abierto (pip, Demucs, FFmpeg)
                Process.Start(new ProcessStartInfo("taskkill", "/T /F /PID " + p.Id) { UseShellExecute = false, CreateNoWindow = true });
        }
        catch (Exception) { }
    }

    // Permite entrar al puerto 8765 solo desde la red local. Windows pide confirmar como administrador.
    static bool PermitirFirewall(string python)
    {
        string netsh = "\"" + Path.Combine(Environment.SystemDirectory, "netsh.exe") + "\" advfirewall firewall ";
        string regla = " dir=in action=allow localport=8765 remoteip=localsubnet profile=any";
        // Se quitan las reglas anteriores, incluido el bloqueo que deja Windows si se cancela su aviso
        string ordenes = netsh + "delete rule name=all dir=in program=\"" + python + "\" & "
            + netsh + "delete rule name=\"KaraSonic TCP\" & " + netsh + "delete rule name=\"KaraSonic UDP\" & "
            + netsh + "add rule name=\"KaraSonic TCP\" protocol=TCP" + regla + " && "
            + netsh + "add rule name=\"KaraSonic UDP\" protocol=UDP" + regla;
        try
        {
            var inicio = new ProcessStartInfo(Path.Combine(Environment.SystemDirectory, "cmd.exe"), "/s /c \"" + ordenes + "\"")
            { Verb = "runas", UseShellExecute = true, WindowStyle = ProcessWindowStyle.Hidden };
            using (var p = Process.Start(inicio))
            {
                p.WaitForExit();
                if (p.ExitCode == 0) return true;
            }
            MessageBox.Show("Windows no pudo crear el permiso en el firewall.", "KaraSonic", MessageBoxButtons.OK, MessageBoxIcon.Warning);
        }
        catch (System.ComponentModel.Win32Exception)
        {
            // se canceló la confirmación de administrador: no se cambia nada
        }
        return false;
    }
}
