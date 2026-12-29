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

        // Ab Windows 10 1703: scharf auf jedem Monitor, auch bei unterschiedlicher Skalierung
        [DllImport("user32.dll")]
        private static extern bool SetProcessDpiAwarenessContext(IntPtr value);

        private static void SetDpiAwareness()
        {
            try { if (SetProcessDpiAwarenessContext(new IntPtr(-4))) return; } catch { } // PER_MONITOR_AWARE_V2
            try { SetProcessDPIAware(); } catch { }
        }

        [STAThread]
        private static void Main()
        {
            using (new Mutex(true, "NexusSpace.App.Single", out bool createdNew))
            {
                if (!createdNew) return; // läuft schon
                SetDpiAwareness();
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
