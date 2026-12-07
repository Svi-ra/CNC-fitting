#!/usr/bin/env python3
# -*- coding: utf-8 -*-
r"""
check_order_ui.py -- the order check in a browser.

Starts a small web server on this computer only (127.0.0.1) and opens the
page in the default browser. There the user picks an order folder -- a
Windows folder dialog, a typed path or one of the recent ones -- runs
check_order.py on it and reads the errors and warnings, grouped by part or by
check, filtered and searchable. A file named in a finding opens in Explorer.

Start it from the desktop shortcut (see make_desktop_shortcut.ps1), from
check_order_ui.cmd, or:

    pythonw check_order_ui.py          no console window
    python  check_order_ui.py --port 8765 --no-browser

A second start finds the running server and only opens the page. The server
stops by itself about two minutes after the last page is closed.

Only requests from the page itself are served: the host must be this
computer, and every action carries the X-Check-Order header, which a page
from any other site cannot send without asking first.

Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import traceback
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_model as CM  # noqa: E402
import check_order as CO  # noqa: E402

PAGE = os.path.join(HERE, "check_order_ui.html")
STATE = os.path.join(CM.APPDATA, "check_order_ui.json")
PORT = 8765
IDLE = 120          # s without a page before the server stops
FIRST = 300         # s to wait for the first page
RECENT = 8

_last_ping = [time.time()]
_seen_page = [False]
_busy = [0]
_lock = threading.Lock()


def load_state():
    try:
        with open(STATE, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {"recent": []}


def save_state(s):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w", encoding="utf-8") as fh:
        json.dump(s, fh, ensure_ascii=False, indent=1)


def remember(path):
    with _lock:
        s = load_state()
        r = [p for p in s.get("recent", []) if os.path.normcase(p) != os.path.normcase(path)]
        s["recent"] = [path] + r[:RECENT - 1]
        save_state(s)


PICK = r"""
import sys, tkinter
from tkinter import filedialog
root = tkinter.Tk(); root.withdraw(); root.attributes("-topmost", True)
p = filedialog.askdirectory(parent=root, initialdir=sys.argv[2] or None,
                            title="Папка заказа (Detaliere, Gaurire, 3d_model)", mustexist=True)
root.destroy()
open(sys.argv[1], "w", encoding="utf-8").write(p or "")
"""


def pick_folder(start):
    """The Windows folder dialog, in its own process so Tk owns its thread."""
    fd, out = tempfile.mkstemp(suffix=".txt")
    os.close(fd)
    try:
        exe = sys.executable
        if exe.lower().endswith("python.exe") and os.path.exists(exe[:-10] + "pythonw.exe"):
            exe = exe[:-10] + "pythonw.exe"
        subprocess.run([exe, "-c", PICK, out, start or ""], timeout=600)
        with open(out, encoding="utf-8") as fh:
            p = fh.read().strip()
        return os.path.normpath(p) if p else None
    finally:
        os.remove(out)


def reveal(path):
    path = os.path.normpath(path)
    if os.path.isdir(path):
        os.startfile(path)
    elif os.path.exists(path):
        subprocess.Popen(["explorer", "/select,", path])
    else:
        raise FileNotFoundError(path)


class Handler(BaseHTTPRequestHandler):
    server_version = "check_order_ui"

    def log_message(self, fmt, *args):
        pass

    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, {"error": "forbidden"})
        if self.path in ("/", "/index.html"):
            with open(PAGE, "rb") as fh:
                return self._send(200, fh.read(), "text/html; charset=utf-8")
        if self.path == "/api/hello":
            return self._send(200, {"app": "check_order_ui"})
        m = re.fullmatch(r"/model/([0-9a-f]{40}\.glb)", self.path.split("?")[0])
        if m:
            p = os.path.join(CM.APPDATA, "cache", m.group(1))
            if os.path.exists(p):
                with open(p, "rb") as fh:
                    return self._send(200, fh.read(), "model/gltf-binary")
        return self._send(404, {"error": "not found"})

    def do_POST(self):
        if not self._host_ok() or self.headers.get("X-Check-Order") != "1":
            return self._send(403, {"error": "forbidden"})
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self._send(400, {"error": "bad json"})
        _last_ping[0] = time.time()
        _seen_page[0] = True
        try:
            if self.path == "/api/ping":
                return self._send(200, {"ok": True})
            if self.path == "/api/state":
                return self._send(200, {"recent": [p for p in load_state().get("recent", [])
                                                   if os.path.isdir(p)],
                                        "rhino": CM.rhino_status(), "reader": CM.reader_status()})
            if self.path == "/api/pick":
                return self._send(200, {"path": pick_folder(body.get("start"))})
            if self.path == "/api/run":
                path = os.path.normpath((body.get("path") or "").strip().strip('"'))
                if not path or not os.path.isdir(path):
                    return self._send(200, {"fatal": "Папка не найдена: %s" % path})
                _busy[0] += 1
                try:
                    if body.get("refresh_model"):
                        for m in CM.find_model(path):
                            c = CM.cache_path(m)
                            if os.path.exists(c):
                                os.remove(c)
                    rep = CO.run(path, use_model=body.get("model", True))
                finally:
                    _busy[0] -= 1
                remember(path)
                rep["rhino"] = CM.rhino_status()
                rep["reader"] = CM.reader_status()
                return self._send(200, rep)
            if self.path == "/api/open":
                reveal(body.get("path") or "")
                return self._send(200, {"ok": True})
            if self.path == "/api/rhino":
                CM.start_rhino()
                return self._send(200, {"ok": True})
            if self.path == "/api/quit":
                self._send(200, {"ok": True})
                threading.Thread(target=self.server.shutdown, daemon=True).start()
                return None
        except Exception as exc:
            return self._send(500, {"error": str(exc), "trace": traceback.format_exc()})
        return self._send(404, {"error": "not found"})


def already_running(port):
    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/api/hello" % port, timeout=1) as r:
            return json.loads(r.read()).get("app") == "check_order_ui"
    except Exception:
        return False


def watchdog(server):
    start = time.time()
    while True:
        time.sleep(5)
        if _busy[0]:
            continue
        idle = time.time() - _last_ping[0]
        if (_seen_page[0] and idle > IDLE) or (not _seen_page[0] and time.time() - start > FIRST):
            server.shutdown()
            return


def main(argv=None):
    ap = argparse.ArgumentParser(description="The order check in a browser.")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--no-browser", action="store_true")
    ap.add_argument("--stay", action="store_true", help="do not stop when the page is closed")
    a = ap.parse_args(argv)
    url = "http://127.0.0.1:%d/" % a.port
    if already_running(a.port):
        if not a.no_browser:
            webbrowser.open(url)
        return 0
    server = ThreadingHTTPServer(("127.0.0.1", a.port), Handler)
    if not a.stay:
        threading.Thread(target=watchdog, args=(server,), daemon=True).start()
    if not a.no_browser:
        threading.Timer(0.3, webbrowser.open, args=(url,)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
