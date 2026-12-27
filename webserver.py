import base64
import json
import os
import re
import secrets
import sqlite3
import subprocess
import threading
import time
import uuid
import webbrowser
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse
import app as audio

ROOT = Path(__file__).resolve().parent
WEB = ROOT / "web"
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)
DB = DATA / "library.sqlite3"
TEMP = DATA / "temp"
TEMP.mkdir(exist_ok=True)
TOKEN = secrets.token_urlsafe(32)
JOBS = {}
LOCK = threading.Lock()
GENRES = ("BKB INDO", "BKB ENGLISH", "RNB", "Pop", "Hip Hop", "EDM", "Dangdut", "Other")

def compact_title(value):
    text = re.sub(r"(?i)[\[(](?:official[^)\]]*|lyrics?[^)\]]*|audio|music video|hd|4k)[)\]]", "", str(value))
    text = re.sub(r"\s+", " ", text).strip(" -_|")
    def abbreviate(part):
        words = re.findall(r"[^\W\d_]+", part, re.UNICODE)
        if 2 <= len(words) <= 4 and re.fullmatch(r"[\w\s]+", part) and words[0].upper() != "DJ":
            return "".join(w[0].upper() for w in words)
        return part
    parts = re.split(r"\s+[-–—]\s+", text)
    result = " - ".join(abbreviate(p.strip()) for p in parts)
    return (result[:31].rstrip() + "…") if len(result) > 32 else (result or "Audio")

def supported_url(value):
    try:
        p = urlparse(value)
        return audio.youtube_url(value) or (p.scheme in ("http", "https") and
            (p.hostname or "").lower() in ("tiktok.com", "www.tiktok.com", "m.tiktok.com",
                                           "vm.tiktok.com", "vt.tiktok.com"))
    except ValueError:
        return False

def detect_genre(title, info=None):
    info = info or {}
    text = " ".join([str(title), str(info.get("description") or "")[:1500],
                     " ".join(map(str, info.get("tags") or [])),
                     " ".join(map(str, info.get("categories") or []))]).lower().replace("_", " ")
    def has(pattern):
        return re.search(pattern, text, re.I) is not None
    if has(r"\b(r\s*&\s*b|rnb|r and b|rhythm and blues)\b"):
        return "RNB"
    if has(r"\b(bkb|break\s*beat|breakbeat|funkot)\b"):
        if has(r"\b(indo|indonesia|indo remix|bahasa|sayang|cinta|malam|rindu|galau)\b"):
            return "BKB INDO"
        if has(r"\b(english|barat|love|heart|night|baby|dance|remix english)\b"):
            return "BKB ENGLISH"
        return "Other"
    if has(r"\b(dangdut|koplo)\b"):
        return "Dangdut"
    if has(r"\b(hip[ -]?hop|rap|trap|drill)\b"):
        return "Hip Hop"
    if has(r"\b(edm|house|techno|dubstep|trance)\b"):
        return "EDM"
    if has(r"\b(pop)\b"):
        return "Pop"
    return "Other"

@contextmanager
def db():
    c = sqlite3.connect(DB, timeout=30)
    c.row_factory = sqlite3.Row
    try:
        with c:
            yield c
    finally:
        c.close()

def init():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS assets (
            id TEXT PRIMARY KEY, title TEXT NOT NULL, source TEXT, status TEXT,
            created TEXT, permissions TEXT DEFAULT '[]')""")
        columns = {r["name"] for r in c.execute("PRAGMA table_info(assets)")}
        if "genre" not in columns:
            c.execute("ALTER TABLE assets ADD COLUMN genre TEXT DEFAULT 'Other'")
            for row in c.execute("SELECT id,title FROM assets").fetchall():
                c.execute("UPDATE assets SET genre=? WHERE id=?", (detect_genre(row["title"]), row["id"]))
        if "original_title" not in columns:
            c.execute("ALTER TABLE assets ADD COLUMN original_title TEXT")
    history = ROOT / "history.json"
    if history.exists():
        try:
            entries = json.loads(history.read_text(encoding="utf-8-sig"))
            for e in entries:
                if str(e.get("asset_id", "")).isdigit():
                    save(str(e["asset_id"]), e.get("name", "Audio"), "Riwayat lama",
                         e.get("status", "Unknown"))
        except (ValueError, OSError, TypeError):
            pass

def save(asset, title, source, status, genre=None, original_title=None):
    genre = genre if genre in GENRES else detect_genre(title)
    with db() as c:
        c.execute("INSERT OR IGNORE INTO assets(id,title,source,status,created,genre,original_title) VALUES(?,?,?,?,?,?,?)",
                  (asset, title, source, status, time.strftime("%Y-%m-%d %H:%M"), genre, original_title))

def job(fn):
    jid = uuid.uuid4().hex
    with LOCK:
        expired = [k for k,v in JOBS.items() if v["state"] != "running" and
                   time.monotonic() - v["created"] > 3600]
        for k in expired:
            del JOBS[k]
        JOBS[jid] = {"state":"running", "items":[], "stages":{}, "message":"Memproses",
                     "created":time.monotonic()}
    def progress(item):
        with LOCK:
            if item.get("phase"):
                JOBS[jid]["stages"][item.get("source", "")] = item
            else:
                JOBS[jid]["stages"].pop(item.get("source", ""), None)
                JOBS[jid]["items"].append(item)
    def run():
        try:
            fn(progress)
            with LOCK:
                JOBS[jid].update(state="done", message="Selesai")
        except Exception as e:
            with LOCK:
                JOBS[jid].update(state="error", message=str(e)[:700])
    threading.Thread(target=run, daemon=True).start()
    return jid

def safe_error(e, key=""):
    msg = str(e)
    if "confirm you" in msg.lower() and "bot" in msg.lower():
        return "YouTube meminta login. Aktifkan login browser dengan akun yang berwenang, lalu coba lagi."
    if "403" in msg or "forbidden" in msg.lower():
        return "Layanan menolak akses (403). Coba lagi nanti atau gunakan file audio lokal yang berhak lo pakai."
    if "bad record mac" in msg.lower() or "ssl" in msg.lower():
        return "Koneksi TLS gagal. Periksa jaringan lalu coba lagi."
    return (msg.replace(key, "[redacted]") if key else msg)[:500]

def download_media(src, prefix, report, browser=None):
    cmd = [str(Path(audio.sys.executable).with_name("python.exe")), "-m", "yt_dlp",
           "--ignore-config", "--no-playlist", "--js-runtimes", "deno:" + str(audio.DENO),
           "--ffmpeg-location", str(audio.FF), "--newline", "--progress",
           "--progress-template", "download:ZYPROGRESS:%(progress._percent_str)s",
           "--no-warnings", "--retries", "2", "--fragment-retries", "2",
           "--socket-timeout", "20", "-f", "bestaudio", "-o", str(prefix) + "-src.%(ext)s"]
    if browser in ("edge", "chrome", "firefox"):
        cmd += ["--cookies-from-browser", browser]
    cmd.append(src)
    lines = deque(maxlen=15)
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", creationflags=audio.FLAGS)
    timer = threading.Timer(360, proc.kill)
    timer.start()
    last = 0
    try:
        for line in proc.stdout:
            line = line.strip()
            if line.startswith("ZYPROGRESS:"):
                if time.monotonic() - last > 1:
                    report("Mengunduh " + line.split(":", 1)[1].strip())
                    last = time.monotonic()
            else:
                lines.append(line)
        code = proc.wait()
    finally:
        timer.cancel()
        proc.stdout.close()
    if code:
        detail = " ".join(lines)
        if "confirm you" in detail.lower() and "bot" in detail.lower():
            raise ValueError("YouTube meminta login. Aktifkan login browser jika akun lo berwenang.")
        if "403" in detail or "Forbidden" in detail:
            raise ValueError("Layanan menolak unduhan (403). Coba lagi atau gunakan file lokal yang berhak lo pakai.")
        raise ValueError(detail[-500:] or "Unduhan gagal atau melewati batas waktu.")
    matches = [f for f in prefix.parent.glob(prefix.name + "-src.*") if f.suffix != ".part"]
    if not matches:
        raise ValueError("File unduhan tidak ditemukan.")
    return matches[0]

def upload_batch(p, progress):
    key = p.get("key", "").strip()
    creator = str(p.get("creator", ""))
    kind = p.get("kind", "User")
    if not key or not creator.isdigit() or kind not in ("User", "Group"):
        raise ValueError("API key dan Creator ID wajib diisi.")
    speed = float(p.get("speed", 2.33))
    volume = float(p.get("volume", -4))
    duration = int(p.get("duration", 400))
    if not (0.5 <= speed <= 4 and -30 <= volume <= 20 and 1 <= duration <= 400):
        raise ValueError("Pengaturan konversi tidak valid.")
    items = p.get("items", [])[:100]
    def process(pair):
        index, item = pair
        src = item.get("source", "")
        title = audio.short_title(item.get("title", "Audio"))
        def report(phase):
            progress({"phase":phase, "source":src, "index":index+1, "total":len(items), "title":title})
        uid = uuid.uuid4().hex
        downloaded = None
        local = False
        dest = TEMP / (uid + ".mp3")
        try:
            if supported_url(src):
                report("Mengunduh")
                downloaded = download_media(src, TEMP / uid, report, p.get("browser"))
                source = str(downloaded)
            elif re.fullmatch(r"[a-f0-9]{32}\.(mp3|wav|ogg|flac)", src):
                source = str(TEMP / src)
                downloaded = TEMP / src
                local = True
                if not downloaded.is_file():
                    raise ValueError("File lokal tidak ditemukan")
            else:
                raise ValueError("Sumber tidak valid")
            report("Mengonversi")
            r = subprocess.run([str(audio.FF),"-nostdin","-y","-i",source,"-vn",
                "-af",f"asetrate=44100*{speed},aresample=44100,volume={volume}dB",
                "-t",str(duration),"-ar","44100","-ac","2","-b:a","192k",str(dest)],
                capture_output=True, creationflags=audio.FLAGS, timeout=300)
            if r.returncode:
                raise ValueError("Konversi FFmpeg gagal")
            report("Mengunggah ke Roblox")
            asset, status = audio.upload(dest, title, kind, creator, key, on_status=report)
            save(asset, title, src if supported_url(src) else "File lokal", status,
                 item.get("genre"), item.get("original_title"))
            progress({"source":src, "title":title, "id":asset, "status":status})
            if local and downloaded:
                downloaded.unlink(missing_ok=True)
        except Exception as e:
            progress({"source":src, "title":title, "error":safe_error(e,key)})
        finally:
            dest.unlink(missing_ok=True)
            if downloaded and not local:
                downloaded.unlink(missing_ok=True)
    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(process, enumerate(items)))

def grant_batch(p, progress):
    key = p.get("key", "").strip()
    kind, target = audio.parse_target(str(p.get("target","")), p.get("kind","Universe"))
    if not key or not target.isdigit() or kind not in ("User","Group","Universe"):
        raise ValueError("API key dan target valid diperlukan.")
    ids = [str(x) for x in p.get("ids", []) if str(x).isdigit()][:100]
    with db() as c:
        known = {r["id"] for r in c.execute("SELECT id FROM assets")}
    for asset in ids:
        try:
            if asset not in known:
                raise ValueError("Aset tidak ada di library")
            res = audio.grant([asset], kind, target, key)
            if asset not in [str(x) for x in res.get("successAssetIds", [])]:
                raise ValueError(str(res.get("errors", "Izin ditolak")))
            with db() as c:
                row = c.execute("SELECT permissions FROM assets WHERE id=?", (asset,)).fetchone()
                perms = json.loads(row["permissions"])
                entry = {"kind":kind, "target":target}
                if entry not in perms:
                    perms.append(entry)
                c.execute("UPDATE assets SET permissions=? WHERE id=?", (json.dumps(perms), asset))
            progress({"id":asset, "status":"Use diberikan"})
        except Exception as e:
            progress({"id":asset, "error":safe_error(e,key)})

class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, obj, content_type="application/json"):
        body = json.dumps(obj).encode() if content_type == "application/json" else obj
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.end_headers()
        self.wfile.write(body)

    def valid_host(self):
        return self.headers.get("Host","") in self.server.allowed_hosts

    def do_GET(self):
        if not self.valid_host():
            return self.reply(403, {"error":"Host ditolak"})
        path = urlparse(self.path).path
        files = {"/":("index.html","text/html; charset=utf-8"),
                 "/style.css":("style.css","text/css; charset=utf-8"),
                 "/ui.js":("ui.js","text/javascript; charset=utf-8")}
        if path in files:
            name, mime = files[path]
            return self.reply(200, (WEB / name).read_bytes(), mime)
        if self.headers.get("X-Zyron-Token") != TOKEN:
            return self.reply(403, {"error":"Token diperlukan"})
        if path == "/api/session":
            return self.reply(200, {"ok":True})
        if path == "/api/library":
            with db() as c:
                rows = [dict(r) for r in c.execute("SELECT * FROM assets ORDER BY created DESC")]
            for r in rows:
                r["permissions"] = json.loads(r["permissions"])
                r["display_title"] = compact_title(r["title"])
            return self.reply(200, rows)
        if path.startswith("/api/jobs/"):
            with LOCK:
                state = JOBS.get(path.split("/")[-1])
                state = json.loads(json.dumps(state)) if state else None
            return self.reply(200 if state else 404, state or {"error":"Job tidak ditemukan"})
        return self.reply(404, {"error":"Tidak ditemukan"})

    def do_POST(self):
        if not self.valid_host() or self.headers.get("X-Zyron-Token") != TOKEN:
            return self.reply(403, {"error":"Akses ditolak"})
        try:
            length = int(self.headers.get("Content-Length", "0"))
            path = urlparse(self.path).path
            if path == "/api/file":
                if length < 1 or length > 100 * 1024 * 1024:
                    raise ValueError("Maksimal 100 MB per file")
                ext = Path(self.headers.get("X-File-Name","")).suffix.lower()
                if ext not in {".mp3", ".wav", ".ogg", ".flac"}:
                    raise ValueError("Format tidak didukung")
                name = uuid.uuid4().hex + ext
                with (TEMP / name).open("wb") as f:
                    remaining = length
                    while remaining:
                        chunk = self.rfile.read(min(1024 * 1024, remaining))
                        if not chunk:
                            raise ValueError("Transfer file terputus.")
                        f.write(chunk)
                        remaining -= len(chunk)
                return self.reply(200, {"source":name})
            if length > 1024 * 1024:
                raise ValueError("Request terlalu besar")
            p = json.loads(self.rfile.read(length) or b"{}")
            if path == "/api/detect":
                urls = list(dict.fromkeys(p.get("urls", [])))[:100]
                def detect(progress):
                    def one(url):
                        try:
                            if not supported_url(url):
                                raise ValueError("Link YouTube/TikTok tidak valid")
                            browser = p.get("browser")
                            browser = browser if browser in ("edge", "chrome", "firefox") else None
                            info = json.loads(audio.ytdlp(["--skip-download","--dump-single-json",url], browser))
                            title = info.get("title","Audio")
                            progress({"source":url, "title":compact_title(title), "original_title":title,
                                      "genre":detect_genre(title, info)})
                        except Exception as e:
                            progress({"source":url, "error":safe_error(e)})
                    with ThreadPoolExecutor(max_workers=2) as pool:
                        list(pool.map(one, urls))
                return self.reply(200, {"job":job(detect)})
            if path == "/api/upload":
                return self.reply(200, {"job":job(lambda progress:upload_batch(p,progress))})
            if path == "/api/grant":
                return self.reply(200, {"job":job(lambda progress:grant_batch(p,progress))})
            if path == "/api/import":
                for row in p.get("rows", [])[:1000]:
                    asset = str(row.get("id",""))
                    if asset.isdigit():
                        save(asset, audio.short_title(str(row.get("title","Audio"))), "Impor", "Imported")
                return self.reply(200, {"ok":True})
            if path == "/api/genre":
                asset, genre = str(p.get("id","")), p.get("genre")
                if not asset.isdigit() or genre not in GENRES:
                    raise ValueError("Genre atau Asset ID tidak valid")
                with db() as c:
                    c.execute("UPDATE assets SET genre=? WHERE id=?", (genre, asset))
                return self.reply(200, {"ok":True})
            if path == "/api/classify":
                title = str(p.get("title",""))
                return self.reply(200, {"genre":detect_genre(title), "title":compact_title(title)})
            if path == "/api/stop":
                self.reply(200, {"ok":True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return
            return self.reply(404, {"error":"Tidak ditemukan"})
        except Exception as e:
            return self.reply(400, {"error":"Permintaan gagal: " + str(e)[:200]})

def main():
    init()
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    port = server.server_address[1]
    server.allowed_hosts = {f"127.0.0.1:{port}"}
    # The token is delivered only in the URL fragment, which never reaches HTTP logs.
    webbrowser.open(f"http://127.0.0.1:{port}/#token={TOKEN}")
    server.serve_forever()

if __name__ == "__main__":
    main()

