using System;
using System.Diagnostics;
using System.IO;
using System.Windows.Forms;
class Launcher {
    [STAThread]
    static void Main() {
        try {
            string dir = AppDomain.CurrentDomain.BaseDirectory;
            var info = new ProcessStartInfo(Path.Combine(dir, ".venv", "Scripts", "pythonw.exe"), "\"" + Path.Combine(dir, "desktop_host.py") + "\"");
            info.WorkingDirectory = dir;
            info.UseShellExecute = false;
            Process.Start(info);
        } catch (Exception ex) {
            MessageBox.Show(ex.Message, "ZYRON", MessageBoxButtons.OK, MessageBoxIcon.Error);
        }
    }
}
