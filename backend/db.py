"""SQLite (WAL) persistence layer with Muse auto-claim execution queue & safe migrations."""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from pathlib import Path
from typing import Any

from backend.config import CATEGORIES, DB_PATH, DEFAULT_PROFILE


def now_utc() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


def now_iso() -> str:
    return now_utc().replace(microsecond=0).isoformat().replace("+00:00", "Z")


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    target = db_path or DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=15.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout=15000;")
    conn.execute("PRAGMA foreign_keys=ON;")
    return conn


def init_db(db_path: Path | None = None) -> sqlite3.Connection:
    conn = get_connection(db_path)
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA synchronous=NORMAL;")
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS deals (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fingerprint TEXT NOT NULL UNIQUE,
            title_zh TEXT NOT NULL,
            title_en TEXT DEFAULT '',
            vendor TEXT DEFAULT '',
            category TEXT NOT NULL DEFAULT 'ai',
            offer_zh TEXT DEFAULT '',
            offer_en TEXT DEFAULT '',
            value_text TEXT DEFAULT '',
            value_usd REAL DEFAULT NULL,
            free_type TEXT DEFAULT '免费额度',
            conditions_zh TEXT DEFAULT '',
            steps_json TEXT DEFAULT '[]',
            regions TEXT DEFAULT '全球可用',
            region_codes_json TEXT DEFAULT '["global"]',
            official_url TEXT DEFAULT '',
            source_url TEXT NOT NULL,
            clean_url TEXT NOT NULL,
            source_name TEXT DEFAULT '',
            sources_json TEXT DEFAULT '[]',
            link_type TEXT DEFAULT 'source',
            had_aff_params INTEGER DEFAULT 0,
            verified INTEGER DEFAULT 0,
            verification_status TEXT DEFAULT 'pending',
            evidence_quote TEXT DEFAULT '',
            risk_flags_json TEXT DEFAULT '[]',
            risk_note TEXT DEFAULT '',
            requires_card INTEGER DEFAULT 0,
            requires_kyc INTEGER DEFAULT 0,
            requires_edu INTEGER DEFAULT 0,
            is_trial_autorenew INTEGER DEFAULT 0,
            value_score INTEGER DEFAULT 50,
            fit_score INTEGER DEFAULT 50,
            fit_reasons_json TEXT DEFAULT '[]',
            auto_claimable INTEGER DEFAULT 0,
            exec_priority TEXT DEFAULT 'P2',
            exec_status TEXT DEFAULT 'idle',
            exec_log TEXT DEFAULT '',
            exec_updated_at TEXT DEFAULT NULL,
            status TEXT DEFAULT 'active',
            deadline TEXT DEFAULT NULL,
            first_seen_at TEXT NOT NULL,
            last_seen_at TEXT NOT NULL,
            last_verified_at TEXT DEFAULT NULL,
            is_favorite INTEGER DEFAULT 0,
            is_claimed INTEGER DEFAULT 0,
            is_ignored INTEGER DEFAULT 0,
            user_notes TEXT DEFAULT ''
        );

        CREATE INDEX IF NOT EXISTS idx_deals_category ON deals(category);
        CREATE INDEX IF NOT EXISTS idx_deals_status ON deals(status);
        CREATE INDEX IF NOT EXISTS idx_deals_fit ON deals(fit_score DESC, value_score DESC);
        CREATE INDEX IF NOT EXISTS idx_deals_seen ON deals(first_seen_at DESC);
        CREATE INDEX IF NOT EXISTS idx_deals_exec ON deals(exec_status, exec_priority);

        CREATE TABLE IF NOT EXISTS ai_news (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            fingerprint TEXT NOT NULL UNIQUE,
            title TEXT NOT NULL,
            vendor TEXT DEFAULT '',
            summary TEXT DEFAULT '',
            url TEXT NOT NULL,
            source_name TEXT DEFAULT '',
            importance INTEGER DEFAULT 3,
            published_at TEXT NOT NULL,
            fetched_at TEXT NOT NULL,
            tags_json TEXT DEFAULT '[]'
        );

        CREATE INDEX IF NOT EXISTS idx_ai_news_pub ON ai_news(published_at DESC);

        CREATE TABLE IF NOT EXISTS trials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            deal_id INTEGER DEFAULT NULL,
            service_name TEXT NOT NULL,
            plan_name TEXT DEFAULT '',
            card_hint TEXT DEFAULT '',
            cancel_url TEXT DEFAULT '',
            started_at TEXT NOT NULL,
            renew_at TEXT NOT NULL,
            monthly_cost TEXT DEFAULT '',
            status TEXT DEFAULT 'active',
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY(deal_id) REFERENCES deals(id) ON DELETE SET NULL
        );

        CREATE INDEX IF NOT EXISTS idx_trials_renew ON trials(renew_at ASC);

        CREATE TABLE IF NOT EXISTS scan_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tier TEXT NOT NULL,
            trigger_mode TEXT NOT NULL,
            started_at TEXT NOT NULL,
            finished_at TEXT DEFAULT NULL,
            status TEXT DEFAULT 'running',
            new_deals INTEGER DEFAULT 0,
            updated_deals INTEGER DEFAULT 0,
            new_news INTEGER DEFAULT 0,
            verified_count INTEGER DEFAULT 0,
            error_msg TEXT DEFAULT '',
            details_json TEXT DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS user_profile (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            profile_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS cloud_monitors (
            monitor_key TEXT PRIMARY KEY,
            remote_id TEXT DEFAULT '',
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            query TEXT NOT NULL,
            cron_expr TEXT NOT NULL,
            status TEXT DEFAULT 'local_only',
            last_synced_at TEXT DEFAULT NULL,
            last_result_count INTEGER DEFAULT 0
        );
        """
    )

    # Safe incremental migration for pre-existing databases
    existing_cols = {r["name"] for r in conn.execute("PRAGMA table_info(deals)").fetchall()}
    migrations = [
        ("auto_claimable", "INTEGER DEFAULT 0"),
        ("exec_priority", "TEXT DEFAULT 'P2'"),
        ("exec_status", "TEXT DEFAULT 'idle'"),
        ("exec_log", "TEXT DEFAULT ''"),
        ("exec_updated_at", "TEXT DEFAULT NULL"),
    ]
    for col, col_def in migrations:
        if col not in existing_cols:
            conn.execute(f"ALTER TABLE deals ADD COLUMN {col} {col_def}")

    cur = conn.execute("SELECT COUNT(*) FROM user_profile WHERE id = 1")
    if cur.fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO user_profile (id, profile_json, updated_at) VALUES (1, ?, ?)",
            (json.dumps(DEFAULT_PROFILE, ensure_ascii=False), now_iso()),
        )
    conn.commit()
    return conn


def get_profile(conn: sqlite3.Connection) -> dict[str, Any]:
    row = conn.execute("SELECT profile_json FROM user_profile WHERE id = 1").fetchone()
    if not row:
        return dict(DEFAULT_PROFILE)
    merged = dict(DEFAULT_PROFILE)
    try:
        merged.update(json.loads(row["profile_json"]))
    except Exception:
        pass
    return merged


def save_profile(conn: sqlite3.Connection, updates: dict[str, Any]) -> dict[str, Any]:
    current = get_profile(conn)
    current.update(updates)
    conn.execute(
        "UPDATE user_profile SET profile_json = ?, updated_at = ? WHERE id = 1",
        (json.dumps(current, ensure_ascii=False), now_iso()),
    )
    conn.commit()
    return current


def _decode_deal_row(row: sqlite3.Row) -> dict[str, Any]:
    d = dict(row)
    for json_col, out_key in [
        ("steps_json", "steps"),
        ("region_codes_json", "region_codes"),
        ("sources_json", "sources"),
        ("risk_flags_json", "risk_flags"),
        ("fit_reasons_json", "fit_reasons"),
    ]:
        raw = d.pop(json_col, "[]")
        try:
            d[out_key] = json.loads(raw) if raw else []
        except Exception:
            d[out_key] = []
    for bool_col in [
        "had_aff_params",
        "verified",
        "requires_card",
        "requires_kyc",
        "requires_edu",
        "is_trial_autorenew",
        "auto_claimable",
        "is_favorite",
        "is_claimed",
        "is_ignored",
    ]:
        d[bool_col] = bool(d.get(bool_col))
    return d


def upsert_deal(conn: sqlite3.Connection, deal: dict[str, Any]) -> tuple[int, bool]:
    fp = deal["fingerprint"]
    existing = conn.execute("SELECT * FROM deals WHERE fingerprint = ?", (fp,)).fetchone()
    ts = now_iso()

    if existing:
        old_sources = json.loads(existing["sources_json"] or "[]")
        incoming_sources = deal.get("sources") or ([deal.get("source_name")] if deal.get("source_name") else [])
        merged_sources = list(dict.fromkeys([s for s in (old_sources + incoming_sources) if s]))

        verified = 1 if (existing["verified"] or deal.get("verified")) else 0
        verification_status = (
            deal.get("verification_status")
            if (deal.get("verified") or not existing["verified"])
            else existing["verification_status"]
        )
        evidence_quote = deal.get("evidence_quote") or existing["evidence_quote"] or ""
        official_url = deal.get("official_url") or existing["official_url"] or ""
        link_type = "official" if official_url else (deal.get("link_type") or existing["link_type"])
        deadline = deal.get("deadline") or existing["deadline"]
        status = deal.get("status") or existing["status"]
        if existing["status"] == "expired" and deal.get("status") != "active":
            status = "expired"

        cross_boost = min(10, max(0, (len(merged_sources) - 1) * 4))
        val_score = min(
            100,
            max(int(existing["value_score"]), int(deal.get("value_score", 50)))
            + (cross_boost if len(merged_sources) > len(old_sources) else 0),
        )
        fit_score = min(100, int(deal.get("fit_score", existing["fit_score"])))

        conn.execute(
            """
            UPDATE deals SET
                title_zh = CASE WHEN ? != '' THEN ? ELSE title_zh END,
                offer_zh = CASE WHEN ? != '' THEN ? ELSE offer_zh END,
                value_text = CASE WHEN ? != '' THEN ? ELSE value_text END,
                value_usd = COALESCE(?, value_usd),
                official_url = ?,
                link_type = ?,
                sources_json = ?,
                verified = ?,
                verification_status = ?,
                evidence_quote = ?,
                risk_flags_json = ?,
                risk_note = CASE WHEN ? != '' THEN ? ELSE risk_note END,
                value_score = ?,
                fit_score = ?,
                fit_reasons_json = ?,
                auto_claimable = ?,
                exec_priority = ?,
                status = ?,
                deadline = ?,
                last_seen_at = ?,
                last_verified_at = COALESCE(?, last_verified_at)
            WHERE id = ?
            """,
            (
                deal.get("title_zh", ""), deal.get("title_zh", ""),
                deal.get("offer_zh", ""), deal.get("offer_zh", ""),
                deal.get("value_text", ""), deal.get("value_text", ""),
                deal.get("value_usd"),
                official_url,
                link_type,
                json.dumps(merged_sources, ensure_ascii=False),
                verified,
                verification_status,
                evidence_quote,
                json.dumps(deal.get("risk_flags") or json.loads(existing["risk_flags_json"] or "[]"), ensure_ascii=False),
                deal.get("risk_note", ""), deal.get("risk_note", ""),
                val_score,
                fit_score,
                json.dumps(deal.get("fit_reasons") or json.loads(existing["fit_reasons_json"] or "[]"), ensure_ascii=False),
                1 if deal.get("auto_claimable") else 0,
                deal.get("exec_priority", existing["exec_priority"] or "P2"),
                status,
                deadline,
                ts,
                deal.get("last_verified_at"),
                existing["id"],
            ),
        )
        return int(existing["id"]), False

    sources = deal.get("sources") or ([deal.get("source_name")] if deal.get("source_name") else ["direct"])
    cur = conn.execute(
        """
        INSERT INTO deals (
            fingerprint, title_zh, title_en, vendor, category,
            offer_zh, offer_en, value_text, value_usd, free_type,
            conditions_zh, steps_json, regions, region_codes_json,
            official_url, source_url, clean_url, source_name, sources_json,
            link_type, had_aff_params, verified, verification_status,
            evidence_quote, risk_flags_json, risk_note,
            requires_card, requires_kyc, requires_edu, is_trial_autorenew,
            value_score, fit_score, fit_reasons_json,
            auto_claimable, exec_priority, exec_status,
            status, deadline, first_seen_at, last_seen_at, last_verified_at
        ) VALUES (
            ?, ?, ?, ?, ?,
            ?, ?, ?, ?, ?,
            ?, ?, ?, ?,
            ?, ?, ?, ?, ?,
            ?, ?, ?, ?,
            ?, ?, ?,
            ?, ?, ?, ?,
            ?, ?, ?,
            ?, ?, 'idle',
            ?, ?, ?, ?, ?
        )
        """,
        (
            fp,
            deal["title_zh"],
            deal.get("title_en", ""),
            deal.get("vendor", ""),
            deal.get("category", "ai"),
            deal.get("offer_zh", ""),
            deal.get("offer_en", ""),
            deal.get("value_text", ""),
            deal.get("value_usd"),
            deal.get("free_type", "免费额度"),
            deal.get("conditions_zh", ""),
            json.dumps(deal.get("steps") or [], ensure_ascii=False),
            deal.get("regions", "全球可用"),
            json.dumps(deal.get("region_codes") or ["global"], ensure_ascii=False),
            deal.get("official_url", ""),
            deal["source_url"],
            deal.get("clean_url", deal["source_url"]),
            deal.get("source_name", ""),
            json.dumps(list(dict.fromkeys(sources)), ensure_ascii=False),
            deal.get("link_type", "official" if deal.get("official_url") else "source"),
            1 if deal.get("had_aff_params") else 0,
            1 if deal.get("verified") else 0,
            deal.get("verification_status", "verified" if deal.get("verified") else "pending"),
            deal.get("evidence_quote", ""),
            json.dumps(deal.get("risk_flags") or [], ensure_ascii=False),
            deal.get("risk_note", ""),
            1 if deal.get("requires_card") else 0,
            1 if deal.get("requires_kyc") else 0,
            1 if deal.get("requires_edu") else 0,
            1 if deal.get("is_trial_autorenew") else 0,
            int(deal.get("value_score", 50)),
            int(deal.get("fit_score", 50)),
            json.dumps(deal.get("fit_reasons") or [], ensure_ascii=False),
            1 if deal.get("auto_claimable") else 0,
            deal.get("exec_priority", "P2"),
            deal.get("status", "active"),
            deal.get("deadline"),
            deal.get("first_seen_at") or ts,
            ts,
            deal.get("last_verified_at"),
        ),
    )
    return int(cur.lastrowid), True


def upsert_ai_news(conn: sqlite3.Connection, item: dict[str, Any]) -> bool:
    existing = conn.execute("SELECT id FROM ai_news WHERE fingerprint = ?", (item["fingerprint"],)).fetchone()
    if existing:
        return False
    conn.execute(
        """
        INSERT INTO ai_news (fingerprint, title, vendor, summary, url, source_name, importance, published_at, fetched_at, tags_json)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            item["fingerprint"],
            item["title"],
            item.get("vendor", ""),
            item.get("summary", ""),
            item["url"],
            item.get("source_name", ""),
            int(item.get("importance", 3)),
            item.get("published_at") or now_iso(),
            now_iso(),
            json.dumps(item.get("tags") or [], ensure_ascii=False),
        ),
    )
    return True


def refresh_expired_deals(conn: sqlite3.Connection) -> int:
    today = now_utc().date().isoformat()
    cur = conn.execute(
        """
        UPDATE deals
        SET status = 'expired'
        WHERE status = 'active' AND deadline IS NOT NULL AND deadline != '' AND substr(deadline, 1, 10) < ?
        """,
        (today,),
    )
    conn.commit()
    return cur.rowcount


def list_deals(
    conn: sqlite3.Connection,
    *,
    tab: str = "latest",
    category: str | None = None,
    q: str = "",
    free_type: str = "",
    verified_only: bool = False,
    show_ignored: bool = False,
    sort: str = "fit",
    limit: int = 120,
) -> list[dict[str, Any]]:
    profile = get_profile(conn)
    enabled_cats = profile.get("enabled_categories") or [c["key"] for c in CATEGORIES]
    today = now_utc().date()
    in_7_days = (today + dt.timedelta(days=7)).isoformat()

    clauses: list[str] = []
    params: list[Any] = []

    if not show_ignored and tab != "ignored":
        clauses.append("is_ignored = 0")

    if tab == "expired":
        clauses.append("status = 'expired'")
    elif tab == "favorites":
        clauses.append("is_favorite = 1")
    elif tab == "claimed":
        clauses.append("is_claimed = 1")
    elif tab == "queue":
        clauses.append("exec_status IN ('queued', 'running', 'needs_approval', 'failed')")
    elif tab == "expiring":
        clauses.append("status = 'active'")
        clauses.append("deadline IS NOT NULL AND deadline != '' AND substr(deadline, 1, 10) <= ?")
        params.append(in_7_days)
    elif tab in {"ai", "vps", "bank_ucard", "crypto", "software"}:
        clauses.append("status = 'active'")
        clauses.append("category = ?")
        params.append(tab)
    else:
        clauses.append("status = 'active'")
        if enabled_cats and tab in {"latest", "top_fit", "top_value"}:
            placeholders = ",".join("?" for _ in enabled_cats)
            clauses.append(f"category IN ({placeholders})")
            params.extend(enabled_cats)

    if category and category != "all":
        clauses.append("category = ?")
        params.append(category)

    if verified_only:
        clauses.append("verified = 1")

    if free_type and free_type != "all":
        clauses.append("free_type = ?")
        params.append(free_type)

    if q.strip():
        like = f"%{q.strip()}%"
        clauses.append(
            "(title_zh LIKE ? OR title_en LIKE ? OR vendor LIKE ? OR offer_zh LIKE ? OR conditions_zh LIKE ? OR regions LIKE ?)"
        )
        params.extend([like, like, like, like, like, like])

    order_map = {
        "fit": "fit_score DESC, value_score DESC, first_seen_at DESC",
        "value": "value_score DESC, fit_score DESC, first_seen_at DESC",
        "newest": "first_seen_at DESC, fit_score DESC",
        "ending": "CASE WHEN deadline IS NULL OR deadline = '' THEN 1 ELSE 0 END, deadline ASC, fit_score DESC",
        "priority": "CASE exec_priority WHEN 'P0' THEN 0 WHEN 'P1' THEN 1 ELSE 2 END, fit_score DESC",
    }
    if tab == "queue":
        order_sql = "CASE exec_status WHEN 'needs_approval' THEN 0 WHEN 'running' THEN 1 WHEN 'queued' THEN 2 ELSE 3 END, CASE exec_priority WHEN 'P0' THEN 0 WHEN 'P1' THEN 1 ELSE 2 END, fit_score DESC"
    elif tab == "top_value":
        order_sql = order_map["value"]
    elif tab == "expiring":
        order_sql = order_map["ending"]
    else:
        order_sql = order_map.get(sort, order_map["fit"])

    where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = f"SELECT * FROM deals {where_sql} ORDER BY {order_sql} LIMIT ?"
    params.append(limit)
    rows = conn.execute(sql, params).fetchall()
    return [_decode_deal_row(r) for r in rows]


def update_deal_execution(
    conn: sqlite3.Connection,
    deal_id: int,
    *,
    exec_status: str,
    exec_priority: str | None = None,
    exec_log: str | None = None,
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
    if not row:
        raise ValueError(f"Deal {deal_id} not found")
    ts = now_iso()
    prio = exec_priority or row["exec_priority"] or "P1"
    log_text = exec_log if exec_log is not None else (row["exec_log"] or "")
    is_claimed = 1 if exec_status == "done" else row["is_claimed"]
    conn.execute(
        """
        UPDATE deals
        SET exec_status = ?, exec_priority = ?, exec_log = ?, exec_updated_at = ?, is_claimed = ?
        WHERE id = ?
        """,
        (exec_status, prio, log_text[:600], ts, is_claimed, deal_id),
    )
    conn.commit()
    return _decode_deal_row(conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone())


def auto_enqueue_high_priority(conn: sqlite3.Connection, min_fit: int = 80, safe_only: bool = True) -> int:
    profile = get_profile(conn)
    enabled_cats = profile.get("enabled_categories") or [c["key"] for c in CATEGORIES]
    placeholders = ",".join("?" for _ in enabled_cats)
    safe_clause = "AND auto_claimable = 1" if safe_only else ""
    ts = now_iso()
    cur = conn.execute(
        f"""
        UPDATE deals
        SET exec_status = CASE WHEN auto_claimable = 1 THEN 'queued' ELSE 'needs_approval' END,
            exec_updated_at = ?
        WHERE status = 'active'
          AND is_ignored = 0
          AND is_claimed = 0
          AND exec_status = 'idle'
          AND fit_score >= ?
          AND category IN ({placeholders})
          {safe_clause}
        """,
        [ts, min_fit] + list(enabled_cats),
    )
    conn.commit()
    return cur.rowcount


def pop_next_queued_deal(conn: sqlite3.Connection) -> dict[str, Any] | None:
    row = conn.execute(
        """
        SELECT * FROM deals
        WHERE status = 'active' AND is_ignored = 0 AND exec_status = 'queued'
        ORDER BY CASE exec_priority WHEN 'P0' THEN 0 WHEN 'P1' THEN 1 ELSE 2 END,
                 auto_claimable DESC, fit_score DESC
        LIMIT 1
        """
    ).fetchone()
    return _decode_deal_row(row) if row else None


def get_dashboard_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    profile = get_profile(conn)
    enabled_cats = profile.get("enabled_categories") or [c["key"] for c in CATEGORIES]
    now = now_utc()
    since_24h = (now - dt.timedelta(hours=24)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    today_str = now.date().isoformat()
    in_7_days = (now.date() + dt.timedelta(days=7)).isoformat()
    in_3_days = (now.date() + dt.timedelta(days=3)).isoformat()

    placeholders = ",".join("?" for _ in enabled_cats) if enabled_cats else "'ai'"
    cat_filter = f"category IN ({placeholders})" if enabled_cats else "1=1"
    cat_params = list(enabled_cats)

    active_total = conn.execute(
        f"SELECT COUNT(*) FROM deals WHERE status='active' AND is_ignored=0 AND {cat_filter}",
        cat_params,
    ).fetchone()[0]

    new_24h = conn.execute(
        f"SELECT COUNT(*) FROM deals WHERE status='active' AND is_ignored=0 AND first_seen_at >= ? AND {cat_filter}",
        [since_24h] + cat_params,
    ).fetchone()[0]

    expiring_7d = conn.execute(
        f"""
        SELECT COUNT(*) FROM deals
        WHERE status='active' AND is_ignored=0
          AND deadline IS NOT NULL AND deadline != ''
          AND substr(deadline, 1, 10) >= ? AND substr(deadline, 1, 10) <= ?
          AND {cat_filter}
        """,
        [today_str, in_7_days] + cat_params,
    ).fetchone()[0]

    true_free = conn.execute(
        f"""
        SELECT COUNT(*) FROM deals
        WHERE status='active' AND is_ignored=0
          AND free_type IN ('免费领', '真正免费', '免费额度', '免费试用')
          AND {cat_filter}
        """,
        cat_params,
    ).fetchone()[0]

    high_fit_count = conn.execute(
        f"SELECT COUNT(*) FROM deals WHERE status='active' AND is_ignored=0 AND fit_score >= 78 AND {cat_filter}",
        cat_params,
    ).fetchone()[0]

    queued_count = conn.execute(
        "SELECT COUNT(*) FROM deals WHERE exec_status IN ('queued', 'running', 'needs_approval')"
    ).fetchone()[0]
    approval_count = conn.execute(
        "SELECT COUNT(*) FROM deals WHERE exec_status = 'needs_approval'"
    ).fetchone()[0]

    ai_news_24h = conn.execute(
        "SELECT COUNT(*) FROM ai_news WHERE published_at >= ? OR fetched_at >= ?",
        (since_24h, since_24h),
    ).fetchone()[0]
    ai_news_total = conn.execute("SELECT COUNT(*) FROM ai_news").fetchone()[0]

    category_counts: dict[str, int] = {}
    for row in conn.execute(
        "SELECT category, COUNT(*) AS cnt FROM deals WHERE status='active' AND is_ignored=0 GROUP BY category"
    ).fetchall():
        category_counts[row["category"]] = row["cnt"]

    favorites_count = conn.execute("SELECT COUNT(*) FROM deals WHERE is_favorite=1").fetchone()[0]
    expired_count = conn.execute("SELECT COUNT(*) FROM deals WHERE status='expired'").fetchone()[0]
    claimed_count = conn.execute("SELECT COUNT(*) FROM deals WHERE is_claimed=1").fetchone()[0]

    spotlight_row = conn.execute(
        f"""
        SELECT * FROM deals
        WHERE status='active' AND is_ignored=0 AND {cat_filter}
        ORDER BY (fit_score * 0.65 + value_score * 0.35) DESC, verified DESC, first_seen_at DESC
        LIMIT 1
        """,
        cat_params,
    ).fetchone()

    top_news_row = conn.execute(
        "SELECT * FROM ai_news ORDER BY importance DESC, published_at DESC LIMIT 1"
    ).fetchone()

    urgent_trials = conn.execute(
        "SELECT COUNT(*) FROM trials WHERE status='active' AND substr(renew_at, 1, 10) <= ?",
        (in_3_days,),
    ).fetchone()[0]
    active_trials = conn.execute("SELECT COUNT(*) FROM trials WHERE status='active'").fetchone()[0]

    last_scan = conn.execute("SELECT * FROM scan_runs ORDER BY id DESC LIMIT 1").fetchone()

    return {
        "kpis": {
            "active_total": active_total,
            "new_24h": new_24h,
            "expiring_7d": expiring_7d,
            "ai_news_24h": ai_news_24h,
            "ai_news_total": ai_news_total,
            "true_free": true_free,
            "high_fit_count": high_fit_count,
            "queued_count": queued_count,
            "approval_count": approval_count,
            "urgent_trials": urgent_trials,
            "active_trials": active_trials,
        },
        "counts": {
            "categories": category_counts,
            "favorites": favorites_count,
            "expired": expired_count,
            "claimed": claimed_count,
            "expiring": expiring_7d,
            "queue": queued_count,
            "ai_news": ai_news_total,
        },
        "spotlight": _decode_deal_row(spotlight_row) if spotlight_row else None,
        "headline_news": dict(top_news_row) if top_news_row else None,
        "last_scan": dict(last_scan) if last_scan else None,
        "profile": profile,
    }


def list_ai_news(conn: sqlite3.Connection, limit: int = 50, q: str = "") -> list[dict[str, Any]]:
    if q.strip():
        like = f"%{q.strip()}%"
        rows = conn.execute(
            """
            SELECT * FROM ai_news
            WHERE title LIKE ? OR vendor LIKE ? OR summary LIKE ?
            ORDER BY published_at DESC, importance DESC LIMIT ?
            """,
            (like, like, like, limit),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM ai_news ORDER BY published_at DESC, importance DESC LIMIT ?",
            (limit,),
        ).fetchall()
    out = []
    for r in rows:
        item = dict(r)
        try:
            item["tags"] = json.loads(item.pop("tags_json", "[]") or "[]")
        except Exception:
            item["tags"] = []
        out.append(item)
    return out


def list_trials(conn: sqlite3.Connection) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM trials ORDER BY CASE WHEN status='active' THEN 0 ELSE 1 END, renew_at ASC"
    ).fetchall()
    today = now_utc().date()
    result = []
    for r in rows:
        item = dict(r)
        try:
            renew_date = dt.date.fromisoformat(item["renew_at"][:10])
            item["days_left"] = (renew_date - today).days
        except Exception:
            item["days_left"] = None
        result.append(item)
    return result


def create_trial(conn: sqlite3.Connection, payload: dict[str, Any]) -> dict[str, Any]:
    ts = now_iso()
    cur = conn.execute(
        """
        INSERT INTO trials (deal_id, service_name, plan_name, card_hint, cancel_url, started_at, renew_at, monthly_cost, status, notes, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'active', ?, ?)
        """,
        (
            payload.get("deal_id"),
            payload["service_name"].strip(),
            payload.get("plan_name", "").strip(),
            payload.get("card_hint", "").strip(),
            payload.get("cancel_url", "").strip(),
            payload.get("started_at") or ts[:10],
            payload["renew_at"][:10],
            payload.get("monthly_cost", "").strip(),
            payload.get("notes", "").strip(),
            ts,
        ),
    )
    if payload.get("deal_id"):
        conn.execute("UPDATE deals SET is_claimed = 1 WHERE id = ?", (payload["deal_id"],))
    conn.commit()
    row = conn.execute("SELECT * FROM trials WHERE id = ?", (cur.lastrowid,)).fetchone()
    return dict(row)
