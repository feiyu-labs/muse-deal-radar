"""Tiered patrol engine, Chinese copy polisher, scheduled re-verifier, and one-click intake."""

from __future__ import annotations

import json
import sqlite3
from typing import Any, Callable

from backend.db import (
    _decode_deal_row,
    auto_enqueue_high_priority,
    get_profile,
    now_iso,
    refresh_expired_deals,
    upsert_ai_news,
    upsert_deal,
)
from backend.keenable_client import KeenableClient
from backend.sources import (
    fetch_community_baseline_feed,
    fetch_eacc_news,
    fetch_exa_semantic_deals,
    fetch_github_releases,
    fetch_hn_deals,
    fetch_keenable_search_deals,
    fetch_releases_fru,
    sync_keenable_cloud_monitors,
    verify_url_with_keenable,
)
from backend.translator import (
    batch_polish_with_deepseek,
    needs_chinese_polish,
    rule_polish_chinese,
    strip_markdown,
)
from backend.verifier import compute_dual_scores, enrich_candidate_deal, is_safe_public_url

ProgressCallback = Callable[[dict[str, Any]], None]


def _emit(cb: ProgressCallback | None, step: int, total: int, stage: str, message: str, **extra: Any) -> None:
    if cb:
        cb({
            "step": step,
            "total": total,
            "stage": stage,
            "message": message,
            "timestamp": now_iso(),
            **extra,
        })


def _polish_deal_candidates_zh(candidates: list[dict[str, Any]]) -> None:
    """Ensure every deal candidate has clean, concise Chinese title & summary."""
    to_translate: list[tuple[int, dict[str, Any]]] = []
    for idx, c in enumerate(candidates):
        title = strip_markdown(c.get("title_zh") or c.get("title") or "")
        offer = strip_markdown(c.get("offer_zh") or c.get("summary") or "")
        c["title_zh"] = title
        c["offer_zh"] = offer
        if needs_chinese_polish(title, offer):
            to_translate.append((idx, c))

    if not to_translate:
        return

    # Optional batch LLM polish via DeepSeek (fast, pennies per 1k items)
    llm_map = batch_polish_with_deepseek([c for _, c in to_translate], kind="deal")
    for pos, (orig_idx, c) in enumerate(to_translate):
        polished = llm_map.get(pos)
        if polished and polished.get("title_zh"):
            c["title_zh"] = strip_markdown(polished["title_zh"])
            if polished.get("offer_zh"):
                c["offer_zh"] = strip_markdown(polished["offer_zh"])
            if polished.get("conditions_zh") and not c.get("conditions_zh"):
                c["conditions_zh"] = strip_markdown(polished["conditions_zh"])
        else:
            t_zh, o_zh = rule_polish_chinese(
                c.get("title_zh", ""),
                c.get("offer_zh", ""),
                vendor=c.get("vendor", ""),
                value_text=c.get("value_text", ""),
            )
            c["title_zh"] = t_zh
            c["offer_zh"] = o_zh


def _polish_news_zh(items: list[dict[str, Any]]) -> None:
    to_translate: list[tuple[int, dict[str, Any]]] = []
    for idx, it in enumerate(items):
        it["title"] = strip_markdown(it.get("title", ""))
        it["summary"] = strip_markdown(it.get("summary", ""))
        if needs_chinese_polish(it["title"], it["summary"]):
            to_translate.append((idx, it))

    if not to_translate:
        return

    llm_map = batch_polish_with_deepseek([it for _, it in to_translate], kind="news")
    for pos, (_, it) in enumerate(to_translate):
        polished = llm_map.get(pos)
        if polished and polished.get("title"):
            it["title"] = strip_markdown(polished["title"])
            if polished.get("summary"):
                it["summary"] = strip_markdown(polished["summary"])
        else:
            t_zh, s_zh = rule_polish_chinese(it["title"], it["summary"], vendor=it.get("vendor", ""))
            it["title"] = t_zh
            it["summary"] = s_zh


def rescore_all_deals(conn: sqlite3.Connection) -> int:
    profile = get_profile(conn)
    rows = conn.execute("SELECT * FROM deals").fetchall()
    updated = 0
    for r in rows:
        deal = _decode_deal_row(r)
        val_score, fit_score, fit_reasons, auto_claimable, exec_priority = compute_dual_scores(deal, profile)
        conn.execute(
            """
            UPDATE deals
            SET value_score = ?, fit_score = ?, fit_reasons_json = ?, auto_claimable = ?, exec_priority = ?
            WHERE id = ?
            """,
            (
                val_score,
                fit_score,
                json.dumps(fit_reasons, ensure_ascii=False),
                1 if auto_claimable else 0,
                exec_priority,
                deal["id"],
            ),
        )
        updated += 1
    conn.commit()
    return updated


def run_verify_cycle(conn: sqlite3.Connection, max_items: int = 8, client: KeenableClient | None = None) -> dict[str, Any]:
    """Scheduled 6h liveness audit: re-verify expiring & top unverified active deals."""
    keenable = client or KeenableClient()
    rows = conn.execute(
        """
        SELECT id FROM deals
        WHERE status = 'active' AND is_ignored = 0
          AND (verified = 0 OR (deadline IS NOT NULL AND deadline != ''))
        ORDER BY fit_score DESC, last_verified_at ASC
        LIMIT ?
        """,
        (max_items,),
    ).fetchall()
    checked = 0
    expired_found = 0
    for r in rows:
        try:
            res = reverify_existing_deal(conn, int(r["id"]), client=keenable)
            checked += 1
            if res["deal"]["status"] == "expired":
                expired_found += 1
        except Exception:
            continue
    return {"checked": checked, "expired_found": expired_found, "finished_at": now_iso()}


def run_patrol_cycle(
    conn: sqlite3.Connection,
    *,
    tier: str = "full",
    trigger_mode: str = "manual",
    on_progress: ProgressCallback | None = None,
    client: KeenableClient | None = None,
) -> dict[str, Any]:
    keenable = client or KeenableClient()
    profile = get_profile(conn)
    started_at = now_iso()

    cur = conn.execute(
        "INSERT INTO scan_runs (tier, trigger_mode, started_at, status) VALUES (?, ?, ?, 'running')",
        (tier, trigger_mode, started_at),
    )
    run_id = int(cur.lastrowid)
    conn.commit()

    new_deals = 0
    updated_deals = 0
    new_news = 0
    verified_count = 0
    logs: list[str] = []
    candidates: list[dict[str, Any]] = []
    news_items: list[dict[str, Any]] = []

    try:
        _emit(on_progress, 1, 5, "first_hand", "正在拉取一手 AI 发布源与海外技术社区...")
        news_items.extend(fetch_eacc_news())
        news_items.extend(fetch_releases_fru())
        if tier == "full":
            news_items.extend(fetch_github_releases())
        hn_deals = fetch_hn_deals()
        candidates.extend(hn_deals)
        logs.append(f"一手资讯={len(news_items)}, HN={len(hn_deals)}")

        if tier == "full" and profile.get("include_community_feed", True):
            _emit(on_progress, 2, 5, "community_feed", "正在同步开源共享库并清洗推广参数...")
            comm_deals = fetch_community_baseline_feed(max_items=75)
            candidates.extend(comm_deals)
            logs.append(f"开源共享库={len(comm_deals)}")
        else:
            _emit(on_progress, 2, 5, "community_feed", "AI 快扫模式：跳过全量共享库，直抓最新突发活动...")

        _emit(on_progress, 3, 5, "keenable", "正在全网实时检索并同步云端定时监控...")
        k_deals, k_logs = fetch_keenable_search_deals(
            keenable,
            tier=tier,
            enabled_categories=profile.get("enabled_categories"),
        )
        m_deals, m_logs = sync_keenable_cloud_monitors(conn, keenable)
        exa_deals, exa_log = fetch_exa_semantic_deals(profile.get("enabled_categories"))
        candidates.extend(k_deals)
        candidates.extend(m_deals)
        candidates.extend(exa_deals)
        logs.extend(k_logs + m_logs + ([exa_log] if exa_log else []))

        _emit(on_progress, 4, 5, "polish", f"正在中文化精炼 {len(candidates)} 条活动与 {len(news_items)} 条资讯...")
        _polish_deal_candidates_zh(candidates)
        _polish_news_zh(news_items)

        _emit(on_progress, 5, 5, "scoring", "正在去重、打分并更新 Muse 优先级队列...")
        for raw in candidates:
            enriched = enrich_candidate_deal(raw, profile)
            if not enriched.get("title_zh") or not enriched.get("clean_url"):
                continue
            _, is_new = upsert_deal(conn, enriched)
            if is_new:
                new_deals += 1
            else:
                updated_deals += 1
            if enriched.get("verified"):
                verified_count += 1

        for n in news_items:
            if upsert_ai_news(conn, n):
                new_news += 1

        expired_now = refresh_expired_deals(conn)
        if expired_now:
            logs.append(f"自动归档过期={expired_now}")

        auto_queued = 0
        if profile.get("auto_enqueue_safe"):
            auto_queued = auto_enqueue_high_priority(conn, min_fit=int(profile.get("alert_threshold", 82)), safe_only=True)
            if auto_queued:
                logs.append(f"自动派给Muse={auto_queued}")

        finished_at = now_iso()
        conn.execute(
            """
            UPDATE scan_runs
            SET finished_at = ?, status = 'completed', new_deals = ?, updated_deals = ?,
                new_news = ?, verified_count = ?, details_json = ?
            WHERE id = ?
            """,
            (
                finished_at,
                new_deals,
                updated_deals,
                new_news,
                verified_count,
                json.dumps({"logs": logs}, ensure_ascii=False),
                run_id,
            ),
        )
        conn.commit()

        result = {
            "run_id": run_id,
            "tier": tier,
            "trigger_mode": trigger_mode,
            "started_at": started_at,
            "finished_at": finished_at,
            "status": "completed",
            "new_deals": new_deals,
            "updated_deals": updated_deals,
            "new_news": new_news,
            "verified_count": verified_count,
            "auto_queued": auto_queued,
            "logs": logs,
        }
        _emit(
            on_progress,
            5,
            5,
            "done",
            f"扫描完成：新增 {new_deals} 条优惠、更新 {updated_deals} 条、新增 {new_news} 条 AI 动态",
            result=result,
        )
        return result

    except Exception as exc:
        finished_at = now_iso()
        conn.execute(
            "UPDATE scan_runs SET finished_at = ?, status = 'failed', error_msg = ? WHERE id = ?",
            (finished_at, str(exc)[:400], run_id),
        )
        conn.commit()
        _emit(on_progress, 5, 5, "error", f"扫描出错：{exc}")
        raise


def intake_deal_from_user(
    conn: sqlite3.Connection,
    *,
    url: str,
    title_hint: str = "",
    category_hint: str = "",
    notes: str = "",
    live_verify: bool = True,
    enqueue: bool = False,
    client: KeenableClient | None = None,
) -> dict[str, Any]:
    safe, reason = is_safe_public_url(url, resolve_dns=True)
    if not safe:
        raise ValueError(reason)

    keenable = client or KeenableClient()
    profile = get_profile(conn)
    verification: dict[str, Any] = {}

    if live_verify and url.strip():
        verification = verify_url_with_keenable(url.strip(), keenable)

    raw = {
        "title_zh": title_hint.strip() or verification.get("title") or url.strip(),
        "title_en": verification.get("title") or "",
        "category": category_hint.strip() if category_hint else "",
        "offer_zh": verification.get("content") or notes.strip() or "手动提交线索",
        "conditions_zh": notes.strip(),
        "source_url": url.strip(),
        "official_url": verification.get("clean_url") or url.strip(),
        "source_name": "手动提交 · 实时核实" if verification.get("ok") else "手动提交",
        "verified": bool(verification.get("verified")),
        "status": verification.get("status") or "active",
        "evidence_quote": verification.get("evidence_quote") or "",
        "had_aff_params": bool(verification.get("had_aff_params")),
        "last_verified_at": verification.get("verified_at"),
    }
    _polish_deal_candidates_zh([raw])
    enriched = enrich_candidate_deal(raw, profile)
    deal_id, is_new = upsert_deal(conn, enriched)
    if enqueue:
        status_next = "queued" if enriched.get("auto_claimable") else "needs_approval"
        conn.execute(
            "UPDATE deals SET exec_status = ?, exec_updated_at = ? WHERE id = ?",
            (status_next, now_iso(), deal_id),
        )
    conn.commit()
    row = conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
    return {
        "deal": _decode_deal_row(row),
        "is_new": is_new,
        "verification": verification,
    }


def ingest_batch_items(
    conn: sqlite3.Connection,
    *,
    deals_in: list[dict[str, Any]] | None = None,
    news_in: list[dict[str, Any]] | None = None,
    source_name: str = "Muse 连接器",
    auto_enqueue_safe: bool = False,
) -> dict[str, Any]:
    """Ingest external search results (e.g., from Meta Muse Secure Vault Keenable connector) safely."""
    from backend.verifier import clean_and_canonicalize_url, infer_vendor, make_fingerprint

    profile = get_profile(conn)
    valid_deals: list[dict[str, Any]] = []
    skipped = 0

    for item in deals_in or []:
        url = (item.get("official_url") or item.get("source_url") or item.get("url") or "").strip()
        safe, _ = is_safe_public_url(url, resolve_dns=False)
        if not safe:
            skipped += 1
            continue
        valid_deals.append({
            "title_zh": item.get("title_zh") or item.get("title") or "",
            "title_en": item.get("title_en") or item.get("title") or "",
            "vendor": item.get("vendor") or "",
            "category": item.get("category") or "",
            "offer_zh": item.get("offer_zh") or item.get("snippet") or item.get("summary") or "",
            "conditions_zh": item.get("conditions_zh") or "",
            "evidence_quote": item.get("evidence_quote") or item.get("snippet") or "",
            "source_url": item.get("source_url") or url,
            "official_url": item.get("official_url") or "",
            "source_name": item.get("source_name") or source_name,
            "verified": bool(item.get("verified")),
            "deadline": item.get("deadline"),
            "value_text": item.get("value_text") or "",
            "value_usd": item.get("value_usd"),
        })

    _polish_deal_candidates_zh(valid_deals)

    new_deals = 0
    updated_deals = 0
    for raw in valid_deals:
        enriched = enrich_candidate_deal(raw, profile)
        if not enriched.get("title_zh") or not enriched.get("clean_url"):
            skipped += 1
            continue
        _, is_new = upsert_deal(conn, enriched)
        if is_new:
            new_deals += 1
        else:
            updated_deals += 1

    valid_news: list[dict[str, Any]] = []
    for n in news_in or []:
        url = (n.get("url") or "").strip()
        title = strip_markdown(n.get("title") or "")
        safe, _ = is_safe_public_url(url, resolve_dns=False)
        if not safe or not title:
            continue
        clean_url, _ = clean_and_canonicalize_url(url)
        valid_news.append({
            "fingerprint": make_fingerprint(clean_url, title, source_name),
            "title": title[:160],
            "vendor": n.get("vendor") or infer_vendor(title, clean_url),
            "summary": strip_markdown(n.get("summary") or n.get("snippet") or "")[:200],
            "url": clean_url,
            "source_name": n.get("source_name") or source_name,
            "importance": int(n.get("importance", 4)),
            "published_at": n.get("published_at") or now_iso(),
            "tags": n.get("tags") or ["AI 动态"],
        })

    _polish_news_zh(valid_news)
    new_news = sum(1 for n in valid_news if upsert_ai_news(conn, n))

    auto_queued = 0
    if auto_enqueue_safe or profile.get("auto_enqueue_safe"):
        auto_queued = auto_enqueue_high_priority(conn, min_fit=int(profile.get("alert_threshold", 82)), safe_only=True)

    conn.commit()
    return {
        "new_deals": new_deals,
        "updated_deals": updated_deals,
        "new_news": new_news,
        "skipped": skipped,
        "auto_queued": auto_queued,
    }


def reverify_existing_deal(
    conn: sqlite3.Connection,
    deal_id: int,
    client: KeenableClient | None = None,
) -> dict[str, Any]:
    row = conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
    if not row:
        raise ValueError(f"Deal {deal_id} not found")
    deal = _decode_deal_row(row)
    target_url = deal.get("official_url") or deal.get("clean_url") or deal.get("source_url")
    keenable = client or KeenableClient()
    verification = verify_url_with_keenable(target_url, keenable)

    profile = get_profile(conn)
    deal["verified"] = bool(verification.get("verified"))
    deal["verification_status"] = "verified" if deal["verified"] else verification.get("status", "unverified")
    if verification.get("status") == "expired":
        deal["status"] = "expired"
    if verification.get("evidence_quote"):
        deal["evidence_quote"] = verification["evidence_quote"]
    val_score, fit_score, fit_reasons, auto_claimable, exec_priority = compute_dual_scores(deal, profile)

    conn.execute(
        """
        UPDATE deals
        SET verified = ?, verification_status = ?, status = ?, evidence_quote = ?,
            value_score = ?, fit_score = ?, fit_reasons_json = ?,
            auto_claimable = ?, exec_priority = ?, last_verified_at = ?
        WHERE id = ?
        """,
        (
            1 if deal["verified"] else 0,
            deal["verification_status"],
            deal["status"],
            deal["evidence_quote"],
            val_score,
            fit_score,
            json.dumps(fit_reasons, ensure_ascii=False),
            1 if auto_claimable else 0,
            exec_priority,
            verification.get("verified_at") or now_iso(),
            deal_id,
        ),
    )
    conn.commit()
    updated = conn.execute("SELECT * FROM deals WHERE id = ?", (deal_id,)).fetchone()
    return {"deal": _decode_deal_row(updated), "verification": verification}
