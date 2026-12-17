"""Unit and integration tests for Muse Deal Radar (including SSRF, Chinese cleaner & Muse queue)."""

from __future__ import annotations

import json
import tempfile
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from backend.collector import rescore_all_deals
from backend.config import DEFAULT_PROFILE, WEB_DIST_DIR
from backend.db import (
    auto_enqueue_high_priority,
    create_trial,
    get_dashboard_summary,
    init_db,
    list_deals,
    list_trials,
    pop_next_queued_deal,
    refresh_expired_deals,
    save_profile,
    update_deal_execution,
    upsert_deal,
)
from backend.server import make_handler
from backend.translator import strip_markdown
from backend.verifier import clean_and_canonicalize_url, enrich_candidate_deal, extract_value_usd, is_safe_public_url


class TestPipeline(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.db_path = Path(self.tmp.name) / "test.db"
        self.conn = init_db(self.db_path)

    def tearDown(self) -> None:
        self.conn.close()
        self.tmp.cleanup()

    def test_ssrf_guard_blocks_private_and_metadata_urls(self) -> None:
        for bad in [
            "http://127.0.0.1:8787/api/health",
            "http://localhost/admin",
            "http://169.254.169.254/latest/meta-data/",
            "http://10.0.0.1/internal",
            "file:///etc/passwd",
        ]:
            ok, _ = is_safe_public_url(bad, resolve_dns=False)
            self.assertFalse(ok, f"Should block {bad}")
        ok, _ = is_safe_public_url("https://openrouter.ai/pricing", resolve_dns=False)
        self.assertTrue(ok)

    def test_markdown_table_cleanup_and_value_boundary(self) -> None:
        raw = "| Google Gemini | $300 | 1 month |\n|---|---|---|\n**Free** [link](https://example.com)"
        cleaned = strip_markdown(raw)
        self.assertNotIn("|", cleaned)
        self.assertNotIn("**", cleaned)
        usd, text = extract_value_usd(cleaned)
        self.assertEqual(usd, 300.0)
        self.assertEqual(text, "$300")

    def test_url_canonicalization_and_aff_stripping(self) -> None:
        raw = "https://www.Example.com/promo/?utm_source=twitter&ref=abc123&plan=pro"
        cleaned, had_aff = clean_and_canonicalize_url(raw)
        self.assertTrue(had_aff)
        self.assertEqual(cleaned, "https://example.com/promo?plan=pro")

    def test_dual_scoring_and_muse_auto_claim_queue(self) -> None:
        uae_deal = enrich_candidate_deal(
            {
                "title_zh": "阿联酋酒店额度活动",
                "offer_zh": "UAE only hotel credit requiring KYC and credit card",
                "source_url": "https://example.com/uae-offer",
                "category": "bank_ucard",
                "verified": True,
            },
            DEFAULT_PROFILE,
        )
        ai_deal = enrich_candidate_deal(
            {
                "title_zh": "OpenRouter 新户免费领 25 美元 API 额度",
                "offer_zh": "Free tier $25 credits, no credit card required, global",
                "source_url": "https://openrouter.ai/promo",
                "official_url": "https://openrouter.ai/promo",
                "category": "ai",
                "verified": True,
            },
            DEFAULT_PROFILE,
        )
        self.assertGreater(ai_deal["fit_score"], uae_deal["fit_score"] + 25)
        self.assertTrue(ai_deal["auto_claimable"])
        self.assertFalse(uae_deal["auto_claimable"])

        id1, _ = upsert_deal(self.conn, ai_deal)
        upsert_deal(self.conn, uae_deal)
        self.conn.commit()

        added = auto_enqueue_high_priority(self.conn, min_fit=75, safe_only=True)
        self.assertEqual(added, 1)

        nxt = pop_next_queued_deal(self.conn)
        self.assertIsNotNone(nxt)
        self.assertEqual(nxt["id"], id1)

        done = update_deal_execution(self.conn, id1, exec_status="done", exec_log="已成功领取 $25")
        self.assertEqual(done["exec_status"], "done")
        self.assertTrue(done["is_claimed"])

    def test_cross_source_dedup_and_credibility_boost(self) -> None:
        d1 = enrich_candidate_deal(
            {
                "title_zh": "Claude API 50 美元开发者额度",
                "offer_zh": "Free $50 API credit",
                "source_url": "https://anthropic.com/grants?ref=kol1",
                "official_url": "https://anthropic.com/grants",
                "source_name": "全网实时检索",
                "verified": False,
            },
            DEFAULT_PROFILE,
        )
        id1, is_new1 = upsert_deal(self.conn, d1)
        self.assertTrue(is_new1)

        d2 = enrich_candidate_deal(
            {
                "title_zh": "Claude API 50 美元开发者额度",
                "offer_zh": "Free $50 API credit verified",
                "source_url": "https://anthropic.com/grants?utm_medium=social",
                "official_url": "https://anthropic.com/grants",
                "source_name": "海外技术社区",
                "verified": True,
                "evidence_quote": "Eligible developers receive $50 in API credits.",
            },
            DEFAULT_PROFILE,
        )
        id2, is_new2 = upsert_deal(self.conn, d2)
        self.assertFalse(is_new2)
        self.assertEqual(id1, id2)
        self.conn.commit()

        deals = list_deals(self.conn, tab="latest")
        self.assertEqual(len(deals), 1)
        self.assertEqual(len(deals[0]["sources"]), 2)
        self.assertTrue(deals[0]["verified"])

    def test_expired_auto_archive_and_profile_rescore(self) -> None:
        old = enrich_candidate_deal(
            {
                "title_zh": "已过期活动",
                "offer_zh": "Ends 2026-01-01",
                "source_url": "https://example.com/old",
                "deadline": "2026-01-01",
            },
            DEFAULT_PROFILE,
        )
        upsert_deal(self.conn, old)
        self.conn.commit()
        refresh_expired_deals(self.conn)
        self.assertEqual(len(list_deals(self.conn, tab="expired")), 1)
        save_profile(self.conn, {"has_edu_email": True})
        self.assertEqual(rescore_all_deals(self.conn), 1)

    def test_trial_alarm_and_http_api_integration(self) -> None:
        d = enrich_candidate_deal(
            {
                "title_zh": "Cursor Pro 14 天免费试用",
                "offer_zh": "14-day free trial, auto-renews at $20/mo",
                "source_url": "https://cursor.com/pricing",
                "official_url": "https://cursor.com/pricing",
                "category": "ai",
                "verified": True,
            },
            DEFAULT_PROFILE,
        )
        deal_id, _ = upsert_deal(self.conn, d)
        self.conn.commit()

        create_trial(
            self.conn,
            {
                "deal_id": deal_id,
                "service_name": "Cursor Pro",
                "plan_name": "14 天试用",
                "renew_at": "2026-12-19",
                "monthly_cost": "$20/月",
            },
        )
        self.assertEqual(len(list_trials(self.conn)), 1)
        self.assertEqual(get_dashboard_summary(self.conn)["kpis"]["active_trials"], 1)

        httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(self.db_path, WEB_DIST_DIR))
        port = httpd.server_address[1]
        t = threading.Thread(target=httpd.serve_forever, daemon=True)
        t.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/dashboard", timeout=5) as r:
                self.assertEqual(r.status, 200)
                dash = json.loads(r.read().decode("utf-8"))
                self.assertEqual(dash["kpis"]["active_total"], 1)
                # Conservative safe defaults
                self.assertFalse(dash["profile"]["has_foreign_card"])
                self.assertFalse(dash["profile"]["allow_kyc"])
                self.assertEqual(dash["profile"]["enabled_categories"], ["ai"])

            # Test Secure Vault connector batch ingest API (including SSRF block)
            batch_req = urllib.request.Request(
                f"http://127.0.0.1:{port}/api/deals/batch",
                data=json.dumps({
                    "source_name": "Muse Keenable Connector",
                    "deals": [
                        {
                            "title": "DeepSeek 新户送 10 美元 API 额度",
                            "url": "https://deepseek.com/promo?utm_source=x&ref=123",
                            "snippet": "Free $10 API credit, no credit card required",
                            "verified": True,
                        },
                        {
                            "title": "SSRF attempt",
                            "url": "http://169.254.169.254/latest/meta-data/",
                            "snippet": "should be skipped",
                        },
                    ],
                    "news": [
                        {
                            "title": "Anthropic 发布新版本",
                            "url": "https://anthropic.com/news/release",
                            "summary": "性能提升",
                        }
                    ],
                }).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(batch_req, timeout=5) as r:
                self.assertEqual(r.status, 200)
                bres = json.loads(r.read().decode("utf-8"))
                self.assertEqual(bres["new_deals"], 1)
                self.assertEqual(bres["skipped"], 1)
                self.assertEqual(bres["new_news"], 1)

            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
                self.assertEqual(r.status, 200)
                self.assertIn("优惠雷达", r.read().decode("utf-8"))
        finally:
            httpd.shutdown()
            httpd.server_close()


if __name__ == "__main__":
    unittest.main()
