using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.IO;
using System.Linq;
using System.Net;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading.Tasks;
using Microsoft.Win32;

namespace NexusSpace
{
    /// <summary>
    /// Suche nach Updates, nur auf Anweisung der App (dort muss sie erlaubt sein). GitHub bekommt eine normale Abfrage
    /// der Datei update.txt, sonst nichts. Installiert wird nur, was mit dem festen Schlüssel unterschrieben und neuer
    /// als diese Version ist. Gegenstück für Linux: nexusspace.py.
    /// </summary>
    internal static class Updater
    {
        // Öffentlicher Schlüssel (RSA-Modul, base64). Leer = Suche nach Updates ist abgeschaltet. Gesetzt von tools/update.py
        private const string Key = "sAO24e+JMRhdUbcfOF4zQZuP9drxUDpAPZ9gyIYKy9sGucrnJ+Yc12xjDM+HxwxXcIbLIT3DSuG0FbmKTy4U6SSkGWPm3Xf2hDNooFcMdHKsDpN79UlsnPqyu95hDDOlIu19oi/8Vtp2v2iJdWuxaIPnevWBDxhxPSANJRz0vyO5BXxX97M4WFD/fiHgqP1DJ41IEJ5oPrHm/1VgGw1kbe+CIe4ZUJ2xApCN8p8L+ZXTtyKS04aZN5KP+W92NqQisIebpoR5NshgfUISmeFQ+RdotgHAHq+LzE1GN8VMvl3bZ+Zy0nNZduTVgxUVTxCMyx6O6TPH8gV2vIxdJ0C95r2pD3rtchbT21K0ygSuFPIQbd0mFRCCpAOCI2rOI1wtUNhnWfu6PlUBhDU3Yb3vXzQswI72GHcxLQkTcpY1jX0Sm7InFSSmzP5M1O0WyUndLrab3l+9x+qSz/1s3CYQcPK+JsWDbWITs0HJfTPd8I17GfVXe3AQ8Q9DN14opmHd";
        private const string Releases = "https://github.com/Robby56962354/nexusspace/releases";
        private const string SetupName = "NexusSpace-Windows-Setup.exe";

        private sealed class Info
        {
            public Version Version;
            public string Name, Tag, Sha;
            public long Size;
        }

        private static Info found;
        private static string setup;
        private static bool busy;
        private static HttpClient web;

        private static string Dir => Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData), "NexusSpace", "update");
        private static string AppDir => Path.GetFullPath(AppDomain.CurrentDomain.BaseDirectory).TrimEnd('\\');
        private static Version Own { get { Version v = typeof(Updater).Assembly.GetName().Version; return new Version(v.Major, v.Minor, v.Build); } }

        /// <summary>"" = keine Suche, "install" = mit dem Setup installiert, "notify" = portabel, nur Hinweis mit Link.</summary>
        public static string Kind
        {
            get
            {
                if (Key.Length == 0) return "";
                try
                {
                    using (RegistryKey k = Registry.CurrentUser.OpenSubKey(@"Software\NexusSpace"))
                    {
                        string dir = k?.GetValue("InstallDir") as string;
                        if (!string.IsNullOrEmpty(dir) && string.Equals(Path.GetFullPath(dir).TrimEnd('\\'), AppDir, StringComparison.OrdinalIgnoreCase)
                            && File.Exists(Path.Combine(AppDir, "Uninstall.exe"))) return "install";
                    }
                }
                catch { }
                return "notify";
            }
        }

        /// <summary>Reste des letzten Updates entfernen (das Setup kann sich nicht selbst löschen).</summary>
        public static void CleanUp()
        {
            Task.Run(async () =>
            {
                for (int i = 0; i < 10 && Directory.Exists(Dir) && !busy && setup == null; i++)
                {
                    try { Directory.Delete(Dir, true); } catch { }
                    await Task.Delay(3000);
                }
            });
        }

        private static string Json(string state, string msg = null, string name = null) =>
            "{\"state\":" + MainForm.JsString(state) + (msg == null ? "" : ",\"msg\":" + MainForm.JsString(msg)) +
            (name == null ? "" : ",\"name\":" + MainForm.JsString(name) + ",\"can\":" + (Kind == "install" ? "true" : "false")) + "}";

        public static string NewsUrl => Releases + (found == null ? "/latest" : "/tag/" + found.Tag);

        /// <summary>"check" sucht, "load" lädt und prüft das Setup. Ergebnis ist die Antwort an die Seite, null = nichts zu melden.</summary>
        public static async Task<string> Run(string what)
        {
            if (Key.Length == 0) return Json("none");
            if (busy) return null;
            busy = true;
            try
            {
                if (what == "check") return await Check();
                if (what == "load") { await Load(); return Json("ready"); }
                return null;
            }
            catch (Exception ex)
            {
                Exception e = ex.GetBaseException();
                string msg = ex is HttpRequestException || ex is TaskCanceledException || e is WebException
                    ? Lang.T("GitHub could not be reached", "GitHub ist nicht erreichbar") : e.Message;
                return Json(what == "check" ? "error" : "failed", msg);
            }
            finally { busy = false; }
        }

        private static HttpClient Web()
        {
            if (web != null) return web;
            ServicePointManager.SecurityProtocol |= SecurityProtocolType.Tls12;
            web = new HttpClient { Timeout = TimeSpan.FromMinutes(10) };
            web.DefaultRequestHeaders.UserAgent.ParseAdd("NexusSpace");
            return web;
        }

        /// <summary>Laden mit Obergrenze. Nicht vorhanden (404) ergibt false.</summary>
        private static async Task<bool> Fetch(string url, long limit, Stream target)
        {
            using (HttpResponseMessage r = await Web().GetAsync(url, HttpCompletionOption.ResponseHeadersRead))
            {
                if (r.StatusCode == HttpStatusCode.NotFound) return false;
                if (!r.IsSuccessStatusCode) throw new InvalidDataException("GitHub: " + (int)r.StatusCode);
                using (Stream s = await r.Content.ReadAsStreamAsync())
                {
                    var buf = new byte[1 << 16];
                    long got = 0;
                    int n;
                    while ((n = await s.ReadAsync(buf, 0, buf.Length)) > 0)
                    {
                        got += n;
                        if (got > limit) throw new InvalidDataException("too large");
                        await target.WriteAsync(buf, 0, n);
                    }
                }
            }
            return true;
        }

        private static async Task<string> Check()
        {
            byte[] data, sig;
            using (var a = new MemoryStream())
            using (var b = new MemoryStream())
            {
                // neueste Version ohne Beschreibung: nichts zu melden
                if (!await Fetch(Releases + "/latest/download/update.txt", 20000, a)) return Json("none");
                if (!await Fetch(Releases + "/latest/download/update.txt.sig", 4000, b)) return Json("error", "GitHub: 404 (update.txt.sig)");
                data = a.ToArray();
                sig = b.ToArray();
            }
            if (!SignatureOk(data, sig))
                return Json("error", Lang.T("the signature of the update is not valid", "die Unterschrift des Updates ist ungültig"));
            Info u = Parse(new UTF8Encoding(false, true).GetString(data));
            if (u.Version <= Own) return Json("none");
            found = u;
            return Json("new", null, u.Name);
        }

        private static bool SignatureOk(byte[] data, byte[] sig)
        {
            try
            {
                using (var rsa = new RSACryptoServiceProvider { PersistKeyInCsp = false })
                {
                    rsa.ImportParameters(new RSAParameters { Modulus = Convert.FromBase64String(Key), Exponent = new byte[] { 1, 0, 1 } });
                    return rsa.VerifyData(data, Convert.FromBase64String(Encoding.ASCII.GetString(sig).Trim()), HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
                }
            }
            catch (Exception ex) when (ex is FormatException || ex is CryptographicException) { return false; }
        }

        private static Info Parse(string text)
        {
            var bad = new InvalidDataException(Lang.T("the update description is not valid", "die Beschreibung des Updates ist ungültig"));
            string[] lines = text.Split('\n');
            if (lines[0] != "nexusspace-update 1") throw bad;
            var u = new Info();
            foreach (string line in lines.Skip(1))
            {
                string[] p = line.Split(new[] { ' ' }, 2);
                if (p.Length < 2) continue;
                if (p[0] == "version" && Regex.IsMatch(p[1], @"\A[0-9]{1,5}\.[0-9]{1,5}\.[0-9]{1,5}\z")) u.Version = new Version(p[1]);
                else if (p[0] == "tag" && Regex.IsMatch(p[1], @"\Av[a-z0-9.-]+\z")) u.Tag = p[1];
                else if (p[0] == "name" && p[1].Length <= 40) u.Name = p[1];
                else if (p[0] == "file")
                {
                    Match m = Regex.Match(p[1], @"\A(\S+) ([0-9]{1,10}) ([0-9a-f]{64})\z");
                    if (!m.Success) throw bad;
                    if (m.Groups[1].Value == SetupName) { u.Size = long.Parse(m.Groups[2].Value); u.Sha = m.Groups[3].Value; }
                }
            }
            if (u.Version == null || u.Tag == null || u.Name == null) throw bad;
            return u;
        }

        private static async Task Load()
        {
            if (Kind != "install" || found?.Sha == null)
                throw new InvalidOperationException(Lang.T("no package for this installation", "kein Paket für diese Installation"));
            Info u = found;
            setup = null;
            if (Directory.Exists(Dir)) Directory.Delete(Dir, true);
            Directory.CreateDirectory(Dir);
            string path = Path.Combine(Dir, SetupName);
            using (var f = new FileStream(path, FileMode.CreateNew, FileAccess.Write, FileShare.None))
                if (!await Fetch(Releases + "/download/" + u.Tag + "/" + SetupName, u.Size, f)) throw new InvalidDataException("GitHub: 404");
            using (FileStream f = File.OpenRead(path)) CheckFile(f, u);
            setup = path;
        }

        private static void CheckFile(FileStream f, Info u)
        {
            using (SHA256 sha = SHA256.Create())
                if (f.Length != u.Size || BitConverter.ToString(sha.ComputeHash(f)).Replace("-", "").ToLowerInvariant() != u.Sha)
                    throw new InvalidDataException(Lang.T("the downloaded file is damaged", "die geladene Datei ist beschädigt"));
        }

        /// <summary>
        /// Das geprüfte Setup starten. Es wartet, bis dieses Fenster zu ist, ersetzt das Programm und startet es wieder.
        /// Klappt das Ersetzen nicht, stellt es die alte Version zurück (installer.nsi).
        /// </summary>
        public static void StartSetup()
        {
            if (setup == null || found == null) throw new InvalidOperationException(Lang.T("no update was downloaded", "es wurde kein Update geladen"));
            using (FileStream f = new FileStream(setup, FileMode.Open, FileAccess.Read, FileShare.Read))   // ab der Prüfung nicht mehr austauschbar
            {
                CheckFile(f, found);
                using (Process p = Process.Start(new ProcessStartInfo(setup, "/S /UPDATE") { UseShellExecute = false }))
                    if (p == null) throw new InvalidOperationException("Setup");
            }
        }
    }
}
