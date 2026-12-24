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
            wv.Dock = DockStyle.Fill;
            wv.DefaultBackgroundColor = Ink;
            Controls.Add(wv);
            SetFull(true);
            Load += async (s, e) => await InitAsync();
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

        private void SetFull(bool on)
        {
            if (on)
            {
                WindowState = FormWindowState.Normal;
                FormBorderStyle = FormBorderStyle.None;
                Bounds = Screen.FromPoint(Cursor.Position).Bounds;
            }
            else
            {
                FormBorderStyle = FormBorderStyle.Sizable;
                WindowState = FormWindowState.Maximized;
            }
            Post("full\n" + (on ? "1" : "0"));
        }

        private void Post(string s)
        {
            try { wv.CoreWebView2?.PostWebMessageAsString(s); } catch { }
        }

        private static bool Ours(string uri) => uri != null && uri.StartsWith(Origin, StringComparison.OrdinalIgnoreCase);

        private static bool Local(string uri) =>
            uri != null && (uri.StartsWith("blob:" + Origin.TrimEnd('/')) || uri.StartsWith("data:") || uri == "about:blank");

        private static string JsString(string s)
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
                await c.AddScriptToExecuteOnDocumentCreatedAsync("window.NEXUS_WIN={data:" + JsString(root) + "};");

                c.WebMessageReceived += OnMessage;
                c.PermissionRequested += (s, e) =>
                {
                    bool ok = Ours(e.Uri) && (e.PermissionKind == CoreWebView2PermissionKind.Camera ||
                                              e.PermissionKind == CoreWebView2PermissionKind.ClipboardRead);
                    e.State = ok ? CoreWebView2PermissionState.Allow : CoreWebView2PermissionState.Deny;
                };
                c.NavigationStarting += (s, e) => { if (!Ours(e.Uri) && !Local(e.Uri)) { e.Cancel = true; External(e.Uri); } };
                c.FrameNavigationStarting += (s, e) => { if (!Ours(e.Uri) && !Local(e.Uri)) e.Cancel = true; };
                c.NewWindowRequested += (s, e) => { e.Handled = true; External(e.Uri); };
                c.WindowCloseRequested += (s, e) => Close();
                c.DownloadStarting += OnDownload;
                c.Navigate(Origin + "NexusSpace.html");
            }
            catch (Exception ex)
            {
                MessageBox.Show("NexusSpace benötigt die Microsoft Edge WebView2-Runtime (bei Windows 11 vorinstalliert).\n\n" + ex.Message,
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
                case "quit": Close(); break;
                case "min": WindowState = FormWindowState.Minimized; break;
                case "full": SetFull(arg == "1"); break;
                case "isfull": Post("full\n" + (FormBorderStyle == FormBorderStyle.None ? "1" : "0")); break;
                case "save": Save(arg); break;
                case "load": Post("load\n" + ReadData()); break;
                case "http": _ = HttpAsync(arg); break;
                case "att": SaveAtt(arg); break;
                case "openatt": OpenAtt(arg); break;
                case "delatt": DelAtt(arg); break;
                case "folder": OpenFolder(); break;
                case "movedir": MoveDir(); break;
                case "purgebackups": PurgeBackups(); break;
                case "legacycheck": LegacyCheck(); break;
            }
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
                        "Im gewählten Ordner liegen schon NexusSpace-Notizen. Diese würden ab jetzt verwendet und deine aktuellen Notizen nicht dorthin kopiert.\n\nTrotzdem wechseln?",
                        "NexusSpace", MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes)
                    return;
                bool copy = !Storage.HasData(target);
                if (copy) Storage.CopyData(root, target);
                Storage.Remember(target);
                SetRoot(target);
                Post("windata\n" + root);
                if (copy) Post("toast\nSpeicherort geändert. Der alte Ordner bleibt erhalten, bis du ihn selbst löschst.");
                else { Post("toast\nSpeicherort geändert."); Post("load\n" + ReadData()); }
            }
            catch (Exception ex)
            {
                MessageBox.Show(this, "Der Speicherort konnte nicht geändert werden:\n" + ex.Message, "NexusSpace",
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
                if (uri.Scheme != "http" && uri.Scheme != "https") throw new Exception("Nur http/https erlaubt");
                // Datenschutz: Notizen dürfen nur an Ollama auf diesem Rechner gehen
                if (!IsLoopback(uri) || uri.Port != 11434 || !uri.AbsolutePath.StartsWith("/api/", StringComparison.Ordinal) || uri.AbsolutePath.Contains(".."))
                    throw new Exception("Nur Ollama auf diesem Gerät erlaubt (127.0.0.1:11434/api/…)");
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
        private string AttPath(string id, string name)
        {
            // gleiche Regel wie die Prüfung in der App: [A-Za-z0-9_-]{1,64}
            if (string.IsNullOrEmpty(id) || id.Length > 64 || !id.All(c => (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '_' || c == '-')) return null;
            string n = name ?? "datei";
            foreach (char bad in Path.GetInvalidFileNameChars()) n = n.Replace(bad, '_');
            n = n.Trim().Trim('.');
            if (n.Length == 0) n = "datei";
            if (n.Length > 150) n = n.Substring(0, 150);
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
                string path = p.Length == 2 ? AttPath(p[0], p[1]) : null;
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
                string path = p.Length == 2 ? AttPath(p[0], p[1]) : null;
                if (path != null && File.Exists(path)) File.Delete(path);
            }
            catch { }
        }

        // ---------- Speichern & Backups ----------
        private string DataFile => Path.Combine(dataDir, "nexusspace.json");
        private string BackupDir => Path.Combine(dataDir, "Backups");

        private string ReadData()
        {
            try { return File.Exists(DataFile) ? File.ReadAllText(DataFile, Encoding.UTF8) : string.Empty; }
            catch { return string.Empty; }
        }

        private void Save(string json)
        {
            if (string.IsNullOrWhiteSpace(json) || json.TrimStart()[0] != '{') return;
            try
            {
                var utf8 = new UTF8Encoding(false);
                Directory.CreateDirectory(dataDir);
                string tmp = DataFile + ".tmp";
                File.WriteAllText(tmp, json, utf8);
                if (File.Exists(DataFile)) File.Replace(tmp, DataFile, null); else File.Move(tmp, DataFile);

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
                        "Auf dem Desktop liegt noch eine alte, unverschlüsselte Kopie deiner Notizen:\n\n" + legacy +
                        "\n\nSie wird NICHT gelöscht, weil diese " + missing.Count + " Datei(en) nicht nachweislich in deinen aktuellen Speicherort übernommen wurden:\n\n" +
                        string.Join("\n", missing.Take(15)) + (missing.Count > 15 ? "\n…" : "") +
                        "\n\nBitte prüfe den Ordner und lösche ihn bei Bedarf selbst.",
                        "NexusSpace", MessageBoxButtons.OK, MessageBoxIcon.Information);
                    return;
                }
                string summary = string.Join("\n", all
                    .GroupBy(r => r.Contains("\\") ? r.Substring(0, r.IndexOf('\\')) : "(Hauptordner)")
                    .Select(g => "  " + g.Key + ": " + g.Count() + " Datei(en)"));
                if (MessageBox.Show(this,
                        "Auf dem Desktop liegt noch eine alte, unverschlüsselte Kopie deiner Notizen. Alle Dateien sind nachweislich in deinem aktuellen Speicherort vorhanden.\n\n" +
                        "Ordner: " + legacy + "\n" + all.Count + " Dateien, " + (bytes / 1024.0 / 1024.0).ToString("0.0") + " MB:\n" + summary +
                        "\n\nDiesen Ordner in den Papierkorb verschieben?", "NexusSpace",
                        MessageBoxButtons.YesNo, MessageBoxIcon.Question, MessageBoxDefaultButton.Button2) != DialogResult.Yes) return;
                RecycleDirectory(legacy);
                Post(Directory.Exists(legacy) ? "toast\nAlte Desktop-Kopie wurde nicht gelöscht" : "toast\nAlte Desktop-Kopie entfernt");
            }
            catch (Exception ex) { Post("toast\nNicht gelöscht: " + ex.Message); }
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
                Post("toast\nAlte Backups gelöscht");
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
                using (var dlg = new SaveFileDialog
                {
                    Title = "NexusSpace – Speichern",
                    FileName = Path.GetFileName(e.ResultFilePath),
                    InitialDirectory = exportDir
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
