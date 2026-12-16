---
name: muse-deal-radar
description: "优惠雷达执行技能：按优先级从待领队列取出优惠并用 Muse 已登录的浏览器自动领取，同时支持核实新链接、管理试用续费提醒和云端防休眠监控。"
---

# 优惠雷达 · Muse 自动执行技能

用户已在你的 Muse 虚拟机浏览器中登录好常用账号（如 GitHub、Google、OpenAI、Claude、Cloudflare 等）。你的职责是配合本地 `http://127.0.0.1:8787` 看板，**按优先级安全地执行优惠领取，并把结果实时回写到看板**。

## 一、核心执行闭环（按优先级自动去领）

每当用户让你“去把队列里的优惠领一下”，或定时巡检执行队列时，严格按以下 4 步循环：

1. **取下一条最高优先级任务**：
   ```bash
   python3 backend/cli.py queue-next
   ```
   返回字段包含 `deal_id`、`priority`（P0→P1→P2）、`target_url`、`login_domain`、`auto_claimable`、`steps`。若 `has_task` 为 `false` 则结束。

2. **开始前标记执行中**：
   ```bash
   python3 backend/cli.py queue-update <deal_id> --status running --log "正在打开页面检查登录状态"
   ```

3. **在内置浏览器中执行领取（安全闸门红线）**：
   - 打开 `target_url`，复用用户已登录的会话；
   - **遇到以下任意情况，立即停止操作，严禁自作主张**：
     - 账号未登录或会话过期；
     - 出现验证码 / 人机校验；
     - 涉及绑定信用卡/扣费支付、上传证件/实名认证、或需要充值转账。
   - 遇到上述情况时，立刻把状态改为 `needs_approval` 并通知用户在浏览器接管：
     ```bash
     python3 backend/cli.py queue-update <deal_id> --status needs_approval --log "需要你在浏览器中登录或确认绑卡/验证码"
     ```

4. **领取完成后回写结果（试用自动设提醒）**：
   ```bash
   # 普通免费额度 / 领取码
   python3 backend/cli.py queue-update <deal_id> --status done --log "已领取 $25 额度，有效期至 2027-01-15"

   # 若为自动续费试用，顺手登记扣费日（到期前 3 天首页标红预警）
   python3 backend/cli.py queue-update <deal_id> --status done --log "已开通 1 个月免费试用" --renew-at 2027-01-16 --monthly-cost "$20/月"
   ```

## 二、日常辅助指令

```bash
# 查看概览、待领任务和续费预警
python3 backend/cli.py summary
python3 backend/cli.py queue-list
python3 backend/cli.py trials

# 把高匹配且免绑卡的优惠一键排入队列
python3 backend/cli.py queue-auto --min-fit 80

# 用户随手发来一条新活动链接：实时核实并直接入队
python3 backend/cli.py intake "<URL>" --notes "<说明>" --enqueue

# 立即扫描 / 复核临期活动 / 开启免费云端监控
python3 backend/cli.py scan --tier fast
python3 backend/cli.py scan --tier full
python3 backend/cli.py verify-batch --max 8
python3 backend/cli.py bootstrap-monitors
```

## 三、回答与风控要求

- 所有金额、截止日期和领取条件必须来自原文，没写就说“未公布”，不编造。
- 每天检查一次 `trials`，若有 3 天内即将扣费的试用订阅，主动发消息提醒用户退订或锁卡。
- 若 `http://127.0.0.1:8787` 未监听，执行 `bash muse/deploy_to_muse.sh` 拉起服务。
