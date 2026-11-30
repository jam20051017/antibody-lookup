# -*- coding: utf-8 -*-
"""本地检索界面（仅用标准库 http.server，方便分享与离线运行）。"""

import json
import threading
import traceback
import urllib.parse
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .config import BASE_DIR, SITES, available_sites
from .engine import Engine
from .excel_template import build_workbook

WEB_DIR = BASE_DIR / "web"
if not WEB_DIR.exists():                    # PyInstaller 打包后资源在 _MEIPASS 下
    import sys as _sys
    if hasattr(_sys, "_MEIPASS"):
        WEB_DIR = Path(_sys._MEIPASS) / "web"
JOBS = {}


def _new_job(targets, site_keys, species=None, apps=None, with_detail=False):
    jid = uuid.uuid4().hex[:8]
    JOBS[jid] = {"id": jid, "state": "running", "done": 0, "total": len(targets) * len(site_keys),
                 "current": "", "rows": [], "logs": [], "targets": targets,
                 "sites": site_keys, "species": species or [], "apps": apps or [],
                 "with_detail": bool(with_detail),
                 "error": "", "file": ""}
    return jid


def _worker(jid, targets, site_keys, species=None, apps=None, with_detail=False):
    job = JOBS[jid]

    def on_progress(p):
        job["done"] = p["done"]
        job["total"] = p["total"]
        job["current"] = p["current"]
        job["rows"].append(p["record"])

    try:
        eng = Engine(site_keys=site_keys)
        recs, logs = eng.run(targets, on_progress=on_progress, species=species, apps=apps)
        job["rows"] = recs
        job["logs"] = logs
        job["file"] = build_workbook(recs, logs, targets,
                                     filters={"species": species or [], "apps": apps or []},
                                     with_detail=with_detail)
        job["state"] = "done"
    except Exception as e:  # noqa: BLE001
        job["state"] = "error"
        job["error"] = f"{e}"
        traceback.print_exc()


class Handler(BaseHTTPRequestHandler):
    server_version = "AntibodyLookup/1.0"

    def log_message(self, fmt, *args):  # 静音访问日志
        pass

    def _send(self, code, body: bytes, ctype="application/json; charset=utf-8", extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _json(self, obj, code=200):
        self._send(code, json.dumps(obj, ensure_ascii=False).encode("utf-8"))

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            html = (WEB_DIR / "index.html").read_bytes()
            return self._send(200, html, "text/html; charset=utf-8")

        if path == "/api/ping":
            return self._json({"ok": True, "sites": len(available_sites())})

        if path == "/api/sites":
            return self._json([{"key": s["key"], "label": s["label"]} for s in available_sites()])

        if path == "/api/status":
            jid = (qs.get("job") or [""])[0]
            job = JOBS.get(jid)
            if not job:
                return self._json({"error": "任务不存在"}, 404)
            return self._json({k: job[k] for k in
                               ("id", "state", "done", "total", "current", "rows", "error", "file")})

        if path == "/api/export":
            jid = (qs.get("job") or [""])[0]
            job = JOBS.get(jid)
            if not job or job["state"] != "done" or not job["file"]:
                return self._json({"error": "结果尚未生成"}, 400)
            data = Path(job["file"]).read_bytes()
            name = urllib.parse.quote(Path(job["file"]).name)
            return self._send(200, data,
                              "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                              {"Content-Disposition": f"attachment; filename*=UTF-8''{name}"})

        return self._send(404, b"not found", "text/plain; charset=utf-8")

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw.decode("utf-8") or "{}")
        except Exception:  # noqa: BLE001
            return self._json({"error": "请求格式错误"}, 400)

        if parsed.path == "/api/run":
            targets = payload.get("targets") or []
            targets = [t.strip() for t in targets if str(t).strip()]
            sites = [k for k in (payload.get("sites") or []) if k in {x["key"] for x in available_sites()}]
            sites = sites or [x["key"] for x in available_sites()]
            species = [x.strip() for x in (payload.get("species") or []) if str(x).strip()]
            apps = [x.strip() for x in (payload.get("apps") or []) if str(x).strip()]
            with_detail = bool(payload.get("with_detail"))
            if not targets:
                return self._json({"error": "请至少输入一个靶标"}, 400)
            jid = _new_job(targets, sites, species, apps, with_detail)
            threading.Thread(target=_worker, args=(jid, targets, sites, species, apps, with_detail),
                             daemon=True).start()
            return self._json({"job": jid})

        return self._json({"error": "未知接口"}, 404)


def _occupied(port: int) -> bool:
    """端口上是否已有服务在监听（避免被其他程序占用后静默串台）。"""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(0.3)
    try:
        return s.connect_ex(("127.0.0.1", port)) == 0
    finally:
        s.close()


def serve(port=8765, open_browser=True):
    httpd = None
    for p in range(port, port + 12):
        if _occupied(p):
            continue
        try:
            httpd = ThreadingHTTPServer(("127.0.0.1", p), Handler)
            port = p
            break
        except OSError:
            continue
    if httpd is None:
        raise RuntimeError("端口被占用，请关闭其他程序后重试")
    url = f"http://127.0.0.1:{port}/"
    print("=" * 58)
    print("  抗体信息快速检索工具 已启动")
    print(f"  访问地址：{url}")
    print("  关闭窗口或按 Ctrl+C 结束")
    print("=" * 58)
    if open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n已退出。")
    finally:
        httpd.server_close()
