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
        caja.Disposed += (s, e) => reloj.Dispose(); // en ventanas que se cierran, el reloj no puede seguir
    }
    int Pedir(int msg, int w, int l)
    {
        try { return (int)SendMessage(caja.Handle, msg, (IntPtr)w, (IntPtr)l); }
        catch (DllNotFoundException) { reloj.Stop(); return 0; }
    }
    void Leer()
    {
        if (caja.IsDisposed || IsDisposed) { reloj.Stop(); return; }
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
    public const string Version = "1.19";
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
        oir = new Boton("Pista MP3"), abrir = new Boton("Ver video"), carpeta = new Boton("Abrir carpeta");
    readonly Label estado = new Label(), titulo = new Label(), origen = new Label();
    readonly Boton canciones = new Boton("Mis canciones"), archivoPc = new Boton("Archivo…"), cancelar = new Boton("Cancelar"),
        celular = new Boton("Celular"), sincronizar = new Boton("Sincronizar"), anadir = new Boton("+ Línea"), vista = new Boton("Vista previa"), menos = new Boton("−"), mas = new Boton("+"),
        color = new Boton(""), fuenteLetra = new Boton("Fuente de la letra"), deshacer = new Boton("Deshacer"),
        importar = new Boton("Importar .lrc"), exportar = new Boton("Exportar .lrc"), cola = new Boton("Varias…"), tamano = new Boton(""), posicion = new Boton("");
    readonly Label tonoTexto = new Label();
    static readonly string[] Colores = { "amarillo", "calipso", "violeta", "rosa", "verde" }, Tamanos = { "pequeña", "mediana", "grande" }, Posiciones = { "abajo", "centro", "arriba" };
    int tono, iColor, iTam = 1, iPos;
    bool ocupado = true;
    string enCurso, ultimoCopiado; // tarea que se puede cancelar y último texto visto en el portapapeles
    readonly Timer portapapeles = new Timer { Interval = 800 };
    readonly Barra barra = new Barra();
    readonly TrackBar voz = new TrackBar();
    readonly NumericUpDown ajuste = new NumericUpDown();
    string fondo = "video", videoListo = "karaoke.mp4", letraFuente = "";
    readonly Stack<Tuple<string, decimal, string>> pasos = new Stack<Tuple<string, decimal, string>>(); // letra, ajuste y fuente
    bool detenerCola, sinNvidia, avisado;
    string prefijo = "", guardado = ""; // guardado: letra y ajustes tal como están en el disco
    bool preparando;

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

    public Ventana()
    {
        H = CarpetaDatos(baseDir); motor = Path.Combine(H, "motor");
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
        canciones.Principal = false; canciones.Font = T.F(9, FontStyle.Bold);
        Poner(this, canciones, 636, 30 + Alto, 150, 38, D);
        canciones.Click += async (s, e) => await Biblioteca();
        celular.Principal = false; celular.Font = T.F(9, FontStyle.Bold);
        Poner(this, celular, 516, 30 + Alto, 110, 38, D);
        celular.Click += async (s, e) => await Celular();
        var arriba = Poner(this, new Tarjeta(), 24, 100 + Alto, 992, 74, A | AnchorStyles.Right);
        Estilo(enlace, 12); enlace.BorderStyle = BorderStyle.None;
        var caja = Poner(arriba, new Panel { BackColor = T.Campo }, 16, 16, 538, 42, A | AnchorStyles.Right);
        Poner(caja, enlace, 12, 9, 514, 24, A | AnchorStyles.Right);
        archivoPc.Principal = false; archivoPc.Font = T.F(9.5f, FontStyle.Bold);
        Poner(arriba, archivoPc, 666, 16, 104, 42, D);
        cola.Principal = false; cola.Font = T.F(9.5f, FontStyle.Bold);
        Poner(arriba, cola, 568, 16, 86, 42, D);
        cola.Click += async (s, e) => await Varias();
        Poner(arriba, preparar, 784, 16, 192, 42, D);

        var izq = Poner(this, new Tarjeta(), 24, 190 + Alto, 660, 444, A | AnchorStyles.Right | AnchorStyles.Bottom);
        Etiqueta(izq, titulo, "Tu canción aparecerá aquí", 18, 14, 624, 28, T.F(13, FontStyle.Bold), T.Texto);
        Etiqueta(izq, origen, "Pega un enlace de YouTube para comenzar.", 18, 44, 624, 22, T.F(9.5f), T.Suave);
        Estilo(letra, 10.5f); letra.Multiline = true; letra.ScrollBars = ScrollBars.None;
        letra.Font = new Font("Consolas", 10.5f); letra.BorderStyle = BorderStyle.None;
        Poner(izq, letra, 18, 74, 608, 316, A | AnchorStyles.Right | AnchorStyles.Bottom);
        Poner(izq, new Desplazador(letra), 630, 74, 14, 316, D | AnchorStyles.Bottom);
        titulo.Anchor = origen.Anchor = A | AnchorStyles.Right; titulo.AutoEllipsis = origen.AutoEllipsis = true;

        fuenteLetra.Principal = false; fuenteLetra.Font = T.F(8.5f, FontStyle.Bold);
        const AnchorStyles Abajo = AnchorStyles.Bottom | AnchorStyles.Left;
        Poner(izq, fuenteLetra, 500, 400, 142, 30, AnchorStyles.Bottom | AnchorStyles.Right);
        foreach (var b in new[] { deshacer, importar, exportar }) { b.Principal = false; b.Font = T.F(8.5f, FontStyle.Bold); }
        Poner(izq, deshacer, 18, 400, 94, 30, Abajo); Poner(izq, importar, 118, 400, 112, 30, Abajo); Poner(izq, exportar, 236, 400, 112, 30, Abajo);
        deshacer.Click += async (s, e) => await Deshacer();
        importar.Click += async (s, e) => await Importar();
        exportar.Click += (s, e) => Exportar();
        fuenteLetra.Click += async (s, e) => await CambiarFuente();
        Poner(izq, miniatura, 18, 74, 626, 352, A | AnchorStyles.Right | AnchorStyles.Bottom);
        miniatura.BringToFront();
        enlace.TextChanged += async (s, e) =>
        {
            if (preparando) return;
            if (job == null) await Previsualizar(); else await Anunciar(); // con una canción abierta, no se toca
        };
        var der = Poner(this, new Tarjeta(), 700, 190 + Alto, 316, 444, D | AnchorStyles.Bottom);
        fVideo.Principal = fColores.Principal = oir.Principal = abrir.Principal = carpeta.Principal = false;
        fVideo.Elegido = true;
        Poner(der, fVideo, 18, 10, 134, 30, A); Poner(der, fColores, 160, 10, 138, 30, A);
        fVideo.Font = fColores.Font = T.F(9, FontStyle.Bold);
        Etiqueta(der, new Label(), "Voz guía", 18, 50, 80, 22, T.F(9.5f, FontStyle.Bold), T.Texto);
        voz.Maximum = 12; voz.TickStyle = TickStyle.None; voz.BackColor = T.Panel; voz.AutoSize = false;
        Poner(der, voz, 102, 48, 202, 26, A);
        Etiqueta(der, new Label(), "Tono", 18, 82, 80, 22, T.F(9.5f, FontStyle.Bold), T.Texto);
        menos.Principal = mas.Principal = false;
        Poner(der, menos, 108, 78, 40, 28, A); Poner(der, mas, 258, 78, 40, 28, A);
        Etiqueta(der, tonoTexto, "Original", 152, 82, 102, 22, T.F(9.5f), T.Texto); tonoTexto.TextAlign = ContentAlignment.TopCenter;
        Etiqueta(der, new Label(), "Ajuste (s)", 18, 114, 86, 22, T.F(9.5f, FontStyle.Bold), T.Texto);
        ajuste.DecimalPlaces = 1; ajuste.Increment = 0.1m; ajuste.Minimum = -60; ajuste.Maximum = 60;
        ajuste.BackColor = T.Campo; ajuste.ForeColor = T.Texto; ajuste.BorderStyle = BorderStyle.None; ajuste.Font = T.F(11);
        Poner(der, ajuste, 108, 111, 190, 26, A);
        foreach (var b in new[] { color, tamano, posicion }) { b.Principal = false; b.Font = T.F(8.5f, FontStyle.Bold); }
        Poner(der, color, 18, 144, 90, 30, A); Poner(der, tamano, 112, 144, 100, 30, A); Poner(der, posicion, 216, 144, 82, 30, A);
        anadir.Principal = false; anadir.Font = T.F(9, FontStyle.Bold);
        sincronizar.Principal = false; sincronizar.Font = oir.Font = vista.Font = T.F(9, FontStyle.Bold); vista.Principal = false;
        Poner(der, sincronizar, 18, 180, 104, 32, A); Poner(der, anadir, 126, 180, 76, 32, A); Poner(der, oir, 206, 180, 92, 32, A);
        Poner(der, vista, 18, 218, 280, 32, A);
        Poner(der, crear, 18, 256, 280, 44, A);
        Poner(der, abrir, 18, 308, 134, 34, A); Poner(der, carpeta, 160, 308, 138, 34, A);
        abrir.Font = carpeta.Font = T.F(9, FontStyle.Bold);
        Rotular();

        Etiqueta(this, estado, "Iniciando…", 24, 646 + Alto, 992, 22, T.F(9.5f), T.Suave);
        estado.Anchor = AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right; estado.AutoEllipsis = true;
        Poner(this, barra, 24, 674 + Alto, 992, 6, AnchorStyles.Bottom | AnchorStyles.Left | AnchorStyles.Right);
        cancelar.Principal = false; cancelar.Font = T.F(9, FontStyle.Bold); cancelar.Visible = false;
        Poner(this, cancelar, 906, 640 + Alto, 110, 28, AnchorStyles.Bottom | AnchorStyles.Right);
        cancelar.Click += async (s, e) =>
        {
            if (enCurso == null) return;
            cancelar.Enabled = false; detenerCola = true;
            try { await Pedir("/cancelar/" + enCurso, new { }); } catch (Exception ex) { Fallo(ex); }
        };
        menos.Click += (s, e) => { tono = Math.Max(-6, tono - 1); Rotular(); };
        mas.Click += (s, e) => { tono = Math.Min(6, tono + 1); Rotular(); };
        color.Click += (s, e) => { iColor = (iColor + 1) % Colores.Length; Rotular(); };
        tamano.Click += (s, e) => { iTam = (iTam + 1) % Tamanos.Length; Rotular(); };
        posicion.Click += (s, e) => { iPos = (iPos + 1) % Posiciones.Length; Rotular(); };
        sincronizar.Click += async (s, e) => await AMano();
        anadir.Click += async (s, e) => await Anadir();
        vista.Click += async (s, e) => await Crear(true);
        archivoPc.Click += async (s, e) =>
        {
            using (var d = new OpenFileDialog { Filter = "Audio y video|*.mp3;*.mp4;*.m4a;*.wav;*.flac;*.ogg;*.opus;*.aac;*.wma;*.mkv;*.webm;*.avi;*.mov|Todos los archivos|*.*" })
                if (d.ShowDialog(this) == DialogResult.OK) await Preparar(d.FileName);
        };
        portapapeles.Tick += (s, e) => Pegar(); portapapeles.Start();

        fVideo.Click += (s, e) => Elegir("video");
        fColores.Click += (s, e) => Elegir("colores");
        preparar.Click += async (s, e) => { if (url0 == null || servidor == null || servidor.HasExited) await Iniciar(); else await Pedido(); };
        crear.Click += async (s, e) => await Crear(false);
        oir.Click += async (s, e) => await Escuchar();
        abrir.Click += (s, e) => Abrir(Path.Combine(motor, "trabajos", job, videoListo));
        carpeta.Click += (s, e) => Abrir(Path.Combine(motor, "trabajos", job));
        enlace.KeyDown += async (s, e) => { if (e.KeyCode == Keys.Enter && preparar.Enabled) { e.SuppressKeyPress = true; await Pedido(); } };
        Shown += async (s, e) => await Iniciar();
        FormClosing += (s, e) => Cerrar();
        Ocupado(true); abrir.Enabled = carpeta.Enabled = false;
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
    void Ocupado(bool si)
    {
        ocupado = si;
        preparar.Enabled = actualizar.Enabled = archivoPc.Enabled = canciones.Enabled = cola.Enabled = !si;
        celular.Enabled = !si || (url0 != null && servidor != null && !servidor.HasExited);
        barra.Mover(si);
        if (!si) { enCurso = null; cancelar.Visible = false; }
        estado.Width = ClientSize.Width - (si ? 172 : 48);
        Habilitar();
    }
    void Habilitar()
    {
        crear.Enabled = vista.Enabled = sincronizar.Enabled = anadir.Enabled = !ocupado && job != null && letra.TextLength > 0;
        fuenteLetra.Enabled = !ocupado && job != null;
        fuenteLetra.Visible = deshacer.Visible = importar.Visible = exportar.Visible = job != null && !preparando;
        importar.Enabled = !ocupado && job != null;
        exportar.Enabled = !ocupado && letra.TextLength > 0;
        deshacer.Enabled = !ocupado && pasos.Count > 0;
        oir.Enabled = !ocupado && job != null;
    }
    void Cancelable(string id) { enCurso = id; cancelar.Enabled = true; cancelar.Visible = true; }
    void Rotular()
    {
        tonoTexto.Text = tono == 0 ? "Original" : (tono > 0 ? "+" : "") + tono + (Math.Abs(tono) == 1 ? " semitono" : " semitonos");
        Func<string, string> mayus = t => char.ToUpper(t[0]) + t.Substring(1);
        color.Text = mayus(Colores[iColor]); tamano.Text = mayus(Tamanos[iTam]); posicion.Text = mayus(Posiciones[iPos]);
        color.Invalidate(); tamano.Invalidate(); posicion.Invalidate();
    }
    void Decir(string s) { if (InvokeRequired) BeginInvoke((Action)(() => estado.Text = s)); else estado.Text = s; }
    void Progreso(string texto, int pct)
    {
        if (InvokeRequired) { BeginInvoke((Action)(() => Progreso(texto, pct))); return; }
        estado.Text = prefijo + (pct < 0 ? texto : texto + "  " + pct + " %");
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
            RevisarEquipo();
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

    const string Lento = "Este PC no tiene una tarjeta NVIDIA: preparar canciones será lento.";

    async void RevisarEquipo()
    {
        try
        {
            var r = await Pedir("/equipo", null);
            sinNvidia = !(bool)r["nvidia"];
            if (sinNvidia && !ocupado && job == null) Decir(Lento);
        }
        catch (Exception) { } // es solo un aviso
    }

    // Se pregunta una vez por sesión, antes de empezar un proceso largo
    bool Seguir()
    {
        if (!sinNvidia || avisado) return true;
        var texto = "Este PC no tiene una tarjeta NVIDIA, así que la voz se separa con el procesador.\n\n" +
            "Puede tardar desde varios minutos hasta más de una hora por canción. Mientras avanza verás el tiempo que falta.\n\n¿Continuar?";
        avisado = MessageBox.Show(this, texto, "KaraSonic", MessageBoxButtons.YesNo, MessageBoxIcon.Information) == DialogResult.Yes;
        return avisado;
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

    // Deja manejar la app desde el celular, por la red de casa
    async Task Celular()
    {
        try
        {
            var r = await Pedir("/celular", new { activo = true });
            var direcciones = new List<string>();
            foreach (var d in (System.Collections.IEnumerable)r["direcciones"]) direcciones.Add((string)d);
            using (var v = new Telefono(direcciones, (string)r["clave"], py))
                if (v.ShowDialog(this) == DialogResult.Abort) { await Pedir("/celular", new { activo = false }); Decir("Conexión con el celular desactivada."); }
                else Decir("El celular puede conectarse mientras KaraSonic esté abierto.");
        }
        catch (Exception ex) { Fallo(ex); }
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
    }

    // YouTube cambia seguido: se renueva yt-dlp y se reinicia el motor
    async Task ActualizarDescargador()
    {
        await Guardar();
        Progreso("Actualizando el descargador de YouTube…", -1);
        await Task.Run(() => Pip("-m pip install --upgrade --no-warn-script-location \"yt-dlp[default]\""));
        Cerrar();
        if (servidor != null) servidor.WaitForExit(10000);
        Soltar();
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
        foreach (var n in new[] { "app.py", "motor.py", "letras.py", "movil.py", "sala.py", "requirements.txt", "index.html", "movil.html", "pantalla.html" })
        {
            var destino = Path.Combine(motor, n.EndsWith(".html") ? "static" : "", n);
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
        bool chica = letra.TextLength > 0 || video != null && video == preparado; // no tapa la letra cargada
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

    async Task Previsualizar(string url = null)
    {
        var id = IdDe(url ?? enlace.Text.Trim());
        if (id == video) return;
        video = id; miniatura.Imagen = null;
        titulo.Text = "Tu canción aparecerá aquí";
        origen.Text = "Pega un enlace de YouTube para comenzar.";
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
                origen.Text = preparando ? "Preparando…" : "Pulsa Preparar canción.";
            }
        }
        catch (Exception) { }
    }

    // Enlace nuevo con una canción abierta: solo se avisa abajo, sin cambiar lo que se está editando
    async Task Anunciar()
    {
        var url = enlace.Text.Trim(); var id = IdDe(url);
        if (ocupado || id == null && !url.Contains("list=") || id != null && id == preparado) return;
        const string Luego = "Pulsa Preparar canción cuando termines con esta.";
        Decir("Enlace nuevo en espera. " + Luego);
        if (id == null) return;
        try
        {
            using (var w = Web())
            {
                var json = await w.DownloadStringTaskAsync("https://www.youtube.com/oembed?format=json&url=https://youtu.be/" + id);
                if (ocupado || job == null || enlace.Text.Trim() != url) return;
                Decir("En espera: " + (string)new JavaScriptSerializer().Deserialize<Dictionary<string, object>>(json)["title"] + ". " + Luego);
            }
        }
        catch (Exception) { }
    }

    // Deja la ventana sin canción abierta
    void Soltar()
    {
        job = null; preparado = null; letra.Clear(); pasos.Clear(); abrir.Enabled = carpeta.Enabled = false;
        Habilitar(); video = ""; // para que se vuelva a mostrar el enlace pegado, si hay
        Refrescar();
    }

    async void Refrescar(string url = null) { await Previsualizar(url); }

    Dictionary<string, object> Ajustes()
    {
        return new Dictionary<string, object> { { "letra", letra.Text.Trim() == "" ? "" : letra.Text }, { "fondo", fondo }, { "voz", voz.Value * 0.05 }, { "adelanto", (double)ajuste.Value },
            { "tono", tono }, { "color", Colores[iColor] }, { "tam", Tamanos[iTam] }, { "pos", Posiciones[iPos] } };
    }

    // Lo editado queda guardado antes de pasar a otra canción
    async Task Guardar()
    {
        if (job == null || !Directory.Exists(Path.Combine(motor, "trabajos", job)) || new JavaScriptSerializer().Serialize(Ajustes()) == guardado) return;
        try
        {
            await Pedir("/guardar/" + job, Ajustes());
            guardado = new JavaScriptSerializer().Serialize(Ajustes());
        }
        catch (Exception ex) { throw new Exception("No pude guardar los cambios de la canción abierta: " + ex.Message); }
    }

    // Si se copia un enlace de YouTube, se pega solo
    void Pegar()
    {
        if (ocupado || Form.ActiveForm != null && Form.ActiveForm != this) return;
        string t;
        try { t = Clipboard.ContainsText() ? Clipboard.GetText().Trim() : ""; }
        catch (ExternalException) { return; } // otro programa lo está usando
        if (t == ultimoCopiado) return;
        ultimoCopiado = t;
        if (t.Length < 300 && t.IndexOf(' ') < 0 && (IdDe(t) != null || Regex.IsMatch(t, @"^https://(www\.|music\.|m\.)?youtube\.com/playlist\?list=")) && enlace.Text.Trim() != t)
        {
            enlace.Text = t; if (job == null) Decir("Enlace pegado desde el portapapeles.");
        }
    }

    void Anotar() { pasos.Push(Tuple.Create(letra.Text, ajuste.Value, letraFuente)); }

    async Task Deshacer()
    {
        if (pasos.Count == 0) return;
        var p = pasos.Pop();
        Ocupado(true);
        try
        {
            if (p.Item3 != letraFuente && p.Item3 != "")
            {
                var r = await Pedir("/restaurar/" + job, new { fuente = p.Item3, letra = p.Item1 });
                letraFuente = p.Item3; origenListo = r["origen"] + ". Puedes editarla."; origen.Text = origenListo;
            }
            letra.Text = p.Item1; ajuste.Value = p.Item2; Decir("Cambio deshecho.");
        }
        catch (Exception ex) { Fallo(ex); }
        Ocupado(false);
    }

    void Exportar()
    {
        var nombre = Regex.Replace(tituloListo ?? "letra", "[\\\\/:*?\"<>|]", "").Trim(' ', '.');
        using (var d = new SaveFileDialog { Filter = "Letra sincronizada|*.lrc", FileName = (nombre == "" ? "letra" : nombre) + ".lrc" })
        {
            if (d.ShowDialog(this) != DialogResult.OK) return;
            try { File.WriteAllText(d.FileName, letra.Text, new UTF8Encoding(true)); Decir("Letra guardada."); }
            catch (Exception ex) { Fallo(ex); }
        }
    }

    async Task Importar()
    {
        using (var d = new OpenFileDialog { Filter = "Letras|*.lrc;*.txt|Todos los archivos|*.*" })
        {
            if (d.ShowDialog(this) != DialogResult.OK) return;
            try
            {
                if (new FileInfo(d.FileName).Length > 200000) throw new Exception("Ese archivo es demasiado grande para ser una letra.");
                var filas = new List<string>();
                foreach (var l in File.ReadAllLines(d.FileName, Encoding.UTF8))
                {
                    if (Regex.IsMatch(l, @"^\s*\[[A-Za-z#]+:.*\]\s*$")) continue; // datos del archivo, como [ar:…]
                    var marcas = Regex.Match(l, @"^\s*((?:\[\d+:\d+(?:\.\d+)?\]\s*)+)(.*)$");
                    if (!marcas.Success) filas.Add(l);
                    else foreach (Match m in Regex.Matches(marcas.Groups[1].Value, @"\[\d+:\d+(?:\.\d+)?\]")) filas.Add(m.Value + " " + marcas.Groups[2].Value);
                }
                // Un coro con varios tiempos queda repetido: se ordena todo, y las líneas sin tiempo siguen a la anterior
                double t = 0;
                var orden = filas.ConvertAll(f =>
                {
                    var m = Regex.Match(f, @"^\s*\[(\d+):(\d+(?:\.\d+)?)\]");
                    if (m.Success) t = int.Parse(m.Groups[1].Value) * 60 + double.Parse(m.Groups[2].Value, System.Globalization.CultureInfo.InvariantCulture);
                    return Tuple.Create(t, f);
                });
                filas = Enumerable.ToList(Enumerable.Select(Enumerable.OrderBy(orden, o => o.Item1), o => o.Item2));
                Anotar(); letra.Text = string.Join("\r\n", filas.ToArray()); ajuste.Value = 0;
            }
            catch (Exception ex) { Fallo(ex); return; }
        }
        int hechos = pasos.Count;
        if (await Completar()) Decir("Letra importada. Revísala con Vista previa.");
        while (pasos.Count > hechos) pasos.Pop(); // importar es un solo paso
        Habilitar();
    }

    // Decide si el enlace es de un video o de una lista
    async Task Pedido()
    {
        var url = enlace.Text.Trim();
        if (url.Contains("list="))
        {
            if (IdDe(url) != null)
                using (var d = new VideoOLista())
                {
                    if (d.ShowDialog(this) != DialogResult.OK) return;
                    if (!d.Lista) { await Preparar(); return; }
                }
            await Cola(new[] { url });
        }
        else await Preparar();
    }

    async Task Varias()
    {
        string texto;
        using (var d = new Enlaces(IdDe(enlace.Text.Trim()) != null || enlace.Text.Contains("list=") ? enlace.Text.Trim() + "\r\n" : ""))
        {
            if (d.ShowDialog(this) != DialogResult.OK) return;
            texto = d.Caja.Text;
        }
        await Cola(texto.Split(new[] { '\r', '\n', ' ' }, StringSplitOptions.RemoveEmptyEntries));
    }

    // Lee los enlaces, deja elegir y prepara las canciones una tras otra
    async Task Cola(string[] enlaces)
    {
        var videos = new List<Dictionary<string, object>>();
        var fallas = new List<string>();
        Ocupado(true);
        for (int i = 0; i < enlaces.Length; i++)
        {
            Progreso("Leyendo enlace " + (i + 1) + " de " + enlaces.Length + "…", -1);
            try
            {
                var r = await Pedir("/lista", new { url = enlaces[i] });
                foreach (Dictionary<string, object> v in (System.Collections.IEnumerable)r["videos"]) videos.Add(v);
            }
            catch (Exception ex) { fallas.Add(ex.Message); }
        }
        Ocupado(false);
        if (videos.Count == 0) { Fallo(new Exception(fallas.Count > 0 ? string.Join("\n", fallas.ToArray()) : "No encontré videos.")); return; }
        var elegidos = new List<Dictionary<string, object>>();
        using (var d = new Elegir(videos.ConvertAll(v => (string)v["titulo"])))
        {
            if (d.ShowDialog(this) != DialogResult.OK) { Decir("Listo."); return; }
            for (int i = 0; i < videos.Count; i++) if (d.Lista.Marcas[i]) elegidos.Add(videos[i]);
        }

        if (!Seguir()) { Decir("Listo."); return; }
        Ocupado(true); detenerCola = false;
        string primera = null;
        int listas = 0;
        for (int i = 0; i < elegidos.Count && !detenerCola; i++)
        {
            prefijo = "Canción " + (i + 1) + " de " + elegidos.Count + " · ";
            try
            {
                Progreso("Empezando…", -1);
                var r = await Pedir("/preparar", new { url = (string)elegidos[i]["url"] });
                var id = (string)r["job"];
                Cancelable(id);
                if (detenerCola) await Pedir("/cancelar/" + id, new { });
                await Esperar(id);
                listas++; if (primera == null) primera = id;
            }
            catch (Exception ex) { if (ex.Message != "cancelado") fallas.Add(elegidos[i]["titulo"] + ": " + ex.Message.Split('\n')[0]); }
        }
        prefijo = "";
        if (IdDe(enlace.Text.Trim()) == null) enlace.Clear(); // la lista ya se procesó
        if (primera != null && job == null) // si hay una canción abierta, se queda
        {
            try
            {
                var info = await Pedir("/abrir/" + primera, new { });
                job = primera; preparado = null; video = null; miniatura.Imagen = null; enlace.Clear(); letra.Clear(); Acomodar();
                Cargar(info); tituloListo = titulo.Text; origenListo = origen.Text;
            }
            catch (Exception ex) { fallas.Add(ex.Message); }
        }
        Ocupado(false);
        var resumen = (detenerCola ? "Cola cancelada. " : "") + "Canciones listas: " + listas + " de " + elegidos.Count + ".";
        Decir(resumen + " Están en Mis canciones.");
        if (fallas.Count > 0) MessageBox.Show(this, resumen + "\n\nNo se pudo con:\n" + string.Join("\n", fallas.GetRange(0, Math.Min(8, fallas.Count)).ToArray()), "KaraSonic", MessageBoxButtons.OK, MessageBoxIcon.Warning);
    }

    async Task Preparar(string archivoLocal = null)
    {
        if (!Seguir()) return;
        Ocupado(true);
        try { await Guardar(); }
        catch (Exception ex) { Ocupado(false); Fallo(ex); return; }
        // Si falla o se cancela, vuelve todo lo que había en pantalla
        string texto = letra.Text, titulo_ = titulo.Text, origen_ = origen.Text, video_ = video, preparado_ = preparado;
        var imagen_ = miniatura.Imagen == null ? null : new Bitmap(miniatura.Imagen);
        var url = enlace.Text.Trim();
        preparando = true;
        Habilitar();
        abrir.Enabled = carpeta.Enabled = false; letra.Clear();
        preparado = null; video = "";
        Refrescar(archivoLocal == null ? url : "");
        if (archivoLocal != null) { titulo.Text = Path.GetFileNameWithoutExtension(archivoLocal); origen.Text = "Preparando…"; }
        try
        {
            var r = await Pedir("/preparar", archivoLocal == null ? (object)new { url = url } : new { archivo = archivoLocal });
            var id = (string)r["job"];
            Cancelable(id);
            var e = await Esperar(id);
            bool habia = job != null && job != id;
            job = id;
            if (archivoLocal != null && IdDe(enlace.Text.Trim()) == preparado_) enlace.Clear();
            Cargar(e); preparado = archivoLocal == null ? IdDe(url) : null; tituloListo = titulo.Text; origenListo = origen.Text; Acomodar();
            Decir("Revisa la letra y pulsa Crear video." + (habia ? " La anterior quedó en Mis canciones." : ""));
        }
        catch (Exception ex)
        {
            if (job != null)
            {
                letra.Text = texto; titulo.Text = titulo_; origen.Text = origen_; video = video_; preparado = preparado_;
                miniatura.Imagen = imagen_; imagen_ = null; Acomodar();
                carpeta.Enabled = true; abrir.Enabled = File.Exists(Path.Combine(motor, "trabajos", job, videoListo));
            }
            else { video = ""; preparando = false; Refrescar(); }
            if (ex.Message == "cancelado") Decir("Cancelado."); else Fallo(ex);
        }
        if (imagen_ != null) imagen_.Dispose();
        preparando = false;
        Ocupado(false);
    }

    // Muestra una canción preparada con los ajustes que se usaron la última vez
    void Cargar(Dictionary<string, object> e)
    {
        titulo.Text = (string)e["titulo"]; origen.Text = e["origen"] + ". Puedes editarla.";
        letra.Text = ((string)e["letra"]).Replace("\r", "").Replace("\n", "\r\n");
        Func<string, object, object> dato = (k, v) => e.ContainsKey(k) && e[k] != null ? e[k] : v;
        Elegir((string)dato("fondo", fondo));
        voz.Value = Math.Max(0, Math.Min(voz.Maximum, (int)Math.Round(Convert.ToDouble(dato("voz", 0), CultureInfo.InvariantCulture) / 0.05)));
        ajuste.Value = Math.Max(ajuste.Minimum, Math.Min(ajuste.Maximum, Convert.ToDecimal(dato("adelanto", 0), CultureInfo.InvariantCulture)));
        tono = Convert.ToInt32(dato("tono", 0));
        iColor = Math.Max(0, Array.IndexOf(Colores, (string)dato("color", Colores[iColor])));
        iTam = Math.Max(0, Array.IndexOf(Tamanos, (string)dato("tam", Tamanos[iTam])));
        iPos = Math.Max(0, Array.IndexOf(Posiciones, (string)dato("pos", Posiciones[iPos])));
        Rotular();
        letraFuente = (string)dato("letra_fuente", "");
        pasos.Clear();
        videoListo = (string)dato("video", "karaoke.mp4");
        abrir.Enabled = File.Exists(Path.Combine(motor, "trabajos", job, videoListo)); carpeta.Enabled = true;
        guardado = new JavaScriptSerializer().Serialize(Ajustes());
    }

    // Segundo de la línea donde está el cursor, para que la vista previa parta ahí
    double? LineaActual()
    {
        var texto = letra.Text;
        int fin = texto.IndexOf('\n', Math.Min(letra.SelectionStart, texto.Length));
        var hasta = fin < 0 ? texto : texto.Substring(0, fin);
        var m = Regex.Match(hasta.Substring(hasta.LastIndexOf('\n') + 1), @"^\s*\[(\d+):(\d+(?:\.\d+)?)\]\s*\S");
        if (!m.Success || letra.SelectionStart == 0) return null; // sin elegir: desde la primera línea
        return int.Parse(m.Groups[1].Value) * 60 + double.Parse(m.Groups[2].Value, CultureInfo.InvariantCulture);
    }

    async Task Crear(bool muestra)
    {
        if (!await Completar()) return;
        var desde = LineaActual();
        Ocupado(true); abrir.Enabled = false;
        try
        {
            await Pedir("/armar/" + job, new { letra = letra.Text, fondo = fondo, voz = voz.Value * 0.05, adelanto = (double)ajuste.Value,
                tono = tono, color = Colores[iColor], tam = Tamanos[iTam], pos = Posiciones[iPos], vista = muestra, desde = desde });
            Cancelable(job);
            var e = await Esperar(job);
            var nombre = (string)e["archivo"];
            if (muestra) { Decir("Vista previa lista."); Abrir(Path.Combine(motor, "trabajos", job, nombre)); }
            else { videoListo = nombre; Decir("¡Video listo!"); }
        }
        catch (Exception ex) { if (ex.Message == "cancelado") Decir("Cancelado."); else Fallo(ex); }
        abrir.Enabled = File.Exists(Path.Combine(motor, "trabajos", job, videoListo));
        Ocupado(false);
    }

    async Task Escuchar()
    {
        Ocupado(true);
        try
        {
            Progreso("Creando el MP3…", -1);
            var r = await Pedir("/pista/" + job, new { tono = tono });
            Abrir(Path.Combine(motor, "trabajos", job, (string)r["archivo"]));
            carpeta.Enabled = true; Decir("MP3 listo. Lo encuentras con Abrir carpeta.");
        }
        catch (Exception ex) { Fallo(ex); }
        Ocupado(false);
    }

    async Task CambiarFuente()
    {
        if (!await Completar()) return;
        string elegida, texto;
        using (var d = new FuenteLetra(letraFuente))
        {
            if (d.ShowDialog(this) != DialogResult.OK) return;
            elegida = d.Fuente; texto = d.Texto;
        }
        Ocupado(true);
        try
        {
            Progreso("Cambiando la letra…", -1);
            var r = await Pedir("/fuente/" + job, new { fuente = elegida, texto = texto, letra = letra.Text });
            Anotar(); letraFuente = (string)r["letra_fuente"];
            letra.Text = ((string)r["letra"]).Replace("\r", "").Replace("\n", "\r\n");
            origenListo = r["origen"] + ". Puedes editarla."; origen.Text = origenListo;
            ajuste.Value = 0; // cada fuente trae sus propios tiempos
            Decir("Letra cambiada. Revísala con Vista previa.");
        }
        catch (Exception ex) { Decir("No se cambió la letra."); MessageBox.Show(this, ex.Message, "KaraSonic", MessageBoxButtons.OK, MessageBoxIcon.Information); }
        Ocupado(false);
    }

    // Calcula el tiempo de las frases escritas sin él, para que se vea dónde quedaron
    async Task<bool> Completar()
    {
        var sueltas = false;
        foreach (var l in letra.Lines)
            if (l.Trim() != "" && !Regex.IsMatch(l, @"^\s*\[\d+:\d+(\.\d+)?\]")) sueltas = true;
        if (!sueltas) return true;
        try
        {
            var r = await Pedir("/completar/" + job, new { letra = letra.Text });
            Anotar(); letra.Text = ((string)r["letra"]).Replace("\r", "").Replace("\n", "\r\n");
            Decir("Se calculó el tiempo de las frases nuevas.");
            return true;
        }
        catch (Exception ex) { Fallo(ex); return false; }
    }

    async Task Anadir()
    {
        if (!await Completar()) return;
        try
        {
            var desde = LineaActual();
            using (var r = new Reproductor(Path.Combine(motor, "trabajos", job, "audio.wav")))
            using (var d = new AnadirLinea(letra.Text, Math.Max(0, (desde ?? 0) - 1), r))
            {
                d.ShowDialog(this);
                if (d.Agregadas == 0) return;
                Anotar(); letra.Text = d.Letra;
                Habilitar(); Decir("Frases añadidas: " + d.Agregadas + ". Revísalas con Vista previa.");
            }
        }
        catch (Exception ex) { Fallo(ex); }
    }

    async Task AMano()
    {
        if (!await Completar()) return;
        try
        {
            using (var r = new Reproductor(Path.Combine(motor, "trabajos", job, "audio.wav")))
            using (var d = new Sincronizar(letra.Text, r))
            {
                if (d.Lineas == 0) { Decir("La letra no tiene líneas con marcas [mm:ss.xx]."); return; }
                if (d.ShowDialog(this) != DialogResult.OK) return;
                Anotar(); letra.Text = d.Resultado; ajuste.Value = 0;
                Habilitar(); Decir("Letra sincronizada. Revísala con Vista previa.");
            }
        }
        catch (Exception ex) { Fallo(ex); }
    }

    async Task Biblioteca()
    {
        try
        {
            using (var d = new MisCanciones())
            {
                Func<Task> llenar = async () =>
                {
                    var r = await Pedir("/biblioteca", null);
                    d.Lista.Filas.Clear(); d.Jobs.Clear();
                    foreach (Dictionary<string, object> x in (System.Collections.IEnumerable)r["canciones"])
                    {
                        var fecha = new DateTime(1970, 1, 1, 0, 0, 0, DateTimeKind.Utc).AddSeconds(Convert.ToDouble(x["fecha"])).ToLocalTime();
                        d.Jobs.Add((string)x["job"]);
                        d.Lista.Filas.Add(new[] { (string)x["titulo"], fecha.ToString("dd-MM-yyyy HH:mm") + ((bool)x["video"] ? "  ·  con video" : "  ·  sin video") });
                    }
                    d.Lista.Elegir(d.Lista.Elegida);
                    d.Abrir.Enabled = d.Borrar.Enabled = d.Jobs.Count > 0;
                };
                await llenar();
                d.Borrar.Click += async (s, e) =>
                {
                    int i = d.Lista.Elegida;
                    if (i < 0 || MessageBox.Show(d, "¿Borrar \"" + d.Lista.Filas[i][0] + "\" y sus videos? No se puede deshacer.", "KaraSonic", MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes) return;
                    try
                    {
                        await Pedir("/borrar/" + d.Jobs[i], new { });
                        if (d.Jobs[i] == job) Soltar();
                        await llenar();
                    }
                    catch (Exception ex) { Fallo(ex); }
                };
                if (d.ShowDialog(this) != DialogResult.OK || d.Lista.Elegida < 0) return;
                var id = d.Jobs[d.Lista.Elegida];
                await Guardar();
                var info = await Pedir("/abrir/" + id, new { });
                job = id;
                if (IdDe(enlace.Text.Trim()) == preparado) enlace.Clear(); // un enlace en espera se conserva
                preparado = null; video = null; miniatura.Imagen = null; Acomodar();
                Cargar(info); tituloListo = titulo.Text; origenListo = origen.Text; Habilitar();
                Decir("Canción abierta.");
            }
        }
        catch (Exception ex) { Fallo(ex); }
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
