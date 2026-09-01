from __future__ import annotations

import json
import mimetypes
import subprocess
import sys
import threading
import time
import tkinter as tk
import uuid
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from tkinter import filedialog, messagebox, ttk


ROOT = Path(__file__).resolve().parent
FFMPEG_MATCHES = list((ROOT / "tools").glob("ffmpeg-*-essentials_build/bin/ffmpeg.exe"))
FFMPEG = FFMPEG_MATCHES[0] if FFMPEG_MATCHES else ROOT / "tools" / "ffmpeg.exe"
OUTPUT_DIR = ROOT / "output"
HISTORY_PATH = ROOT / "history.json"
ROBLOX_API = "https://apis.roblox.com/assets/v1"
SUPPORTED = {".mp3", ".wav", ".ogg", ".flac"}


def multipart(fields: dict[str, str], file_field: str, file_path: Path) -> tuple[bytes, str]:
    boundary = f"----zyron{uuid.uuid4().hex}"
    chunks: list[bytes] = []
    for name, value in fields.items():
        chunks.extend([
            f"--{boundary}\r\n".encode(),
            f'Content-Disposition: form-data; name="{name}"\r\n\r\n'.encode(),
            value.encode(), b"\r\n",
        ])
    mime = mimetypes.guess_type(file_path.name)[0] or "application/octet-stream"
    chunks.extend([
        f"--{boundary}\r\n".encode(),
        f'Content-Disposition: form-data; name="{file_field}"; filename="{file_path.name}"\r\n'.encode(),
        f"Content-Type: {mime}\r\n\r\n".encode(),
        file_path.read_bytes(), b"\r\n",
        f"--{boundary}--\r\n".encode(),
    ])
    return b"".join(chunks), boundary


def request_json(url: str, api_key: str, method: str = "GET", body: bytes | None = None, content_type: str | None = None) -> dict:
    command = [
        "curl.exe", "-sS", "--connect-timeout", "30", "--max-time", "120",
        "-X", method, "-H", f"x-api-key: {api_key}", "-H", "Accept: application/json",
        "-w", "\n%{http_code}", url,
    ]
    if content_type:
        command[command.index("-w"):command.index("-w")] = ["-H", f"Content-Type: {content_type}", "--data-binary", "@-"]
    result = subprocess.run(
        command, input=body, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=150
    )
    if result.returncode != 0:
        detail = result.stderr.decode(errors="replace").strip()
        raise RuntimeError(f"Tidak dapat terhubung ke Roblox: {detail}")
    output = result.stdout.decode(errors="replace")
    payload, _, status_text = output.rpartition("\n")
    try:
        status_code = int(status_text)
    except ValueError as error:
        raise RuntimeError(f"Respons Roblox tidak valid: {output[:500]}") from error
    if status_code >= 400:
        raise RuntimeError(f"Roblox menolak request ({status_code}): {payload[:800]}")
    try:
        return json.loads(payload)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"Respons Roblox tidak dapat dibaca: {payload[:500]}") from error


class ZyronApp(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("ZYRON Audio Uploader")
        self.geometry("760x860")
        self.minsize(680, 760)
        self.configure(bg="#101114")
        self.file_path: Path | None = None
        self.busy = False

        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure("TFrame", background="#101114")
        style.configure("Card.TFrame", background="#17191e")
        style.configure("TLabel", background="#101114", foreground="#e9e9eb", font=("Segoe UI", 10))
        style.configure("Muted.TLabel", foreground="#969aa3")
        style.configure("Card.TLabel", background="#17191e", foreground="#e9e9eb")
        style.configure("TEntry", fieldbackground="#20232a", foreground="#ffffff", insertcolor="#ffffff", bordercolor="#343944", padding=8)
        style.configure("TCombobox", fieldbackground="#20232a", foreground="#ffffff", padding=6)
        style.configure("TButton", background="#2d5bd1", foreground="#ffffff", padding=(12, 9), borderwidth=0)
        style.map("TButton", background=[("active", "#3b6ae0"), ("disabled", "#31343b")])
        style.configure("Horizontal.TProgressbar", background="#4e7df0", troughcolor="#252831")

        container = ttk.Frame(self, padding=22)
        container.pack(fill="both", expand=True)
        ttk.Label(container, text="ZYRON", font=("Segoe UI Semibold", 20)).pack(anchor="w")
        ttk.Label(container, text="Convert dan upload audio langsung ke Roblox Creator.", style="Muted.TLabel").pack(anchor="w", pady=(2, 18))

        card = ttk.Frame(container, style="Card.TFrame", padding=18)
        card.pack(fill="x")

        ttk.Label(card, text="Akun Roblox", style="Card.TLabel", font=("Segoe UI Semibold", 11)).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ttk.Label(card, text="Tipe", style="Card.TLabel").grid(row=1, column=0, sticky="w", pady=5)
        self.creator_type = ttk.Combobox(card, values=("User", "Group"), state="readonly", width=15)
        self.creator_type.set("User")
        self.creator_type.grid(row=1, column=1, sticky="ew", pady=5)

        ttk.Label(card, text="User / Group ID", style="Card.TLabel").grid(row=2, column=0, sticky="w", pady=5)
        self.creator_id = ttk.Entry(card)
        self.creator_id.grid(row=2, column=1, sticky="ew", pady=5)

        ttk.Label(card, text="Open Cloud API Key", style="Card.TLabel").grid(row=3, column=0, sticky="w", pady=5)
        self.api_key = ttk.Entry(card, show="•")
        self.api_key.grid(row=3, column=1, sticky="ew", pady=5)

        ttk.Separator(card).grid(row=4, column=0, columnspan=2, sticky="ew", pady=16)
        ttk.Label(card, text="Audio", style="Card.TLabel", font=("Segoe UI Semibold", 11)).grid(row=5, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ttk.Label(card, text="Link YouTube", style="Card.TLabel").grid(row=6, column=0, sticky="w", pady=5)
        youtube_frame = ttk.Frame(card, style="Card.TFrame")
        youtube_frame.grid(row=6, column=1, sticky="ew", pady=5)
        self.youtube_url = tk.StringVar()
        self.youtube_url.trace_add("write", lambda *_: self.detect_youtube())
        ttk.Entry(youtube_frame, textvariable=self.youtube_url).pack(side="left", fill="x", expand=True)
        self.youtube_state = ttk.Label(youtube_frame, text="", style="Card.TLabel", width=10)
        self.youtube_state.pack(side="right", padx=(8, 0))
        self.use_browser_cookies = tk.BooleanVar(value=False)
        ttk.Checkbutton(youtube_frame, text="Use login", variable=self.use_browser_cookies).pack(side="right", padx=(8, 0))
        self.cookie_browser = ttk.Combobox(youtube_frame, values=("edge", "chrome", "firefox"), state="readonly", width=7)
        self.cookie_browser.set("edge")
        self.cookie_browser.pack(side="right", padx=(8, 0))

        ttk.Label(card, text="Atau file lokal", style="Card.TLabel").grid(row=7, column=0, sticky="w", pady=5)
        file_frame = ttk.Frame(card, style="Card.TFrame")
        file_frame.grid(row=7, column=1, sticky="ew", pady=5)
        self.file_label = ttk.Label(file_frame, text="Belum dipilih", style="Card.TLabel")
        self.file_label.pack(side="left", fill="x", expand=True)
        ttk.Button(file_frame, text="Pilih file", command=self.pick_file).pack(side="right")

        ttk.Label(card, text="Advanced Settings", style="Card.TLabel", font=("Segoe UI Semibold", 11)).grid(row=8, column=0, columnspan=2, sticky="w", pady=(14, 8))
        ttk.Label(card, text="Preset", style="Card.TLabel").grid(row=9, column=0, sticky="w", pady=5)
        preset_frame = ttk.Frame(card, style="Card.TFrame")
        preset_frame.grid(row=9, column=1, sticky="w", pady=5)
        ttk.Button(preset_frame, text="Lambat 2.1x", command=lambda: self.set_speed(2.1)).pack(side="left", padx=(0, 5))
        ttk.Button(preset_frame, text="Default 2.33x", command=lambda: self.set_speed(2.33)).pack(side="left", padx=5)
        ttk.Button(preset_frame, text="Cepat 2.5x", command=lambda: self.set_speed(2.5)).pack(side="left", padx=5)
        ttk.Button(preset_frame, text="Lebih Cepat 2.7x", command=lambda: self.set_speed(2.7)).pack(side="left", padx=5)
        ttk.Button(preset_frame, text="Ultra 2.9x", command=lambda: self.set_speed(2.9)).pack(side="left", padx=5)

        ttk.Label(card, text="Kecepatan", style="Card.TLabel").grid(row=10, column=0, sticky="w", pady=5)
        self.speed = tk.DoubleVar(value=2.33)
        speed_frame = ttk.Frame(card, style="Card.TFrame")
        speed_frame.grid(row=10, column=1, sticky="ew")
        ttk.Scale(speed_frame, from_=2.1, to=2.9, variable=self.speed, command=lambda _: self.update_values()).pack(side="left", fill="x", expand=True)
        self.speed_value = ttk.Label(speed_frame, text="2.33x", style="Card.TLabel", width=6)
        self.speed_value.pack(side="right", padx=(8, 0))

        ttk.Label(card, text="Amplifikasi", style="Card.TLabel").grid(row=11, column=0, sticky="w", pady=5)
        self.volume = tk.DoubleVar(value=-4)
        volume_frame = ttk.Frame(card, style="Card.TFrame")
        volume_frame.grid(row=11, column=1, sticky="ew")
        ttk.Scale(volume_frame, from_=-20, to=20, variable=self.volume, command=lambda _: self.update_values()).pack(side="left", fill="x", expand=True)
        self.volume_value = ttk.Label(volume_frame, text="-4 dB", style="Card.TLabel", width=6)
        self.volume_value.pack(side="right", padx=(8, 0))

        ttk.Label(card, text="Durasi Maks.", style="Card.TLabel").grid(row=12, column=0, sticky="w", pady=5)
        self.duration = tk.IntVar(value=400)
        duration_frame = ttk.Frame(card, style="Card.TFrame")
        duration_frame.grid(row=12, column=1, sticky="ew")
        ttk.Scale(duration_frame, from_=10, to=400, variable=self.duration, command=lambda _: self.update_values()).pack(side="left", fill="x", expand=True)
        self.duration_value = ttk.Label(duration_frame, text="400s", style="Card.TLabel", width=6)
        self.duration_value.pack(side="right", padx=(8, 0))

        self.action = ttk.Button(card, text="Convert & Upload ke Roblox", command=self.start)
        self.action.grid(row=13, column=0, columnspan=2, sticky="ew", pady=(22, 10))
        self.progress = ttk.Progressbar(card, mode="indeterminate")
        self.progress.grid(row=14, column=0, columnspan=2, sticky="ew", pady=5)
        self.status = ttk.Label(card, text="Siap", style="Card.TLabel")
        self.status.grid(row=15, column=0, columnspan=2, sticky="w", pady=(5, 0))
        card.columnconfigure(1, weight=1)

        history_frame = ttk.Frame(container, padding=(0, 16, 0, 0))
        history_frame.pack(fill="both", expand=True)
        ttk.Label(history_frame, text="History", font=("Segoe UI Semibold", 12)).pack(anchor="w", pady=(0, 8))
        self.history = ttk.Treeview(history_frame, columns=("time", "name", "speed", "status", "asset"), show="headings", height=7)
        for key, title, width in (("time", "Waktu", 110), ("name", "Audio", 250), ("speed", "Speed", 65), ("status", "Status", 90), ("asset", "Asset ID", 130)):
            self.history.heading(key, text=title)
            self.history.column(key, width=width, anchor="w")
        self.history.pack(fill="both", expand=True)
        self.load_history()

    def pick_file(self) -> None:
        selected = filedialog.askopenfilename(filetypes=[("Audio", "*.mp3 *.wav *.ogg *.flac")])
        if selected:
            self.file_path = Path(selected)
            self.file_label.configure(text=self.file_path.name)
            self.youtube_url.set("")

    def valid_youtube_url(self) -> bool:
        try:
            parsed = urlparse(self.youtube_url.get().strip())
            host = parsed.hostname.lower() if parsed.hostname else ""
            return parsed.scheme in {"http", "https"} and host in {"youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "music.youtube.com"}
        except ValueError:
            return False

    def detect_youtube(self) -> None:
        value = self.youtube_url.get().strip()
        if not value:
            self.youtube_state.configure(text="")
        elif self.valid_youtube_url():
            self.youtube_state.configure(text="✓ Terdeteksi")
            self.file_path = None
            self.file_label.configure(text="Belum dipilih")
        else:
            self.youtube_state.configure(text="Link salah")

    def set_speed(self, value: float) -> None:
        self.speed.set(value)
        self.update_values()

    def update_values(self) -> None:
        self.speed_value.configure(text=f"{self.speed.get():.2f}x")
        self.volume_value.configure(text=f"{self.volume.get():.0f} dB")
        self.duration_value.configure(text=f"{self.duration.get():.0f}s")

    def load_history(self) -> None:
        try:
            entries = json.loads(HISTORY_PATH.read_text(encoding="utf-8")) if HISTORY_PATH.exists() else []
        except (OSError, json.JSONDecodeError):
            entries = []
        for entry in entries[:50]:
            self.history.insert("", "end", values=(entry["time"], entry["name"], entry["speed"], entry["status"], entry["asset_id"]))

    def record_history(self, name: str, status: str, asset_id: str = "-") -> None:
        entry = {"time": datetime.now().strftime("%d/%m %H:%M"), "name": name, "speed": f"{self.speed.get():.2f}x", "status": status, "asset_id": asset_id}
        try:
            entries = json.loads(HISTORY_PATH.read_text(encoding="utf-8")) if HISTORY_PATH.exists() else []
        except (OSError, json.JSONDecodeError):
            entries = []
        entries.insert(0, entry)
        HISTORY_PATH.write_text(json.dumps(entries[:50], indent=2), encoding="utf-8")
        self.history.insert("", 0, values=(entry["time"], entry["name"], entry["speed"], entry["status"], entry["asset_id"]))

    def set_status(self, text: str) -> None:
        self.after(0, lambda: self.status.configure(text=text))

    def start(self) -> None:
        if self.busy:
            return
        creator_id = self.creator_id.get().strip()
        api_key = self.api_key.get().strip()
        has_youtube = self.valid_youtube_url()
        if not creator_id.isdigit() or not api_key or (not self.file_path and not has_youtube):
            messagebox.showwarning("Data belum lengkap", "Isi ID, API Key, lalu pilih file atau tempel link YouTube.")
            return
        if self.file_path and self.file_path.suffix.lower() not in SUPPORTED:
            messagebox.showerror("Format salah", "Gunakan MP3, WAV, OGG, atau FLAC.")
            return
        if not FFMPEG.exists():
            messagebox.showerror("FFmpeg tidak ditemukan", str(FFMPEG))
            return
        self.busy = True
        self.action.configure(state="disabled")
        self.progress.start(12)
        threading.Thread(target=self.process, args=(creator_id, api_key), daemon=True).start()

    def process(self, creator_id: str, api_key: str) -> None:
        downloaded: Path | None = None
        try:
            OUTPUT_DIR.mkdir(exist_ok=True)
            source = self.file_path
            if self.valid_youtube_url():
                self.set_status("Mengambil audio YouTube...")
                prefix = f"youtube-{uuid.uuid4().hex}"
                template = str(OUTPUT_DIR / f"{prefix}.%(ext)s")
                download_command = [
                    sys.executable, "-m", "yt_dlp", "--no-playlist", "--no-warnings",
                    "-x", "--audio-format", "mp3", "--audio-quality", "0",
                    "--ffmpeg-location", str(FFMPEG.parent), "-o", template,
                ]
                if self.use_browser_cookies.get():
                    download_command.extend(["--cookies-from-browser", self.cookie_browser.get()])
                download_command.append(self.youtube_url.get().strip())
                result = subprocess.run(download_command, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=300)
                matches = list(OUTPUT_DIR.glob(f"{prefix}.*"))
                if result.returncode != 0 or not matches:
                    detail = result.stderr.decode(errors="replace")[-500:]
                    if "HTTP Error 403" in detail and not self.use_browser_cookies.get():
                        detail = "YouTube returned 403. Enable 'Use login', select the browser where you are signed in to YouTube, then retry."
                    raise RuntimeError(f"Gagal mengambil audio YouTube. {detail}")
                downloaded = matches[0]
                source = downloaded
            if source is None:
                raise RuntimeError("Sumber audio tidak ditemukan.")
            display_stem = source.stem if not self.file_path else self.file_path.stem
            output = OUTPUT_DIR / f"{display_stem}-zyron.mp3"
            self.set_status("Mengonversi audio...")
            command = [
                str(FFMPEG), "-nostdin", "-y", "-i", str(source), "-vn",
                "-af", f"asetrate=44100*{self.speed.get():.4f},aresample=44100,volume={self.volume.get():.1f}dB",
                "-t", str(self.duration.get()), "-ar", "44100", "-ac", "2", "-b:a", "192k", str(output),
            ]
            result = subprocess.run(command, capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=300)
            if result.returncode != 0:
                raise RuntimeError("FFmpeg gagal memproses file ini.")

            self.set_status("Mengirim ke Roblox...")
            creator_key = "userId" if self.creator_type.get() == "User" else "groupId"
            request_data = {
                "assetType": "Audio",
                "displayName": display_stem[:50],
                "description": "Uploaded via ZYRON Desktop",
                "creationContext": {"creator": {creator_key: creator_id}},
            }
            body, boundary = multipart({"request": json.dumps(request_data)}, "fileContent", output)
            operation = request_json(
                f"{ROBLOX_API}/assets", api_key, "POST", body,
                f"multipart/form-data; boundary={boundary}",
            )
            operation_id = operation.get("operationId") or operation.get("path", "").split("/")[-1]
            if not operation_id:
                raise RuntimeError("Roblox tidak memberikan Operation ID.")

            for _ in range(60):
                self.set_status("Menunggu moderasi Roblox...")
                time.sleep(2)
                operation = request_json(f"{ROBLOX_API}/operations/{operation_id}", api_key)
                if operation.get("done"):
                    break
            if not operation.get("done"):
                raise RuntimeError("Roblox masih memproses audio. Cek Creator Dashboard nanti.")
            if operation.get("error"):
                raise RuntimeError(operation["error"].get("message", "Roblox menolak upload."))
            asset = operation.get("response", {})
            asset_id = asset.get("assetId", "-")
            moderation = asset.get("moderationResult", {}).get("moderationState", "Unknown")
            if moderation == "Rejected":
                raise RuntimeError(f"Audio ditolak moderasi Roblox. Asset ID: {asset_id}")
            self.after(0, lambda: self.record_history(display_stem, moderation, asset_id))
            self.after(0, lambda: messagebox.showinfo("Upload berhasil", f"Asset ID: {asset_id}\nStatus: {moderation}"))
            self.set_status(f"Selesai — Asset ID {asset_id}")
        except Exception as error:
            self.set_status("Gagal")
            error_message = str(error)
            self.after(0, lambda message=error_message: messagebox.showerror("Proses gagal", message))
        finally:
            if downloaded and downloaded.exists():
                downloaded.unlink(missing_ok=True)
            self.busy = False
            self.after(0, self.progress.stop)
            self.after(0, lambda: self.action.configure(state="normal"))


if __name__ == "__main__":
    ZyronApp().mainloop()
