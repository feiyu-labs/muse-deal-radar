"""Chinese-first copy cleaner & concise translator (DeepSeek optional batch + zero-dep rule fallback)."""

from __future__ import annotations

import json
import os
import re
import urllib.request
from typing import Any

MD_CLEAN_RE = re.compile(r"(\*\*|__|`+|#{1,6}\s*|\[([^\]]+)\]\([^\)]+\))")

PHRASE_MAP = [
    (r"\bawesome[- ]free[- ]?(?:llm|ai)[- ]apis?\b", "免费大模型 API 开源合集"),
    (r"\bfree\s+ai\s+api\s+credits?\b", "免费 AI API 额度"),
    (r"\bfree\s+api\s+credits?\b", "免费 API 额度"),
    (r"\bfree\s+credits?\b", "免费额度"),
    (r"\bfree\s+tier\b", "永久免费层"),
    (r"\bfree\s+trial\b", "免费试用"),
    (r"\bno\s+credit\s+card(?:\s+required)?\b", "免绑卡"),
    (r"\blifetime\s+deal\b", "终身买断优惠"),
    (r"\bstartup\s+credits?\b", "创业扶持额度"),
    (r"\bstudent\s+pack\b", "学生认证福利包"),
    (r"\bpromo\s+code\b", "优惠码"),
    (r"\bsign[- ]?up\s+bonus\b", "新户奖励"),
    (r"\bnew\s+user\s+rewards?\b", "新用户奖励"),
    (r"\bcashback\b", "返现"),
    (r"\bgiveaway\b", "限时免费领"),
    (r"\bairdrop\b", "空投"),
    (r"\blaunchpool\b", "新币挖矿"),
    (r"\bmonths?\s+free\b", "个月免费"),
    (r"\bup\s+to\b", "最高"),
    (r"\bdiscount\b", "折扣"),
]


def strip_markdown(text: str) -> str:
    if not text:
        return ""
    cleaned = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)
    cleaned = re.sub(r"^\s*\|?(?:\s*:?-+:?\s*\|)+\s*$", " ", cleaned, flags=re.MULTILINE)
    cleaned = cleaned.replace("|", " · ")
    cleaned = re.sub(r"(\*\*|__|`+|#{1,6}\s*)", "", cleaned)
    cleaned = re.sub(r"(?:\s*·\s*){2,}", " · ", cleaned)
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" ·")
    return cleaned


def chinese_ratio(text: str) -> float:
    if not text:
        return 0.0
    zh = len(re.findall(r"[\u4e00-\u9fff]", text))
    alpha = len(re.findall(r"[A-Za-z]", text))
    total = zh + alpha
    return (zh / total) if total else 1.0


def needs_chinese_polish(title: str, offer: str = "") -> bool:
    return chinese_ratio(title) < 0.25 or (bool(offer) and chinese_ratio(offer) < 0.2)


def rule_polish_chinese(title: str, offer: str, vendor: str = "", value_text: str = "") -> tuple[str, str]:
    """Fast zero-dependency fallback to make raw English items readable & concise in Chinese."""
    t = strip_markdown(title)
    o = strip_markdown(offer)

    # Strip "GitHub - owner/repo: " prefix
    t = re.sub(r"^GitHub\s*-\s*[^:]+:\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"^[a-zA-Z0-9_.-]+/[a-zA-Z0-9_.-]+:\s*", "", t)

    for pat, repl in PHRASE_MAP:
        t = re.sub(pat, repl, t, flags=re.IGNORECASE)
        o = re.sub(pat, repl, o, flags=re.IGNORECASE)

    # If still mostly English, prepend crisp Chinese anchor with vendor & value
    if chinese_ratio(t) < 0.2:
        prefix = f"{vendor} " if vendor and vendor.lower() not in t.lower() else ""
        val_part = f"（{value_text}）" if value_text and value_text not in ("限时福利", "免费额度 / 限时活动") else ""
        t = f"{prefix}{t[:44]}{val_part}".strip()

    if len(t) > 54:
        t = t[:52].rstrip(" ,;:-") + "…"
    if len(o) > 110:
        o = o[:108].rstrip(" ,;:-") + "…"
    return t, o


def batch_polish_with_deepseek(items: list[dict[str, Any]], *, kind: str = "deal") -> dict[int, dict[str, str]]:
    """Use DeepSeek Chat (ultra-low-cost) to turn raw English titles/summaries into crisp natural Chinese."""
    api_key = os.environ.get("DEEPSEEK_API_KEY", "").strip()
    if not api_key or not items:
        return {}

    results: dict[int, dict[str, str]] = {}
    batch_size = 15

    for start in range(0, len(items), batch_size):
        chunk = items[start : start + batch_size]
        compact = [
            {
                "idx": start + i,
                "title": strip_markdown(it.get("title_zh") or it.get("title") or "")[:140],
                "desc": strip_markdown(it.get("offer_zh") or it.get("summary") or "")[:240],
                "vendor": it.get("vendor", ""),
            }
            for i, it in enumerate(chunk)
        ]

        if kind == "deal":
            sys_prompt = (
                "你是中文产品编辑。把下面每条优惠信息改写成自然、精简的中文："
                "1) title_zh 不超过 26 个汉字，先说谁给什么福利（例：「OpenRouter 新户免费领 25 美元 API 额度」），删掉 GitHub 路径、废话和营销口号；"
                "2) offer_zh 用一句大白话说明核心福利与门槛，不超过 60 字，严禁编造原文没有的数字；"
                "3) conditions_zh 如原文提到限制（地区/绑卡/学生/实名/自动续费）用短词概括，没提则留空。"
                "只返回 JSON 对象：{\"items\":[{\"idx\":0,\"title_zh\":\"...\",\"offer_zh\":\"...\",\"conditions_zh\":\"...\"}]}"
            )
        else:
            sys_prompt = (
                "你是中文科技编辑。把下面每条 AI 资讯翻译并精炼为自然中文："
                "1) title 不超过 28 个汉字，直说发生了什么；"
                "2) summary 用一句简洁中文说明重点，不超过 65 字。"
                "只返回 JSON 对象：{\"items\":[{\"idx\":0,\"title\":\"...\",\"summary\":\"...\"}]}"
            )

        payload = {
            "model": "deepseek-chat",
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": sys_prompt},
                {"role": "user", "content": json.dumps(compact, ensure_ascii=False)},
            ],
        }
        req = urllib.request.Request(
            "https://api.deepseek.com/v1/chat/completions",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            content = data["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            for row in parsed.get("items") or []:
                idx = row.get("idx")
                if isinstance(idx, int):
                    results[idx] = row
        except Exception:
            continue

    return results
