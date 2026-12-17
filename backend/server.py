"""Hardened zero-dependency HTTP API Server, SSE Stream, Multi-Tier Scheduler & Muse Execution Queue."""

from __future__ import annotations

import json
import mimetypes
import queue
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs, urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.collector import (
    ingest_batch_items,
    intake_deal_from_user,
    rescore_all_deals,
    reverify_existing_deal,
    run_patrol_cycle,
    run_verify_cycle,
)
from backend.config import (
    CATEGORIES,
    DEFAULT_HOST,
    DEFAULT_PORT,
    FAST_INTERVAL_SECONDS,
    FULL_INTERVAL_SECONDS,
    TRACK_PRESETS,
    VERIFY_INTERVAL_SECONDS,
    WEB_DIST_DIR,
)
from backend.db import (
    _decode_deal_row,
    auto_enqueue_high_priority,
    create_trial,
    get_connection,
    get_dashboard_summary,
    get_profile,
    init_db,
    list_ai_news,
    list_deals,
    list_trials,
    now_iso,
    save_profile,
    update_deal_execution,
)
from backend.keenable_client import KeenableClient, KeenableError
from backend.sources import bootstrap_keenable_cloud_monitors, sync_keenable_cloud_monitors

SCAN_LOCK = threading.Lock()
SSE_SUBSCRIBERS: list[queue.Queue] = []
SSE_LOCK = threading.Lock()

SCHEDULER_STATE: dict[str, Any] = {
    "running": True,
    "started_at": now_iso(),
    "fast_interval_seconds": FAST_INTERVAL_SECONDS,
    "full_interval_seconds": FULL_INTERVAL_SECONDS,
    "verify_interval_seconds": VERIFY_INTERVAL_SECONDS,
    "next_fast_epoch": time.time() + FAST_INTERVAL_SECONDS,
    "next_full_epoch": time.time() + FULL_INTERVAL_SECONDS,
    "next_verify_epoch": time.time() + VERIFY_INTERVAL_SECONDS,
    "scan_in_progress": False,
    "last_event": None,
    "last_run_at": None,
    "cycles_completed": 0,
}

ALLOWED_LOCAL_ORIGINS = {"http://127.0.0.1", "http://localhost"}


def broadcast_event(event: dict[str, Any]) -> None:
    SCHEDULER_STATE["last_event"] = event
    with SSE_LOCK:
        dead: list[queue.Queue] = []
        for q in SSE_SUBSCRIBERS:
            try:
                q.put_nowait(event)
            except queue.Full:
                dead.append(q)
        for q in dead:
            SSE_SUBSCRIBERS.remove(q)


def execute_patrol_async_safe(tier: str = "full", trigger_mode: str = "manual") -> dict[str, Any]:
    if not SCAN_LOCK.acquire(blocking=False):
        return {"busy": True, "message": "扫描正在运行，请稍候"}
    SCHEDULER_STATE["scan_in_progress"] = True
    conn = get_connection()
    try:
        res = run_patrol_cycle(
            conn,
            tier=tier,
            trigger_mode=trigger_mode,
            on_progress=broadcast_event,
        )
        SCHEDULER_STATE["last_run_at"] = res["finished_at"]
        SCHEDULER_STATE["cycles_completed"] += 1
        if tier == "full":
            SCHEDULER_STATE["next_full_epoch"] = time.time() + FULL_INTERVAL_SECONDS
        SCHEDULER_STATE["next_fast_epoch"] = time.time() + FAST_INTERVAL_SECONDS
        return res
    finally:
        conn.close()
        SCHEDULER_STATE["scan_in_progress"] = False
        SCAN_LOCK.release()


def execute_verify_async_safe() -> None:
    if not SCAN_LOCK.acquire(blocking=False):
        return
    conn = get_connection()
    try:
        run_verify_cycle(conn, max_items=6)
        SCHEDULER_STATE["next_verify_epoch"] = time.time() + VERIFY_INTERVAL_SECONDS
    finally:
        conn.close()
        SCAN_LOCK.release()


def scheduler_loop() -> None:
    while True:
        time.sleep(15)
        now_t = time.time()
        try:
            if now_t >= SCHEDULER_STATE["next_full_epoch"]:
                execute_patrol_async_safe(tier="full", trigger_mode="auto_2h_full")
            elif now_t >= SCHEDULER_STATE["next_fast_epoch"]:
                execute_patrol_async_safe(tier="fast", trigger_mode="auto_30m_fast")
            elif now_t >= SCHEDULER_STATE["next_verify_epoch"]:
                execute_verify_async_safe()
        except Exception as exc:
            broadcast_event({"stage": "error", "message": f"后台扫描出错：{exc}", "timestamp": now_iso()})
            SCHEDULER_STATE["next_fast_epoch"] = time.time() + FAST_INTERVAL_SECONDS


def make_handler(db_path: Path | None = None, web_dir: Path | None = None):
    static_dir = web_dir or WEB_DIST_DIR
    # Ensure schema exists once when handler factory is created
    c_init = init_db(db_path)
    c_init.close()

    class RadarHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _cors_headers(self) -> None:
            origin = self.headers.get("Origin", "")
            if origin and any(origin.startswith(prefix) for prefix in ALLOWED_LOCAL_ORIGINS):
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, DELETE, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")

        def _send_json(self, payload: Any, status: int = 200) -> None:
            raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self._cors_headers()
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0") or "0")
            if length <= 0:
                return {}
            body = self.rfile.read(min(length, 2_000_000))
            return json.loads(body.decode("utf-8"))

        def do_OPTIONS(self) -> None:
            self.send_response(204)
            self._cors_headers()
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            def qv(key: str, default: str = "") -> str:
                vals = qs.get(key)
                return vals[0] if vals else default

            if path == "/api/health":
                self._send_json({
                    "ok": True,
                    "keenable_enabled": KeenableClient().enabled,
                    "scheduler": SCHEDULER_STATE,
                    "server_time": now_iso(),
                })
                return

            if path == "/api/scan/stream":
                self.send_response(200)
                self._cors_headers()
                self.send_header("Content-Type", "text/event-stream; charset=utf-8")
                self.send_header("Cache-Control", "no-cache")
                self.send_header("Connection", "keep-alive")
                self.end_headers()
                sub: queue.Queue = queue.Queue(maxsize=32)
                with SSE_LOCK:
                    SSE_SUBSCRIBERS.append(sub)
                try:
                    init_payload = {
                        "stage": "connected",
                        "scan_in_progress": SCHEDULER_STATE["scan_in_progress"],
                        "last_event": SCHEDULER_STATE["last_event"],
                    }
                    self.wfile.write(f"data: {json.dumps(init_payload, ensure_ascii=False)}\n\n".encode("utf-8"))
                    self.wfile.flush()
                    while True:
                        try:
                            ev = sub.get(timeout=20)
                            self.wfile.write(f"data: {json.dumps(ev, ensure_ascii=False)}\n\n".encode("utf-8"))
                            self.wfile.flush()
                        except queue.Empty:
                            self.wfile.write(b": keepalive\n\n")
                            self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, OSError):
                    pass
                finally:
                    with SSE_LOCK:
                        if sub in SSE_SUBSCRIBERS:
                            SSE_SUBSCRIBERS.remove(sub)
                return

            conn = get_connection(db_path)
            try:
                if path == "/api/dashboard":
                    summary = get_dashboard_summary(conn)
                    monitors = [dict(r) for r in conn.execute("SELECT * FROM cloud_monitors ORDER BY monitor_key").fetchall()]
                    summary["categories"] = CATEGORIES
                    summary["presets"] = TRACK_PRESETS
                    summary["scheduler"] = {
                        **SCHEDULER_STATE,
                        "next_fast_in_sec": max(0, int(SCHEDULER_STATE["next_fast_epoch"] - time.time())),
                        "next_full_in_sec": max(0, int(SCHEDULER_STATE["next_full_epoch"] - time.time())),
                    }
                    summary["keenable_enabled"] = KeenableClient().enabled
                    summary["cloud_monitors"] = monitors
                    self._send_json(summary)
                    return

                if path == "/api/deals":
                    deals = list_deals(
                        conn,
                        tab=qv("tab", "latest"),
                        category=qv("category", ""),
                        q=qv("q", ""),
                        free_type=qv("free_type", ""),
                        verified_only=qv("verified_only", "0") in ("1", "true"),
                        show_ignored=qv("show_ignored", "0") in ("1", "true"),
                        sort=qv("sort", "fit"),
                        limit=min(300, int(qv("limit", "120") or "120")),
                    )
                    self._send_json({"deals": deals, "total": len(deals)})
                    return

                if path == "/api/queue":
                    deals = list_deals(conn, tab="queue", limit=100)
                    self._send_json({"deals": deals, "total": len(deals)})
                    return

                if path == "/api/news":
                    items = list_ai_news(conn, limit=int(qv("limit", "60") or "60"), q=qv("q", ""))
                    self._send_json({"news": items, "total": len(items)})
                    return

                if path == "/api/trials":
                    self._send_json({"trials": list_trials(conn)})
                    return

                if path == "/api/profile":
                    self._send_json({"profile": get_profile(conn), "presets": TRACK_PRESETS, "categories": CATEGORIES})
                    return

                if path == "/api/monitors":
                    local = [dict(r) for r in conn.execute("SELECT * FROM cloud_monitors ORDER BY monitor_key").fetchall()]
                    self._send_json({"monitors": local, "keenable_enabled": KeenableClient().enabled})
                    return

                if path == "/api/billing":
                    client = KeenableClient()
                    if not client.enabled:
                        self._send_json({"enabled": False, "error": "未配置 Keenable 密钥"})
                        return
                    try:
                        self._send_json({"enabled": True, "billing": client.get_billing()})
                    except KeenableError as e:
                        self._send_json({"enabled": True, "error": str(e)}, status=502)
                    return

                if path == "/api/scans":
                    rows = [dict(r) for r in conn.execute("SELECT * FROM scan_runs ORDER BY id DESC LIMIT 15").fetchall()]
                    self._send_json({"scans": rows})
                    return
            finally:
                conn.close()

            self._serve_static(path, static_dir)

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            try:
                body = self._read_json()
            except Exception:
                self._send_json({"error": "请求格式无效"}, status=400)
                return

            if path == "/api/scan":
                tier = body.get("tier", "full")
                if tier not in ("fast", "full"):
                    tier = "full"
                if SCHEDULER_STATE["scan_in_progress"]:
                    self._send_json({"ok": False, "busy": True, "message": "扫描正在运行中"}, status=409)
                    return
                t = threading.Thread(
                    target=execute_patrol_async_safe,
                    kwargs={"tier": tier, "trigger_mode": "manual_ui"},
                    daemon=True,
                )
                t.start()
                self._send_json({"ok": True, "started": True, "tier": tier})
                return

            conn = get_connection(db_path)
            try:
                if path == "/api/intake":
                    url = (body.get("url") or "").strip()
                    if not url:
                        self._send_json({"error": "请填写活动链接"}, status=400)
                        return
                    res = intake_deal_from_user(
                        conn,
                        url=url,
                        title_hint=body.get("title", ""),
                        category_hint=body.get("category", ""),
                        notes=body.get("notes", ""),
                        live_verify=bool(body.get("live_verify", True)),
                        enqueue=bool(body.get("enqueue", False)),
                    )
                    self._send_json({"ok": True, **res})
                    return

                if path == "/api/deals/batch":
                    res = ingest_batch_items(
                        conn,
                        deals_in=body.get("deals") or [],
                        news_in=body.get("news") or [],
                        source_name=str(body.get("source_name") or "Muse 连接器"),
                        auto_enqueue_safe=bool(body.get("auto_enqueue_safe", False)),
                    )
                    self._send_json({"ok": True, **res})
                    return

                if path == "/api/queue/auto-enqueue":
                    min_fit = int(body.get("min_fit", 80))
                    safe_only = bool(body.get("safe_only", True))
                    added = auto_enqueue_high_priority(conn, min_fit=min_fit, safe_only=safe_only)
                    self._send_json({"ok": True, "added": added})
                    return

                if path.startswith("/api/deals/") and path.endswith("/queue"):
                    deal_id = int(path.strip("/").split("/")[2])
                    row = conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
                    if not row:
                        self._send_json({"error": "未找到该活动"}, status=404)
                        return
                    deal = _decode_deal_row(row)
                    requested = body.get("exec_status")
                    if not requested:
                        # Toggle enqueue with safety gate
                        if deal["exec_status"] in ("queued", "needs_approval"):
                            requested = "idle"
                        else:
                            requested = "queued" if deal["auto_claimable"] else "needs_approval"
                    updated = update_deal_execution(
                        conn,
                        deal_id,
                        exec_status=requested,
                        exec_priority=body.get("exec_priority"),
                        exec_log=body.get("exec_log"),
                    )
                    self._send_json({"ok": True, "deal": updated})
                    return

                if path.startswith("/api/deals/") and path.endswith("/action"):
                    parts = path.strip("/").split("/")
                    deal_id = int(parts[2])
                    action = body.get("action")
                    row = conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
                    if not row:
                        self._send_json({"error": "未找到该活动"}, status=404)
                        return
                    if action == "toggle_favorite":
                        conn.execute("UPDATE deals SET is_favorite = 1 - is_favorite WHERE id = ?", (deal_id,))
                    elif action == "toggle_claimed":
                        conn.execute("UPDATE deals SET is_claimed = 1 - is_claimed WHERE id = ?", (deal_id,))
                    elif action == "toggle_ignored":
                        conn.execute("UPDATE deals SET is_ignored = 1 - is_ignored WHERE id = ?", (deal_id,))
                    elif action == "mark_expired":
                        conn.execute("UPDATE deals SET status = 'expired' WHERE id = ?", (deal_id,))
                    elif action == "restore_active":
                        conn.execute("UPDATE deals SET status = 'active' WHERE id = ?", (deal_id,))
                    elif action == "update_notes":
                        conn.execute("UPDATE deals SET user_notes = ? WHERE id = ?", (str(body.get("notes", ""))[:500], deal_id))
                    else:
                        self._send_json({"error": f"不支持的操作：{action}"}, status=400)
                        return
                    conn.commit()
                    updated = conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
                    self._send_json({"ok": True, "deal": _decode_deal_row(updated)})
                    return

                if path.startswith("/api/deals/") and path.endswith("/verify"):
                    deal_id = int(path.strip("/").split("/")[2])
                    res = reverify_existing_deal(conn, deal_id)
                    self._send_json({"ok": True, **res})
                    return

                if path == "/api/trials":
                    if not body.get("service_name") or not body.get("renew_at"):
                        self._send_json({"error": "请填写服务名称和扣费日期"}, status=400)
                        return
                    trial = create_trial(conn, body)
                    self._send_json({"ok": True, "trial": trial})
                    return

                if path.startswith("/api/trials/") and path.endswith("/cancel"):
                    trial_id = int(path.strip("/").split("/")[2])
                    conn.execute("UPDATE trials SET status = 'cancelled' WHERE id = ?", (trial_id,))
                    conn.commit()
                    self._send_json({"ok": True})
                    return

                if path == "/api/profile":
                    saved = save_profile(conn, body)
                    rescored = rescore_all_deals(conn)
                    self._send_json({"ok": True, "profile": saved, "rescored": rescored})
                    return

                if path == "/api/monitors/bootstrap":
                    res = bootstrap_keenable_cloud_monitors(conn, KeenableClient())
                    self._send_json(res, status=200 if res.get("ok") else 400)
                    return

                if path == "/api/monitors/sync":
                    deals, logs = sync_keenable_cloud_monitors(conn, KeenableClient())
                    self._send_json({"ok": True, "fetched": len(deals), "logs": logs})
                    return

                self._send_json({"error": "接口不存在"}, status=404)
            except ValueError as e:
                self._send_json({"error": str(e)}, status=400)
            except Exception as e:
                self._send_json({"error": str(e)}, status=500)
            finally:
                conn.close()

        def do_DELETE(self) -> None:
            parsed = urlparse(self.path)
            path = parsed.path
            conn = get_connection(db_path)
            try:
                if path.startswith("/api/deals/"):
                    deal_id = int(path.strip("/").split("/")[2])
                    conn.execute("DELETE FROM deals WHERE id = ?", (deal_id,))
                    conn.commit()
                    self._send_json({"ok": True})
                    return
                if path.startswith("/api/trials/"):
                    trial_id = int(path.strip("/").split("/")[2])
                    conn.execute("DELETE FROM trials WHERE id = ?", (trial_id,))
                    conn.commit()
                    self._send_json({"ok": True})
                    return
                self._send_json({"error": "Not found"}, status=404)
            finally:
                conn.close()

        def _serve_static(self, req_path: str, dist_dir: Path) -> None:
            rel = req_path.lstrip("/") or "index.html"
            candidate = (dist_dir / rel).resolve()
            if not str(candidate).startswith(str(dist_dir.resolve())) or not candidate.is_file():
                candidate = dist_dir / "index.html"
            if not candidate.is_file():
                msg = b"Frontend not built yet. Run: cd web && npm install && npm run build"
                self.send_response(503)
                self.send_header("Content-Type", "text/plain; charset=utf-8")
                self.send_header("Content-Length", str(len(msg)))
                self.end_headers()
                self.wfile.write(msg)
                return
            mime, _ = mimetypes.guess_type(str(candidate))
            raw = candidate.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", mime or "application/octet-stream")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-cache" if candidate.name == "index.html" else "public, max-age=31536000")
            self.end_headers()
            self.wfile.write(raw)

    return RadarHandler


def run_server(host: str = DEFAULT_HOST, port: int = DEFAULT_PORT, run_initial_scan: bool = False) -> None:
    conn = init_db()
    deal_count = conn.execute("SELECT COUNT(*) FROM deals").fetchone()[0]
    conn.close()

    sched = threading.Thread(target=scheduler_loop, daemon=True)
    sched.start()

    if run_initial_scan or deal_count == 0:
        threading.Thread(
            target=execute_patrol_async_safe,
            kwargs={"tier": "full", "trigger_mode": "startup_seed"},
            daemon=True,
        ).start()

    httpd = ThreadingHTTPServer((host, port), make_handler())
    print(f"[Muse Deal Radar] Running at http://{host}:{port} (Keenable={'ON' if KeenableClient().enabled else 'OFF'})", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n[Muse Deal Radar] Shutting down...", flush=True)
    finally:
        httpd.server_close()


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Muse Deal Radar Server")
    parser.add_argument("--host", default=DEFAULT_HOST)
    parser.add_argument("--port", type=int, default=DEFAULT_PORT)
    parser.add_argument("--scan-on-start", action="store_true")
    args = parser.parse_args()
    run_server(host=args.host, port=args.port, run_initial_scan=args.scan_on_start)
