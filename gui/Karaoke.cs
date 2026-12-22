using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.Drawing.Drawing2D;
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

class Tarjeta : Panel
{
    public Tarjeta() { DoubleBuffered = true; BackColor = T.Fondo; ResizeRedraw = true; }
    protected override void OnPaint(PaintEventArgs e)
    {
        e.Graphics.SmoothingMode = SmoothingMode.AntiAlias;
        using (var p = T.Redondo(new Rectangle(0, 0, Width - 1, Height - 1), 16))
        using (var b = new SolidBrush(T.Panel)) e.Graphics.FillPath(b, p);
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
        g.Clear(Parent is Tarjeta ? T.Panel : T.Fondo);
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

// Barra de desplazamiento propia: la de Windows no permite cambiar el color
class Desplazador : Control
{
    [DllImport("user32.dll")] static extern IntPtr SendMessage(IntPtr h, int msg, IntPtr w, IntPtr l);
    readonly TextBox caja;
    readonly Timer reloj = new Timer { Interval = 60 };
    int total = 1, primera, visibles = 1, agarre = -1;
    public Desplazador(TextBox t)
    {
        caja = t; DoubleBuffered = true; Cursor = Cursors.Hand;
        caja.MouseWheel += (s, e) => Saltar(-e.Delta / 40);
        reloj.Tick += (s, e) => Leer(); reloj.Start();
    }
    int Pedir(int msg, int w, int l)
    {
        try { return (int)SendMessage(caja.Handle, msg, (IntPtr)w, (IntPtr)l); }
        catch (DllNotFoundException) { reloj.Stop(); return 0; }
    }
    void Leer()
    {
        int t = Math.Max(1, Pedir(0x00BA, 0, 0)), p = Pedir(0x00CE, 0, 0);
        int v = Math.Max(1, caja.ClientSize.Height / TextRenderer.MeasureText("Ay", caja.Font).Height);
        if (t != total || p != primera || v != visibles) { total = t; primera = p; visibles = v; Invalidate(); }
    }
    void Saltar(int lineas) { Pedir(0x00B6, 0, lineas); Leer(); }
    Rectangle Pulgar()
    {
        int alto = Math.Max(36, Height * visibles / Math.Max(total, visibles));
        int y = total <= visibles ? 0 : (Height - alto) * primera / (total - visibles);
        return new Rectangle(1, Math.Max(0, Math.Min(Height - alto, y)), Width - 3, alto - 1);
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias;
        g.Clear(T.Panel);
        using (var p = T.Redondo(new Rectangle(1, 0, Width - 3, Height - 1), 5))
        using (var b = new SolidBrush(T.Campo)) g.FillPath(b, p);
        if (total <= visibles) return;
        var r = Pulgar();
        using (var p = T.Redondo(r, 5))
        using (var b = new LinearGradientBrush(r, T.Violeta, T.Rosa, 90f)) g.FillPath(b, p);
    }
    protected override void OnMouseDown(MouseEventArgs e)
    {
        var r = Pulgar();
        if (e.Y >= r.Top && e.Y <= r.Bottom) agarre = e.Y - r.Top;
        else Saltar(e.Y < r.Top ? -visibles : visibles);
    }
    protected override void OnMouseUp(MouseEventArgs e) { agarre = -1; }
    protected override void OnMouseMove(MouseEventArgs e)
    {
        int libre = Height - Pulgar().Height - 1;
        if (agarre < 0 || libre <= 0) return;
        int meta = (int)Math.Round((double)(e.Y - agarre) * (total - visibles) / libre);
        Saltar(Math.Max(0, Math.Min(total - visibles, meta)) - primera);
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

// Miniatura del video, centrada y sin deformar
class Miniatura : Control
{
    Image imagen;
    public Miniatura() { DoubleBuffered = true; ResizeRedraw = true; Visible = false; }
    public Image Imagen { get { return imagen; } set { if (imagen != null) imagen.Dispose(); imagen = value; Invalidate(); } }
    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias; g.InterpolationMode = InterpolationMode.HighQualityBicubic;
        g.Clear(T.Panel);
        if (imagen == null) return;
        double k = Math.Min((double)Width / imagen.Width, (double)Height / imagen.Height);
        int w = (int)(imagen.Width * k), h = (int)(imagen.Height * k);
        var r = new Rectangle((Width - w) / 2, (Height - h) / 2, w, h);
        using (var p = T.Redondo(r, Math.Min(14, h / 6)))
        {
            g.SetClip(p); g.DrawImage(imagen, r); g.ResetClip();
        }
    }
}

class Ventana : Form
{
    readonly Miniatura miniatura = new Miniatura();
    string video, preparado, tituloListo, origenListo; // ids de YouTube y textos de la canción preparada
    public const string Version = "1.2";
    const string Fuente = "https://raw.githubusercontent.com/gbrss/karasonic/main/release/";
    public static string Reabrir; // exe que se abre después de actualizar
    readonly Boton actualizar = new Boton("Buscar actualizaciones");
    Dictionary<string, object> nueva;
    const int Alto = 34; // alto de la barra de título
    protected override CreateParams CreateParams
    {
        // Permite minimizar desde la barra de tareas y maximizar con doble clic
        get { var p = base.CreateParams; p.Style |= 0x20000 | 0x10000; return p; }
    }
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
    protected override void WndProc(ref Message m)
    {
        if (m.Msg == 0x00A3) Limitar(); // doble clic en el título
        base.WndProc(ref m);
        if (m.Msg != 0x84 || (int)m.Result != 1) return; // solo WM_NCHITTEST sobre la ventana
        long l = m.LParam.ToInt64();
        var q = PointToClient(new Point((short)(l & 0xFFFF), (short)((l >> 16) & 0xFFFF)));
        const int B = 7;
        bool normal = WindowState == FormWindowState.Normal;
        bool iz = normal && q.X < B, de = normal && q.X >= ClientSize.Width - B,
             ar = normal && q.Y < B, ab = normal && q.Y >= ClientSize.Height - B;
        int r = ar && iz ? 13 : ar && de ? 14 : ab && iz ? 16 : ab && de ? 17 : iz ? 10 : de ? 11 : ar ? 12 : ab ? 15 : q.Y < Alto ? 2 : 1;
        m.Result = (IntPtr)r;
    }

    readonly string baseDir = AppDomain.CurrentDomain.BaseDirectory;
    string H, motor, py, url0, job;
    Process servidor, instalador;
    readonly TextBox enlace = new TextBox(), letra = new TextBox();
    readonly Boton preparar = new Boton("Preparar canción"), crear = new Boton("Crear video"),
        fVideo = new Boton("Video original"), fColores = new Boton("Colores animados"),
        oir = new Boton("Escuchar pista"), abrir = new Boton("Ver video"), carpeta = new Boton("Abrir carpeta");
    readonly Label estado = new Label(), titulo = new Label(), origen = new Label();
    readonly Barra barra = new Barra();
    readonly TrackBar voz = new TrackBar();
    readonly NumericUpDown ajuste = new NumericUpDown();
    string fondo = "video";

    public Ventana()
    {
        H = Path.Combine(baseDir, "herramientas"); motor = Path.Combine(H, "motor");
        py = Path.Combine(H, "python", "tools", "python.exe");
        Text = "KaraSonic"; Icon = Icon.ExtractAssociatedIcon(Assembly.GetExecutingAssembly().Location); BackColor = T.Fondo; ForeColor = T.Texto; Font = T.F(10);
        FormBorderStyle = FormBorderStyle.None;
        ClientSize = new Size(1040, 700 + Alto); MinimumSize = new Size(924, 622 + Alto);
        for (int i = 0; i < 3; i++)
        {
            int tipo = i;
            var b = Poner(this, new BotonVentana(i), 1040 - (3 - i) * 46, 0, 46, Alto, AnchorStyles.Top | AnchorStyles.Right);
            b.Click += (s, e) => { if (tipo == 0) WindowState = FormWindowState.Minimized; else if (tipo == 1) Maximizar(); else Close(); };
        }
        StartPosition = FormStartPosition.CenterScreen; DoubleBuffered = true; ResizeRedraw = true;
        const AnchorStyles A = AnchorStyles.Top | AnchorStyles.Left, D = AnchorStyles.Top | AnchorStyles.Right;

        actualizar.Principal = false; actualizar.Font = T.F(9, FontStyle.Bold);
        Poner(this, actualizar, 796, 30 + Alto, 220, 38, D);
        actualizar.Click += async (s, e) => await Actualizar();
        var arriba = Poner(this, new Tarjeta(), 24, 100 + Alto, 992, 74, A | AnchorStyles.Right);
        Estilo(enlace, 12); enlace.BorderStyle = BorderStyle.None;
        var caja = Poner(arriba, new Panel { BackColor = T.Campo }, 16, 16, 752, 42, A | AnchorStyles.Right);
        Poner(caja, enlace, 12, 9, 728, 24, A | AnchorStyles.Right);
        Poner(arriba, preparar, 784, 16, 192, 42, D);

        var izq = Poner(this, new Tarjeta(), 24, 190 + Alto, 660, 444, A | AnchorStyles.Right | AnchorStyles.Bottom);
        Etiqueta(izq, titulo, "Tu canción aparecerá aquí", 18, 14, 624, 28, T.F(13, FontStyle.Bold), T.Texto);
        Etiqueta(izq, origen, "Pega un enlace de YouTube para comenzar.", 18, 44, 624, 22, T.F(9.5f), T.Suave);
        Estilo(letra, 10.5f); letra.Multiline = true; letra.ScrollBars = ScrollBars.None;
        letra.Font = new Font("Consolas", 10.5f); letra.BorderStyle = BorderStyle.None;
        Poner(izq, letra, 18, 74, 608, 352, A | AnchorStyles.Right | AnchorStyles.Bottom);
        Poner(izq, new Desplazador(letra), 630, 74, 14, 352, D | AnchorStyles.Bottom);
        titulo.Anchor = origen.Anchor = A | AnchorStyles.Right; titulo.AutoEllipsis = origen.AutoEllipsis = true;

        Poner(izq, miniatura, 18, 74, 626, 352, A | AnchorStyles.Right | AnchorStyles.Bottom);
        miniatura.BringToFront();
        enlace.TextChanged += async (s, e) => await Previsualizar();
        var der = Poner(this, new Tarjeta(), 700, 190 + Alto, 316, 444, D | AnchorStyles.Bottom);
        Etiqueta(der, new Label(), "Fondo del video", 18, 10, 280, 22, T.F(10, FontStyle.Bold), T.Texto);
        fVideo.Principal = fColores.Principal = oir.Principal = abrir.Principal = carpeta.Principal = false;
        fVideo.Elegido = true;
        Poner(der, fVideo, 18, 36, 134, 38, A); Poner(der, fColores, 160, 36, 138, 38, A);
        fVideo.Font = fColores.Font = T.F(9, FontStyle.Bold);
        Etiqueta(der, new Label(), "Voz guía (0 = sin voz)", 18, 84, 280, 22, T.F(10, FontStyle.Bold), T.Texto);
        voz.Maximum = 12; voz.TickStyle = TickStyle.None; voz.BackColor = T.Panel; voz.AutoSize = false;
        Poner(der, voz, 12, 108, 292, 30, A);
        Etiqueta(der, new Label(), "Ajuste de la letra (segundos)", 18, 144, 280, 22, T.F(10, FontStyle.Bold), T.Texto);
        ajuste.DecimalPlaces = 1; ajuste.Increment = 0.1m; ajuste.Minimum = -60; ajuste.Maximum = 60;
        ajuste.BackColor = T.Campo; ajuste.ForeColor = T.Texto; ajuste.BorderStyle = BorderStyle.None; ajuste.Font = T.F(12);
        Poner(der, ajuste, 18, 168, 120, 28, A);
        Poner(der, oir, 18, 206, 280, 36, A);
        Poner(der, crear, 18, 250, 280, 46, A);
        Poner(der, abrir, 18, 306, 134, 38, A); Poner(der, carpeta, 160, 306, 138, 38, A);
        abrir.Font = carpeta.Font = T.F(9, FontStyle.Bold);

        Etiqueta(this, estado, "Iniciando…", 24, 646 + Alto, 992, 22, T.F(9.5f), T.Suave);
        estado.Anchor = AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right; estado.AutoEllipsis = true;
        Poner(this, barra, 24, 674 + Alto, 992, 6, AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right);

        fVideo.Click += (s, e) => Elegir("video");
        fColores.Click += (s, e) => Elegir("colores");
        preparar.Click += async (s, e) => { if (url0 == null || servidor == null || servidor.HasExited) await Iniciar(); else await Preparar(); };
        crear.Click += async (s, e) => await Crear();
        oir.Click += (s, e) => Abrir(Path.Combine(motor, "trabajos", job, "pista.wav"));
        abrir.Click += (s, e) => Abrir(Path.Combine(motor, "trabajos", job, "karaoke.mp4"));
        carpeta.Click += (s, e) => Abrir(Path.Combine(motor, "trabajos", job));
        enlace.KeyDown += async (s, e) => { if (e.KeyCode == Keys.Enter && preparar.Enabled) { e.SuppressKeyPress = true; await Preparar(); } };
        Shown += async (s, e) => await Iniciar();
        FormClosing += (s, e) => Cerrar();
        Ocupado(true); crear.Enabled = oir.Enabled = abrir.Enabled = carpeta.Enabled = false;
    }

    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias;
        using (var br = new SolidBrush(T.Titulo)) g.FillRectangle(br, 0, 0, Width, Alto);
        TextRenderer.DrawText(g, "KaraSonic " + Version, T.F(9.5f), new Rectangle(36, 0, 300, Alto), T.Suave, TextFormatFlags.VerticalCenter);
        g.DrawIcon(Icon, new Rectangle(12, 9, 16, 16));
        g.TranslateTransform(0, Alto);
        using (var logo = Image.FromStream(Assembly.GetExecutingAssembly().GetManifestResourceStream("icono.png")))
        {
            g.InterpolationMode = InterpolationMode.HighQualityBicubic;
            g.DrawImage(logo, new Rectangle(24, 20, 56, 56));
        }
        g.ResetTransform(); // el texto de Windows no usa la transformación
        TextRenderer.DrawText(g, "KaraSonic", T.F(21, FontStyle.Bold), new Point(94, 18 + Alto), T.Texto);
        TextRenderer.DrawText(g, "Convierte tus canciones favoritas en video karaoke", T.F(10), new Point(98, 60 + Alto), T.Suave);
    }

    static C Poner<C>(Control padre, C c, int x, int y, int w, int h, AnchorStyles a) where C : Control
    {
        // El tamaño del contenedor ya está fijado, así los anclajes quedan bien calculados
        c.SetBounds(x, y, w, h); c.Anchor = a; padre.Controls.Add(c); return c;
    }
    void Etiqueta(Control p, Label l, string t, int x, int y, int w, int h, Font f, Color c)
    {
        l.Text = t; l.Font = f; l.ForeColor = c; l.BackColor = p is Tarjeta ? T.Panel : T.Fondo;
        Poner(p, l, x, y, w, h, AnchorStyles.Top | AnchorStyles.Left);
    }
    static void Estilo(TextBox t, float tam) { t.BackColor = T.Campo; t.ForeColor = T.Texto; t.Font = T.F(tam); }
    void Elegir(string f) { fondo = f; fVideo.Elegido = f == "video"; fColores.Elegido = f == "colores"; fVideo.Invalidate(); fColores.Invalidate(); }
    void Ocupado(bool si) { preparar.Enabled = actualizar.Enabled = !si; barra.Mover(si); if (si) crear.Enabled = false; }
    void Decir(string s) { if (InvokeRequired) BeginInvoke((Action)(() => estado.Text = s)); else estado.Text = s; }
    void Progreso(string texto, int pct)
    {
        if (InvokeRequired) { BeginInvoke((Action)(() => Progreso(texto, pct))); return; }
        estado.Text = pct < 0 ? texto : texto + "  " + pct + " %";
        barra.Avance(pct);
    }
    void Abrir(string ruta) { try { Process.Start(ruta); } catch (Exception ex) { Fallo(ex); } }
    void Fallo(Exception ex)
    {
        Decir("Algo falló. Puedes reintentar.");
        MessageBox.Show(this, ex.Message, "KaraSonic", MessageBoxButtons.OK, MessageBoxIcon.Warning);
    }

    async Task Iniciar()
    {
        Ocupado(true); preparar.Text = "Preparar canción";
        try
        {
            await Task.Run(() => { Extraer(); if (!File.Exists(Path.Combine(H, "instalado.txt"))) Instalar(); });
            await Arrancar();
            Ocupado(false); Decir("Listo. Pega un enlace de YouTube.");
            Revisar(); // sin esperar: no retrasa el uso
        }
        catch (Exception ex) { url0 = null; Ocupado(false); preparar.Text = "Reintentar"; preparar.Invalidate(); Fallo(ex); }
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

    void Ofrecer()
    {
        actualizar.Text = "Actualizar a la " + nueva["version"];
        actualizar.Principal = true; actualizar.Invalidate();
    }

    async void Revisar()
    {
        try
        {
            File.Delete(Assembly.GetExecutingAssembly().Location + ".anterior");
        }
        catch (Exception) { }
        try { nueva = await Publicada(); if (nueva != null) Ofrecer(); }
        catch (Exception) { } // sin internet no se molesta al usuario
    }

    async Task Actualizar()
    {
        Ocupado(true);
        try
        {
            Progreso("Buscando actualizaciones…", -1);
            nueva = await Publicada();
            if (nueva == null)
            {
                await ActualizarDescargador();
                Ocupado(false); Decir("Ya tienes la última versión (" + Version + "). El descargador de YouTube quedó al día.");
            }
            else
            {
                Ofrecer();
                var pregunta = "Hay una versión nueva: " + nueva["version"] + "\n\n" + nueva["notas"] + "\n\n¿Actualizar ahora? La app se vuelve a abrir sola.";
                if (MessageBox.Show(this, pregunta, "KaraSonic", MessageBoxButtons.YesNo, MessageBoxIcon.Question) == DialogResult.Yes)
                {
                    await Reemplazar();
                    return;
                }
                Ocupado(false); Decir("Actualización pendiente.");
            }
        }
        catch (Exception ex) { Ocupado(false); Fallo(ex); }
        crear.Enabled = job != null && letra.TextLength > 0;
    }

    // YouTube cambia seguido: se renueva yt-dlp y se reinicia el motor
    async Task ActualizarDescargador()
    {
        Progreso("Actualizando el descargador de YouTube…", -1);
        await Task.Run(() => Pip("-m pip install --upgrade --no-warn-script-location \"yt-dlp[default]\""));
        Cerrar();
        if (servidor != null) servidor.WaitForExit(10000);
        job = null; oir.Enabled = abrir.Enabled = carpeta.Enabled = false; letra.Clear();
        preparado = null; Acomodar();
        await Arrancar();
    }

    async Task Reemplazar()
    {
        var actual = Assembly.GetExecutingAssembly().Location;
        var bajada = actual + ".nueva";
        using (var w = Web())
        {
            w.DownloadProgressChanged += (s, e) => Progreso("Descargando la versión " + nueva["version"], e.ProgressPercentage);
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
        Close();
    }

    // El motor viaja dentro del .exe
    void Extraer()
    {
        Directory.CreateDirectory(Path.Combine(motor, "static"));
        foreach (var n in new[] { "app.py", "motor.py", "letras.py", "requirements.txt", "index.html" })
        {
            var destino = Path.Combine(motor, n == "index.html" ? "static" : "", n);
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
        var i = new ProcessStartInfo(py, args) { WorkingDirectory = motor, UseShellExecute = false, CreateNoWindow = true, RedirectStandardOutput = true, RedirectStandardError = true };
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
        var i = Info("app.py"); i.EnvironmentVariables["KARAOKE_PUERTO"] = puerto.ToString();
        servidor = Lanzar(i, null, false);
        for (int n = 0; n < 120; n++)
        {
            try { using (var w = new WebClient { Proxy = null }) await w.DownloadStringTaskAsync(url0 + "/"); return; }
            catch (WebException) { }
            await Task.Delay(500);
        }
        throw new Exception("El motor no respondió. Revisa herramientas\\registro.txt");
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

    async Task<Dictionary<string, object>> Esperar(string id)
    {
        while (true)
        {
            var e = await Pedir("/estado/" + id, null);
            if (e.ContainsKey("error") && e["error"] != null) throw new Exception(Convert.ToString(e["error"]));
            if (!(bool)e["ocupado"]) return e;
            Progreso((string)e["paso"], e.ContainsKey("pct") && e["pct"] != null ? Convert.ToInt32(e["pct"]) : -1);
            await Task.Delay(1200);
        }
    }

    static string IdDe(string url)
    {
        var m = Regex.Match(url, @"^https?://(?:www\.|m\.|music\.)?(?:youtu\.be/|youtube\.com/(?:watch\?(?:[^#]*&)?v=|shorts/|live/|embed/))([A-Za-z0-9_-]{11})(?![A-Za-z0-9_-])");
        return m.Success ? m.Groups[1].Value : null;
    }

    // Grande mientras no hay letra; pequeña junto al título cuando ya está preparada
    void Acomodar()
    {
        var izq = miniatura.Parent;
        bool chica = video != null && video == preparado;
        miniatura.Visible = miniatura.Imagen != null;
        if (chica) { miniatura.Anchor = AnchorStyles.Top | AnchorStyles.Left; miniatura.SetBounds(18, 12, 96, 54); }
        else
        {
            miniatura.Anchor = AnchorStyles.Top | AnchorStyles.Left | AnchorStyles.Right | AnchorStyles.Bottom;
            miniatura.SetBounds(18, 74, izq.Width - 34, izq.Height - 92);
        }
        int x = chica && miniatura.Visible ? 126 : 18;
        titulo.SetBounds(x, titulo.Top, izq.Width - x - 18, titulo.Height);
        origen.SetBounds(x, origen.Top, izq.Width - x - 18, origen.Height);
    }

    async Task Previsualizar()
    {
        var id = IdDe(enlace.Text.Trim());
        if (id == video) return;
        video = id; miniatura.Imagen = null;
        titulo.Text = preparado != null ? tituloListo : "Tu canción aparecerá aquí";
        origen.Text = preparado != null ? origenListo : "Pega un enlace de YouTube para comenzar.";
        Acomodar();
        if (id == null) return;
        foreach (var tam in new[] { "maxresdefault", "mqdefault" }) // no todos los videos tienen la grande
        {
            try
            {
                byte[] datos;
                using (var w = Web()) datos = await w.DownloadDataTaskAsync("https://i.ytimg.com/vi/" + id + "/" + tam + ".jpg");
                if (video != id) return; // ya se pegó otro enlace
                using (var m = new MemoryStream(datos))
                using (var img = Image.FromStream(m)) miniatura.Imagen = new Bitmap(img);
                break;
            }
            catch (Exception) { } // sin miniatura la app funciona igual
        }
        if (video != id) return;
        Acomodar();
        if (id == preparado) return;
        try
        {
            using (var w = Web())
            {
                var json = await w.DownloadStringTaskAsync("https://www.youtube.com/oembed?format=json&url=https://youtu.be/" + id);
                if (video != id || id == preparado) return;
                titulo.Text = (string)new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(json)["title"];
                origen.Text = "Pulsa Preparar canción.";
            }
        }
        catch (Exception) { }
    }

    async Task Preparar()
    {
        Ocupado(true); oir.Enabled = abrir.Enabled = carpeta.Enabled = false; letra.Clear();
        preparado = null; Acomodar();
        try
        {
            var pedido = IdDe(enlace.Text.Trim());
            var r = await Pedir("/preparar", new { url = enlace.Text.Trim() });
            var id = (string)r["job"];
            var e = await Esperar(id);
            job = id;
            titulo.Text = (string)e["titulo"]; origen.Text = e["origen"] + ". Puedes editarla.";
            letra.Text = ((string)e["letra"]).Replace("\n", "\r\n");
            preparado = pedido; tituloListo = titulo.Text; origenListo = origen.Text; Acomodar();
            oir.Enabled = carpeta.Enabled = true;
            Decir("Revisa la letra y pulsa Crear video.");
        }
        catch (Exception ex) { Fallo(ex); }
        Ocupado(false); crear.Enabled = job != null && letra.TextLength > 0;
    }

    async Task Crear()
    {
        Ocupado(true); abrir.Enabled = false;
        try
        {
            await Pedir("/armar/" + job, new { letra = letra.Text, fondo = fondo, voz = voz.Value * 0.05, adelanto = (double)ajuste.Value });
            await Esperar(job);
            abrir.Enabled = true; Decir("¡Video listo!");
        }
        catch (Exception ex) { Fallo(ex); }
        Ocupado(false); crear.Enabled = true;
    }

    void Cerrar()
    {
        // /T también cierra lo que hayan abierto (pip, Demucs, FFmpeg)
        foreach (var p in new[] { instalador, servidor })
        {
            try
            {
                if (p != null && !p.HasExited)
                    Process.Start(new ProcessStartInfo("taskkill", "/T /F /PID " + p.Id) { UseShellExecute = false, CreateNoWindow = true });
            }
            catch (Exception) { }
        }
    }

    [STAThread]
    static void Main()
    {
        bool unico;
        using (var candado = new System.Threading.Mutex(true, "KaraSonicLocal", out unico))
        {
            if (!unico) { MessageBox.Show("KaraSonic ya está abierto.", "KaraSonic"); return; }
            Application.SetUnhandledExceptionMode(UnhandledExceptionMode.CatchException);
            Application.ThreadException += (s, e) => Anotar(e.Exception);
            AppDomain.CurrentDomain.UnhandledException += (s, e) => Anotar(e.ExceptionObject);
            Application.EnableVisualStyles();
            try { Application.Run(new Ventana()); }
            catch (Exception ex) { Anotar(ex); }
            candado.ReleaseMutex();
        }
        if (Ventana.Reabrir != null) Process.Start(Ventana.Reabrir);
    }

    static void Anotar(object error)
    {
        try { File.AppendAllText(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "error.txt"), DateTime.Now + " " + error + Environment.NewLine); }
        catch (Exception) { }
        MessageBox.Show(Convert.ToString(error), "KaraSonic: error", MessageBoxButtons.OK, MessageBoxIcon.Error);
    }
}
