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
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

static class T
{
    public static readonly Color Fondo = Color.FromArgb(0, 0, 0), Panel = Color.FromArgb(14, 14, 22),
        Campo = Color.FromArgb(28, 27, 44), Texto = Color.FromArgb(45, 212, 191), Suave = Color.FromArgb(38, 148, 136),
        Titulo = Color.FromArgb(6, 5, 10), Rosa = Color.FromArgb(139, 92, 246), Violeta = Color.FromArgb(79, 70, 229);
    public static Font F(float t, FontStyle s = FontStyle.Regular) { return new Font("Segoe UI", t, s); }
    public static GraphicsPath Redondo(Rectangle r, int radio)
    {
        var p = new GraphicsPath(); int d = radio * 2;
        p.AddArc(r.X, r.Y, d, d, 180, 90); p.AddArc(r.Right - d, r.Y, d, d, 270, 90);
        p.AddArc(r.Right - d, r.Bottom - d, d, d, 0, 90); p.AddArc(r.X, r.Bottom - d, d, d, 90, 90);
        p.CloseFigure(); return p;
    }
}

class Boton : Control
{
    public bool Principal = true, Elegido;
    bool encima;
    public Boton(string texto)
    {
        Text = texto; Font = T.F(10.5f, FontStyle.Bold); Cursor = Cursors.Hand; Height = 42;
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.ResizeRedraw, true);
    }
    protected override void OnMouseEnter(EventArgs e) { encima = true; Invalidate(); base.OnMouseEnter(e); }
    protected override void OnMouseLeave(EventArgs e) { encima = false; Invalidate(); base.OnMouseLeave(e); }
    protected override void OnEnabledChanged(EventArgs e) { Invalidate(); base.OnEnabledChanged(e); }
    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias;
        g.Clear(T.Fondo);
        var r = new Rectangle(0, 0, Width - 1, Height - 1);
        Color a = T.Violeta, b = T.Rosa;
        if (!Principal && !Elegido) a = b = T.Campo;
        if (!Enabled) a = b = Color.FromArgb(34, 33, 50);
        else if (encima) { a = ControlPaint.Light(a, .25f); b = ControlPaint.Light(b, .25f); }
        using (var p = T.Redondo(r, 12))
        using (var br = new LinearGradientBrush(r, a, b, 0f)) g.FillPath(br, p);
        TextRenderer.DrawText(g, Text, Font, r, !Enabled ? T.Suave : Principal || Elegido ? Color.White : T.Texto, TextFormatFlags.HorizontalCenter | TextFormatFlags.VerticalCenter);
    }
}

class Barra : Control
{
    public bool Activa;
    int x, pct = -1;
    readonly Timer reloj = new Timer { Interval = 25 };
    public Barra()
    {
        Height = 6; DoubleBuffered = true;
        reloj.Tick += (s, e) => { x = (x + 7) % (Width + 220); Invalidate(); };
    }
    public void Avance(int p) { pct = p; Invalidate(); }
    public void Mover(bool si) { pct = -1; Activa = si; if (si) reloj.Start(); else reloj.Stop(); Invalidate(); }
    protected override void OnPaint(PaintEventArgs e)
    {
        e.Graphics.Clear(T.Campo);
        if (!Activa) return;
        // Con porcentaje conocido se llena de verdad; si no, solo se anima
        var r = pct < 0 ? new Rectangle(x - 220, 0, 220, Height) : new Rectangle(0, 0, Math.Max(1, Width * pct / 100), Height);
        using (var br = new LinearGradientBrush(r, T.Violeta, T.Rosa, 0f)) e.Graphics.FillRectangle(br, r);
    }
}

// Botones de la barra de título
class BotonVentana : Control
{
    readonly int tipo;
    bool encima;
    public BotonVentana(int t)
    {
        tipo = t; DoubleBuffered = true;
    }
    protected override void OnMouseEnter(EventArgs e) { encima = true; Invalidate(); }
    protected override void OnMouseLeave(EventArgs e) { encima = false; Invalidate(); }
    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics;
        g.Clear(!encima ? T.Titulo : tipo == 2 ? Color.FromArgb(225, 29, 72) : T.Campo);
        int x = Width / 2 - 5, y = Height / 2 - 5;
        using (var l = new Pen(T.Texto, 1))
        {
            if (tipo == 0) g.DrawLine(l, x, y + 5, x + 10, y + 5);
            else if (tipo == 1) g.DrawRectangle(l, x, y, 9, 9);
            else { g.SmoothingMode = SmoothingMode.AntiAlias; g.DrawLine(l, x, y, x + 10, y + 10); g.DrawLine(l, x + 10, y, x, y + 10); }
        }
    }
}

// La ventana: muestra la página del motor (static/pc.html) y le presta lo que solo Windows puede hacer
partial class Ventana : Form
{
    public const string Version = "2.14";
    const string Fuente = "https://raw.githubusercontent.com/gbrss/karasonic/main/release/";
    public static string Reabrir; // exe que se abre después de actualizar

    readonly string baseDir = AppDomain.CurrentDomain.BaseDirectory;
    readonly string H, motor, py;
    string url0, ultimoCopiado;
    Process servidor, instalador;
    Dictionary<string, object> nueva;
    bool puedeCerrar, pidioCerrar, lista, completa;
    FormWindowState estadoAntes;
    Rectangle lugarAntes;
    Pantalla pantalla;

    readonly WebView2 web = new WebView2 { Visible = false, Dock = DockStyle.Fill, DefaultBackgroundColor = Color.Black };
    readonly Label estado = new Label();
    readonly Barra barra = new Barra();
    readonly Boton reintentar = new Boton("Reintentar") { Visible = false };
    readonly BotonVentana[] botones = { new BotonVentana(0), new BotonVentana(2) };
    readonly Timer portapapeles = new Timer { Interval = 800 };

    [DllImport("user32.dll")] static extern bool ReleaseCapture();
    [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr h, int msg, IntPtr w, IntPtr l);
    [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h, int cual, ref int valor, int largo);

    [DllImport("user32.dll")] static extern int GetDpiForWindow(IntPtr h);

    // La escala de Windows (100 %, 125 %…) del monitor donde está la ventana. DeviceDpi no sirve: sin un archivo .config siempre dice 96.
    float Escala { get { try { return GetDpiForWindow(Handle) / 96f; } catch (EntryPointNotFoundException) { return 1; } } }
    int E(int v) { return (int)Math.Round(v * Escala); }

    protected override CreateParams CreateParams
    {
        // Permite minimizar desde la barra de tareas y maximizar con doble clic
        get { var p = base.CreateParams; p.Style |= 0x20000 | 0x10000; return p; }
    }

    public Ventana()
    {
        H = CarpetaDatos(baseDir); motor = Path.Combine(H, "motor");
        py = Path.Combine(H, "python", "tools", "python.exe");
        Text = "KaraSonic"; Icon = Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location);
        BackColor = T.Fondo; ForeColor = T.Texto; Font = T.F(10);
        AutoScaleMode = AutoScaleMode.None; FormBorderStyle = FormBorderStyle.None; DoubleBuffered = true; ResizeRedraw = true;
        StartPosition = FormStartPosition.Manual;
        Ubicar();

        estado.TextAlign = ContentAlignment.TopCenter; estado.ForeColor = Color.FromArgb(157, 154, 184); estado.Font = T.F(11); estado.BackColor = T.Fondo;
        reintentar.Click += async (s, e) => await Iniciar();
        botones[0].Click += (s, e) => WindowState = FormWindowState.Minimized;
        botones[1].Click += (s, e) => Close();
        Controls.Add(web); Controls.Add(estado); Controls.Add(barra); Controls.Add(reintentar); Controls.AddRange(botones);
        portapapeles.Tick += (s, e) => MirarPortapapeles();
        Bordes(); Acomodar();
        Shown += async (s, e) => { int redondo = 2; try { DwmSetWindowAttribute(Handle, 33, ref redondo, 4); } catch (Exception) { } await Iniciar(); };
        FormClosing += AlCerrar;
    }

    // El menor tamaño en que todo se ve completo
    void Minimo()
    {
        var area = Screen.FromHandle(Handle).WorkingArea;
        MinimumSize = new Size(Math.Min(E(960), area.Width), Math.Min(E(640), area.Height));
    }

    // Abre donde y como se dejó la última vez; la primera, al centro y en el tamaño mínimo
    string Recuerdo { get { return Path.Combine(H, "ventana.txt"); } }
    void Ubicar()
    {
        Minimo();
        try
        {
            var n = Array.ConvertAll(File.ReadAllText(Recuerdo).Split(','), int.Parse);
            var r = new Rectangle(n[0], n[1], n[2], n[3]);
            // Si ese monitor ya no está o cambió la resolución, se acomoda en el más cercano
            var a = Screen.FromRectangle(r).WorkingArea;
            Location = new Point(Math.Max(a.X, Math.Min(r.X, a.Right - 100)), Math.Max(a.Y, Math.Min(r.Y, a.Bottom - 100)));
            Minimo();
            int ancho = Math.Max(MinimumSize.Width, Math.Min(r.Width, a.Width)), alto = Math.Max(MinimumSize.Height, Math.Min(r.Height, a.Height));
            Bounds = new Rectangle(Math.Max(a.X, Math.Min(r.X, a.Right - ancho)), Math.Max(a.Y, Math.Min(r.Y, a.Bottom - alto)), ancho, alto);
            if (n[4] == 1) { Limitar(); WindowState = FormWindowState.Maximized; }
        }
        catch (Exception) // no hay recuerdo, o no se entiende
        {
            var a = Screen.PrimaryScreen.WorkingArea;
            Size = MinimumSize;
            Location = new Point(a.X + (a.Width - Width) / 2, a.Y + (a.Height - Height) / 2);
        }
    }
    void Recordar()
    {
        try
        {
            var r = completa ? lugarAntes : WindowState == FormWindowState.Normal ? Bounds : RestoreBounds;
            bool grande = (completa ? estadoAntes : WindowState) == FormWindowState.Maximized;
            File.WriteAllText(Recuerdo, string.Join(",", r.X, r.Y, r.Width, r.Height, grande ? 1 : 0));
        }
        catch (Exception) { } // sin recuerdo se abre como la primera vez
    }

    // ---------- Pantalla de inicio ----------

    void Acomodar()
    {
        int cx = ClientSize.Width / 2, y = ClientSize.Height / 2;
        estado.SetBounds(cx - E(330), y + E(62), E(660), E(74));
        barra.SetBounds(cx - E(200), y + E(38), E(400), E(6));
        reintentar.SetBounds(cx - E(90), y + E(150), E(180), E(46));
        for (int i = 0; i < 2; i++) botones[i].SetBounds(ClientSize.Width - (2 - i) * E(46), 0, E(46), E(34));
    }
    protected override void OnResize(EventArgs e) { base.OnResize(e); if (botones[0] != null) { Bordes(); Acomodar(); } }
    // La página cubre la ventana, así que se deja un borde libre para poder cambiar el tamaño con el mouse
    void Bordes() { Padding = new Padding(completa || WindowState != FormWindowState.Normal ? 0 : E(5)); }

    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        if (web.Visible) return;
        var g = e.Graphics; g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        int cx = ClientSize.Width / 2, y = ClientSize.Height / 2;
        using (var logo = Image.FromStream(Assembly.GetExecutingAssembly().GetManifestResourceStream("icono.png")))
            g.DrawImage(logo, new Rectangle(cx - E(56), y - E(158), E(112), E(112)));
        TextRenderer.DrawText(g, "KaraSonic", T.F(22, FontStyle.Bold), new Rectangle(0, y - E(38), ClientSize.Width, E(60)), T.Texto, TextFormatFlags.HorizontalCenter | TextFormatFlags.Top);
    }

    void Portada(bool si)
    {
        estado.Visible = barra.Visible = si; reintentar.Visible = false; foreach (var b in botones) b.Visible = si;
        barra.Mover(si); web.Visible = !si; lista = !si; Invalidate();
    }

    void Progreso(string texto, int pct)
    {
        if (InvokeRequired) { BeginInvoke((Action)(() => Progreso(texto, pct))); return; }
        estado.Text = pct < 0 ? texto : texto + "  " + pct + " %";
        barra.Avance(pct);
    }

    void NoSePudo(string que)
    {
        Portada(true); barra.Mover(false); barra.Visible = false;
        estado.Text = que.Length > 420 ? que.Substring(0, 420) + "…" : que; reintentar.Visible = true;
    }

    async Task Iniciar()
    {
        Portada(true); Progreso("Abriendo…", -1);
        try
        {
            bool primera = !File.Exists(Path.Combine(H, "instalado.txt"));
            await Task.Run(() => { Extraer(); PonerNavegador(); if (primera) Instalar(); });
            await Encender();
        }
        catch (Exception ex) { NoSePudo(ex.Message); }
    }

    async Task Encender()
    {
        Progreso("Abriendo…", -1);
        await Arrancar();
        var este = servidor;
        este.EnableRaisingEvents = true;
        este.Exited += (s, e) => { try { BeginInvoke((Action)(() => { if (este == servidor && !puedeCerrar) NoSePudo("El motor de KaraSonic se cerró. Pulsa Reintentar: tus canciones siguen guardadas."); })); } catch (InvalidOperationException) { } };
        await PrepararWeb();
        web.CoreWebView2.Navigate(url0 + "/");
    }

    // ---------- Página ----------

    static CoreWebView2Environment entorno;

    // WebView2 es el componente de Edge que muestra la interfaz. Casi siempre ya viene en Windows; si no, se instala.
    void PonerNavegador()
    {
        CoreWebView2Environment.SetLoaderDllFolderPath(Program.PonerCargador(H));
        try { CoreWebView2Environment.GetAvailableBrowserVersionString(); return; }
        catch (WebView2RuntimeNotFoundException) { }
        Directory.CreateDirectory(H);
        var bajado = Bajar("WebView2 de Microsoft", "https://go.microsoft.com/fwlink/p/?LinkId=2124703", "webview2.exe");
        Progreso("Primera vez: instalando WebView2 de Microsoft…", -1);
        using (var p = Process.Start(new ProcessStartInfo(bajado, "/silent /install") { UseShellExecute = false })) p.WaitForExit();
        File.Delete(bajado);
        try { CoreWebView2Environment.GetAvailableBrowserVersionString(); }
        catch (WebView2RuntimeNotFoundException) { throw new Exception("No se pudo instalar WebView2, el componente de Microsoft que muestra KaraSonic. Instálalo desde microsoft.com/edge/webview2 y pulsa Reintentar."); }
    }

    static async Task Conectar(WebView2 w, string carpeta)
    {
        if (entorno == null)
            entorno = await CoreWebView2Environment.CreateAsync(null, Path.Combine(carpeta, "navegador"),
                new CoreWebView2EnvironmentOptions("--autoplay-policy=no-user-gesture-required"));
        await w.EnsureCoreWebView2Async(entorno);
        var a = w.CoreWebView2.Settings;
        a.IsStatusBarEnabled = a.IsZoomControlEnabled = a.AreBrowserAcceleratorKeysEnabled = a.AreDevToolsEnabled = false;
        a.IsPasswordAutosaveEnabled = a.IsGeneralAutofillEnabled = false;
        // Nada abre ventanas aquí; el "Ver en YouTube" del reproductor va al navegador del PC
        w.CoreWebView2.NewWindowRequested += (s, e) =>
        {
            e.Handled = true;
            if (e.Uri.StartsWith("https://www.youtube.com/watch")) try { Process.Start(e.Uri); } catch (Exception) { }
        };
    }

    async Task PrepararWeb()
    {
        if (web.CoreWebView2 != null) return;
        await Conectar(web, H);
        web.CoreWebView2.NavigationStarting += (s, e) => { if (!Nuestra(e.Uri)) e.Cancel = true; };
        web.CoreWebView2.WebMessageReceived += Mensaje;
        web.CoreWebView2.ContainsFullScreenElementChanged += (s, e) => Completa(web.CoreWebView2.ContainsFullScreenElement);
        web.CoreWebView2.ProcessFailed += (s, e) => { if (e.ProcessFailedKind == CoreWebView2ProcessFailedKind.RenderProcessExited) BeginInvoke((Action)(() => web.Reload())); };
    }

    bool Nuestra(string uri) { return url0 != null && uri.StartsWith(url0 + "/"); }

    void Enviar(object datos)
    {
        if (lista && web.CoreWebView2 != null) web.CoreWebView2.PostWebMessageAsJson(new JavaScriptSerializer { MaxJsonLength = int.MaxValue }.Serialize(datos));
    }

    async void Mensaje(object s, CoreWebView2WebMessageReceivedEventArgs e)
    {
        if (!Nuestra(e.Source)) return;
        try
        {
            var d = new JavaScriptSerializer { MaxJsonLength = int.MaxValue }.Deserialize<Dictionary<string, object>>(e.WebMessageAsJson);
            Func<string, string> t = k => d.ContainsKey(k) ? Convert.ToString(d[k]) : "";
            switch (t("que"))
            {
                case "listo": Portada(false); web.Focus(); Enviar(new { evento = "version", actual = Version }); portapapeles.Start(); await BuscarNueva(false); break;
                case "min": WindowState = FormWindowState.Minimized; break;
                case "max": Maximizar(); break;
                case "arrastrar": ReleaseCapture(); SendMessage(Handle, 0xA1, (IntPtr)2, IntPtr.Zero); break;
                case "cerrar": Salir(); break;
                case "portapapeles": Enviar(new { evento = "portapapeles", texto = Copiado() ?? "" }); break;
                case "archivo": ElegirArchivos(); break;
                case "soltados":
                    var rutas = e.AdditionalObjects.OfType<CoreWebView2File>().Select(f => f.Path).Where(File.Exists).ToArray();
                    if (rutas.Length > 0) Enviar(new { evento = "archivos", rutas = rutas });
                    break;
                case "importar": Importar(); break;
                case "exportar": Exportar(t("nombre"), t("texto")); break;
                case "copiar": await Copiar(DeCancion(t("job"), t("archivo")), t("nombre")); break;
                case "mostrar": Process.Start("explorer.exe", "/select,\"" + DeCancion(t("job"), t("archivo")) + "\""); break;
                case "carpeta": Process.Start("explorer.exe", "\"" + (t("job") == "" ? Path.Combine(motor, "trabajos") : DeCancion(t("job"), "")) + "\""); break;
                case "registro": Process.Start("notepad.exe", "\"" + Path.Combine(H, "registro.txt") + "\""); break;
                case "web": Process.Start("https://kadmiel.cl/KaraSonic"); break;
                case "firewall": bool ok = await Task.Run(() => PermitirFirewall(py)); Enviar(new { evento = "firewall", ok = ok }); break;
                case "buscar": await BuscarNueva(true); break;
                case "revisar": await BuscarNueva(false); break;
                case "actualizar": await Reemplazar(); break;
                case "ytdlp": await ActualizarDescargador(); break;
                case "cerrar-pantalla": if (pantalla != null) pantalla.Close(); break;
            }
        }
        catch (Exception ex) { Enviar(new { evento = "aviso", texto = ex.Message }); }
    }

    // Solo archivos que están dentro de la carpeta de una canción
    string DeCancion(string job, string nombre)
    {
        if (!Regex.IsMatch(job, "^[0-9a-f]{10}$") || nombre.IndexOfAny(Path.GetInvalidFileNameChars()) >= 0 || nombre == "..") throw new Exception("No encuentro ese archivo.");
        return Path.Combine(motor, "trabajos", job, nombre).TrimEnd('\\');
    }

    // ---------- Archivos ----------

    void ElegirArchivos()
    {
        using (var d = new OpenFileDialog { Multiselect = true, Filter = "Audio y video|*.mp3;*.mp4;*.m4a;*.wav;*.flac;*.ogg;*.opus;*.aac;*.wma;*.mkv;*.webm;*.avi;*.mov|Todos los archivos|*.*" })
            if (d.ShowDialog(this) == DialogResult.OK) Enviar(new { evento = "archivos", rutas = d.FileNames });
    }

    void Importar()
    {
        using (var d = new OpenFileDialog { Filter = "Letra (*.lrc, *.txt)|*.lrc;*.txt" })
        {
            if (d.ShowDialog(this) != DialogResult.OK) return;
            if (new FileInfo(d.FileName).Length > 1000000) throw new Exception("Ese archivo es demasiado grande para ser una letra.");
            var b = File.ReadAllBytes(d.FileName);
            string t;
            try { t = new UTF8Encoding(false, true).GetString(b); }
            catch (DecoderFallbackException) { t = Encoding.Default.GetString(b); } // archivos antiguos de Windows
            Enviar(new { evento = "letra", texto = t.TrimStart('\uFEFF') });
        }
    }

    void Exportar(string nombre, string texto)
    {
        using (var d = new SaveFileDialog { Filter = "Letra (*.lrc)|*.lrc", FileName = nombre })
            if (d.ShowDialog(this) == DialogResult.OK) { File.WriteAllText(d.FileName, texto.Replace("\n", "\r\n"), new UTF8Encoding(false)); Enviar(new { evento = "aviso", texto = "Letra guardada" }); }
    }

    async Task Copiar(string origen, string nombre)
    {
        using (var d = new SaveFileDialog { Filter = "Video (*.mp4)|*.mp4", FileName = nombre, InitialDirectory = Environment.GetFolderPath(Environment.SpecialFolder.MyVideos) })
        {
            if (d.ShowDialog(this) != DialogResult.OK) return;
            var destino = d.FileName;
            Enviar(new { evento = "aviso", texto = "Guardando…" });
            await Task.Run(() => File.Copy(origen, destino, true));
            Enviar(new { evento = "aviso", texto = "Video guardado" });
        }
    }

    // ---------- Portapapeles ----------

    static string Copiado()
    {
        try { return Clipboard.ContainsText() ? Clipboard.GetText().Trim() : ""; }
        catch (ExternalException) { return null; } // otro programa lo está usando
    }

    void MirarPortapapeles()
    {
        var t = Copiado();
        if (t == null || t == ultimoCopiado) return;
        ultimoCopiado = t;
        if (t.Length < 300 && Regex.IsMatch(t, @"^https?://(www\.|music\.|m\.)?(youtube\.com/|youtu\.be/)\S+$")) Enviar(new { evento = "enlace", texto = t });
    }

    // ---------- Avisos de Windows ----------

    [DllImport("user32.dll")] static extern IntPtr GetForegroundWindow();
    NotifyIcon globo;

    // Solo si se está en otra cosa: con la ventana a la vista basta el aviso de adentro
    void Avisar(string titulo, string texto)
    {
        if (pantalla != null || GetForegroundWindow() == Handle && WindowState != FormWindowState.Minimized) return;
        if (globo == null)
        {
            globo = new NotifyIcon { Icon = Icon, Text = "KaraSonic" };
            globo.BalloonTipClicked += (s, e) => Traer();
            globo.Click += (s, e) => Traer();
            globo.BalloonTipClosed += (s, e) => globo.Visible = false;
        }
        globo.Visible = true;
        globo.ShowBalloonTip(8000, titulo, texto.Length > 0 ? texto : "KaraSonic", ToolTipIcon.None);
        try { File.AppendAllText(Path.Combine(H, "registro.txt"), "Aviso de Windows: " + titulo + " · " + texto + Environment.NewLine); } catch (IOException) { }
    }
    void Traer()
    {
        if (WindowState == FormWindowState.Minimized) ShowWindow(Handle, 9);
        Activate(); globo.Visible = false;
    }
    [DllImport("user32.dll")] static extern bool ShowWindow(IntPtr ventana, int como);

    // ---------- Pantalla para cantar ----------

    void AbrirPantalla()
    {
        if (pantalla != null) { pantalla.Activate(); return; }
        pantalla = new Pantalla(url0 + "/pantalla", Screen.FromControl(this), Icon, H);
        pantalla.FormClosed += async (s, e) => { pantalla = null; try { if (!puedeCerrar) await Pedir("/sala/cerrada", new { }); } catch (Exception) { } };
        pantalla.Show();
    }

    class Pantalla : Form
    {
        public Pantalla(string url, Screen actual, Icon icono, string carpeta)
        {
            Text = "KaraSonic: pantalla"; Icon = icono; BackColor = Color.Black; FormBorderStyle = FormBorderStyle.None;
            StartPosition = FormStartPosition.Manual; KeyPreview = true; AutoScaleMode = AutoScaleMode.None;
            // Con un televisor o un segundo monitor se canta allá, y el programa queda libre en este
            var otra = Screen.AllScreens.FirstOrDefault(p => !p.Equals(actual)) ?? actual;
            Bounds = otra.Bounds;
            var w = new WebView2 { Dock = DockStyle.Fill, DefaultBackgroundColor = Color.Black };
            Controls.Add(w);
            KeyDown += (s, e) => { if (e.KeyCode == Keys.Escape) Close(); };
            Shown += async (s, e) =>
            {
                try
                {
                    await Conectar(w, carpeta);
                    w.CoreWebView2.WebMessageReceived += (x, m) => { if (m.WebMessageAsJson.Contains("cerrar-pantalla")) BeginInvoke((Action)Close); };
                    w.CoreWebView2.Navigate(url); w.Focus();
                }
                catch (ObjectDisposedException) { } // se cerró antes de cargar
            };
        }
    }

    // ---------- Actualizaciones ----------

    async Task BuscarNueva(bool pedida)
    {
        try { File.Delete(Assembly.GetExecutingAssembly().Location + ".anterior"); } catch (Exception) { }
        try
        {
            nueva = await Publicada();
            Enviar(new { evento = "version", actual = Version, nueva = nueva, buscada = pedida });
        }
        catch (Exception) { if (pedida) Enviar(new { evento = "version", actual = Version, error = "No pude revisar. Comprueba tu conexión." }); }
    }

    // YouTube cambia seguido: se renueva yt-dlp y se reinicia el motor
    async Task ActualizarDescargador()
    {
        Portada(true); Progreso("Actualizando el descargador de YouTube…", -1);
        var viejo = servidor; servidor = null;
        Matar(viejo);
        string fallo = null;
        await Task.Run(() => { viejo.WaitForExit(10000); try { Pip("-m pip install --upgrade --no-warn-script-location \"yt-dlp[default]\""); } catch (Exception ex) { fallo = ex.Message; } });
        try { await Encender(); }
        catch (Exception ex) { NoSePudo(ex.Message); return; }
        if (fallo != null) MessageBox.Show(this, "No se pudo actualizar el descargador. Se sigue con el anterior.\n\n" + fallo, "KaraSonic", MessageBoxButtons.OK, MessageBoxIcon.Warning);
    }

    // ---------- Ventana ----------

    void Maximizar()
    {
        if (WindowState == FormWindowState.Maximized) { WindowState = FormWindowState.Normal; return; }
        Limitar(); WindowState = FormWindowState.Maximized;
    }
    void Limitar()
    {
        var p = Screen.FromControl(this);
        MaximizedBounds = new Rectangle(p.WorkingArea.X - p.Bounds.X, p.WorkingArea.Y - p.Bounds.Y, p.WorkingArea.Width, p.WorkingArea.Height);
    }
    void Completa(bool si)
    {
        if (si == completa) return;
        completa = si;
        if (si)
        {
            estadoAntes = WindowState; WindowState = FormWindowState.Normal; lugarAntes = Bounds;
            Bordes(); Bounds = Screen.FromControl(this).Bounds;
        }
        else { Bounds = lugarAntes; if (estadoAntes == FormWindowState.Maximized) { Limitar(); WindowState = estadoAntes; } Bordes(); }
    }

    protected override void WndProc(ref Message m)
    {
        if (m.Msg == 0x00A3) Limitar(); // doble clic en el título
        if (m.Msg == 0x02E0) // la ventana pasó a un monitor con otra escala
        {
            var r = (int[])new int[4]; Marshal.Copy(m.LParam, r, 0, 4);
            if (!completa && WindowState == FormWindowState.Normal) { MinimumSize = Size.Empty; Bounds = Rectangle.FromLTRB(r[0], r[1], r[2], r[3]); Minimo(); }
        }
        base.WndProc(ref m);
        if (m.Msg != 0x84 || (int)m.Result != 1) return; // solo WM_NCHITTEST sobre la ventana
        long l = m.LParam.ToInt64();
        var q = PointToClient(new Point((short)(l & 0xFFFF), (short)((l >> 16) & 0xFFFF)));
        int b = E(7);
        bool normal = WindowState == FormWindowState.Normal && !completa;
        bool iz = normal && q.X < b, de = normal && q.X >= ClientSize.Width - b, ar = normal && q.Y < b, ab = normal && q.Y >= ClientSize.Height - b;
        int z = ar && iz ? 13 : ar && de ? 14 : ab && iz ? 16 : ab && de ? 17 : iz ? 10 : de ? 11 : ar ? 12 : ab ? 15 : q.Y < E(34) ? 2 : 1;
        m.Result = (IntPtr)z;
    }

    void AlCerrar(object s, FormClosingEventArgs e)
    {
        // La página guarda lo editado y avisa si hay algo en proceso. Pedirlo dos veces cierra igual.
        if (!puedeCerrar && lista && !pidioCerrar && e.CloseReason == CloseReason.UserClosing)
        {
            e.Cancel = true; pidioCerrar = true;
            Enviar(new { evento = "cerrar" });
            var t = new Timer { Interval = 6000, Enabled = true }; t.Tick += (x, y) => { pidioCerrar = false; t.Dispose(); };
            return;
        }
        puedeCerrar = true; Recordar();
        if (globo != null) globo.Dispose();
        if (pantalla != null) pantalla.Close();
        Cerrar();
    }
    void Salir() { puedeCerrar = true; Close(); }
}

static class Program
{
    [DllImport("user32.dll")] static extern bool SetProcessDpiAwarenessContext(IntPtr modo);

    [STAThread]
    static void Main()
    {
        AppDomain.CurrentDomain.AssemblyResolve += Incluida;
        bool unico;
        using (var candado = new System.Threading.Mutex(true, "KaraSonicLocal", out unico))
        {
            if (!unico) { MessageBox.Show("KaraSonic ya está abierto.", "KaraSonic"); return; }
            try { SetProcessDpiAwarenessContext((IntPtr)(-4)); } catch (EntryPointNotFoundException) { } // letras nítidas con cualquier escala
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
            Application.ThreadException += (s, e) => Anotar(e.Exception);
            AppDomain.CurrentDomain.UnhandledException += (s, e) => Anotar(e.ExceptionObject);
            Application.EnableVisualStyles();
            try { Abrir(); }
            catch (Exception ex) { Anotar(ex); }
            candado.ReleaseMutex();
        }
        Reabrir();
    }

    // Aparte, porque nombran a la ventana: sus librerías se buscan recién aquí, cuando Incluida ya está puesta
    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
    static void Abrir() { Application.Run(new Ventana()); }
    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
    static void Reabrir() { if (Ventana.Reabrir != null) Process.Start(Ventana.Reabrir); }

    // Las librerías de WebView2 viajan dentro del .exe
    static Assembly Incluida(object s, ResolveEventArgs e)
    {
        var b = Recurso(new AssemblyName(e.Name).Name + ".dll");
        return b == null ? null : Assembly.Load(b);
    }
    static byte[] Recurso(string nombre)
    {
        using (var r = Assembly.GetExecutingAssembly().GetManifestResourceStream(nombre))
        {
            if (r == null) return null;
            var m = new MemoryStream(); r.CopyTo(m); return m.ToArray();
        }
    }
    public static string PonerCargador(string carpeta)
    {
        var d = Path.Combine(carpeta, "webview2"); Directory.CreateDirectory(d);
        var destino = Path.Combine(d, "WebView2Loader.dll"); var b = Recurso("WebView2Loader.dll");
        if (!File.Exists(destino) || new FileInfo(destino).Length != b.Length) File.WriteAllBytes(destino, b);
        return d;
    }

    static void Anotar(object error)
    {
        try { File.AppendAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "error.txt"), DateTime.Now + " " + error + Environment.NewLine); }
        catch (Exception) { }
        MessageBox.Show(Convert.ToString(error), "KaraSonic: error", MessageBoxButtons.OK, MessageBoxIcon.Error);
    }
}
