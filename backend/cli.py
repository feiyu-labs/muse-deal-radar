"""CLI interface for Meta Muse Agent (SKILL.md) including Auto-Claim Execution Queue."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.collector import ingest_batch_items, intake_deal_from_user, run_patrol_cycle, run_verify_cycle
from backend.db import (
    auto_enqueue_high_priority,
    create_trial,
    get_dashboard_summary,
    init_db,
    list_ai_news,
    list_deals,
    list_trials,
    pop_next_queued_deal,
    update_deal_execution,
)
from backend.keenable_client import KeenableClient
from backend.sources import bootstrap_keenable_cloud_monitors


def main() -> None:
    parser = argparse.ArgumentParser(prog="muse-radar", description="优惠雷达 Muse 执行命令行")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_scan = sub.add_parser("scan", help="立即执行一轮巡检")
    p_scan.add_argument("--tier", choices=["fast", "full"], default="full")

    p_verify = sub.add_parser("verify-batch", help="复核临期和未核实活动")
    p_verify.add_argument("--max", type=int, default=8)

    p_list = sub.add_parser("list", help="列出优惠")
    p_list.add_argument("--tab", default="latest")
    p_list.add_argument("--q", default="")
    p_list.add_argument("--verified", action="store_true")
    p_list.add_argument("--sort", choices=["fit", "value", "newest", "ending", "priority"], default="fit")
    p_list.add_argument("--limit", type=int, default=15)

    p_intake = sub.add_parser("intake", help="提交并核实一条新链接")
    p_intake.add_argument("url")
    p_intake.add_argument("--title", default="")
    p_intake.add_argument("--category", default="")
    p_intake.add_argument("--notes", default="")
    p_intake.add_argument("--enqueue", action="store_true")

    p_batch = sub.add_parser("ingest-stdin", help="从标准输入批量导入 JSON（供 Muse Secure Vault 连接器推送）")
    p_batch.add_argument("--source", default="Muse 连接器")
    p_batch.add_argument("--auto-enqueue", action="store_true")

    # Muse Auto-Claim Execution Queue commands
    sub.add_parser("queue-list", help="查看待 Muse 执行的任务队列")
    sub.add_parser("queue-next", help="按优先级取出下一条可由 Muse 自动领取的任务")

    p_autoq = sub.add_parser("queue-auto", help="把高匹配且免绑卡的优惠批量加入待领队列")
    p_autoq.add_argument("--min-fit", type=int, default=80)
    p_autoq.add_argument("--include-approval", action="store_true")

    p_qupd = sub.add_parser("queue-update", help="Muse 执行后回写状态、结果日志与可选续费提醒")
    p_qupd.add_argument("deal_id", type=int)
    p_qupd.add_argument("--status", required=True, choices=["idle", "queued", "running", "needs_approval", "done", "failed"])
    p_qupd.add_argument("--priority", choices=["P0", "P1", "P2"], default=None)
    p_qupd.add_argument("--log", default="")
    p_qupd.add_argument("--renew-at", default="", help="若为试用订阅，顺手登记自动续费日期 YYYY-MM-DD")
    p_qupd.add_argument("--monthly-cost", default="")

    sub.add_parser("summary", help="查看概览指标")
    sub.add_parser("news", help="查看最新 AI 动态")
    sub.add_parser("trials", help="查看续费提醒列表")
    sub.add_parser("bootstrap-monitors", help="部署免费 Keenable 云端监控")

    args = parser.parse_args()
    conn = init_db()
    try:
        if args.cmd == "scan":
            print(json.dumps(run_patrol_cycle(conn, tier=args.tier, trigger_mode="muse_cli"), ensure_ascii=False, indent=2))
        elif args.cmd == "verify-batch":
            print(json.dumps(run_verify_cycle(conn, max_items=args.max), ensure_ascii=False, indent=2))
        elif args.cmd == "list":
            deals = list_deals(conn, tab=args.tab, q=args.q, verified_only=args.verified, sort=args.sort, limit=args.limit)
            print(json.dumps({"count": len(deals), "deals": deals}, ensure_ascii=False, indent=2))
        elif args.cmd == "intake":
            res = intake_deal_from_user(
                conn,
                url=args.url,
                title_hint=args.title,
                category_hint=args.category,
                notes=args.notes,
                enqueue=args.enqueue,
            )
            print(json.dumps(res, ensure_ascii=False, indent=2))
        elif args.cmd == "ingest-stdin":
            payload = json.loads(sys.stdin.read() or "{}")
            deals_in = payload if isinstance(payload, list) else (payload.get("deals") or payload.get("results") or [])
            news_in = [] if isinstance(payload, list) else (payload.get("news") or [])
            res = ingest_batch_items(
                conn,
                deals_in=deals_in,
                news_in=news_in,
                source_name=args.source,
                auto_enqueue_safe=args.auto_enqueue,
            )
            print(json.dumps({"ok": True, **res}, ensure_ascii=False, indent=2))
        elif args.cmd == "queue-list":
            deals = list_deals(conn, tab="queue", limit=50)
            print(json.dumps({"count": len(deals), "queue": deals}, ensure_ascii=False, indent=2))
        elif args.cmd == "queue-next":
            nxt = pop_next_queued_deal(conn)
            if not nxt:
                print(json.dumps({"has_task": False, "message": "当前没有待自动执行的任务"}, ensure_ascii=False, indent=2))
            else:
                target = nxt.get("official_url") or nxt.get("clean_url")
                domain = urlparse(target).netloc
                print(json.dumps({
                    "has_task": True,
                    "task": {
                        "deal_id": nxt["id"],
                        "priority": nxt["exec_priority"],
                        "fit_score": nxt["fit_score"],
                        "title": nxt["title_zh"],
                        "vendor": nxt["vendor"],
                        "target_url": target,
                        "login_domain": domain,
                        "auto_claimable": nxt["auto_claimable"],
                        "steps": nxt["steps"],
                        "safety_rules": [
                            "仅使用 Muse 浏览器中用户已登录的会话操作",
                            "遇到登录失效、验证码、支付绑卡、实名认证或需要充值时，立即停止并执行 queue-update --status needs_approval 通知用户",
                            "领取成功后执行 queue-update --status done --log '结果说明'；若是免费试用，同时传 --renew-at 记入续费提醒",
                        ],
                    },
                }, ensure_ascii=False, indent=2))
        elif args.cmd == "queue-auto":
            added = auto_enqueue_high_priority(conn, min_fit=args.min_fit, safe_only=not args.include_approval)
            print(json.dumps({"ok": True, "added": added}, ensure_ascii=False, indent=2))
        elif args.cmd == "queue-update":
            updated = update_deal_execution(
                conn,
                args.deal_id,
                exec_status=args.status,
                exec_priority=args.priority,
                exec_log=args.log,
            )
            trial_created = None
            if args.status == "done" and args.renew_at:
                trial_created = create_trial(
                    conn,
                    {
                        "deal_id": args.deal_id,
                        "service_name": updated["vendor"] or updated["title_zh"][:24],
                        "plan_name": updated["value_text"] or updated["free_type"],
                        "cancel_url": updated["official_url"] or updated["clean_url"],
                        "renew_at": args.renew_at,
                        "monthly_cost": args.monthly_cost,
                    },
                )
            print(json.dumps({"ok": True, "deal": updated, "trial": trial_created}, ensure_ascii=False, indent=2))
        elif args.cmd == "summary":
            print(json.dumps(get_dashboard_summary(conn), ensure_ascii=False, indent=2))
        elif args.cmd == "news":
            print(json.dumps(list_ai_news(conn, limit=15), ensure_ascii=False, indent=2))
        elif args.cmd == "trials":
            print(json.dumps(list_trials(conn), ensure_ascii=False, indent=2))
        elif args.cmd == "bootstrap-monitors":
            print(json.dumps(bootstrap_keenable_cloud_monitors(conn, KeenableClient()), ensure_ascii=False, indent=2))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
