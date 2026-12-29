using System.IO;
using System.Text;

namespace NexusSpace
{
    /// <summary>Sprache der Windows-Dialoge: Englisch, außer in %APPDATA%\NexusSpace\lang.txt steht "de".</summary>
    internal static class Lang
    {
        private static readonly string File_ = Path.Combine(Storage.AppDataRoot, "lang.txt");

        public static bool De { get; private set; } = Read();

        public static string T(string en, string de) => De ? de : en;

        private static bool Read()
        {
            try { return File.Exists(File_) && File.ReadAllText(File_).Trim() == "de"; } catch { return false; }
        }

        public static void Set(string lang)
        {
            if (lang != "en" && lang != "de") return;
            De = lang == "de";
            try
            {
                Directory.CreateDirectory(Storage.AppDataRoot);
                File.WriteAllText(File_, lang, new UTF8Encoding(false));
            }
            catch { }
        }
    }
}
