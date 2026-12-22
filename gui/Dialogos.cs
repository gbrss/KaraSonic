using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Drawing;
using System.Drawing.Drawing2D;
using System.Globalization;
using System.Runtime.InteropServices;
using System.Text;
using System.Text.RegularExpressions;
using System.Windows.Forms;

// Ventana secundaria con la misma barra de título oscura
class Dialogo : Form
{
    protected const int Alto = 34;
    readonly string nombre;
    public Dialogo(string titulo, int ancho, int alto)
    {
        nombre = titulo; Text = titulo; FormBorderStyle = FormBorderStyle.None; ShowInTaskbar = false;
        StartPosition = FormStartPosition.CenterParent; ClientSize = new Size(ancho, alto + Alto);
        BackColor = T.Fondo; ForeColor = T.Texto; Font = T.F(10); DoubleBuffered = true; KeyPreview = true;
        var x = new BotonVentana(2); x.SetBounds(ancho - 46, 0, 46, Alto); x.Click += (s, e) => Close(); Controls.Add(x);
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        using (var br = new SolidBrush(T.Titulo)) e.Graphics.FillRectangle(br, 0, 0, Width, Alto);
        TextRenderer.DrawText(e.Graphics, nombre, T.F(9.5f), new Rectangle(14, 0, Width - 70, Alto), T.Suave, TextFormatFlags.VerticalCenter);
        using (var p = new Pen(T.Campo)) e.Graphics.DrawRectangle(p, 0, 0, Width - 1, Height - 1);
    }
    protected override void WndProc(ref Message m)
    {
        base.WndProc(ref m);
        if (m.Msg != 0x84 || (int)m.Result != 1) return;
        long l = m.LParam.ToInt64();
        if (PointToClient(new Point((short)(l & 0xFFFF), (short)((l >> 16) & 0xFFFF))).Y < Alto) m.Result = (IntPtr)2;
    }
    protected override bool ProcessCmdKey(ref Message m, Keys k)
    {
        if (k == Keys.Escape) { Close(); return true; }
        return base.ProcessCmdKey(ref m, k);
    }
    protected Boton Agregar(string texto, int x, int y, int w, bool principal)
    {
        var b = new Boton(texto) { Principal = principal }; b.SetBounds(x, y + Alto, w, 40); Controls.Add(b); return b;
    }
}

// Lista propia: la de Windows trae una barra de desplazamiento clara
class Lista : Control
{
    public readonly List<string[]> Filas = new List<string[]>(); // título y detalle
    public int Elegida = -1;
    public List<bool> Marcas; // si existe, cada fila tiene casilla
    public event Action Cambio;
    int arriba;
    const int Fila = 52;
    public event Action Abrir;
    public Lista()
    {
        SetStyle(ControlStyles.UserPaint | ControlStyles.AllPaintingInWmPaint | ControlStyles.OptimizedDoubleBuffer | ControlStyles.Selectable, true);
    }
    int Caben { get { return Math.Max(1, Height / Fila); } }
    public void Mover(int pasos) { arriba = Math.Max(0, Math.Min(Filas.Count - Caben, arriba + pasos)); Invalidate(); }
    public void Elegir(int i)
    {
        Elegida = Filas.Count == 0 ? -1 : Math.Max(0, Math.Min(Filas.Count - 1, i));
        if (Elegida >= 0 && Elegida < arriba) arriba = Elegida;
        if (Elegida >= arriba + Caben) arriba = Elegida - Caben + 1;
        Mover(0);
    }
    public void Alternar(int i)
    {
        if (Marcas == null || i < 0 || i >= Marcas.Count) return;
        Marcas[i] = !Marcas[i]; Invalidate(); if (Cambio != null) Cambio();
    }
    protected override void OnMouseWheel(MouseEventArgs e) { Mover(-Math.Sign(e.Delta)); }
    protected override void OnMouseDown(MouseEventArgs e)
    {
        Focus();
        int i = arriba + e.Y / Fila;
        if (i < Filas.Count) { Elegir(i); Alternar(i); }
    }
    protected override void OnMouseDoubleClick(MouseEventArgs e) { if (arriba + e.Y / Fila == Elegida && Abrir != null) Abrir(); }
    protected override void OnPaint(PaintEventArgs e)
    {
        var g = e.Graphics; g.SmoothingMode = SmoothingMode.AntiAlias; g.Clear(T.Panel);
        for (int i = arriba; i < Filas.Count && i <= arriba + Caben; i++)
        {
            var r = new Rectangle(0, (i - arriba) * Fila, Width - 14, Fila - 4);
            if (i == Elegida)
                using (var p = T.Redondo(r, 10))
                using (var b = new LinearGradientBrush(r, T.Violeta, T.Rosa, 0f)) g.FillPath(b, p);
            const TextFormatFlags f = TextFormatFlags.EndEllipsis | TextFormatFlags.NoPrefix;
            int x = 12;
            if (Marcas != null)
            {
                var c = new Rectangle(12, r.Y + 15, 18, 18); x = 42;
                using (var b = new SolidBrush(Marcas[i] ? T.Texto : T.Campo)) g.FillRectangle(b, c);
                using (var l = new Pen(Color.White)) g.DrawRectangle(l, c);
                if (Marcas[i]) using (var l = new Pen(T.Titulo, 2.5f)) g.DrawLines(l, new[] { new Point(c.X + 4, c.Y + 9), new Point(c.X + 8, c.Y + 13), new Point(c.X + 14, c.Y + 5) });
            }
            TextRenderer.DrawText(g, Filas[i][0], T.F(10.5f, FontStyle.Bold), new Rectangle(x, r.Y + 5, r.Width - x - 8, 22), i == Elegida ? Color.White : T.Texto, f);
            TextRenderer.DrawText(g, Filas[i][1], T.F(8.5f), new Rectangle(x, r.Y + 27, r.Width - x - 8, 18), i == Elegida ? Color.White : T.Suave, f);
        }
        if (Filas.Count > Caben)
        {
            int alto = Math.Max(30, Height * Caben / Filas.Count), y = (Height - alto) * arriba / (Filas.Count - Caben);
            using (var b = new SolidBrush(T.Rosa)) g.FillRectangle(b, Width - 7, y, 5, alto);
        }
    }
}

class MisCanciones : Dialogo
{
    public readonly Lista Lista = new Lista();
    public readonly Boton Abrir, Borrar;
    public readonly List<string> Jobs = new List<string>();
    public MisCanciones() : base("Mis canciones", 560, 460)
    {
        Lista.SetBounds(16, Alto + 14, 528, 374); Controls.Add(Lista);
        Borrar = Agregar("Borrar", 16, 404, 120, false);
        Abrir = Agregar("Abrir canción", 374, 404, 170, true);
        Lista.Abrir += () => { if (Abrir.Enabled) DialogResult = DialogResult.OK; };
        Abrir.Click += (s, e) => { if (Lista.Elegida >= 0) DialogResult = DialogResult.OK; };
    }
    protected override bool ProcessCmdKey(ref Message m, Keys k)
    {
        if (k == Keys.Up || k == Keys.Down) { Lista.Elegir(Lista.Elegida + (k == Keys.Up ? -1 : 1)); return true; }
        if (k == Keys.Enter && Lista.Elegida >= 0) { DialogResult = DialogResult.OK; return true; }
        return base.ProcessCmdKey(ref m, k);
    }
}

// Cómo conectar el celular
class Telefono : Dialogo
{
    readonly string direcciones, clave;
    public Telefono(List<string> ips, string clave, string python) : base("Conectar el celular", 500, 372)
    {
        direcciones = ips.Count == 0 ? "No encontré una red. Conecta este PC al Wi-Fi." : string.Join("\n", ips.ToArray()); this.clave = clave;
        Agregar("Desactivar", 16, 318, 150, false).Click += (s, e) => DialogResult = DialogResult.Abort;
        var firewall = Agregar("Abrir firewall", 176, 318, 148, false);
        firewall.Click += (s, e) => { if (PermitirFirewall(python)) { firewall.Text = "Firewall listo"; firewall.Enabled = false; firewall.Invalidate(); } };
        Agregar("Listo", 334, 318, 150, true).Click += (s, e) => DialogResult = DialogResult.OK;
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
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var g = e.Graphics;
        TextRenderer.DrawText(g, "1. El celular y este PC deben estar en la misma red.\n2. Abre la app KaraSonic (o escribe la dirección en el navegador).\n3. Escribe la clave.", T.F(9.5f), new Point(14, Alto + 14), T.Texto);
        TextRenderer.DrawText(g, "Dirección", T.F(9, FontStyle.Bold), new Point(14, Alto + 80), T.Suave);
        TextRenderer.DrawText(g, direcciones, T.F(13, FontStyle.Bold), new Point(12, Alto + 100), T.Texto);
        TextRenderer.DrawText(g, "Clave", T.F(9, FontStyle.Bold), new Point(14, Alto + 158), T.Suave);
        TextRenderer.DrawText(g, clave.Substring(0, 3) + " " + clave.Substring(3), T.F(26, FontStyle.Bold), new Point(10, Alto + 174), T.Texto);
        TextRenderer.DrawText(g, "Si el celular no carga la página, pulsa Abrir firewall.\nÚsalo solo en tu casa, no en redes públicas.", T.F(9), new Point(14, Alto + 226), T.Suave);
    }
}

// Varios enlaces de una vez
class Enlaces : Dialogo
{
    public readonly TextBox Caja = new TextBox { Multiline = true, BorderStyle = BorderStyle.None, BackColor = T.Campo, ForeColor = T.Texto, Font = T.F(10), AcceptsReturn = true, WordWrap = false, MaxLength = 20000 };
    public Enlaces(string inicial) : base("Preparar varias canciones", 560, 330)
    {
        Caja.SetBounds(16, Alto + 44, 510, 220); Caja.Text = inicial; Controls.Add(Caja);
        var barra = new Desplazador(Caja); barra.SetBounds(530, Alto + 44, 14, 220); Controls.Add(barra);
        Agregar("Continuar", 374, 278, 170, true).Click += (s, e) => { if (Caja.Text.Trim() != "") DialogResult = DialogResult.OK; };
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        TextRenderer.DrawText(e.Graphics, "Pega enlaces de videos o de listas de reproducción, uno por línea.", T.F(9.5f), new Point(14, Alto + 14), T.Suave);
    }
}

// Marcar qué canciones se preparan
class Elegir : Dialogo
{
    public readonly Lista Lista = new Lista { Marcas = new List<bool>() };
    readonly Boton preparar, todas;
    public Elegir(IEnumerable<string> titulos) : base("Elige las canciones", 560, 460)
    {
        foreach (var t in titulos) { Lista.Filas.Add(new[] { t, "Canción " + (Lista.Filas.Count + 1) }); Lista.Marcas.Add(true); }
        Lista.SetBounds(16, Alto + 14, 528, 374); Controls.Add(Lista);
        todas = Agregar("Ninguna", 16, 404, 120, false);
        preparar = Agregar("", 324, 404, 220, true);
        todas.Click += (s, e) => { bool v = Lista.Marcas.Contains(false); for (int i = 0; i < Lista.Marcas.Count; i++) Lista.Marcas[i] = v; Lista.Invalidate(); Contar(); };
        preparar.Click += (s, e) => DialogResult = DialogResult.OK;
        Lista.Cambio += Contar; Contar();
    }
    void Contar()
    {
        int n = Lista.Marcas.FindAll(m => m).Count;
        preparar.Text = n == 1 ? "Preparar 1 canción" : "Preparar " + n + " canciones"; preparar.Enabled = n > 0; preparar.Invalidate();
        todas.Text = Lista.Marcas.Contains(false) ? "Todas" : "Ninguna"; todas.Invalidate();
    }
    protected override bool ProcessCmdKey(ref Message m, Keys k)
    {
        if (k == Keys.Up || k == Keys.Down) { Lista.Elegir(Lista.Elegida + (k == Keys.Up ? -1 : 1)); return true; }
        if (k == Keys.Space) { Lista.Alternar(Lista.Elegida); return true; }
        return base.ProcessCmdKey(ref m, k);
    }
}

// Enlace de un video que además viene con lista
class VideoOLista : Dialogo
{
    public bool Lista;
    public VideoOLista() : base("Ese enlace trae una lista", 460, 120)
    {
        Agregar("Solo este video", 16, 62, 200, true).Click += (s, e) => DialogResult = DialogResult.OK;
        Agregar("Elegir de la lista", 244, 62, 200, false).Click += (s, e) => { Lista = true; DialogResult = DialogResult.OK; };
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        TextRenderer.DrawText(e.Graphics, "¿Qué quieres preparar?", T.F(11), new Point(14, Alto + 22), T.Texto);
    }
}

// Elegir de dónde sale la letra, o pegar una propia
class FuenteLetra : Dialogo
{
    public string Fuente, Texto = "";
    static readonly string[] Claves = { "canal", "lrclib", "whisper", "auto" },
        Nombres = { "Subtítulos del canal", "LRCLIB", "Transcripción (Whisper)", "Automáticos de YouTube" };
    readonly TextBox caja = new TextBox { Multiline = true, BorderStyle = BorderStyle.None, BackColor = T.Campo, ForeColor = T.Texto, Font = T.F(10), AcceptsReturn = true, MaxLength = 20000 };
    public FuenteLetra(string actual) : base("Fuente de la letra", 560, 470)
    {
        for (int i = 0; i < Claves.Length; i++)
        {
            var clave = Claves[i];
            Agregar(Nombres[i], 16 + i % 2 * 268, 14 + i / 2 * 48, 260, clave == actual).Click += (s, e) => { Fuente = clave; DialogResult = DialogResult.OK; };
        }
        caja.SetBounds(16, Alto + 144, 510, 264); Controls.Add(caja);
        var barra = new Desplazador(caja); barra.SetBounds(530, Alto + 144, 14, 264); Controls.Add(barra);
        Agregar("Usar mi letra", 374, 420, 170, true).Click += (s, e) =>
        {
            if (caja.Text.Trim() == "") { caja.Focus(); return; }
            Fuente = "propia"; Texto = caja.Text; DialogResult = DialogResult.OK;
        };
        Agregar("La última que pegué", 16, 420, 200, actual == "propia").Click += (s, e) => { Fuente = "propia"; DialogResult = DialogResult.OK; };
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        TextRenderer.DrawText(e.Graphics, "O pega aquí tu letra, una línea por verso. Los tiempos se calculan solos.", T.F(9.5f), new Point(14, Alto + 118), T.Suave);
    }
}

// Reproduce el WAV con las funciones de Windows, que permiten saber por dónde va
class Reproductor : IDisposable
{
    [DllImport("winmm.dll", CharSet = CharSet.Unicode)] static extern int mciSendString(string orden, StringBuilder respuesta, int largo, IntPtr aviso);
    bool abierto;
    static int Orden(string o, StringBuilder r = null) { return mciSendString(o, r, r == null ? 0 : r.Capacity, IntPtr.Zero); }
    public Reproductor(string ruta)
    {
        Orden("close karasonic");
        if (Orden("open \"" + ruta + "\" type waveaudio alias karasonic") != 0) throw new Exception("No pude reproducir el audio de la canción.");
        abierto = true; Orden("set karasonic time format milliseconds");
    }
    public double Posicion
    {
        get { var r = new StringBuilder(32); Orden("status karasonic position", r); double ms; return double.TryParse(r.ToString(), out ms) ? ms / 1000 : 0; }
    }
    public void Tocar(double desde) { Orden("play karasonic from " + (int)(Math.Max(0, desde) * 1000)); }
    public void Pausar() { Orden("pause karasonic"); }
    public void Dispose() { if (abierto) Orden("close karasonic"); abierto = false; }
}

// Escucha la canción y agrega, donde suena, una frase que falta
class AnadirLinea : Dialogo
{
    readonly Reproductor audio;
    readonly Timer reloj = new Timer { Interval = 100 };
    readonly TextBox caja = new TextBox { BorderStyle = BorderStyle.None, BackColor = T.Campo, ForeColor = T.Texto, Font = T.F(13), Enabled = false, MaxLength = 200 };
    readonly Boton marcar, seguir;
    readonly double inicio;
    double marcada = -1;
    bool sonando = true;
    public string Letra;
    public int Agregadas;
    public AnadirLinea(string lrc, double desde, Reproductor reproductor) : base("Añadir una frase", 640, 330)
    {
        audio = reproductor; Letra = lrc; inicio = desde;
        Agregar("« 5 s", 16, 214, 90, false).Click += (s, e) => Saltar(-5);
        seguir = Agregar("Pausa", 114, 214, 120, false);
        seguir.Click += (s, e) => { if (sonando) Pausar(); else Sonar(audio.Posicion); };
        Agregar("5 s »", 242, 214, 90, false).Click += (s, e) => Saltar(5);
        marcar = Agregar("Empieza aquí (espacio)", 372, 214, 252, true);
        marcar.Click += (s, e) => Marcar();
        caja.SetBounds(28, Alto + 171, 584, 26); Controls.Add(caja);
        Agregar("Listo", 454, 272, 170, false).Click += (s, e) => Close();
        reloj.Tick += (s, e) => Invalidate();
        Shown += (s, e) => { Sonar(inicio); reloj.Start(); };
        FormClosed += (s, e) => { reloj.Dispose(); audio.Dispose(); };
    }
    void Sonar(double t) { audio.Tocar(t); sonando = true; seguir.Text = "Pausa"; seguir.Invalidate(); }
    void Pausar() { audio.Pausar(); sonando = false; seguir.Text = "Seguir"; seguir.Invalidate(); }
    void Saltar(double s) { double t = Math.Max(0, audio.Posicion + s); Sonar(t); if (!sonando) Pausar(); }
    void Marcar()
    {
        marcada = Math.Max(0, audio.Posicion - 0.3); // descuenta lo que se tarda en reaccionar
        Pausar(); caja.Enabled = true; caja.Focus(); Invalidate();
    }
    static double Tiempo(Match m) { return int.Parse(m.Groups[1].Value) * 60 + double.Parse(m.Groups[2].Value, CultureInfo.InvariantCulture); }
    static readonly Regex Linea = new Regex(@"^\s*\[(\d+):(\d+(?:\.\d+)?)\][ \t]*(.*)$");
    void Insertar()
    {
        var texto = caja.Text.Trim();
        if (texto == "" || marcada < 0) return;
        var filas = new List<string>(Letra.Replace("\r", "").Split(new[] { '\n' }));
        int i = filas.FindIndex(f => { var m = Linea.Match(f); return m.Success && Tiempo(m) > marcada; });
        int cs = (int)Math.Round(marcada * 100);
        filas.Insert(i < 0 ? filas.Count : i, string.Format(CultureInfo.InvariantCulture, "[{0:00}:{1:00.00}] {2}", cs / 6000, cs % 6000 / 100.0, texto));
        Letra = string.Join("\r\n", filas.ToArray()); Agregadas++;
        caja.Clear(); caja.Enabled = false; var t = marcada; marcada = -1; Sonar(t);
    }
    protected override bool ProcessCmdKey(ref Message m, Keys k)
    {
        if (caja.Enabled)
        {
            if (k == Keys.Enter) { Insertar(); return true; }
            if (k == Keys.Escape) { caja.Clear(); caja.Enabled = false; marcada = -1; Sonar(audio.Posicion); Invalidate(); return true; }
            return false; // el espacio y las demás teclas escriben
        }
        if (k == Keys.Space) { Marcar(); return true; }
        return base.ProcessCmdKey(ref m, k);
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var g = e.Graphics;
        const TextFormatFlags f = TextFormatFlags.HorizontalCenter | TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix;
        double p = audio.Posicion;
        string antes = "", despues = "";
        foreach (var fila in Letra.Split(new[] { '\n' }))
        {
            var m = Linea.Match(fila.TrimEnd('\r'));
            if (!m.Success || m.Groups[3].Value == "") continue;
            if (Tiempo(m) <= p) antes = m.Groups[3].Value; else { despues = m.Groups[3].Value; break; }
        }
        TextRenderer.DrawText(g, "Cuando empiece la frase que falta, pulsa espacio, escríbela y pulsa Enter.", T.F(9.5f), new Rectangle(16, Alto + 12, 608, 22), T.Suave, f);
        TextRenderer.DrawText(g, string.Format("{0}:{1:00}", (int)p / 60, (int)p % 60), T.F(11, FontStyle.Bold), new Rectangle(16, Alto + 38, 608, 24), T.Texto, f);
        TextRenderer.DrawText(g, antes, T.F(13, FontStyle.Bold), new Rectangle(16, Alto + 68, 608, 46), T.Texto, f);
        TextRenderer.DrawText(g, despues, T.F(10.5f), new Rectangle(16, Alto + 116, 608, 30), T.Suave, f);
        using (var path = T.Redondo(new Rectangle(16, Alto + 162, 608, 42), 10))
        using (var b = new SolidBrush(T.Campo)) g.FillPath(b, path);
        if (!caja.Enabled) TextRenderer.DrawText(g, Agregadas == 0 ? "" : "Frases añadidas: " + Agregadas, T.F(9.5f), new Point(16, Alto + 282), T.Suave);
    }
}

// Marca el inicio de cada línea con la barra espaciadora mientras suena la canción
class Sincronizar : Dialogo
{
    readonly List<string> lineas = new List<string>();
    readonly List<double> previos = new List<double>(), marcas = new List<double>();
    readonly Reproductor audio;
    readonly Timer reloj = new Timer { Interval = 100 };
    public string Resultado;
    public Sincronizar(string lrc, Reproductor reproductor) : base("Sincronizar la letra a mano", 640, 360)
    {
        audio = reproductor;
        foreach (Match m in Regex.Matches(lrc, @"^\s*\[(\d+):(\d+(?:\.\d+)?)\][ \t]*([^\r\n]*)", RegexOptions.Multiline))
            if (m.Groups[3].Value.Trim() != "")
            {
                previos.Add(int.Parse(m.Groups[1].Value) * 60 + double.Parse(m.Groups[2].Value, CultureInfo.InvariantCulture));
                lineas.Add(m.Groups[3].Value.Trim());
            }
        Agregar("Marcar (espacio)", 16, 304, 200, true).Click += (s, e) => Marcar();
        Agregar("Deshacer (retroceso)", 226, 304, 190, false).Click += (s, e) => Deshacer();
        Agregar("Guardar (Enter)", 454, 304, 170, false).Click += (s, e) => Guardar();
        reloj.Tick += (s, e) => Invalidate();
        Shown += (s, e) => { audio.Tocar(0); reloj.Start(); };
        FormClosed += (s, e) => { reloj.Stop(); audio.Dispose(); };
    }
    public int Lineas { get { return lineas.Count; } }
    void Marcar() { if (marcas.Count < lineas.Count) { marcas.Add(Math.Max(0, audio.Posicion - 0.1)); Invalidate(); } }
    void Deshacer()
    {
        if (marcas.Count == 0) { audio.Tocar(0); return; }
        var t = marcas[marcas.Count - 1]; marcas.RemoveAt(marcas.Count - 1);
        audio.Tocar(t - 3); Invalidate(); // vuelve un poco para marcarla de nuevo
    }
    void Guardar()
    {
        if (marcas.Count > 0)
        {
            var s = new StringBuilder();
            // Las líneas sin marcar conservan su distancia respecto de la última marcada
            double corrido = marcas[marcas.Count - 1] - previos[marcas.Count - 1];
            for (int i = 0; i < lineas.Count; i++)
            {
                double t = i < marcas.Count ? marcas[i] : Math.Max(marcas[marcas.Count - 1], previos[i] + corrido);
                int cs = (int)Math.Round(t * 100);
                s.Append(string.Format(CultureInfo.InvariantCulture, "[{0:00}:{1:00.00}] {2}\r\n", cs / 6000, cs % 6000 / 100.0, lineas[i]));
            }
            Resultado = s.ToString().TrimEnd(); DialogResult = DialogResult.OK;
        }
        else Close();
    }
    protected override bool ProcessCmdKey(ref Message m, Keys k)
    {
        if (k == Keys.Space) { Marcar(); return true; }
        if (k == Keys.Back) { Deshacer(); return true; }
        if (k == Keys.Enter) { Guardar(); return true; }
        return base.ProcessCmdKey(ref m, k);
    }
    protected override void OnPaint(PaintEventArgs e)
    {
        base.OnPaint(e);
        var g = e.Graphics;
        const TextFormatFlags f = TextFormatFlags.HorizontalCenter | TextFormatFlags.WordBreak | TextFormatFlags.NoPrefix;
        double p = audio.Posicion;
        TextRenderer.DrawText(g, "Pulsa espacio justo cuando empiece a cantarse la línea destacada.", T.F(9.5f), new Rectangle(16, Alto + 14, 608, 22), T.Suave, f);
        TextRenderer.DrawText(g, string.Format("{0}:{1:00}   ·   línea {2} de {3}", (int)p / 60, (int)p % 60, Math.Min(marcas.Count + 1, lineas.Count), lineas.Count), T.F(9.5f), new Rectangle(16, Alto + 40, 608, 22), T.Suave, f);
        int i = marcas.Count;
        if (i > 0) TextRenderer.DrawText(g, lineas[i - 1], T.F(11), new Rectangle(16, Alto + 78, 608, 44), T.Suave, f);
        TextRenderer.DrawText(g, i < lineas.Count ? lineas[i] : "Todas marcadas. Pulsa Enter para guardar.", T.F(19, FontStyle.Bold), new Rectangle(16, Alto + 130, 608, 90), T.Texto, f);
        if (i + 1 < lineas.Count) TextRenderer.DrawText(g, lineas[i + 1], T.F(12), new Rectangle(16, Alto + 236, 608, 48), T.Suave, f);
    }
}
