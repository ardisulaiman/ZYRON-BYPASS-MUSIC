import json
import os
import queue
import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog
import requests
from core import multipart

ROOT = Path(__file__).resolve().parent
FF = ROOT / "tools" / "ffmpeg.exe"
DENO = ROOT / "runtime" / "Scripts" / "deno.exe"
if not DENO.exists():
    DENO = Path(sys.executable).parent / "deno.exe"
OUT = ROOT / "output"
FLAGS = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
API = "https://apis.roblox.com/assets/v1"
PERMS = "https://apis.roblox.com/asset-permissions-api/v1/assets/permissions"

def short_title(title):
    title = re.sub(r"(?i)[\[(](?:official[^)\]]*|lyrics?[^)\]]*|audio|music video|hd|4k)[)\]]", "", title)
    title = re.sub(r"\s+", " ", title).strip(" -_|")
    return (title[:31].rstrip() + "…") if len(title) > 32 else (title or "Audio")

def youtube_url(s):
    from urllib.parse import urlparse
    try:
        p = urlparse(s)
        return p.scheme in ("https", "http") and (p.hostname or "").lower() in (
            "youtube.com", "www.youtube.com", "m.youtube.com", "music.youtube.com", "youtu.be")
    except ValueError:
        return False

def ytdlp(args, browser=None):
    cmd = [sys.executable.replace("pythonw.exe", "python.exe"), "-m", "yt_dlp",
           "--ignore-config", "--no-playlist", "--js-runtimes", "deno:" + str(DENO),
           "--ffmpeg-location", str(FF)]
    if browser:
        cmd += ["--cookies-from-browser", browser]
    r = subprocess.run(cmd + args, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", creationflags=FLAGS, timeout=360)
    if r.returncode:
        raise RuntimeError(r.stderr[-900:].strip() or "yt-dlp gagal")
    return r.stdout

def cloud(method, url, key, **kwargs):
    r = requests.request(method, url, headers={"x-api-key": key}, timeout=120, **kwargs)
    if not r.ok:
        raise RuntimeError("Roblox HTTP " + str(r.status_code) + ": " + r.text[:600])
    return r.json()

def upload(path, title, kind, creator, key, on_status=None):
    data = {"assetType": "Audio", "displayName": title[:50], "description": "Uploaded via ZYRON",
            "creationContext": {"creator": {("userId" if kind == "User" else "groupId"): creator}}}
    body, boundary = multipart({"request": json.dumps(data)}, "fileContent", path)
    class UploadBody:
        def __len__(self):
            return len(body)

        def __iter__(self):
            last = -1
            for offset in range(0, len(body), 256 * 1024):
                end = min(offset + 256 * 1024, len(body))
                yield body[offset:end]
                percent = int(end * 100 / len(body))
                if on_status and percent != last:
                    on_status(f"Mengunggah {percent}%")
                    last = percent
            if on_status:
                on_status("Menunggu Roblox")
    r = requests.post(API + "/assets", headers={"x-api-key": key,
        "Content-Type": "multipart/form-data; boundary=" + boundary},
        data=UploadBody() if on_status else body, timeout=120)
    if not r.ok:
        raise RuntimeError("Upload HTTP " + str(r.status_code) + ": " + r.text[:600])
    op = r.json()
    opid = op.get("operationId") or op.get("path", "").split("/")[-1
    ]
    if not opid:
        raise RuntimeError("Operation ID tidak tersedia")
    if on_status:
        on_status("Menunggu Roblox")
    for _ in range(90):
        time.sleep(2)
        op = cloud("GET", API + "/operations/" + str(opid), key)
        if op.get("done"):
            if op.get("error"):
                raise RuntimeError(str(op["error"]))
            result = op.get("response", {})
            asset = result.get("assetId")
            if not asset:
                raise RuntimeError("Asset ID tidak tersedia")
            return str(asset), result.get("moderationResult", {}).get("moderationState", "Unknown")
    raise RuntimeError("Masih diproses Roblox. Periksa Creator Dashboard sebelum mengulang.")

def parse_target(value, default):
    value = value.strip()
    match = re.fullmatch(r"(?i)(user|player|group|community|universe)\s*:\s*(\d+)", value)
    if match:
        kind = {"player": "User", "community": "Group"}.get(match[1].lower(), match[1].capitalize())
        return kind, match[2]
    match = re.fullmatch(r"(?i)https?://(?:www\.)?roblox\.com/(users|groups|communities)/(\d+)(?:/[^?#]*)?(?:[?#].*)?", value)
    if match:
        return ("User" if match[1].lower() == "users" else "Group"), match[2]
    if value.isdigit():
        return default, value
    raise ValueError("Gunakan ID, player:ID, community:ID, universe:ID, atau link profil/grup Roblox.")

def grant(ids, kind, target, key):
    return cloud("PATCH", PERMS, key, json={"subjectType": kind, "subjectId": target,
        "action": "Use", "requests": [{"assetId": int(a)} for a in ids]})

class App(tk.Tk):
    def dark_theme(self):
        bg, panel, field = "#101114", "#191b20", "#242730"
        fg, muted, accent = "#f0f1f4", "#a8adba", "#315ddb"
        self.configure(bg=bg)
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(".", background=bg, foreground=fg, font=("Segoe UI", 10))
        style.configure("TFrame", background=bg)
        style.configure("TLabelframe", background=panel, bordercolor="#343842", relief="solid")
        style.configure("TLabelframe.Label", background=panel, foreground=fg)
        style.configure("TLabel", background=bg, foreground=fg)
        style.configure("Panel.TLabel", background=panel, foreground=muted)
        style.configure("TEntry", fieldbackground=field, foreground=fg, insertcolor=fg,
                        bordercolor="#454956", padding=7)
        style.map("TEntry", fieldbackground=[("readonly", field)], foreground=[("disabled", muted)])
        style.configure("TCombobox", fieldbackground=field, background=field,
                        foreground=fg, arrowcolor=fg, bordercolor="#454956", padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", field)],
                  foreground=[("readonly", fg)], selectbackground=[("readonly", field)],
                  selectforeground=[("readonly", fg)])
        self.option_add("*TCombobox*Listbox.background", field)
        self.option_add("*TCombobox*Listbox.foreground", fg)
        self.option_add("*TCombobox*Listbox.selectBackground", accent)
        style.configure("TButton", background=accent, foreground=fg, padding=(10, 7), borderwidth=0)
        style.map("TButton", background=[("active", "#416eea"), ("disabled", "#343844")],
                  foreground=[("disabled", muted)])
        style.configure("TCheckbutton", background=panel, foreground=fg)
        style.map("TCheckbutton", background=[("active", panel)], foreground=[("active", fg)])
        style.configure("Treeview", background=field, fieldbackground=field, foreground=fg,
                        bordercolor="#343842", rowheight=28)
        style.configure("Treeview.Heading", background=panel, foreground=fg, padding=6)
        style.map("Treeview", background=[("selected", accent)], foreground=[("selected", fg)])
        style.configure("TScrollbar", background=field, troughcolor=panel, arrowcolor=fg)
        if os.name == "nt":
            try:
                import ctypes
                self.update_idletasks()
                hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
                value = ctypes.c_int(1)
                ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(value), ctypes.sizeof(value))
            except Exception:
                pass

    def paste_key(self):
        try:
            value = self.clipboard_get().strip()
            if value:
                self.key.set(value)
                self.key_entry.focus_set()
                self.key_entry.icursor("end")
        except tk.TclError:
            messagebox.showinfo("API Key", "Clipboard kosong atau tidak berisi teks.", parent=self)

    def toggle_key(self):
        visible = self.key_entry.cget("show") == ""
        self.key_entry.configure(show="•" if visible else "")
        self.show_key.configure(text="Lihat" if visible else "Sembunyikan")

    def __init__(self):
        super().__init__()
        self.title("ZYRON Batch Audio")
        self.geometry("960x780")
        self.minsize(780, 640)
        self.dark_theme()
        self.events = queue.Queue()
        self.busy = False
        self.rows = {}
        self.pending = None
        self.last_text = ""
        self.auto = tk.BooleanVar(value=True)
        self.login = tk.BooleanVar(value=False)
        self.browser = tk.StringVar(value="edge")
        self.kind = tk.StringVar(value="User")
        self.creator = tk.StringVar()
        self.key = tk.StringVar()
        self.target = tk.StringVar()
        self.permit = tk.BooleanVar(value=False)
        self.target_kind = tk.StringVar(value="Universe")
        self.speed = tk.StringVar(value="2.33")
        self.volume = tk.StringVar(value="-4")
        self.duration = tk.StringVar(value="400")
        self.status = tk.StringVar(value="Siap")
        root = ttk.Frame(self, padding=16)
        root.pack(fill="both", expand=True)
        ttk.Label(root, text="ZYRON  /  Batch Audio", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        acct = ttk.LabelFrame(root, text="Akun Roblox", padding=10)
        acct.pack(fill="x", pady=8)
        ttk.Label(acct,text="Tipe").grid(row=0,column=0,sticky="w",padx=4)
        ttk.Label(acct,text="Creator ID").grid(row=0,column=1,sticky="w",padx=4)
        ttk.Label(acct,text="API Key").grid(row=0,column=2,sticky="w",padx=4)
        ttk.Combobox(acct, textvariable=self.kind, values=("User", "Group"), state="readonly", width=8).grid(row=1,column=0,padx=4,sticky="ew")
        ttk.Entry(acct, textvariable=self.creator, width=15).grid(row=1,column=1,padx=4,sticky="ew")
        self.key_entry = ttk.Entry(acct, textvariable=self.key, show="•")
        self.key_entry.grid(row=1,column=2,padx=4,sticky="ew")
        ttk.Button(acct,text="Paste",command=self.paste_key).grid(row=1,column=3,padx=4)
        self.show_key = ttk.Button(acct,text="Lihat",command=self.toggle_key)
        self.show_key.grid(row=1,column=4,padx=4)
        acct.columnconfigure(2,weight=1)
        box = ttk.LabelFrame(root, text="Link YouTube · satu per baris", padding=10)
        box.pack(fill="x")
        self.links = tk.Text(box,height=4,wrap="none",font=("Consolas",10),
                             bg="#242730",fg="#f0f1f4",insertbackground="#ffffff",
                             selectbackground="#315ddb",relief="flat",padx=8,pady=6)
        self.links.pack(fill="x")
        self.links.bind("<<Modified>>", self.changed)
        bar = ttk.Frame(box)
        bar.pack(fill="x",pady=5)
        ttk.Checkbutton(bar,text="Auto deteksi",variable=self.auto).pack(side="left")
        ttk.Checkbutton(bar,text="Use login",variable=self.login).pack(side="left",padx=8)
        ttk.Combobox(bar,textvariable=self.browser,values=("edge","chrome","firefox"),state="readonly",width=8).pack(side="left")
        self.detect_btn = ttk.Button(bar,text="Deteksi judul",command=self.detect)
        self.detect_btn.pack(side="right")
        self.file_btn = ttk.Button(bar,text="Tambah file",command=self.files)
        self.file_btn.pack(side="right",padx=6)
        frame = ttk.Frame(root)
        frame.pack(fill="both",expand=True,pady=8)
        self.tree = ttk.Treeview(frame,columns=("title","source","status","asset"),show="headings",height=7)
        for col, name, width in (("title","Judul singkat",210),("source","Sumber",180),("status","Status",150),("asset","Asset ID",110)):
            self.tree.heading(col,text=name)
            self.tree.column(col,width=width,stretch=True)
        scroll = ttk.Scrollbar(frame,orient="vertical",command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left",fill="both",expand=True)
        scroll.pack(side="right",fill="y")
        self.tree.bind("<Double-1>",self.edit)
        tools = ttk.Frame(root)
        tools.pack(fill="x")
        ttk.Button(tools,text="Edit judul",command=self.edit).pack(side="left")
        ttk.Button(tools,text="Hapus pilihan",command=self.remove).pack(side="left",padx=5)
        settings = ttk.LabelFrame(root,text="Konversi",padding=8)
        settings.pack(fill="x",pady=6)
        for label,var in (("Speed",self.speed),("dB",self.volume),("Durasi maks. (s)",self.duration)):
            ttk.Label(settings,text=label).pack(side="left",padx=4)
            ttk.Entry(settings,textvariable=var,width=7).pack(side="left",padx=4)
        perms = ttk.LabelFrame(root,text="Izin penggunaan Roblox",padding=8)
        perms.pack(fill="x")
        ttk.Checkbutton(perms,text="Beri akses setelah upload",variable=self.permit).pack(side="left")
        ttk.Combobox(perms,textvariable=self.target_kind,values=("Universe","Group","User"),state="readonly",width=10).pack(side="left",padx=5)
        ttk.Entry(perms,textvariable=self.target,width=18).pack(side="left")
        ttk.Label(perms,text="ID / link target").pack(side="left",padx=5)
        ttk.Button(perms,text="Deteksi target",command=self.detect_target).pack(side="left",padx=5)
        bottom = ttk.Frame(root)
        bottom.pack(fill="x",pady=8)
        self.run_btn = ttk.Button(bottom,text="Convert & Upload Semua",command=self.start)
        self.run_btn.pack(side="right")
        ttk.Label(bottom,textvariable=self.status,wraplength=530).pack(side="left",fill="x",expand=True)
        self.after(100,self.drain)

    def drain(self):
        try:
            while True:
                fn,args,kwargs = self.events.get_nowait()
                fn(*args,**kwargs)
        except queue.Empty:
            pass
        self.after(100,self.drain)

    def post(self,fn,*args,**kwargs):
        self.events.put((fn,args,kwargs))

    def changed(self,event=None):
        if not self.links.edit_modified():
            return
        self.links.edit_modified(False)
        if self.pending:
            self.after_cancel(self.pending)
        if self.auto.get():
            self.pending = self.after(1200,self.detect)

    def setbusy(self,b):
        self.busy = b
        for btn in (self.detect_btn,self.file_btn,self.run_btn):
            btn.configure(state="disabled" if b else "normal")

    def add(self,source,title,status):
        row = self.tree.insert("","end",values=(title,source,status,""))
        self.rows[row] = {"source":source,"title":title}
        return row

    def update_row(self,row,**changes):
        if row not in self.rows:
            return
        self.rows[row].update(changes)
        d = self.rows[row]
        self.tree.item(row,values=(d["title"],d["source"],d.get("status",""),d.get("asset","")))

    def detect(self):
        self.pending = None
        if self.busy:
            return
        lines = list(dict.fromkeys(x.strip() for x in self.links.get("1.0","end").splitlines() if x.strip()))
        invalid = [x for x in lines if not youtube_url(x)]
        if invalid:
            self.status.set("Ada link YouTube tidak valid. Periksa tiap baris.")
            return
        existing = {d["source"] for d in self.rows.values()}
        todo = [x for x in lines if x not in existing]
        if not todo:
            return
        browser = self.browser.get() if self.login.get() else None
        self.setbusy(True)
        def worker():
            for url in todo:
                try:
                    self.post(self.status.set,"Mendeteksi " + url)
                    info = json.loads(ytdlp(["--skip-download","--dump-single-json",url],browser))
                    self.post(self.add,url,short_title(info.get("title","Audio")),"Siap")
                except Exception as e:
                    self.post(self.add,url,short_title(url),"Deteksi gagal: " + str(e)[:180])
            self.post(self.setbusy,False)
            self.post(self.status.set,"Deteksi selesai. Klik dua kali judul untuk edit.")
        threading.Thread(target=worker,daemon=True).start()

    def files(self):
        for path in filedialog.askopenfilenames(filetypes=[("Audio","*.mp3 *.wav *.ogg *.flac")]):
            if path not in {d["source"] for d in self.rows.values()}:
                self.add(path,short_title(Path(path).stem),"Siap")

    def edit(self,event=None):
        selected = self.tree.selection()
        if not selected or self.busy:
            return
        row = selected[0]
        title = simpledialog.askstring("Edit judul","Judul Roblox (maks. 50 karakter)",
                                       initialvalue=self.rows[row]["title"],parent=self)
        if title and title.strip():
            self.update_row(row,title=title.strip()[:50])

    def remove(self):
        if self.busy:
            return
        for row in self.tree.selection():
            self.tree.delete(row)
            self.rows.pop(row,None)

    def detect_target(self):
        try:
            kind, target = parse_target(self.target.get(), self.target_kind.get())
            self.target_kind.set(kind)
            self.target.set(target)
            self.status.set("Target terdeteksi " + kind + " " + target + ". Izin diperiksa saat diberikan.")
        except ValueError as e:
            messagebox.showerror("Target", str(e))

    def start(self):
        if self.busy or not self.rows:
            return
        key, creator = self.key.get().strip(), self.creator.get().strip()
        kind = self.kind.get()
        target_kind, target = self.target_kind.get(), self.target.get().strip()
        permit = self.permit.get()
        if permit:
            try:
                target_kind, target = parse_target(target, target_kind)
                self.target_kind.set(target_kind)
                self.target.set(target)
            except ValueError as e:
                messagebox.showerror("Target", str(e))
                return
        try:
            speed, volume, duration = float(self.speed.get()), float(self.volume.get()), int(self.duration.get())
            if not (0.5 <= speed <= 4 and -30 <= volume <= 20 and 1 <= duration <= 400):
                raise ValueError()
        except ValueError:
            messagebox.showerror("Konversi","Speed 0.5–4, dB -30–20, durasi 1–400.")
            return
        if not key or not creator.isdigit() or (permit and not target.isdigit()):
            messagebox.showerror("Data belum lengkap","Isi API key, Creator ID, dan ID target jika izin diaktifkan.")
            return
        todo = [(r,d.copy()) for r,d in self.rows.items() if not d.get("asset")]
        if not todo:
            return
        if not messagebox.askyesno("Konfirmasi","Upload " + str(len(todo)) + " audio ke Roblox?" +
            ("\nBerikan izin Use ke " + target_kind + " " + target + " setelah upload." if permit else "") +
            "\nPastikan lo punya hak atas semua audio."):
            return
        browser = self.browser.get() if self.login.get() else None
        self.setbusy(True)
        def worker():
            OUT.mkdir(exist_ok=True)
            for row,d in todo:
                temp = None
                try:
                    self.post(self.update_row,row,status="Memproses")
                    source = d["source"]
                    uid = uuid.uuid4().hex
                    if youtube_url(source):
                        ytdlp(["-f","bestaudio","-o",str(OUT / (uid + ".%(ext)s")),source],browser)
                        matches = list(OUT.glob(uid + ".*"))
                        if not matches:
                            raise RuntimeError("File unduhan tidak ditemukan")
                        temp = matches[0]
                        source = str(temp)
                    dest = OUT / (uid + ".mp3")
                    r = subprocess.run([str(FF),"-nostdin","-y","-i",source,"-vn","-af",
                        f"asetrate=44100*{speed},aresample=44100,volume={volume}dB",
                        "-t",str(duration),"-ar","44100","-ac","2","-b:a","192k",str(dest)],
                        capture_output=True,creationflags=FLAGS,timeout=300)
                    if r.returncode:
                        raise RuntimeError("FFmpeg gagal")
                    self.post(self.update_row,row,status="Upload")
                    asset, moderation = upload(dest,d["title"],kind,creator,key)
                    self.post(self.update_row,row,asset=asset,status=moderation)
                    if permit and moderation != "Rejected":
                        try:
                            response = grant([asset],target_kind,target,key)
                            ok = str(asset) in [str(x) for x in response.get("successAssetIds",[])]
                            self.post(self.update_row,row,status=moderation + (" / Izin OK" if ok else " / Izin gagal: " + str(response.get("errors",""))[:100]))
                        except Exception as e:
                            self.post(self.update_row,row,status="Izin gagal: " + str(e)[:120])
                except Exception as e:
                    self.post(self.update_row,row,status="Gagal: " + str(e)[:160])
                finally:
                    if temp:
                        temp.unlink(missing_ok=True)
            self.post(self.setbusy,False)
            self.post(self.status.set,"Batch selesai. Periksa status setiap audio.")
        threading.Thread(target=worker,daemon=True).start()

if __name__ == "__main__":
    App().mainloop()

