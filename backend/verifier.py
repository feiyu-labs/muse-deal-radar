"""URL safety (SSRF guard), canonicalization, Aff stripping, trap auditing, Dual Scoring & Auto-Claim eligibility."""

from __future__ import annotations

import datetime as dt
import hashlib
import ipaddress
import re
import socket
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from backend.config import CATEGORY_KEYS
from backend.translator import strip_markdown

AFF_PARAM_PREFIXES = ("utm_", "fbclid", "gclid", "mc_", "spm", "from")
AFF_PARAM_EXACT = {
    "ref", "ref_id", "referral", "referral_code", "aff", "aff_id", "affiliate",
    "affiliate_id", "invite", "invite_code", "inviter", "partner", "partner_id",
    "via", "click_id", "clickid", "irclickid", "promo_ref", "rcode", "share_id",
}

EXPIRED_PATTERNS = [
    re.compile(p, re.IGNORECASE)
    for p in [
        r"this\s+offer\s+has\s+ended",
        r"promotion\s+has\s+expired",
        r"campaign\s+has\s+ended",
        r"no\s+longer\s+available",
        r"sold\s+out",
        r"all\s+claimed",
        r"活动已结束",
        r"已领完",
        r"已过期",
        r"已失效",
    ]
]

NOISE_PATTERNS = [
    "ask hn:", "who is hiring", "lawsuit", "data breach", "hacked", "layoffs",
    "postmortem", "obituary", "ransomware", "cve-20",
]


def is_safe_public_url(raw_url: str, *, resolve_dns: bool = False) -> tuple[bool, str]:
    """Guard against SSRF: only allow public http/https URLs; reject loopback/private/link-local hosts."""
    url = (raw_url or "").strip()
    if not url:
        return False, "链接为空"
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
        return False, "仅支持 http 或 https 链接"
    host = (parsed.hostname or "").strip().lower()
    if not host:
        return False, "缺少有效域名"
    if host in ("localhost", "0.0.0.0") or host.endswith(".local") or host.endswith(".internal"):
        return False, "拒绝访问本机或内网地址"

    # Direct IP literal check
    try:
        ip_obj = ipaddress.ip_address(host)
        if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved or ip_obj.is_multicast:
            return False, "拒绝访问私有或保留 IP"
        return True, ""
    except ValueError:
        pass

    if resolve_dns:
        try:
            infos = socket.getaddrinfo(host, parsed.port or (443 if parsed.scheme == "https" else 80), proto=socket.IPPROTO_TCP)
            for info in infos:
                ip_str = info[4][0]
                ip_obj = ipaddress.ip_address(ip_str)
                if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_link_local or ip_obj.is_reserved:
                    return False, "目标域名解析到内网地址，已拦截"
        except Exception:
            # Allow offline unit tests or transient DNS blips when Keenable proxy fetches remotely
            pass
    return True, ""


def clean_and_canonicalize_url(raw_url: str) -> tuple[str, bool]:
    """Strip tracking/affiliate params and normalize URL. Returns (clean_url, had_aff)."""
    url = (raw_url or "").strip()
    if not url:
        return "", False
    parsed = urlparse(url)
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    netloc_norm = netloc[4:] if netloc.startswith("www.") else netloc

    had_aff = False
    kept_params: list[tuple[str, str]] = []
    for k, v in parse_qsl(parsed.query, keep_blank_values=False):
        kl = k.lower()
        if kl in AFF_PARAM_EXACT or any(kl.startswith(p) for p in AFF_PARAM_PREFIXES):
            had_aff = True
        else:
            kept_params.append((k, v))

    if re.search(r"/(?:affiliate|referral|ref|invite)[-_/\w]*", parsed.path, re.IGNORECASE):
        had_aff = True

    path = parsed.path.rstrip("/") or "/"
    clean_query = urlencode(sorted(kept_params))
    cleaned = urlunparse((scheme, netloc_norm, path, "", clean_query, ""))
    return cleaned, had_aff


def make_fingerprint(clean_url: str, title: str = "", vendor: str = "") -> str:
    base = clean_url.lower().strip()
    if not base or base in ("https:///", "http:///"):
        base = f"{vendor.lower().strip()}::{re.sub(r'[^a-z0-9\u4e00-\u9fff]+', '', title.lower())[:80]}"
    return hashlib.sha256(base.encode("utf-8")).hexdigest()[:24]


def detect_category(text: str, fallback: str = "ai") -> str:
    t = (text or "").lower()
    if any(k in t for k in [
        "claude", "anthropic", "openai", "chatgpt", "gpt-", "gemini", "cursor",
        "windsurf", "copilot", "deepseek", "openrouter", "perplexity", "groq",
        "huggingface", "llm", "ai api", "ai订阅", "token", "kimi", "zhipu", "qwen",
        "midjourney", "suno", "v0.dev", "bolt.new", "lovable", "codex",
    ]):
        return "ai"
    if any(k in t for k in [
        "vps", "oracle cloud", "aws credit", "gcp credit", "azure credit",
        "cloudflare", "vercel", "hetzner", "digitalocean", "vultr", "linode",
        "free domain", "域名", "云服务器", "lowendtalk", "serverless", "hosting",
    ]):
        return "vps"
    if any(k in t for k in [
        "u卡", "虚拟卡", "wise", "revolut", "n26", "redotpay", "bybit card",
        "ether.fi", "schwab", "ibkr", "hsbc", "bank", "cashback card", "visa", "mastercard",
    ]):
        return "bank_ucard"
    if any(k in t for k in [
        "airdrop", "launchpool", "binance", "okx", "bitget", "bybit", "crypto",
        "testnet", "defi", "staking", "usdt", "空投", "交易所",
    ]):
        return "crypto"
    if any(k in t for k in [
        "jetbrains", "notion", "spotify", "youtube", "netflix", "adobe", "apple",
        "1password", "setapp", "raycast", "microsoft 365", "steam", "epic games",
        "giveaway", "限免", "会员", "software",
    ]):
        return "software"
    return fallback if fallback in CATEGORY_KEYS else "ai"


def infer_vendor(title: str, url: str) -> str:
    u_low = (url or "").lower()
    t_low = (title or "").lower()

    # Aggregator / awesome-list GitHub repos should not be misattributed to a single vendor
    if "github.com" in u_low and any(k in f"{t_low} {u_low}" for k in ["awesome", "free-llm", "free-ai", "curated", "providers", "合集"]):
        return "开源合集"

    # Match domain first (more accurate than snippet keywords)
    domain_vendors = [
        ("openai.com", "OpenAI"),
        ("anthropic.com", "Anthropic"),
        ("claude.ai", "Claude"),
        ("ai.google.dev", "Google Gemini"),
        ("cloud.google.com", "Google Cloud"),
        ("cursor.com", "Cursor"),
        ("windsurf.com", "Windsurf"),
        ("cloudflare.com", "Cloudflare"),
        ("vercel.com", "Vercel"),
        ("aws.amazon.com", "AWS"),
        ("oracle.com", "Oracle"),
        ("deepseek.com", "DeepSeek"),
        ("openrouter.ai", "OpenRouter"),
        ("groq.com", "Groq"),
        ("perplexity.ai", "Perplexity"),
        ("huggingface.co", "HuggingFace"),
        ("digitalocean.com", "DigitalOcean"),
        ("hetzner.com", "Hetzner"),
        ("jetbrains.com", "JetBrains"),
        ("notion.so", "Notion"),
        ("wise.com", "Wise"),
        ("revolut.com", "Revolut"),
        ("redotpay.com", "RedotPay"),
        ("bybit.com", "Bybit"),
        ("okx.com", "OKX"),
        ("binance.com", "Binance"),
        ("bitget.com", "Bitget"),
        ("n26.com", "N26"),
        ("adobe.com", "Adobe"),
    ]
    for dom, name in domain_vendors:
        if dom in u_low:
            return name

    # Fallback: match title only
    for _, name in domain_vendors:
        if name.lower() in t_low:
            return name

    host = urlparse(url).netloc.lower().replace("www.", "")
    if host:
        parts = host.split(".")
        return parts[0].capitalize() if parts else "官方活动"
    return "官方活动"


def extract_value_usd(text: str) -> tuple[float | None, str]:
    if not text:
        return None, "限时福利"
    m_zh_usd = re.search(r"(\d{1,4}(?:,\d{3})?(?:\.\d{1,2})?)\s*美元", text)
    if m_zh_usd:
        val = float(m_zh_usd.group(1).replace(",", ""))
        if 1 <= val <= 50000:
            return val, f"${val:g}"
    m_usd = re.search(r"(?:\$|USD\s?)(\d{1,4}(?:,\d{3})?(?:\.\d{1,2})?)\b", text, re.IGNORECASE)
    if m_usd:
        val = float(m_usd.group(1).replace(",", ""))
        if 1 <= val <= 50000:
            return val, f"${val:g}"
    m_eur = re.search(r"€\s?(\d{1,4}(?:\.\d{1,2})?)", text)
    if m_eur:
        val = float(m_eur.group(1))
        return round(val * 1.08, 2), f"€{val:g}"
    m_cny = re.search(r"[¥￥]\s?(\d{1,5})", text)
    if m_cny:
        val = float(m_cny.group(1))
        return round(val / 7.2, 2), f"¥{val:g}"
    m_pct = re.search(r"(\d{1,2})%\s*(?:off|discount|cashback|返现|折)", text, re.IGNORECASE)
    if m_pct:
        pct = int(m_pct.group(1))
        return None, f"立减 {pct}%"
    m_months = re.search(r"(\d{1,2})\s*(?:months?|个月)\s*(?:free|免费|试用)", text, re.IGNORECASE)
    if m_months:
        n = int(m_months.group(1))
        return float(n * 20), f"{n} 个月免费"
    return None, "免费额度"


def extract_deadline(text: str) -> str | None:
    if not text:
        return None
    m = re.search(r"\b(202[6-9]-\d{2}-\d{2})\b", text)
    if m:
        return m.group(1)
    m_zh = re.search(r"(202[6-9])年(\d{1,2})月(\d{1,2})日", text)
    if m_zh:
        return f"{m_zh.group(1)}-{int(m_zh.group(2)):02d}-{int(m_zh.group(3)):02d}"
    return None


def analyze_risks_and_requirements(text: str, had_aff: bool = False) -> dict[str, Any]:
    t = (text or "").lower()
    risk_flags: list[str] = []
    requires_card = any(k in t for k in ["credit card", "绑卡", "外卡", "信用卡", "payment method", "billing required"])
    no_card = any(k in t for k in ["no credit card", "without credit card", "无需绑卡", "免绑卡", "no card required"])
    if no_card:
        requires_card = False

    requires_kyc = any(k in t for k in ["kyc", "identity verification", "实名", "护照", "身份验证", "passport", "id verification"])
    requires_edu = any(k in t for k in [".edu", "student", "学生", "github education", "university email"])
    is_trial_autorenew = any(k in t for k in [
        "free trial", "免费试用", "首月", "auto-renew", "自动续费", "cancel anytime", "months free", "天试用"
    ])
    is_prize_pool = any(k in t for k in ["prize pool", "瓜分", "share of", "奖池", "lottery", "抽奖", "raffle"])
    is_invite_or_cap = any(k in t for k in ["invitee task", "referral bonus", "up to $", "最高可得", "邀请好友", "拉新"])
    requires_deposit = any(k in t for k in ["deposit", "充值", "入金", "trade volume", "交易量", "spend $", "消费满"])

    if is_trial_autorenew:
        risk_flags.append("自动续费，记得退订")
    if requires_card:
        risk_flags.append("需绑外卡")
    if requires_kyc:
        risk_flags.append("需实名认证")
    if requires_edu:
        risk_flags.append("需学生邮箱")
    if is_prize_pool:
        risk_flags.append("奖池瓜分")
    if is_invite_or_cap:
        risk_flags.append("含拉新或上限门槛")
    if requires_deposit:
        risk_flags.append("需充值或交易")
    if had_aff:
        risk_flags.append("已去掉推广参数")

    region_codes: list[str] = []
    regions_zh = "全球可用"
    if any(k in t for k in ["uae", "阿联酋", "spain", "西班牙", "uk only", "us only", "仅限美国", "europe only", "eea only"]):
        if "uae" in t or "阿联酋" in t:
            region_codes.append("ae")
            regions_zh = "仅阿联酋"
        elif "us only" in t or "仅限美国" in t:
            region_codes.append("us")
            regions_zh = "仅美国"
        elif "uk only" in t:
            region_codes.append("gb")
            regions_zh = "仅英国"
        elif "spain" in t or "西班牙" in t:
            region_codes.append("es")
            regions_zh = "仅西班牙"
        else:
            region_codes.append("eu")
            regions_zh = "仅欧洲"
    elif any(k in t for k in ["中国大陆", "国内", "支付宝", "微信", "京东", "淘宝"]):
        region_codes.append("cn")
        regions_zh = "中国大陆"
    else:
        region_codes.append("global")
        regions_zh = "全球可用"

    if is_prize_pool:
        free_type = "奖池瓜分"
    elif is_invite_or_cap or requires_deposit:
        free_type = "充值/返现"
    elif is_trial_autorenew:
        free_type = "免费试用"
    elif any(k in t for k in ["% off", "discount", "折扣", "立减", "promo code", "coupon"]):
        free_type = "折扣优惠"
    elif any(k in t for k in ["free tier", "free credit", "免费额度", "no credit card", "无需绑卡", "free api"]):
        free_type = "免费领"
    else:
        free_type = "免费额度"

    is_expired = any(p.search(text or "") for p in EXPIRED_PATTERNS)

    return {
        "risk_flags": risk_flags,
        "requires_card": requires_card,
        "requires_kyc": requires_kyc,
        "requires_edu": requires_edu,
        "is_trial_autorenew": is_trial_autorenew,
        "region_codes": region_codes,
        "regions": regions_zh,
        "free_type": free_type,
        "is_expired": is_expired,
        "requires_deposit": requires_deposit or is_prize_pool,
    }


def compute_dual_scores(deal: dict[str, Any], profile: dict[str, Any]) -> tuple[int, int, list[str], bool, str]:
    """Compute (value_score, fit_score, fit_reasons, auto_claimable, exec_priority)."""
    v = 48
    free_type = deal.get("free_type", "")
    if free_type in ("免费领", "真正免费"):
        v += 20
    elif free_type in ("免费额度", "免费试用"):
        v += 14
    elif free_type == "折扣优惠":
        v += 8
    elif free_type in ("奖池瓜分", "充值/返现"):
        v -= 8

    usd = deal.get("value_usd")
    if isinstance(usd, (int, float)):
        if usd >= 500:
            v += 16
        elif usd >= 100:
            v += 14
        elif usd >= 20:
            v += 10
        elif usd >= 5:
            v += 5

    if deal.get("verified"):
        v += 12
    if deal.get("link_type") == "official":
        v += 6
    if deal.get("evidence_quote"):
        v += 4
    if deal.get("had_aff_params"):
        v -= 4

    days_left = None
    deadline = deal.get("deadline")
    if deadline:
        try:
            days_left = (dt.date.fromisoformat(deadline[:10]) - dt.datetime.now(dt.timezone.utc).date()).days
            if 0 <= days_left <= 7:
                v += 6
            elif days_left < 0:
                v = min(v, 20)
        except Exception:
            pass

    value_score = max(5, min(100, int(round(v))))

    fit = value_score
    reasons: list[str] = []

    enabled_cats = set(profile.get("enabled_categories") or [])
    if enabled_cats and deal.get("category") not in enabled_cats:
        fit -= 35
        reasons.append("非当前赛道")
    elif deal.get("category") == "ai":
        fit += 6
        reasons.append("AI 重点")

    region = (profile.get("region") or "CN").upper()
    rcodes = [c.lower() for c in (deal.get("region_codes") or ["global"])]
    region_ok = "global" in rcodes or region.lower() in rcodes
    if region_ok:
        reasons.append("地区可用")
    else:
        fit -= 42
        reasons.append(f"受限·{deal.get('regions', '限地区')}")

    if deal.get("requires_card"):
        if profile.get("has_foreign_card"):
            reasons.append("需外卡")
        else:
            fit -= 28
            reasons.append("需外卡(未备)")
    else:
        fit += 5
        reasons.append("免绑卡")

    if deal.get("requires_edu"):
        if profile.get("has_edu_email"):
            reasons.append("学生可领")
        else:
            fit -= 30
            reasons.append("需学生邮箱")

    if deal.get("requires_kyc") and not profile.get("allow_kyc", True):
        fit -= 25
        reasons.append("需实名")

    if deal.get("is_trial_autorenew"):
        reasons.append("试用需退订")

    fit_score = max(5, min(100, int(round(fit))))

    # Determine whether Muse can safely auto-claim using user's logged-in browser without approval gate
    safe_free = free_type in ("免费领", "真正免费", "免费额度")
    no_sensitive = not deal.get("requires_card") and not deal.get("requires_kyc") and not deal.get("is_trial_autorenew")
    auto_claimable = bool(
        region_ok
        and safe_free
        and no_sensitive
        and deal.get("status") == "active"
        and deal.get("link_type") == "official"
    )

    # Priority tier for Muse execution queue
    if fit_score >= 86 or (fit_score >= 78 and days_left is not None and 0 <= days_left <= 3):
        exec_priority = "P0"
    elif fit_score >= 72:
        exec_priority = "P1"
    else:
        exec_priority = "P2"

    return value_score, fit_score, reasons[:4], auto_claimable, exec_priority


def is_noise_title(title: str) -> bool:
    tl = (title or "").lower().strip()
    if len(tl) < 8:
        return True
    return any(n in tl for n in NOISE_PATTERNS)


def enrich_candidate_deal(raw: dict[str, Any], profile: dict[str, Any]) -> dict[str, Any]:
    source_url = raw.get("source_url") or raw.get("official_url") or ""
    official_url = raw.get("official_url") or ""
    clean_source, aff1 = clean_and_canonicalize_url(source_url)
    clean_official, aff2 = clean_and_canonicalize_url(official_url) if official_url else ("", False)
    had_aff = bool(raw.get("had_aff_params") or aff1 or aff2)
    primary_clean = clean_official or clean_source

    title_zh = strip_markdown(raw.get("title_zh") or raw.get("title") or "")
    title_en = strip_markdown(raw.get("title_en") or "")
    offer_zh = strip_markdown(raw.get("offer_zh") or raw.get("summary") or "")
    conditions_zh = strip_markdown(raw.get("conditions_zh") or "")
    combined_text = f"{title_zh} {title_en} {offer_zh} {conditions_zh} {raw.get('evidence_quote', '')}"

    category = raw.get("category")
    if category not in CATEGORY_KEYS:
        category = detect_category(combined_text, fallback="ai")

    vendor = (raw.get("vendor") or "").strip() or infer_vendor(title_zh or title_en, primary_clean)
    risks = analyze_risks_and_requirements(combined_text, had_aff=had_aff)

    value_usd = raw.get("value_usd")
    value_text = (raw.get("value_text") or "").strip()
    if not value_text or value_usd is None:
        est_usd, est_text = extract_value_usd(combined_text)
        if value_usd is None:
            value_usd = est_usd
        if not value_text:
            value_text = est_text

    deadline = raw.get("deadline") or extract_deadline(combined_text)
    status = raw.get("status") or ("expired" if risks["is_expired"] else "active")
    if deadline:
        try:
            if dt.date.fromisoformat(deadline[:10]) < dt.datetime.now(dt.timezone.utc).date():
                status = "expired"
        except Exception:
            pass

    steps = raw.get("steps") or [
        f"打开{'官方页面' if clean_official else '来源链接'}确认活动仍有效",
        "用 Muse 虚拟机里已登录的账号完成领取或兑换",
        "如含试用扣费，领取后记得记入「续费提醒」",
    ]

    merged_flags = list(dict.fromkeys((raw.get("risk_flags") or []) + risks["risk_flags"]))
    region_codes = raw.get("region_codes") or risks["region_codes"]
    regions = raw.get("regions") or risks["regions"]
    free_type = raw.get("free_type") or risks["free_type"]

    deal = {
        "fingerprint": make_fingerprint(primary_clean, title_zh, vendor),
        "title_zh": title_zh[:120],
        "title_en": title_en[:160],
        "vendor": vendor[:40],
        "category": category,
        "offer_zh": offer_zh[:260],
        "offer_en": (raw.get("offer_en") or "")[:300],
        "value_text": value_text[:40],
        "value_usd": value_usd,
        "free_type": free_type,
        "conditions_zh": conditions_zh[:200] or ("；".join(merged_flags) if merged_flags else "以官方页面说明为准"),
        "steps": steps[:5],
        "regions": regions,
        "region_codes": region_codes,
        "official_url": clean_official,
        "source_url": clean_source or source_url,
        "clean_url": primary_clean,
        "source_name": raw.get("source_name") or "全网检索",
        "sources": raw.get("sources") or [raw.get("source_name") or "全网检索"],
        "link_type": "official" if clean_official else (raw.get("link_type") or "source"),
        "had_aff_params": had_aff,
        "verified": bool(raw.get("verified")),
        "verification_status": "verified" if raw.get("verified") else ("expired" if status == "expired" else "pending"),
        "evidence_quote": strip_markdown(raw.get("evidence_quote") or "")[:280],
        "risk_flags": merged_flags,
        "risk_note": (raw.get("risk_note") or "").strip(),
        "requires_card": raw.get("requires_card") if raw.get("requires_card") is not None else risks["requires_card"],
        "requires_kyc": raw.get("requires_kyc") if raw.get("requires_kyc") is not None else risks["requires_kyc"],
        "requires_edu": raw.get("requires_edu") if raw.get("requires_edu") is not None else risks["requires_edu"],
        "is_trial_autorenew": raw.get("is_trial_autorenew") if raw.get("is_trial_autorenew") is not None else risks["is_trial_autorenew"],
        "status": status,
        "deadline": deadline,
        "first_seen_at": raw.get("first_seen_at"),
        "last_verified_at": raw.get("last_verified_at"),
    }

    val_score, fit_score, fit_reasons, auto_claimable, exec_priority = compute_dual_scores(deal, profile)
    deal["value_score"] = val_score
    deal["fit_score"] = fit_score
    deal["fit_reasons"] = fit_reasons
    deal["auto_claimable"] = auto_claimable
    deal["exec_priority"] = exec_priority
    return deal
