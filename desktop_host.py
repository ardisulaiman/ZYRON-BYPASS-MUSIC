import threading
import traceback
from pathlib import Path
import webview
import webserver as server

ROOT = Path(__file__).resolve().parent

class WindowControls:
    def __init__(self):
        self.window = None
        self.maximized = False

    def minimize(self):
        self.window.minimize()

    def maximize(self):
        if self.maximized:
            self.window.restore()
        else:
            self.window.maximize()
        self.maximized = not self.maximized

    def close(self):
        self.window.destroy()

def main():
    server.init()
    http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    port = http.server_address[1]
    http.allowed_hosts = {f"127.0.0.1:{port}"}
    threading.Thread(target=http.serve_forever, daemon=True).start()
    controls = WindowControls()
    try:
        controls.window = webview.create_window(
            "ZYRON Audio Studio",
            f"http://127.0.0.1:{port}/?desktop=1#token={server.TOKEN}",
            js_api=controls, width=1280, height=820, min_size=(800, 560),
            frameless=True, easy_drag=False, background_color="#0b0d14")
        webview.start(gui="edgechromium", debug=False)
    finally:
        http.shutdown()
        http.server_close()

if __name__ == "__main__":
    try:
        main()
    except Exception:
        (ROOT / "desktop-error.log").write_text(traceback.format_exc(), encoding="utf-8")
        import ctypes
        ctypes.windll.user32.MessageBoxW(None, "ZYRON gagal membuka jendela. Periksa desktop-error.log di folder aplikasi.", "ZYRON", 16)
