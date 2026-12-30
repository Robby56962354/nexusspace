using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Net.Http;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

namespace NexusSpace
{
    /// <summary>
    /// Fenster mit WebView2. Die App selbst ist web\NexusSpace.html und läuft unter der
    /// virtuellen Adresse https://nexusspace.app/ (nur lokal, nichts wird aus dem Internet geladen).
    /// Die Seite spricht über window.chrome.webview.postMessage("befehl\n…") mit diesem Fenster.
    /// </summary>
    internal sealed class MainForm : Form
    {
        private const string Host = "nexusspace.app";
        private const string Origin = "https://nexusspace.app/";
        private static readonly Color Ink = Color.FromArgb(6, 6, 8);

        private readonly string appDir = AppDomain.CurrentDomain.BaseDirectory;
        private readonly WebView2 wv = new WebView2();
        private string root, dataDir, attDir, exportDir;
        private DateTime lastBackup = DateTime.MinValue;

        // Ollama-Brücke: keine Weiterleitungen, kein Proxy
        private static readonly HttpClient Http = new HttpClient(new HttpClientHandler { AllowAutoRedirect = false, UseProxy = false })
        {
            Timeout = TimeSpan.FromSeconds(300)
        };

        // Nur diese Dateitypen werden direkt geöffnet (Bilder, PDF, Text, Office ohne Makros).
        // Alles andere wird nur im Explorer markiert.
        private static readonly HashSet<string> Allowed = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
        {
            ".png", ".jpg", ".jpeg", ".gif", ".webp", ".bmp", ".heic", ".heif", ".tif", ".tiff", ".pdf", ".txt", ".md",
            ".csv", ".rtf", ".docx", ".xlsx", ".pptx", ".odt", ".ods", ".odp", ".eml", ".mp3", ".m4a", ".wav", ".ogg",
            ".mp4", ".mov", ".webm"
        };

        public MainForm(string dataRoot)
        {
            SetRoot(dataRoot);
            Text = "NexusSpace";
            BackColor = Ink;
            try { Icon = new Icon(Path.Combine(appDir, "nexusspace.ico")); } catch { }
            StartPosition = FormStartPosition.Manual;
            AutoScaleMode = AutoScaleMode.None;   // die Skalierung übernimmt WebView2
            MinimumSize = new Size(480, 480);
            wv.Dock = DockStyle.Fill;
            wv.DefaultBackgroundColor = Ink;
            Controls.Add(wv);
            SetFull(false);   // Start als Fenster mit Titelleiste; Vollbild per F11 oder Einstellung
            Load += async (s, e) => await InitAsync();
            Updater.CleanUp();
        }

        private void SetRoot(string r)
        {
            root = r;
            dataDir = Storage.DataDir(r);
            attDir = Storage.AttDir(r);
            exportDir = Storage.ExportDir(r);
        }

        // ---------- Fenster ----------
        [DllImport("dwmapi.dll")]
        private static extern int DwmSetWindowAttribute(IntPtr hwnd, int attr, ref int val, int size);

        protected override void OnHandleCreated(EventArgs e)
        {
            base.OnHandleCreated(e);
            try
            {
                // dunkle Titelleiste, schwarzer Rahmen
                int on = 1;
                DwmSetWindowAttribute(Handle, 20, ref on, 4);
                DwmSetWindowAttribute(Handle, 19, ref on, 4);
                int border = 0x262220, caption = 0x080606, text = 0xF6F2F2; // Farben als 0x00BBGGRR
                DwmSetWindowAttribute(Handle, 34, ref border, 4);
                DwmSetWindowAttribute(Handle, 35, ref caption, 4);
                DwmSetWindowAttribute(Handle, 36, ref text, 4);
            }
            catch { }
        }

        private Rectangle lastBounds;
        private bool lastMax = true, placed;

        private bool IsFull { get { return FormBorderStyle == FormBorderStyle.None; } }

        private void SetFull(bool on)
        {
            if (placed && on == IsFull) { Post("full\n" + (on ? "1" : "0")); return; }
            // Start: Monitor mit dem Mauszeiger. Später: der Monitor, auf dem das Fenster liegt.
            Screen scr = placed ? Screen.FromHandle(Handle) : Screen.FromPoint(Cursor.Position);
            if (on)
            {
                lastMax = WindowState != FormWindowState.Normal;
                lastBounds = lastMax ? RestoreBounds : Bounds;
                WindowState = FormWindowState.Normal;
                FormBorderStyle = FormBorderStyle.None;
                Bounds = scr.Bounds;
            }
            else
            {
                // zurück zur vorigen Größe; beim ersten Mal 80 % des Monitors, mittig, egal ob quer oder hochkant
                Rectangle a = scr.WorkingArea;
                FormBorderStyle = FormBorderStyle.Sizable;
                bool ok = lastBounds.Width >= MinimumSize.Width && a.IntersectsWith(lastBounds);
                Bounds = ok ? lastBounds : new Rectangle(a.X + a.Width / 10, a.Y + a.Height / 10, a.Width * 8 / 10, a.Height * 8 / 10);
                WindowState = lastMax ? FormWindowState.Maximized : FormWindowState.Normal;
            }
            placed = true;
            Post("full\n" + (on ? "1" : "0"));
        }

        // ---------- Schließen: erst die Seite speichern lassen ----------
        private bool closing;
        private bool switching;   // Ordner mit eigenen Notizen gewählt, die App hat sie noch nicht geladen

        protected override void OnFormClosing(FormClosingEventArgs e)
        {
            // Beim Herunterfahren nicht aufhalten; antwortet die Seite nicht, nach 2 Sekunden trotzdem schließen
            if (!closing && e.CloseReason == CloseReason.UserClosing && wv.CoreWebView2 != null)
            {
                closing = true;
                e.Cancel = true;
                Post("flush");
                var t = new Timer { Interval = 2000 };
                t.Tick += (s, a) => { t.Dispose(); if (!IsDisposed) Close(); };
                t.Start();
            }
            base.OnFormClosing(e);
        }

        private const int WM_DISPLAYCHANGE = 0x007E, WM_DPICHANGED = 0x02E0;

        [StructLayout(LayoutKind.Sequential)]
        private struct RECT { public int Left, Top, Right, Bottom; }

        /// <summary>Monitor gedreht, umgesteckt oder andere Auflösung/Skalierung: Fenster neu einpassen.</summary>
        protected override void WndProc(ref Message m)
        {
            if (m.Msg == WM_DPICHANGED && FormBorderStyle != FormBorderStyle.None && WindowState == FormWindowState.Normal)
            {
                var r = (RECT)Marshal.PtrToStructure(m.LParam, typeof(RECT)); // von Windows vorgeschlagene Größe
                Bounds = Rectangle.FromLTRB(r.Left, r.Top, r.Right, r.Bottom);
                m.Result = IntPtr.Zero;
                return;
            }
            base.WndProc(ref m);
            if ((m.Msg == WM_DISPLAYCHANGE || m.Msg == WM_DPICHANGED) && IsHandleCreated && !IsDisposed)
                BeginInvoke(new Action(Refit));
        }

        private void Refit()
        {
            if (IsDisposed || WindowState == FormWindowState.Minimized) return;
            Screen scr = Screen.FromHandle(Handle);
            if (FormBorderStyle == FormBorderStyle.None)
            {
                if (Bounds != scr.Bounds) Bounds = scr.Bounds;
            }
            else if (WindowState == FormWindowState.Normal && !Screen.AllScreens.Any(x => x.WorkingArea.IntersectsWith(Bounds)))
            {
                Rectangle a = scr.WorkingArea;  // Fenster lag auf einem Monitor, den es nicht mehr gibt
                Bounds = new Rectangle(a.X + a.Width / 10, a.Y + a.Height / 10, a.Width * 8 / 10, a.Height * 8 / 10);
            }
        }

        private void Post(string s)
        {
            try { wv.CoreWebView2?.PostWebMessageAsString(s); } catch { }
        }

        private static bool Ours(string uri) => uri != null && uri.StartsWith(Origin, StringComparison.OrdinalIgnoreCase);

        private static bool Local(string uri) =>
            uri != null && (uri.StartsWith("blob:" + Origin.TrimEnd('/')) || uri.StartsWith("data:") || uri == "about:blank");

        internal static string JsString(string s)
        {
            var sb = new StringBuilder("\"");
            foreach (char c in s)
            {
                if (c == '"' || c == '\\') sb.Append('\\').Append(c);
                else if (c < 0x20 || c == '\u2028' || c == '\u2029') sb.AppendFormat("\\u{0:x4}", (int)c);
                else sb.Append(c);
            }
            return sb.Append('"').ToString();
        }

        private async Task InitAsync()
        {
            try
            {
                string userData = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "NexusSpace", "WebView2");
                var env = await CoreWebView2Environment.CreateAsync(null, userData);
                await wv.EnsureCoreWebView2Async(env);
                CoreWebView2 c = wv.CoreWebView2;
                c.SetVirtualHostNameToFolderMapping(Host, Path.Combine(appDir, "web"), CoreWebView2HostResourceAccessKind.DenyCors);
                c.Settings.AreDefaultContextMenusEnabled = false;
                c.Settings.AreDevToolsEnabled = false;
                c.Settings.IsStatusBarEnabled = false;
                c.Settings.IsZoomControlEnabled = false;
                c.Settings.IsPinchZoomEnabled = false;
                c.Settings.IsSwipeNavigationEnabled = false;
                c.Settings.AreBrowserAcceleratorKeysEnabled = false;
                c.Settings.IsPasswordAutosaveEnabled = false;
                c.Settings.IsGeneralAutofillEnabled = false;
                await c.AddScriptToExecuteOnDocumentCreatedAsync("window.NEXUS_WIN={data:" + JsString(root) + ",update:" + JsString(Updater.Kind) + "};");

                c.WebMessageReceived += OnMessage;
                // Nur für die eigene Seite: Kamera („Foto aufnehmen“) und Zwischenablage lesen („Einfügen“ im Menü).
                // Mehrere Downloads: sonst klappt pro Start nur ein Export (jeder fragt trotzdem nach dem Speicherort).
                // Mikrofon, alle anderen Rechte und fremde Seiten bleiben gesperrt.
                c.PermissionRequested += (s, e) =>
                {
                    bool ok = Ours(e.Uri) && (e.PermissionKind == CoreWebView2PermissionKind.Camera ||
                                              e.PermissionKind == CoreWebView2PermissionKind.ClipboardRead ||
                                              e.PermissionKind == CoreWebView2PermissionKind.MultipleAutomaticDownloads);
                    e.State = ok ? CoreWebView2PermissionState.Allow : CoreWebView2PermissionState.Deny;
                };
                c.NavigationStarting += (s, e) => { if (!Ours(e.Uri) && !Local(e.Uri)) { e.Cancel = true; External(e.Uri); } };
                c.FrameNavigationStarting += (s, e) => { if (!Ours(e.Uri) && !Local(e.Uri)) e.Cancel = true; };
                c.NewWindowRequested += (s, e) => { e.Handled = true; External(e.Uri); };
                c.WindowCloseRequested += (s, e) => Close();
                c.DownloadStarting += OnDownload;
                // Frühere Versionen haben die Ablehnung im Profil gespeichert: überschreiben
                try { await c.Profile.SetPermissionStateAsync(CoreWebView2PermissionKind.MultipleAutomaticDownloads, Origin, CoreWebView2PermissionState.Allow); } catch { }
                c.Navigate(Origin + (Lang.De ? "NexusSpace.de.html" : "NexusSpace.html"));
            }
            catch (Exception ex)
            {
                MessageBox.Show(Lang.T("NexusSpace needs the Microsoft Edge WebView2 Runtime (preinstalled on Windows 11).\n\n", "NexusSpace benötigt die Microsoft Edge WebView2-Runtime (bei Windows 11 vorinstalliert).\n\n") + ex.Message,
                    "NexusSpace", MessageBoxButtons.OK, MessageBoxIcon.Warning);
                Close();
            }
        }

        /// <summary>Links aus Notizen im normalen Browser öffnen (nur http, https, mailto).</summary>
        private static void External(string uri)
        {
            try
            {
                if (Uri.TryCreate(uri, UriKind.Absolute, out Uri u) && (u.Scheme == "https" || u.Scheme == "http" || u.Scheme == "mailto"))
                    Process.Start(new ProcessStartInfo(u.AbsoluteUri) { UseShellExecute = true });
            }
            catch { }
        }

        // ---------- Nachrichten von der Seite ----------
        private void OnMessage(object sender, CoreWebView2WebMessageReceivedEventArgs e)
        {
            if (!Ours(e.Source)) return;
            string msg;
            try { msg = e.TryGetWebMessageAsString(); } catch { return; }
            if (msg == null) return;
            int i = msg.IndexOf('\n');
            string cmd = i >= 0 ? msg.Substring(0, i) : msg;
            string arg = i >= 0 ? msg.Substring(i + 1) : string.Empty;
            switch (cmd)
            {
                case "quit": closing = true; Close(); break;
                case "min": WindowState = FormWindowState.Minimized; break;
                case "full": SetFull(arg == "1"); break;
                case "isfull": Post("full\n" + (FormBorderStyle == FormBorderStyle.None ? "1" : "0")); break;
                case "save": Save(arg); break;
                case "load": switching = false; Post(LoadMessage()); break;
                case "keep": Post(KeepCopy(arg)); break;
                case "http": _ = HttpAsync(arg); break;
                case "att": SaveAtt(arg); break;
                case "openatt": OpenAtt(arg); break;
                case "delatt": DelAtt(arg); break;
                case "folder": OpenFolder(); break;
                case "lang": Lang.Set(arg.Trim()); break;
                case "movedir": MoveDir(); break;
                case "purgebackups": PurgeBackups(); break;
                case "legacycheck": LegacyCheck(); break;
                case "update": _ = UpdateAsync(arg.Trim()); break;
            }
        }

        /// <summary>Updates: suchen, laden, auf Wunsch installieren. Vor "restart" hat die Seite schon gespeichert.</summary>
        private async Task UpdateAsync(string what)
        {
            if (what == "news") { External(Updater.NewsUrl); return; }
            if (what != "restart")
            {
                string answer = await Updater.Run(what);
                if (answer != null && !IsDisposed) Post("update\n" + answer);
                return;
            }
            try
            {
                if (File.Exists(DataFile))
                {
                    Directory.CreateDirectory(BackupDir);
                    File.Copy(DataFile, Path.Combine(BackupDir, "nexusspace-" + DateTime.Now.ToString("yyyy-MM-dd_HH-mm") + ".json"), true);
                }
                Updater.StartSetup();
            }
            catch (Exception ex)
            {
                Post("update\n{\"state\":\"failed\",\"msg\":" + JsString(ex.Message) + "}");
                return;
            }
            closing = true;
            Close();
        }

        private void OpenFolder()
        {
            try { Directory.CreateDirectory(dataDir); Process.Start("explorer.exe", "\"" + dataDir + "\""); } catch { }
        }

        /// <summary>Speicherort ändern: Daten in den neuen Ordner kopieren, ab dann dort speichern.</summary>
        private void MoveDir()
        {
            string target = Storage.PickFolder(this, root);
            if (target == null || Storage.SamePath(target, root)) return;
            try
            {
                if (Storage.HasData(target) && MessageBox.Show(this,
                        Lang.T("The chosen folder already contains NexusSpace notes. They would be used from now on, and your current notes would not be copied there.\n\nSwitch anyway?", "Im gewählten Ordner liegen schon NexusSpace-Notizen. Diese würden ab jetzt verwendet und deine aktuellen Notizen nicht dorthin kopiert.\n\nTrotzdem wechseln?"),
                        "NexusSpace", MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes)
                    return;
                bool copy = !Storage.HasData(target);
                if (copy) Storage.CopyData(root, target);
                Storage.Remember(target);
                switching = !copy;   // vor dem Laden nichts in den neuen Ordner schreiben
                SetRoot(target);
                Post("windata\n" + root);
                if (copy) Post("toast\n" + Lang.T("Storage location changed. The old folder stays until you delete it yourself.", "Speicherort geändert. Der alte Ordner bleibt erhalten, bis du ihn selbst löschst."));
                else { Post("toast\n" + Lang.T("Storage location changed.", "Speicherort geändert.")); Post("switch\n"); }
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, Lang.T("The storage location could not be changed:\n", "Der Speicherort konnte nicht geändert werden:\n") + ex.Message, "NexusSpace",
                    MessageBoxButtons.OK, MessageBoxIcon.Warning);
            }
        }

        // ---------- Ollama (nur auf diesem Gerät) ----------
        private static bool IsLoopback(Uri u) =>
            u.IsLoopback || u.Host == "127.0.0.1" || u.Host.Equals("localhost", StringComparison.OrdinalIgnoreCase) || u.Host == "[::1]";

        private async Task HttpAsync(string arg)
        {
            string[] p = arg.Split(new[] { '\n' }, 4);
            string id = p[0];
            int status = 0;
            string body;
            try
            {
                string method = p.Length > 1 ? p[1] : "GET";
                var uri = new Uri(p.Length > 2 ? p[2] : string.Empty);
                if (uri.Scheme != "http" && uri.Scheme != "https") throw new Exception(Lang.T("Only http/https allowed", "Nur http/https erlaubt"));
                // Datenschutz: Notizen dürfen nur an Ollama auf diesem Rechner gehen
                if (!IsLoopback(uri) || uri.Port != 11434 || !uri.AbsolutePath.StartsWith("/api/", StringComparison.Ordinal) || uri.AbsolutePath.Contains(".."))
                    throw new Exception(Lang.T("Only Ollama on this device is allowed (127.0.0.1:11434/api/…)", "Nur Ollama auf diesem Gerät erlaubt (127.0.0.1:11434/api/…)"));
                if (uri.Host.Equals("localhost", StringComparison.OrdinalIgnoreCase)) uri = new UriBuilder(uri) { Host = "127.0.0.1" }.Uri;
                var req = new HttpRequestMessage(method == "POST" ? HttpMethod.Post : HttpMethod.Get, uri);
                if (method == "POST") req.Content = new StringContent(p.Length > 3 ? p[3] : string.Empty, Encoding.UTF8, "application/json");
                using (HttpResponseMessage resp = await Http.SendAsync(req))
                {
                    status = (int)resp.StatusCode;
                    body = await resp.Content.ReadAsStringAsync();
                }
            }
            catch (Exception ex)
            {
                status = 0;
                body = ex.InnerException?.Message ?? ex.Message;
            }
            Post("http\n" + id + "\n" + status + "\n" + body);
        }

        // ---------- Anhänge ----------
        /// <summary>Name auf 150 Zeichen kürzen, die Endung bleibt; Zeichen aus zwei Teilen (Emoji) werden nicht zerschnitten.</summary>
        private static string ShortName(string n)
        {
            if (n.Length <= 150) return n;
            string ext = System.Text.RegularExpressions.Regex.Match(n, @"\.[A-Za-z0-9]{1,15}\z").Value;
            int len = 150 - ext.Length;
            if (char.IsHighSurrogate(n[len - 1])) len--;
            return n.Substring(0, len) + ext;
        }

        /// <summary>Pfad eines gespeicherten Anhangs. Bis 1.7.0 wurden Namen nach 150 Zeichen abgeschnitten, auch in der Endung.</summary>
        private string FindAtt(string id, string name)
        {
            string path = AttPath(id, name);
            if (path == null || File.Exists(path)) return path;
            string old = AttPath(id, name, true);
            return old != null && File.Exists(old) ? old : path;
        }

        private string AttPath(string id, string name, bool old = false)
        {
            // gleiche Regel wie die Prüfung in der App: [A-Za-z0-9_-]{1,64}
            if (string.IsNullOrEmpty(id) || id.Length > 64 || !id.All(c => (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-')) return null;
            string n = name ?? "datei";
            foreach (char bad in Path.GetInvalidFileNameChars()) n = n.Replace(bad, '_');
            n = n.Trim().Trim('.');
            if (n.Length == 0) n = "datei";
            n = old && n.Length > 150 ? n.Substring(0, 150) : ShortName(n);
            string full = Path.GetFullPath(Path.Combine(attDir, id + "_" + n));
            return full.StartsWith(Path.GetFullPath(attDir), StringComparison.OrdinalIgnoreCase) ? full : null;
        }

        private void SaveAtt(string arg)
        {
            try
            {
                string[] p = arg.Split(new[] { '\n' }, 3);
                string path = p.Length == 3 ? AttPath(p[0], p[1]) : null;
                if (path == null) return;
                Directory.CreateDirectory(attDir);
                File.WriteAllBytes(path, Convert.FromBase64String(p[2]));
            }
            catch { }
        }

        private void OpenAtt(string arg)
        {
            try
            {
                string[] p = arg.Split(new[] { '\n' }, 2);
                string path = p.Length == 2 ? FindAtt(p[0], p[1]) : null;
                if (path == null || !File.Exists(path)) return;
                // Endung am tatsächlich gespeicherten Pfad prüfen
                if (Allowed.Contains(Path.GetExtension(path)))
                    Process.Start(new ProcessStartInfo(path) { UseShellExecute = true });
                else
                    Process.Start("explorer.exe", "/select,\"" + path + "\"");
            }
            catch { }
        }

        private void DelAtt(string arg)
        {
            try
            {
                string[] p = arg.Split(new[] { '\n' }, 2);
                string path = p.Length == 2 ? FindAtt(p[0], p[1]) : null;
                if (path != null && File.Exists(path)) File.Delete(path);
            }
            catch { }
        }

        // ---------- Speichern & Backups ----------
        private string DataFile => Path.Combine(dataDir, "nexusspace.json");
        private string BackupDir => Path.Combine(dataDir, "Backups");

        /// <summary>Antwort auf „load“. Die App unterscheidet: Datei fehlt (load, leer), Lesefehler (loaderr), kein Text (loadbad).</summary>
        private string LoadMessage()
        {
            byte[] raw;
            try { raw = File.ReadAllBytes(DataFile); }
            catch (FileNotFoundException) { return "load\n"; }
            catch (DirectoryNotFoundException) { return "load\n"; }
            catch (Exception ex) { return "loaderr\n" + ex.Message; }
            try
            {
                // streng: ungültige Zeichen nicht still ersetzen
                using (var r = new StreamReader(new MemoryStream(raw), new UTF8Encoding(false, true), true))
                {
                    string text = r.ReadToEnd();
                    // leere Datei: es gab schon Notizen; Nullbyte (z. B. nach Stromausfall): die Nachricht an die App würde dort enden
                    return string.IsNullOrWhiteSpace(text) || text.IndexOf('\0') >= 0 ? "loadbad\n" : "load\n" + text;
                }
            }
            catch (DecoderFallbackException) { return "loadbad\n"; }
        }

        /// <summary>Die Notizdatei unverändert neben das Original kopieren, bevor die App sie ersetzt.</summary>
        private string KeepCopy(string kind)
        {
            if (kind != "beschaedigt" && kind != "vorher") return "keeperr\n";
            string path = null;
            bool created = false;
            try
            {
                byte[] raw = File.ReadAllBytes(DataFile);
                string prefix = "nexusspace-" + kind + "-";
                foreach (string old in Directory.GetFiles(dataDir, prefix + "*.json"))
                    if (File.ReadAllBytes(old).SequenceEqual(raw)) return "kept\n" + Path.GetFileName(old);   // schon gesichert
                string name = prefix + DateTime.Now.ToString("yyyy-MM-dd_HH-mm-ss");
                path = Path.Combine(dataDir, name + ".json");
                for (int n = 2; File.Exists(path); n++) path = Path.Combine(dataDir, name + "_" + n + ".json");
                using (var f = new FileStream(path, FileMode.CreateNew, FileAccess.Write))
                {
                    created = true;
                    f.Write(raw, 0, raw.Length);
                    f.Flush(true);
                }
                return "kept\n" + Path.GetFileName(path);
            }
            catch (Exception ex)
            {
                if (created) try { File.Delete(path); } catch { }   // keine halbe Kopie liegen lassen
                return "keeperr\n" + ex.Message;
            }
        }

        private void Save(string json)
        {
            if (switching) return;
            if (string.IsNullOrWhiteSpace(json) || json.TrimStart()[0] != '{') return;
            try
            {
                var utf8 = new UTF8Encoding(false);
                Directory.CreateDirectory(dataDir);
                string tmp = DataFile + ".tmp";
                File.WriteAllText(tmp, json, utf8);
                if (File.Exists(DataFile)) File.Replace(tmp, DataFile, null); else File.Move(tmp, DataFile);
                Post("saved\n");

                if ((DateTime.Now - lastBackup).TotalMinutes <= 30) return;
                lastBackup = DateTime.Now;
                Directory.CreateDirectory(BackupDir);
                File.WriteAllText(Path.Combine(BackupDir, "nexusspace-" + DateTime.Now.ToString("yyyy-MM-dd_HH-mm") + ".json"), json, utf8);
                foreach (FileInfo old in new DirectoryInfo(BackupDir).GetFiles("*.json").OrderByDescending(x => x.Name).Skip(60))
                    try { old.Delete(); } catch { }
            }
            catch (Exception ex)
            {
                Post("saveerr\n" + ex.Message); // Fehler in der App anzeigen statt verschlucken
            }
        }

        /// <summary>Nach dem Einschalten der Verschlüsselung: unverschlüsselte Kopie vom Desktop (bis 1.6.7) löschen?</summary>
        private void LegacyCheck()
        {
            string legacy = Storage.LegacyRoot;
            if (!Directory.Exists(legacy)) return;
            // Speicherort liegt im alten Ordner (oder ist er): niemals löschen
            if (Storage.IsInside(root, legacy)) return;
            try
            {
                List<string> missing = Storage.LegacyNotTakenOver(root, out List<string> all, out long bytes);
                if (all.Count == 0) return;
                if (missing.Count > 0)
                {
                    MessageBox.Show(this,
                        Lang.T("There is still an old, unencrypted copy of your notes on the desktop:\n\n", "Auf dem Desktop liegt noch eine alte, unverschlüsselte Kopie deiner Notizen:\n\n") + legacy +
                        Lang.T("\n\nIt will NOT be deleted, because these " + missing.Count + " file(s) could not be confirmed in your current storage location:\n\n",
                            "\n\nSie wird NICHT gelöscht, weil diese " + missing.Count + " Datei(en) nicht nachweislich in deinen aktuellen Speicherort übernommen wurden:\n\n") +
                        string.Join("\n", missing.Take(15)) + (missing.Count > 15 ? "\n…" : "") +
                        Lang.T("\n\nPlease check the folder and delete it yourself if you no longer need it.", "\n\nBitte prüfe den Ordner und lösche ihn bei Bedarf selbst."),
                        "NexusSpace", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    return;
                }
                string summary = string.Join("\n", all
                    .GroupBy(r => r.Contains("\\") ? r.Substring(0, r.IndexOf('\\')) : Lang.T("(main folder)", "(Hauptordner)"))
                    .Select(g => "  " + g.Key + ": " + g.Count() + Lang.T(" file(s)", " Datei(en)")));
                if (MessageBox.Show(this,
                        Lang.T("There is still an old, unencrypted copy of your notes on the desktop. All files are confirmed to be in your current storage location.\n\n", "Auf dem Desktop liegt noch eine alte, unverschlüsselte Kopie deiner Notizen. Alle Dateien sind nachweislich in deinem aktuellen Speicherort vorhanden.\n\n") +
                        Lang.T("Folder: ", "Ordner: ") + legacy + "\n" + all.Count + Lang.T(" files, ", " Dateien, ") + (bytes / 1024.0 / 1024.0).ToString("0.0") + " MB:\n" + summary +
                        Lang.T("\n\nMove this folder to the recycle bin?", "\n\nDiesen Ordner in den Papierkorb verschieben?"), "NexusSpace",
                        MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
                RecycleDirectory(legacy);
                Post("toast\n" + (Directory.Exists(legacy) ? Lang.T("Old desktop copy was not deleted", "Alte Desktop-Kopie wurde nicht gelöscht") : Lang.T("Old desktop copy removed", "Alte Desktop-Kopie entfernt")));
            }
            catch (Exception ex) { Post("toast\n" + Lang.T("Not deleted: ", "Nicht gelöscht: ") + ex.Message); }
        }

        [StructLayout(LayoutKind.Sequential, CharSet = CharSet.Unicode)]
        private struct SHFILEOPSTRUCT
        {
            public IntPtr hwnd;
            public uint wFunc;
            public IntPtr pFrom;
            public IntPtr pTo;
            public ushort fFlags;
            public int fAnyOperationsAborted;
            public IntPtr hNameMappings;
            public IntPtr lpszProgressTitle;
        }

        [DllImport("shell32.dll", CharSet = CharSet.Unicode)]
        private static extern int SHFileOperationW(ref SHFILEOPSTRUCT op);

        /// <summary>Ordner in den Papierkorb verschieben. Geht das nicht (Papierkorb aus, Ordner zu groß),
        /// fragt Windows vor dem endgültigen Löschen nach (FOF_WANTNUKEWARNING).</summary>
        private void RecycleDirectory(string path)
        {
            const uint FO_DELETE = 3;
            const ushort FOF_NOCONFIRMATION = 0x10, FOF_ALLOWUNDO = 0x40, FOF_WANTNUKEWARNING = 0x4000;
            // Liste der Pfade, doppelt nullterminiert
            IntPtr from = Marshal.StringToHGlobalUni(Path.GetFullPath(path) + "\0");
            try
            {
                var op = new SHFILEOPSTRUCT { hwnd = Handle, wFunc = FO_DELETE, pFrom = from, fFlags = (ushort)(FOF_ALLOWUNDO | FOF_NOCONFIRMATION | FOF_WANTNUKEWARNING) };
                SHFileOperationW(ref op);
            }
            finally { Marshal.FreeHGlobal(from); }
        }

        /// <summary>Nach dem Einschalten der Verschlüsselung: alte, unverschlüsselte Backups löschen.</summary>
        private void PurgeBackups()
        {
            try
            {
                if (Directory.Exists(BackupDir))
                    foreach (string f in Directory.GetFiles(BackupDir, "*.json"))
                        try { File.Delete(f); } catch { }
                lastBackup = DateTime.MinValue; // nächstes Speichern legt sofort ein neues (verschlüsseltes) Backup an
                Post("toast\n" + Lang.T("Old backups deleted", "Alte Backups gelöscht"));
            }
            catch { }
        }

        // ---------- Exporte ----------
        private void OnDownload(object sender, CoreWebView2DownloadStartingEventArgs e)
        {
            CoreWebView2Deferral deferral = e.GetDeferral();
            try
            {
                Directory.CreateDirectory(exportDir);
                string name = Path.GetFileName(e.ResultFilePath), ext = Path.GetExtension(name).TrimStart('.');
                // Das Notfallblatt enthält den Wiederherstellungscode und gehört nicht neben die Notizen
                bool sheet = name.StartsWith("NexusSpace emergency sheet", StringComparison.Ordinal) || name.StartsWith("NexusSpace Notfallblatt", StringComparison.Ordinal);
                using (var dlg = new SaveFileDialog
                {
                    Title = Lang.T("NexusSpace – Save", "NexusSpace – Speichern"),
                    FileName = name,
                    InitialDirectory = sheet ? Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments) : exportDir,
                    DefaultExt = ext,
                    Filter = (ext.Length > 0 ? ext.ToUpperInvariant() + " (*." + ext + ")|*." + ext + "|" : "") + Lang.T("All files (*.*)|*.*", "Alle Dateien (*.*)|*.*")
                })
                {
                    if (dlg.ShowDialog(this) == DialogResult.OK) { e.ResultFilePath = dlg.FileName; e.Handled = true; }
                    else e.Cancel = true;
                }
            }
            finally { deferral.Complete(); }
        }
    }
}
