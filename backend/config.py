"""Configuration, Chinese-first category taxonomy, search matrix, and default personal profile."""

from __future__ import annotations

import os
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("GDH_DATA_DIR", str(ROOT_DIR / "data")))
DB_PATH = DATA_DIR / "muse_radar.db"
WEB_DIST_DIR = ROOT_DIR / "web" / "dist"

DEFAULT_PORT = int(os.environ.get("GDH_PORT", "8787"))
DEFAULT_HOST = os.environ.get("GDH_HOST", "127.0.0.1")
FAST_INTERVAL_SECONDS = int(os.environ.get("GDH_FAST_INTERVAL", "1800"))      # 30 min
FULL_INTERVAL_SECONDS = int(os.environ.get("GDH_FULL_INTERVAL", "7200"))      # 2 hours
VERIFY_INTERVAL_SECONDS = int(os.environ.get("GDH_VERIFY_INTERVAL", "21600")) # 6 hours

CATEGORIES = [
    {"key": "ai", "zh": "AI 订阅与额度", "en": "AI", "accent": "emerald", "priority": 1},
    {"key": "vps", "zh": "云服务与服务器", "en": "Cloud", "accent": "sky", "priority": 2},
    {"key": "bank_ucard", "zh": "银行与 U 卡", "en": "Cards", "accent": "violet", "priority": 3},
    {"key": "crypto", "zh": "加密活动", "en": "Crypto", "accent": "amber", "priority": 4},
    {"key": "software", "zh": "软件与会员", "en": "Software", "accent": "rose", "priority": 5},
]

CATEGORY_KEYS = {c["key"] for c in CATEGORIES}

TRACK_PRESETS = {
    "ai_safe": {
        "name": "AI 订阅与额度（安全默认）",
        "description": "默认只看 AI 订阅与免费 API 额度，不假设外卡或实名，确认个人条件后再扩展其他赛道。",
        "enabled_categories": ["ai"],
    },
    "hunter_core": {
        "name": "全能羊毛（不含常规软件会员）",
        "description": "关注 AI 订阅、免费额度、云服务、银行 U 卡和加密活动，屏蔽影音与常规软件会员。",
        "enabled_categories": ["ai", "vps", "bank_ucard", "crypto"],
    },
    "ai_and_subs": {
        "name": "AI 与软件会员",
        "description": "只看 AI 订阅、免费 API 额度，以及正版软件和数字会员优惠。",
        "enabled_categories": ["ai", "software"],
    },
    "developer_focus": {
        "name": "开发者专用",
        "description": "只看 AI 额度、开发工具订阅、免费云额度和域名。",
        "enabled_categories": ["ai", "vps"],
    },
    "all_tracks": {
        "name": "全部显示",
        "description": "打开全部 5 个分类，不做赛道过滤。",
        "enabled_categories": ["ai", "vps", "bank_ucard", "crypto", "software"],
    },
}

DEFAULT_PROFILE = {
    "region": "CN",
    "has_foreign_card": False,
    "has_edu_email": False,
    "allow_kyc": False,
    "hide_aff_only": True,
    "min_fit_score": 0,
    "preset": "ai_safe",
    "enabled_categories": ["ai"],
    "alert_threshold": 82,
    "auto_enqueue_safe": False,
    "include_community_feed": os.environ.get("GDH_INCLUDE_COMMUNITY_FEED", "1") != "0",
}

KEENABLE_SEARCH_QUERIES = [
    {
        "id": "ai_api_credits_en",
        "category": "ai",
        "tier": "fast",
        "mode": "pro",
        "query_time": "7d",
        "query": 'free AI API credits OR "free tier" OR "promo code" Claude OR OpenAI OR Gemini OR Cursor OR Windsurf OR OpenRouter',
        "objective": "Find active free AI API credits, trials, and subscription discounts with official claim links.",
        "max_results": 8,
    },
    {
        "id": "ai_subs_zh",
        "category": "ai",
        "tier": "fast",
        "mode": "pro",
        "query_time": "7d",
        "query": "(免费领取 OR 免费额度 OR 优惠 OR 白嫖 OR 折扣) (Claude OR Gemini OR ChatGPT OR Cursor OR AI订阅 OR API额度) (site:linux.do OR site:v2ex.com OR site:nodeseek.com OR 官网)",
        "objective": "发现近期真实有效的 AI 订阅优惠、免费 API 额度和开发者福利，过滤过期和引流帖。",
        "max_results": 8,
    },
    {
        "id": "vps_cloud_deals",
        "category": "vps",
        "tier": "full",
        "mode": "realtime",
        "query_time": "7d",
        "query": '(free cloud credits OR "free VPS" OR "free domain" OR "startup credits") (Cloudflare OR AWS OR GCP OR Oracle OR Vercel OR DigitalOcean OR Hetzner OR LowEndTalk)',
        "objective": "Find verified free cloud credits, VPS promotions, and free developer hosting or domain deals.",
        "max_results": 6,
    },
    {
        "id": "bank_ucard_deals",
        "category": "bank_ucard",
        "tier": "full",
        "mode": "realtime",
        "query_time": "7d",
        "query": '(U卡 OR 虚拟卡 OR 海外银行 OR Wise OR Bybit Card OR RedotPay OR Revolut OR Ether.fi) (返现 OR 开卡免年费 OR 新户奖励 OR cashback bonus)',
        "objective": "找出近期海外银行与虚拟卡的新户奖励、免年费和返现活动，标注实名与地区限制。",
        "max_results": 6,
    },
    {
        "id": "crypto_airdrop_deals",
        "category": "crypto",
        "tier": "full",
        "mode": "realtime",
        "query_time": "7d",
        "query": '(airdrop OR launchpool OR "sign up bonus" OR "zero fee") (Binance OR OKX OR Bybit OR Bitget OR Backpack) 2026',
        "objective": "Find active crypto exchange promotions, launchpool rewards, and verified low-barrier bonus campaigns.",
        "max_results": 5,
    },
    {
        "id": "software_subs_deals",
        "category": "software",
        "tier": "full",
        "mode": "realtime",
        "query_time": "7d",
        "query": '(free giveaway OR "lifetime deal" OR "months free" OR 限免) (JetBrains OR Notion OR Perplexity OR Setapp OR Raycast OR 1Password OR Adobe OR Spotify)',
        "objective": "Find active official software giveaways, free trials, and subscription discounts.",
        "max_results": 5,
    },
]

KEENABLE_CLOUD_MONITORS = [
    {
        "key": "muse-radar-ai-credits",
        "name": "AI 订阅与免费额度监控",
        "category": "ai",
        "query": '(free AI credits OR free subscription OR promo code OR 免费API额度 OR AI白嫖) (Claude OR Gemini OR OpenAI OR Cursor OR Windsurf OR DeepSeek OR OpenRouter)',
        "cron": "0 */2 * * *",
    },
    {
        "key": "muse-radar-vps-cloud",
        "name": "云服务与服务器免费额度监控",
        "category": "vps",
        "query": '(free cloud credits OR startup credits OR 免费VPS OR 免费域名) (AWS OR GCP OR Cloudflare OR Vercel OR DigitalOcean OR Oracle OR LowEndTalk)',
        "cron": "30 */4 * * *",
    },
    {
        "key": "muse-radar-bank-crypto",
        "name": "银行 U 卡与低门槛活动监控",
        "category": "bank_ucard",
        "query": '(U卡返现 OR 开卡奖励 OR cashback bonus OR launchpool) (RedotPay OR Bybit Card OR Wise OR Revolut OR OKX OR Binance)',
        "cron": "15 */4 * * *",
    },
]

COMMUNITY_FEED_URL = "https://raw.githubusercontent.com/huluohu/global-deal-hunter-feed/main/deals.json"
EACC_FEED_URL = "https://e-acc.ai/feed.xml"
RELEASES_FRU_URL = "https://releases.fru.dev/api/releases?limit=20"
GITHUB_RELEASE_REPOS = [
    "anthropics/claude-code",
    "openai/codex",
    "google-gemini/gemini-cli",
]
