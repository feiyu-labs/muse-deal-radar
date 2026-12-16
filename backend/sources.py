"""Multi-layer collectors: First-hand feeds + Keenable 1.0 + optional Exa semantic radar + SSRF-safe verifier."""

from __future__ import annotations

import concurrent.futures
import datetime as dt
import email.utils
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from typing import Any

from backend.config import (
    COMMUNITY_FEED_URL,
    EACC_FEED_URL,
    GITHUB_RELEASE_REPOS,
    KEENABLE_CLOUD_MONITORS,
    KEENABLE_SEARCH_QUERIES,
    RELEASES_FRU_URL,
)
from backend.db import now_iso
from backend.keenable_client import KeenableClient, KeenableError
from backend.translator import strip_markdown
from backend.verifier import (
    clean_and_canonicalize_url,
    detect_category,
    infer_vendor,
    is_noise_title,
    is_safe_public_url,
    make_fingerprint,
)

USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 MuseDealRadar/2.1"

DEAL_SIGNAL_RE = re.compile(
    r"(free\s+tier|free\s+credit|free\s+api|free\s+trial|promo\s+code|coupon|discount|"
    r"%\s*off|giveaway|lifetime\s+deal|student\s+pack|startup\s+credit|launchpool|airdrop|"
    r"cashback|sign[- ]?up\s+bonus|免费|白嫖|额度|优惠|折扣|返现|开卡|限免|羊毛|立减)",
    re.IGNORECASE,
)

OFFICIAL_DOMAINS = (
    "openai.com", "anthropic.com", "claude.ai", "ai.google.dev", "cloud.google.com",
    "deepmind.google", "cursor.com", "windsurf.com", "github.com", "cloudflare.com",
    "vercel.com", "aws.amazon.com", "oracle.com", "deepseek.com", "openrouter.ai",
    "groq.com", "perplexity.ai", "huggingface.co", "digitalocean.com", "hetzner.com",
    "jetbrains.com", "notion.so", "wise.com", "revolut.com", "n26.com", "bybit.com",
    "okx.com", "binance.com", "bitget.com", "redotpay.com", "ether.fi", "adobe.com",
)


def _http_get_text(url: str, timeout: int = 10, max_bytes: int = 1_500_000, *, check_ssrf: bool = False) -> str:
    if check_ssrf:
        safe, reason = is_safe_public_url(url, resolve_dns=True)
        if not safe:
            raise ValueError(reason)
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "application/json, application/xml, text/xml, text/html, */*",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return resp.read(max_bytes).decode("utf-8", errors="replace")


def _parse_date_to_iso(raw: str | None) -> str:
    if not raw:
        return now_iso()
    s = raw.strip()
    try:
        if re.match(r"^\d{4}-\d{2}-\d{2}", s):
            return s if "T" in s else f"{s[:10]}T00:00:00Z"
        parsed = email.utils.parsedate_to_datetime(s)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except Exception:
        return now_iso()


def _is_official_host(url: str) -> bool:
    u = (url or "").lower()
    if any(ugc in u for ugc in ["/square/post/", "/community/", "/forum/", "reddit.com", "linux.do", "v2ex.com", "nodeseek.com"]):
        return False
    return any(dom in u for dom in OFFICIAL_DOMAINS)


# ---------------------------------------------------------------------------
# Layer 1: Zero-Cost First-Hand AI News & Deal Radars
# ---------------------------------------------------------------------------

def fetch_eacc_news(limit: int = 20) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    try:
        xml_text = _http_get_text(EACC_FEED_URL, timeout=10)
        root = ET.fromstring(xml_text)
        for item in root.findall(".//item")[:limit]:
            title = strip_markdown(item.findtext("title") or "")
            link = (item.findtext("link") or "").strip()
            desc = strip_markdown(re.sub(r"<[^>]+>", " ", (item.findtext("description") or "")))
            pub = _parse_date_to_iso(item.findtext("pubDate"))
            if not title or not link:
                continue
            clean_url, _ = clean_and_canonicalize_url(link)
            imp = 5 if any(k in title.lower() for k in ["gpt", "claude", "gemini", "deepseek", "free", "price", "降价", "免费"]) else 4
            items.append({
                "fingerprint": make_fingerprint(clean_url, title, "e-acc"),
                "title": title[:160],
                "vendor": infer_vendor(title, clean_url),
                "summary": desc[:200],
                "url": clean_url,
                "source_name": "前沿 AI 动态",
                "importance": imp,
                "published_at": pub,
                "tags": ["AI 动态"],
            })
    except Exception:
        pass
    return items


def fetch_releases_fru(limit: int = 15) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    try:
        raw = _http_get_text(RELEASES_FRU_URL, timeout=10)
        data = json.loads(raw)
        rows = data if isinstance(data, list) else (data.get("releases") or data.get("data") or [])
        for r in rows[:limit]:
            title = strip_markdown(r.get("title") or r.get("name") or "")
            url = (r.get("url") or r.get("link") or "https://releases.fru.dev").strip()
            company = (r.get("company") or r.get("vendor") or "").strip()
            summary = strip_markdown(r.get("summary") or r.get("description") or "")
            pub = _parse_date_to_iso(r.get("date") or r.get("published_at") or r.get("publishedAt"))
            if not title:
                continue
            clean_url, _ = clean_and_canonicalize_url(url)
            items.append({
                "fingerprint": make_fingerprint(f"{clean_url}#{title[:40]}", title, company),
                "title": f"{company.capitalize()}：{title}" if company and company.lower() not in title.lower() else title,
                "vendor": company.capitalize() if company else infer_vendor(title, clean_url),
                "summary": summary[:200],
                "url": clean_url,
                "source_name": "官方更新日志",
                "importance": 4,
                "published_at": pub,
                "tags": ["官方更新", company or "AI"],
            })
    except Exception:
        pass
    return items


def fetch_github_releases() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    ns = {"atom": "http://www.w3.org/2005/Atom"}

    def _one(repo: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        try:
            xml_text = _http_get_text(f"https://github.com/{repo}/releases.atom", timeout=8)
            root = ET.fromstring(xml_text)
            for entry in root.findall("atom:entry", ns)[:2]:
                title = strip_markdown(entry.findtext("atom:title", default="", namespaces=ns) or "")
                link_el = entry.find("atom:link", ns)
                url = link_el.attrib.get("href", "") if link_el is not None else f"https://github.com/{repo}/releases"
                updated = _parse_date_to_iso(entry.findtext("atom:updated", default="", namespaces=ns))
                content = strip_markdown(re.sub(r"<[^>]+>", " ", entry.findtext("atom:content", default="", namespaces=ns) or ""))
                if not title:
                    continue
                out.append({
                    "fingerprint": make_fingerprint(url, f"{repo} {title}", repo),
                    "title": f"{repo.split('/')[-1]} 发布新版本 {title}",
                    "vendor": repo.split("/")[0],
                    "summary": content[:180],
                    "url": url,
                    "source_name": "开源版本发布",
                    "importance": 4,
                    "published_at": updated,
                    "tags": ["开发工具"],
                })
        except Exception:
            pass
        return out

    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        for res in pool.map(_one, GITHUB_RELEASE_REPOS):
            items.extend(res)
    return items


def fetch_hn_deals() -> list[dict[str, Any]]:
    """Query Hacker News Algolia for free-tier / credit / launch promo stories in the last 14 days."""
    deals: list[dict[str, Any]] = []
    since_ts = int(time.time()) - 14 * 86400
    queries = ["free credits AI", "free tier API"]
    seen_ids: set[str] = set()
    for q in queries:
        try:
            qs = urllib.parse.urlencode({
                "query": q,
                "tags": "story",
                "numericFilters": f"created_at_i>{since_ts},points>12",
                "hitsPerPage": 10,
            })
            data = json.loads(_http_get_text(f"https://hn.algolia.com/api/v1/search_by_date?{qs}", timeout=8))
            for hit in data.get("hits") or []:
                oid = str(hit.get("objectID") or "")
                if oid in seen_ids:
                    continue
                seen_ids.add(oid)
                title = strip_markdown(hit.get("title") or "")
                url = (hit.get("url") or f"https://news.ycombinator.com/item?id={oid}").strip()
                if not title or is_noise_title(title) or not DEAL_SIGNAL_RE.search(title):
                    continue
                is_off = _is_official_host(url)
                deals.append({
                    "title_zh": title,
                    "title_en": title,
                    "offer_zh": f"Hacker News 热门讨论（{hit.get('points', 0)} 赞）：{title}",
                    "source_url": url,
                    "official_url": url if is_off else "",
                    "source_name": "海外技术社区",
                    "verified": is_off,
                    "first_seen_at": _parse_date_to_iso(hit.get("created_at")),
                })
        except Exception:
            pass
    return deals


def fetch_exa_semantic_deals(enabled_categories: list[str] | None = None) -> tuple[list[dict[str, Any]], str]:
    """Optional Exa semantic radar for non-keyword AI grants & developer credit programs."""
    exa_key = os.environ.get("EXA_API_KEY", "").strip()
    if not exa_key:
        return [], ""
    if enabled_categories and "ai" not in enabled_categories:
        return [], ""

    payload = {
        "query": "Official announcement offering free AI API developer credits, startup grants, or free Pro subscription trial in 2026:",
        "type": "lite",
        "numResults": 6,
        "contents": {"highlights": {"numSentences": 2}},
    }
    req = urllib.request.Request(
        "https://api.exa.ai/search",
        data=json.dumps(payload).encode("utf-8"),
        headers={"x-api-key": exa_key, "Content-Type": "application/json"},
        method="POST",
    )
    deals: list[dict[str, Any]] = []
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8", errors="replace"))
        for r in data.get("results") or []:
            title = strip_markdown(r.get("title") or "")
            url = (r.get("url") or "").strip()
            hl = strip_markdown(" ".join(r.get("highlights") or []))
            if not title or not url or is_noise_title(title):
                continue
            is_off = _is_official_host(url)
            deals.append({
                "title_zh": title,
                "title_en": title,
                "category": detect_category(f"{title} {hl}", fallback="ai"),
                "offer_zh": hl[:260] or title,
                "evidence_quote": hl[:220],
                "source_url": url,
                "official_url": url if is_off else "",
                "source_name": "语义检索发现",
                "verified": is_off and len(hl) > 50,
            })
        return deals, f"Exa 语义发现: ok({len(deals)})"
    except Exception as e:
        return [], f"Exa 跳过({e})"


def fetch_community_baseline_feed(max_items: int = 75) -> list[dict[str, Any]]:
    deals: list[dict[str, Any]] = []
    cat_map = {
        "ai": "ai",
        "ai_tool": "ai",
        "dev": "vps",
        "cloud": "vps",
        "vps": "vps",
        "domain": "vps",
        "bank": "bank_ucard",
        "card": "bank_ucard",
        "ucard": "bank_ucard",
        "finance": "bank_ucard",
        "crypto": "crypto",
        "exchange": "crypto",
        "software": "software",
        "membership": "software",
        "subscription": "software",
        "shopping": "software",
    }
    try:
        raw = _http_get_text(COMMUNITY_FEED_URL, timeout=12, max_bytes=3_000_000)
        data = json.loads(raw)
        for item in data.get("deals") or []:
            if item.get("status") == "expired":
                continue
            title_zh = strip_markdown(item.get("titleZh") or item.get("title") or "")
            if not title_zh:
                continue
            src_cat = (item.get("category") or "").lower()
            mapped_cat = cat_map.get(src_cat) or detect_category(f"{title_zh} {item.get('offerZh', '')}")
            official_url = (item.get("officialUrl") or "").strip()
            source_url = (item.get("accessUrl") or item.get("sourceUrl") or official_url).strip()
            if not source_url:
                continue
            deals.append({
                "title_zh": title_zh,
                "title_en": strip_markdown(item.get("titleEn") or item.get("title") or ""),
                "vendor": (item.get("vendor") or "").strip(),
                "category": mapped_cat,
                "offer_zh": strip_markdown(item.get("offerZh") or item.get("offer") or ""),
                "offer_en": strip_markdown(item.get("offerEn") or item.get("offer") or ""),
                "conditions_zh": strip_markdown(item.get("conditionsZh") or item.get("conditions") or ""),
                "steps": item.get("stepsZh") or item.get("steps") or [],
                "regions": (item.get("regionsZh") or item.get("regions") or "全球可用").strip(),
                "region_codes": item.get("regionCodes") or None,
                "value_text": (item.get("valueTextZh") or item.get("valueText") or "").strip(),
                "value_usd": item.get("valueUsd"),
                "free_type": (item.get("freeType") or "").strip() or None,
                "official_url": official_url,
                "source_url": source_url,
                "source_name": f"开源共享库 · {item.get('sourceName') or '社区'}",
                "link_type": item.get("linkType") or ("official" if official_url else "source"),
                "verified": bool(item.get("verified")),
                "risk_note": (item.get("riskZh") or item.get("riskNote") or "").strip(),
                "deadline": (item.get("endsAt") or "")[:10] or None,
                "first_seen_at": item.get("firstSeenAt") or now_iso(),
                "last_verified_at": item.get("lastVerifiedAt"),
            })
            if len(deals) >= max_items:
                break
    except Exception:
        pass
    return deals


# ---------------------------------------------------------------------------
# Layer 2: Keenable 1.0 Pro/Realtime Search & Cloud Monitors v2
# ---------------------------------------------------------------------------

def fetch_keenable_search_deals(
    client: KeenableClient,
    *,
    tier: str = "full",
    enabled_categories: list[str] | None = None,
) -> tuple[list[dict[str, Any]], list[str]]:
    if not client.enabled:
        return [], ["未配置 Keenable 密钥，已跳过全网检索"]

    selected = []
    enabled_set = set(enabled_categories or [])
    for q in KEENABLE_SEARCH_QUERIES:
        if tier == "fast" and q["tier"] != "fast":
            continue
        if enabled_set and q["category"] not in enabled_set:
            continue
        selected.append(q)

    deals: list[dict[str, Any]] = []
    logs: list[str] = []

    def _run_query(qcfg: dict[str, Any]) -> tuple[str, list[dict[str, Any]], str]:
        try:
            results = client.search(
                qcfg["query"],
                mode=qcfg["mode"],
                max_results=qcfg["max_results"],
                query_time=qcfg.get("query_time", "7d"),
                objective=qcfg.get("objective"),
            )
            out: list[dict[str, Any]] = []
            for r in results:
                title = strip_markdown(r.get("title") or "")
                url = (r.get("url") or "").strip()
                snippet = strip_markdown(r.get("snippet") or r.get("description") or "")
                if not title or not url or is_noise_title(title):
                    continue
                is_off = _is_official_host(url)
                out.append({
                    "title_zh": title,
                    "title_en": title,
                    "category": detect_category(f"{title} {snippet}", fallback=qcfg["category"]),
                    "offer_zh": snippet[:260] or title,
                    "evidence_quote": snippet[:220],
                    "source_url": url,
                    "official_url": url if is_off else "",
                    "source_name": "全网实时检索",
                    "verified": is_off and len(snippet) > 60,
                    "last_verified_at": now_iso() if is_off else None,
                })
            return qcfg["id"], out, f"ok({len(out)})"
        except KeenableError as e:
            return qcfg["id"], [], f"err({e.status})"
        except Exception as e:
            return qcfg["id"], [], f"err({e})"

    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        for qid, found, status in pool.map(_run_query, selected):
            deals.extend(found)
            logs.append(f"检索[{qid}]: {status}")

    return deals, logs


def bootstrap_keenable_cloud_monitors(conn, client: KeenableClient) -> dict[str, Any]:
    if not client.enabled:
        return {"ok": False, "error": "尚未配置 Keenable 密钥", "monitors": []}

    existing_remote = client.list_monitors()
    by_name = {m.get("name", ""): m for m in existing_remote}
    synced: list[dict[str, Any]] = []

    for spec in KEENABLE_CLOUD_MONITORS:
        remote = by_name.get(spec["name"])
        if not remote:
            try:
                remote = client.create_monitor(
                    name=spec["name"],
                    query=spec["query"],
                    cron_expr=spec["cron"],
                    timezone="Asia/Shanghai",
                )
            except KeenableError as e:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO cloud_monitors (monitor_key, remote_id, name, category, query, cron_expr, status, last_synced_at)
                    VALUES (?, '', ?, ?, ?, ?, ?, ?)
                    """,
                    (spec["key"], spec["name"], spec["category"], spec["query"], spec["cron"], f"error:{e.status}", now_iso()),
                )
                continue
        rid = str(remote.get("id") or remote.get("monitor_id") or "")
        status = remote.get("status") or "active"
        conn.execute(
            """
            INSERT OR REPLACE INTO cloud_monitors (monitor_key, remote_id, name, category, query, cron_expr, status, last_synced_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (spec["key"], rid, spec["name"], spec["category"], spec["query"], spec["cron"], status, now_iso()),
        )
        synced.append({"key": spec["key"], "remote_id": rid, "name": spec["name"], "status": status, "cron": spec["cron"]})

    conn.commit()
    return {"ok": True, "monitors": synced}


def sync_keenable_cloud_monitors(conn, client: KeenableClient) -> tuple[list[dict[str, Any]], list[str]]:
    if not client.enabled:
        return [], []
    rows = conn.execute("SELECT * FROM cloud_monitors WHERE remote_id != ''").fetchall()
    if not rows:
        return [], ["云端监控尚未开启"]

    deals: list[dict[str, Any]] = []
    logs: list[str] = []
    for row in rows:
        rid = row["remote_id"]
        try:
            results = client.get_monitor_results(rid, min_importance=3)
            count = 0
            for r in results:
                title = strip_markdown(r.get("title") or "")
                url = (r.get("url") or "").strip()
                snippet = strip_markdown(r.get("snippet") or r.get("summary") or "")
                if not title or not url:
                    continue
                is_off = _is_official_host(url)
                deals.append({
                    "title_zh": title,
                    "title_en": title,
                    "category": detect_category(f"{title} {snippet}", fallback=row["category"]),
                    "offer_zh": snippet[:260] or title,
                    "evidence_quote": snippet[:220],
                    "source_url": url,
                    "official_url": url if is_off else "",
                    "source_name": f"云端监控 · {row['name']}",
                    "verified": is_off,
                })
                count += 1
            conn.execute(
                "UPDATE cloud_monitors SET last_synced_at = ?, last_result_count = ? WHERE monitor_key = ?",
                (now_iso(), count, row["monitor_key"]),
            )
            logs.append(f"云监控[{row['monitor_key']}]: +{count}")
        except KeenableError as e:
            logs.append(f"云监控[{row['monitor_key']}]: err({e.status})")
    conn.commit()
    return deals, logs


# ---------------------------------------------------------------------------
# Layer 3: SSRF-Safe Live Page Verification
# ---------------------------------------------------------------------------

def verify_url_with_keenable(url: str, client: KeenableClient) -> dict[str, Any]:
    safe, reason = is_safe_public_url(url, resolve_dns=True)
    if not safe:
        return {
            "ok": False,
            "method": "blocked",
            "clean_url": url,
            "had_aff_params": False,
            "verified": False,
            "status": "unverified",
            "evidence_quote": "",
            "error": reason,
            "verified_at": now_iso(),
        }

    clean_url, had_aff = clean_and_canonicalize_url(url)
    if client.enabled:
        prompt = (
            "请严格依据网页原文，用简洁中文回答，严禁编造："
            "1) 活动是否有效(有效/已结束/未知)；"
            "2) 具体优惠和金额；"
            "3) 领取条件（地区、外卡、实名、学生、自动续费）；"
            "4) 截止日期（没写就写未公布）；"
            "5) 摘录一句最关键的原文条款。"
        )
        try:
            results = client.fetch([clean_url], prompt=prompt, max_chars=1600, max_age_hours=0)
            if results:
                item = results[0]
                content = strip_markdown(item.get("content") or "")
                title = strip_markdown(item.get("title") or "")
                is_dead = any(k in content.lower() for k in ["404", "not found", "expired", "ended", "已结束", "已失效", "已过期"])
                return {
                    "ok": True,
                    "method": "keenable_live_fetch",
                    "clean_url": clean_url,
                    "had_aff_params": had_aff,
                    "title": title,
                    "content": content,
                    "verified": bool(content) and not is_dead,
                    "status": "expired" if is_dead else "active",
                    "evidence_quote": content[:260],
                    "verified_at": now_iso(),
                }
        except KeenableError as e:
            fallback_err = f"Keenable fetch error {e.status}"
        except Exception as e:
            fallback_err = str(e)
    else:
        fallback_err = "KEENABLE_API_KEY not set"

    try:
        html = _http_get_text(clean_url, timeout=8, max_bytes=120_000, check_ssrf=True)
        m_title = re.search(r"<title[^>]*>(.*?)</title>", html, re.IGNORECASE | re.DOTALL)
        title = strip_markdown(m_title.group(1)) if m_title else ""
        text = strip_markdown(re.sub(r"<[^>]+>", " ", html))
        is_dead = any(k in text.lower() for k in ["offer has ended", "promotion has expired", "活动已结束"])
        return {
            "ok": True,
            "method": "http_probe",
            "clean_url": clean_url,
            "had_aff_params": had_aff,
            "title": title[:140],
            "content": text[:600],
            "verified": bool(text) and not is_dead,
            "status": "expired" if is_dead else "active",
            "evidence_quote": text[:240],
            "verified_at": now_iso(),
            "note": fallback_err,
        }
    except Exception as e:
        return {
            "ok": False,
            "method": "failed",
            "clean_url": clean_url,
            "had_aff_params": had_aff,
            "verified": False,
            "status": "unverified",
            "evidence_quote": "",
            "error": str(e),
            "verified_at": now_iso(),
        }
