# -*- coding: utf-8 -*-
"""Local music API server for the ViceHook LocalRadio mod.

Serves a minimal NetEase-compatible HTTPS API on 127.0.0.1:443 so the patched
LocalRadio.asi plays files from the local music folder without contacting
music.163.com.
"""
import io
import json
import mimetypes
import os
import re
import ssl
import struct
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

try:
    from PIL import Image
    _HAS_PIL = True
except Exception:
    _HAS_PIL = False

ROOT = os.path.dirname(os.path.abspath(__file__))
DEFAULT_MUSIC_DIR = os.path.normpath(os.path.join(ROOT, "..", "..", "本地音乐"))
PATH_FILE = os.path.join(ROOT, "音乐路径.txt")


def resolve_music_dir():
    """Resolve music folder from CLI arg, then 音乐路径.txt, then default."""
    if len(sys.argv) > 1:
        candidate = sys.argv[1].strip().strip('"').strip("'")
        if candidate:
            return os.path.abspath(os.path.expanduser(candidate))
    try:
        with open(PATH_FILE, encoding="utf-8-sig") as f:
            for line in f:
                line = line.strip().strip('"').strip("'")
                if not line or line.startswith("#") or line.startswith(";"):
                    continue
                return os.path.abspath(os.path.expanduser(line))
    except OSError:
        pass
    return DEFAULT_MUSIC_DIR


MUSIC_DIR = resolve_music_dir()
CERT = os.path.join(ROOT, "server.crt")
KEY = os.path.join(ROOT, "server.key")
PORT_API = 443      # patched ASI talks HTTPS to 127.0.0.1:443
PORT_FILE = 16382   # plain HTTP for audio bytes (no self-signed cert issue)
EXTS = (".mp3", ".flac", ".m4a", ".aac", ".wav", ".ogg", ".opus", ".wma")
DEFAULT_DURATION_MS = 180000
COVER_DIR = os.path.join(ROOT, "covers")
COVER_SIZE = 240


def _extract_id3_apic(data):
    if data[:3] != b"ID3":
        return None
    size = ((data[6] & 0x7f) << 21) | ((data[7] & 0x7f) << 14) | \
           ((data[8] & 0x7f) << 7) | (data[9] & 0x7f)
    pos, end = 10, 10 + size
    while pos + 10 <= end and pos + 10 <= len(data):
        fid = data[pos:pos + 4]
        if not fid.strip(b"\x00"):
            break
        fsz = struct.unpack(">I", data[pos + 4:pos + 8])[0]
        if fsz == 0 or pos + 10 + fsz > len(data):
            break
        body = data[pos + 10:pos + 10 + fsz]
        if fid == b"APIC" and len(body) > 5:
            enc = body[0]
            p = 1
            while p < len(body) and body[p] != 0:
                p += 1
            p += 1
            if p >= len(body):
                break
            p += 1  # picture type
            if enc in (0, 3):
                while p < len(body) and body[p] != 0:
                    p += 1
                p += 1
            else:
                while p + 1 < len(body) and not (body[p] == 0 and body[p + 1] == 0):
                    p += 2
                p += 2
            return body[p:] if p < len(body) else None
        pos += 10 + fsz
    return None


def _extract_flac_picture(path):
    with open(path, "rb") as f:
        if f.read(4) != b"fLaC":
            return None
        while True:
            h = f.read(4)
            if len(h) < 4:
                return None
            last = bool(h[0] & 0x80)
            typ = h[0] & 0x7f
            ln = (h[1] << 16) | (h[2] << 8) | h[3]
            blk = f.read(ln)
            if len(blk) < ln:
                return None
            if typ == 6:  # PICTURE block
                p = 4
                ml = struct.unpack(">I", blk[p:p + 4])[0]; p += 4
                p += ml  # mime
                dl = struct.unpack(">I", blk[p:p + 4])[0]; p += 4
                p += dl  # description
                p += 16  # width, height, depth, colors
                dl2 = struct.unpack(">I", blk[p:p + 4])[0]; p += 4
                return blk[p:p + dl2]
            if last:
                break
    return None


def _extract_m4a_cover(data):
    i = data.find(b"covr")
    if i < 0:
        return None
    p = i + 4
    while p < len(data) - 8:
        if data[p:p + 4] == b"data":
            sz = struct.unpack(">I", data[p + 4:p + 8])[0]
            return data[p + 16:p + sz] if sz > 16 else None
        p += 1
    return None


def _raw_cover(path):
    ext = os.path.splitext(path)[1].lower()
    try:
        if ext == ".flac":
            return _extract_flac_picture(path)
        with open(path, "rb") as f:
            data = f.read()
        if ext == ".mp3":
            return _extract_id3_apic(data)
        if ext in (".m4a", ".aac"):
            return _extract_m4a_cover(data)
    except OSError:
        pass
    return None


def cover_path(tid):
    """Return path to a cached 240x240 JPEG cover for track id, generating on demand."""
    dest = os.path.join(COVER_DIR, "%d.jpg" % tid)
    if os.path.exists(dest) and os.path.getsize(dest) > 0:
        return dest
    tracks = scan_tracks()
    t = next((x for x in tracks if x["id"] == tid), None)
    if t is None:
        return None
    raw = _raw_cover(os.path.join(MUSIC_DIR, t["_file"]))
    if not raw or not _HAS_PIL:
        return None
    try:
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((COVER_SIZE, COVER_SIZE))
        canvas = Image.new("RGB", (COVER_SIZE, COVER_SIZE), (24, 24, 28))
        canvas.paste(im, ((COVER_SIZE - im.width) // 2, (COVER_SIZE - im.height) // 2))
        os.makedirs(COVER_DIR, exist_ok=True)
        canvas.save(dest, "JPEG", quality=88)
        return dest
    except Exception:
        return None


def scan_tracks():
    tracks = []
    if not os.path.isdir(MUSIC_DIR):
        return tracks
    names = [n for n in os.listdir(MUSIC_DIR)
             if n.lower().endswith(EXTS) and os.path.isfile(os.path.join(MUSIC_DIR, n))]
    names.sort(key=lambda s: s.lower())
    for i, name in enumerate(names, 1):
        tracks.append({
            "id": i,
            "name": os.path.splitext(name)[0],
            "ar": [{"name": "本地文件"}],
            # Uppercase HTTP on purpose: the patched ASI only rewrites lowercase
            # "http://" to https (which would fail on our self-signed cert), while
            # WinHTTP itself is case-insensitive and parses "HTTP://" fine.
            "al": {"name": "本地音乐",
                   "picUrl": "HTTP://127.0.0.1:%d/cover?id=%d" % (PORT_FILE, i)},
            "dt": DEFAULT_DURATION_MS,
            "_file": name,
        })
    return tracks


def public_track(t):
    return {k: v for k, v in t.items() if not k.startswith("_")}


def song_url(t):
    return "http://127.0.0.1:%d/file?id=%d" % (PORT_FILE, t["id"])


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        line = "[LocalRadio] " + (fmt % args) + "\n"
        sys.stderr.write(line)
        try:
            with open(os.path.join(ROOT, "server-access.log"), "a", encoding="utf-8") as lf:
                lf.write(line)
        except OSError:
            pass

    def _send(self, obj, status=200, headers=None):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        if headers:
            for k, v in headers:
                self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urlparse(self.path)
        if u.path == "/health":
            self._send({"ok": True, "music_dir": MUSIC_DIR, "count": len(scan_tracks())})
        elif u.path == "/file":
            self._serve_file(u.query)
        elif u.path == "/cover":
            self._serve_cover(u.query)
        else:
            self._send({"error": "not found"}, 404)

    def _serve_cover(self, query):
        q = parse_qs(query)
        try:
            tid = int(q.get("id", ["0"])[0])
        except ValueError:
            tid = 0
        path = cover_path(tid)
        if not path:
            self.send_error(404, "cover not found")
            return
        try:
            size = os.path.getsize(path)
            self.send_response(200)
            self.send_header("Content-Type", "image/jpeg")
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", "max-age=86400")
            self.end_headers()
            with open(path, "rb") as f:
                self.wfile.write(f.read())
        except (OSError, BrokenPipeError, ConnectionResetError):
            pass

    def _serve_file(self, query):
        q = parse_qs(query)
        try:
            tid = int(q.get("id", ["0"])[0])
        except ValueError:
            tid = 0
        t = next((x for x in scan_tracks() if x["id"] == tid), None)
        if t is None:
            self.send_error(404, "track not found")
            return
        path = os.path.join(MUSIC_DIR, t["_file"])
        try:
            size = os.path.getsize(path)
            ctype = mimetypes.guess_type(path)[0] or "audio/mpeg"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(size))
            self.send_header("Accept-Ranges", "bytes")
            self.end_headers()
            with open(path, "rb") as f:
                while True:
                    chunk = f.read(131072)
                    if not chunk:
                        break
                    self.wfile.write(chunk)
        except (OSError, BrokenPipeError, ConnectionResetError):
            pass

    def do_POST(self):
        path = urlparse(self.path).path
        length = int(self.headers.get("Content-Length", "0") or 0)
        raw = self.rfile.read(length) if length else b""
        form = parse_qs(raw.decode("utf-8", "ignore"))

        def first(key, default=""):
            return form.get(key, [default])[0]

        tracks = scan_tracks()
        pub = [public_track(t) for t in tracks]

        if path == "/api/login/qrcode/unikey":
            return self._send({"code": 200, "unikey": "localradio"})
        if path == "/api/login/qrcode/client/login":
            return self._send(
                {"code": 803, "message": "本地音乐模式已授权", "nickname": "本地音乐", "avatarUrl": ""},
                200, [("Set-Cookie", "os=pc; appver=local")])
        if path == "/api/w/nuser/account/get":
            return self._send({"code": 200, "profile": {
                "userId": 1, "nickname": "本地音乐", "avatarUrl": "", "vipType": 0}})
        if path == "/api/user/playlist":
            first_cover = "HTTP://127.0.0.1:%d/cover?id=1" % PORT_FILE if tracks else ""
            return self._send({"code": 200, "playlist": [{
                "id": 1, "name": "本地音乐", "coverImgUrl": first_cover,
                "trackCount": len(tracks)}]})
        if path == "/api/v6/playlist/detail":
            return self._send({"code": 200, "playlist": {
                "id": 1, "name": "本地音乐",
                "trackIds": [{"id": t["id"]} for t in tracks], "tracks": pub}})
        if path == "/api/v3/song/detail":
            try:
                arr = json.loads(first("c", "[]"))
                ids = {int(x.get("id", 0)) for x in arr if isinstance(x, dict)}
            except Exception:
                ids = set()
            return self._send({"code": 200, "songs": [public_track(t) for t in tracks if t["id"] in ids]})
        if path == "/api/v3/discovery/recommend/songs":
            return self._send({"code": 200, "data": {"dailySongs": pub}})
        if path == "/api/v1/radio/get":
            return self._send({"code": 200, "data": pub})
        if path == "/api/cloudsearch/pc":
            kw = first("s", "").strip().lower()
            found = [public_track(t) for t in tracks if not kw or kw in t["name"].lower()]
            return self._send({"code": 200, "result": {"songs": found}})
        if path == "/api/song/enhance/player/url/v1":
            m = re.search(r"\[(\d+)\]", first("ids", ""))
            tid = int(m.group(1)) if m else 0
            t = next((x for x in tracks if x["id"] == tid), None)
            if t is None:
                return self._send({"code": 200, "data": []})
            return self._send({"code": 200, "data": [{
                "id": tid, "url": song_url(t), "time": t["dt"], "type": "mp3"}]})
        return self._send({"code": 404, "error": "unknown endpoint"})


def main():
    print("Music folder:", MUSIC_DIR)
    print("Tracks found:", len(scan_tracks()))
    if not os.path.isdir(MUSIC_DIR):
        os.makedirs(MUSIC_DIR, exist_ok=True)
        print("Created music folder")
    if not (os.path.exists(CERT) and os.path.exists(KEY)):
        print("ERROR: certificate files missing:", CERT, KEY)
        sys.exit(1)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(CERT, KEY)
    api = ThreadingHTTPServer(("127.0.0.1", PORT_API), Handler)
    api.socket = ctx.wrap_socket(api.socket, server_side=True)
    print("LocalRadio API listening on https://127.0.0.1:%d" % PORT_API)

    files = ThreadingHTTPServer(("127.0.0.1", PORT_FILE), Handler)
    print("LocalRadio audio listening on http://127.0.0.1:%d" % PORT_FILE)

    import threading
    threading.Thread(target=api.serve_forever, daemon=True).start()
    print("Keep this window open while playing; close it when done.")
    try:
        files.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
