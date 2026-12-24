using System;
using System.Runtime.InteropServices;
using System.Threading;
using System.Windows.Forms;

namespace NexusSpace
{
    internal static class Program
    {
        [DllImport("user32.dll")]
        private static extern bool SetProcessDPIAware();

        [STAThread]
        private static void Main()
        {
            using (new Mutex(true, "NexusSpace.App.Single", out bool createdNew))
            {
                if (!createdNew) return; // läuft schon
                try { SetProcessDPIAware(); } catch { }
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);

                // Beim ersten Start fragen, wo die Notizen liegen sollen (Standard: AppData)
                string root = Storage.Resolve();
                if (root == null) return; // Dialog abgebrochen
                Application.Run(new MainForm(root));
            }
        }
    }
}
