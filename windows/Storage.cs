using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Windows.Forms;

namespace NexusSpace
{
    /// <summary>
    /// Wo liegen die Notizen? Gemerkt in %APPDATA%\NexusSpace\speicherort.txt.
    /// Standard ist %APPDATA%\NexusSpace. Beim ersten Start wird gefragt.
    /// </summary>
    internal static class Storage
    {
        public static readonly string AppDataRoot =
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData), "NexusSpace");

        private static readonly string ConfigFile = Path.Combine(AppDataRoot, "speicherort.txt");

        // Ort bis Version 1.6.7 (Desktop). Wird beim ersten Start übernommen, wenn dort Daten liegen.
        public static readonly string LegacyRoot =
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory), "App Files", "NexusSpace");

        public static string DataDir(string root) => Path.Combine(root, "Daten");
        public static string AttDir(string root) => Path.Combine(root, "Anhänge");
        public static string ExportDir(string root) => Path.Combine(root, "Exporte");

        /// <summary>Gespeicherten Ort lesen oder beim ersten Start fragen. null = abgebrochen.</summary>
        public static string Resolve()
        {
            string env = Environment.GetEnvironmentVariable("NEXUS_DATA");
            if (!string.IsNullOrWhiteSpace(env)) return env;
            try
            {
                if (File.Exists(ConfigFile))
                {
                    string saved = File.ReadAllText(ConfigFile, Encoding.UTF8).Trim();
                    if (saved.Length > 0) return saved;
                }
            }
            catch { }

            string chosen = FirstRunDialog();
            if (chosen == null) return null;
            Remember(chosen);
            if (HasData(LegacyRoot) && !HasData(chosen) && !SamePath(LegacyRoot, chosen))
            {
                CopyData(LegacyRoot, chosen);
                RecordMigration(LegacyRoot, chosen);   // Nachweis, welche Dateien vollständig übernommen wurden
                MessageBox.Show(
                    Lang.T("Your previous notes from the desktop (App Files\\NexusSpace) were copied to\n\n", "Deine bisherigen Notizen vom Desktop (App Files\\NexusSpace) wurden nach\n\n") + chosen +
                    Lang.T("\n\nThe old folder on the desktop stays unchanged. Once everything is there, you can delete it.", "\n\nkopiert. Der alte Ordner auf dem Desktop bleibt unverändert. Wenn alles da ist, kannst du ihn löschen."),
                    "NexusSpace", MessageBoxButtons.OK, MessageBoxIcon.Information);
            }
            return chosen;
        }

        public static void Remember(string root)
        {
            Directory.CreateDirectory(AppDataRoot);
            File.WriteAllText(ConfigFile, root, new UTF8Encoding(false));
        }

        public static bool HasData(string root) =>
            File.Exists(Path.Combine(DataDir(root), "nexusspace.json"));

        public static bool SamePath(string a, string b) =>
            string.Equals(Path.GetFullPath(a).TrimEnd('\\'), Path.GetFullPath(b).TrimEnd('\\'), StringComparison.OrdinalIgnoreCase);

        /// <summary>Daten, Backups, Anhänge und Exporte kopieren (nichts wird gelöscht, nichts überschrieben).</summary>
        public static void CopyData(string from, string to)
        {
            CopyTree(DataDir(from), DataDir(to));
            CopyTree(AttDir(from), AttDir(to));
            CopyTree(ExportDir(from), ExportDir(to));
        }

        // Liste der bei der Übernahme vom Desktop nachweislich identisch kopierten Dateien (Prüfsumme + relativer Pfad)
        private static readonly string MigrationFile = Path.Combine(AppDataRoot, "uebernahme-desktop.txt");

        public static string Sha256(string file)
        {
            using (var sha = SHA256.Create())
            using (var fs = File.OpenRead(file))
                return BitConverter.ToString(sha.ComputeHash(fs)).Replace("-", "");
        }

        private static string Rel(string root, string file) =>
            file.Substring(Path.GetFullPath(root).TrimEnd('\\').Length).TrimStart('\\');

        /// <summary>Nach dem Kopieren: jede Datei prüfen und nur identische Kopien als „übernommen“ vermerken.</summary>
        public static void RecordMigration(string from, string to)
        {
            try
            {
                var lines = new List<string>();
                foreach (string f in Directory.GetFiles(from, "*", SearchOption.AllDirectories))
                {
                    string rel = Rel(from, f), t = Path.Combine(to, rel);
                    string h = Sha256(f);
                    if (File.Exists(t) && Sha256(t) == h) lines.Add(h + "\t" + rel);
                }
                Directory.CreateDirectory(AppDataRoot);
                File.WriteAllLines(MigrationFile, lines, new UTF8Encoding(false));
            }
            catch { }
        }

        /// <summary>Liegt <paramref name="inner"/> in <paramref name="outer"/> (oder ist derselbe Ordner)?</summary>
        public static bool IsInside(string inner, string outer)
        {
            string i = Path.GetFullPath(inner).TrimEnd('\\') + "\\", o = Path.GetFullPath(outer).TrimEnd('\\') + "\\";
            return i.StartsWith(o, StringComparison.OrdinalIgnoreCase);
        }

        /// <summary>Prüft jede Datei im alten Desktop-Ordner: übernommen nur, wenn die Datei im neuen Speicherort
        /// vorhanden ist und dort identisch ist oder bei der Übernahme nachweislich identisch kopiert wurde.</summary>
        public static List<string> LegacyNotTakenOver(string root, out List<string> all, out long bytes)
        {
            var missing = new List<string>(); all = new List<string>(); bytes = 0;
            var migrated = new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            if (File.Exists(MigrationFile)) foreach (string l in File.ReadAllLines(MigrationFile, Encoding.UTF8)) migrated.Add(l);
            foreach (string f in Directory.GetFiles(LegacyRoot, "*", SearchOption.AllDirectories))
            {
                string rel = Rel(LegacyRoot, f), t = Path.Combine(root, rel);
                all.Add(rel); bytes += new FileInfo(f).Length;
                string h = Sha256(f);
                bool ok = File.Exists(t) && (migrated.Contains(h + "\t" + rel) || Sha256(t) == h);
                if (!ok) missing.Add(rel);
            }
            // Verknüpfungen/Junctions im Ordner: nicht automatisch löschen
            if (Directory.GetDirectories(LegacyRoot, "*", SearchOption.AllDirectories).Any(d => (File.GetAttributes(d) & FileAttributes.ReparsePoint) != 0))
                missing.Add(Lang.T("(folder contains links to other folders)", "(Ordner enthält Verknüpfungen auf andere Ordner)"));
            return missing;
        }

        private static void CopyTree(string src, string dst)
        {
            if (!Directory.Exists(src)) return;
            Directory.CreateDirectory(dst);
            foreach (string f in Directory.GetFiles(src))
            {
                string t = Path.Combine(dst, Path.GetFileName(f));
                if (!File.Exists(t)) File.Copy(f, t);
            }
            foreach (string d in Directory.GetDirectories(src))
                CopyTree(d, Path.Combine(dst, Path.GetFileName(d)));
        }

        /// <summary>Liegt der Ordner in einem Cloud-Ordner (OneDrive, iCloud, Dropbox, Nextcloud, Google Drive …)?
        /// Gibt den Namen des Dienstes zurück oder null.</summary>
        public static string CloudName(string path)
        {
            string full = Path.GetFullPath(path);
            foreach (string v in new[] { "OneDrive", "OneDriveConsumer", "OneDriveCommercial" })
            {
                string od = Environment.GetEnvironmentVariable(v);
                if (!string.IsNullOrEmpty(od) && full.StartsWith(Path.GetFullPath(od), StringComparison.OrdinalIgnoreCase))
                    return "OneDrive";
            }
            string[,] known = { { "OneDrive", "OneDrive" }, { "iCloudDrive", "iCloud" }, { "iCloud Drive", "iCloud" }, { "Dropbox", "Dropbox" },
                                { "Nextcloud", "Nextcloud" }, { "ownCloud", "ownCloud" }, { "Google Drive", "Google Drive" }, { "My Drive", "Google Drive" },
                                { "Box", "Box" }, { "MEGA", "MEGA" }, { "pCloud", "pCloud" } };
            string[] parts = full.Split(Path.DirectorySeparatorChar);
            for (int i = 0; i < known.GetLength(0); i++)
                foreach (string part in parts)
                    if (part.Equals(known[i, 0], StringComparison.OrdinalIgnoreCase) || part.StartsWith(known[i, 0] + " - ", StringComparison.OrdinalIgnoreCase))
                        return known[i, 1];
            return null;
        }

        /// <summary>Ordner auswählen lassen. null = abgebrochen.</summary>
        public static string PickFolder(IWin32Window owner, string start)
        {
            using (var fb = new FolderBrowserDialog())
            {
                fb.Description = Lang.T("Choose a folder for your NexusSpace notes. The subfolders Daten, Anhänge and Exporte are created in it.", "Ordner für deine NexusSpace-Notizen wählen. Darin werden die Unterordner Daten, Anhänge und Exporte angelegt.");
                fb.ShowNewFolderButton = true;
                if (!string.IsNullOrEmpty(start) && Directory.Exists(start)) fb.SelectedPath = start;
                if (fb.ShowDialog(owner) != DialogResult.OK || string.IsNullOrEmpty(fb.SelectedPath)) return null;
                string p = fb.SelectedPath;
                // Eigenen Unterordner nehmen, außer der Nutzer hat schon einen NexusSpace-Ordner gewählt
                if (!string.Equals(Path.GetFileName(p.TrimEnd('\\')), "NexusSpace", StringComparison.OrdinalIgnoreCase))
                    p = Path.Combine(p, "NexusSpace");
                string cloud = CloudName(p);
                if (cloud != null && MessageBox.Show(owner,
                        Lang.T("This folder seems to be synced with " + cloud + ". Your notes will then also be stored on that provider's servers.\n\n" +
                        "Tip: turn on encryption in NexusSpace (Settings → Data → Encryption).\n\nUse this folder anyway?",
                        "Dieser Ordner wird anscheinend mit " + cloud + " synchronisiert. Deine Notizen liegen dann auch auf den Servern dieses Anbieters.\n\n" +
                        "Tipp: Schalte in NexusSpace die Verschlüsselung ein (Einstellungen → Daten → Verschlüsselung).\n\nTrotzdem diesen Ordner verwenden?"),
                        "NexusSpace", MessageBoxButtons.YesNo, MessageBoxIcon.Warning) != DialogResult.Yes)
                    return null;
                return p;
            }
        }

        private static string FirstRunDialog()
        {
            string result = null;
            using (var f = new Form())
            {
                f.Text = Lang.T("NexusSpace – Storage location", "NexusSpace – Speicherort");
                f.FormBorderStyle = FormBorderStyle.FixedDialog;
                f.MaximizeBox = false; f.MinimizeBox = false;
                f.StartPosition = FormStartPosition.CenterScreen;
                f.AutoScaleMode = AutoScaleMode.Dpi;
                f.ClientSize = new Size(520, 250);
                f.BackColor = Color.FromArgb(18, 18, 22);
                f.ForeColor = Color.FromArgb(235, 235, 240);
                f.Font = new Font("Segoe UI", 10f);

                var title = new Label { Text = Lang.T("Where should your notes be saved?", "Wo sollen deine Notizen gespeichert werden?"), AutoSize = false, Bounds = new Rectangle(20, 18, 480, 28), Font = new Font("Segoe UI Semibold", 12.5f) };
                string info = Lang.T("Recommended is your personal program folder (AppData):\n", "Empfohlen ist dein persönlicher Programmordner (AppData):\n") + AppDataRoot +
                              Lang.T("\n\nThere the notes are only available to your Windows user and are not on the desktop. You can change the location later in the settings.", "\n\nDort liegen die Notizen nur für deinen Windows-Benutzer und nicht auf dem Desktop. Du kannst den Ort später in den Einstellungen ändern.");
                if (HasData(LegacyRoot)) info += Lang.T("\n\nYour previous notes from the desktop are taken over automatically.", "\n\nDeine bisherigen Notizen vom Desktop werden automatisch übernommen.");
                var text = new Label { Text = info, AutoSize = false, Bounds = new Rectangle(20, 52, 480, 130), ForeColor = Color.FromArgb(180, 180, 190) };

                var ok = new Button { Text = Lang.T("AppData (recommended)", "AppData (empfohlen)"), Bounds = new Rectangle(190, 196, 170, 34), FlatStyle = FlatStyle.System };
                var other = new Button { Text = Lang.T("Other folder …", "Anderer Ordner …"), Bounds = new Rectangle(370, 196, 130, 34), FlatStyle = FlatStyle.System };
                ok.Click += (s, e) => { result = AppDataRoot; f.DialogResult = DialogResult.OK; };
                other.Click += (s, e) =>
                {
                    string p = PickFolder(f, Environment.GetFolderPath(Environment.SpecialFolder.MyDocuments));
                    if (p != null) { result = p; f.DialogResult = DialogResult.OK; }
                };
                f.AcceptButton = ok;
                f.Controls.AddRange(new Control[] { title, text, ok, other });
                f.ShowDialog();
            }
            return result;
        }
    }
}
