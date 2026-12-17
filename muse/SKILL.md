---
name: muse-deal-radar
description: "优惠雷达 Muse 协同技能：将本地 127.0.0.1:8787 作为传感器与优先级队列，配合 Muse Secure Vault 连接器灌入情报、在原生 Space 展示，并按安全闸门自动领取高匹配优惠。"
---

# 优惠雷达 · Muse 协同执行技能

本仓库在 Meta Muse 虚拟机内定位为**本地传感器、去重打分引擎与待领任务队列**（监听 `http://127.0.0.1:8787`），由 Muse 负责：
1. 通过 **Secure Vault / 自定义连接器**安全管理 Keenable 等外部密钥（严禁把密钥写入 `.env`、代码或聊天记录）；
2. 构建名为「优惠雷达」的**原生 Muse Space**，读取 `http://127.0.0.1:8787/api/*` 展示高匹配优惠、待领队列和续费提醒；
3. 按优先级用用户已登录的内置浏览器安全领取优惠，并把结果回写队列。

## 一、把连接器检索结果喂给传感器（无需本地密钥）

当 Muse 通过自己的 Secure Vault Keenable 连接器搜到新优惠或 AI 动态时，直接批量推入本地引擎做去重、去推广参数、中文化精炼、风险审计和双评分：

```bash
# 方式 A：通过标准输入管道批量导入 JSON
echo '{"deals":[{"title":"...","url":"https://...","snippet":"..."}],"news":[]}' \
  | python3 backend/cli.py ingest-stdin --source "Muse Keenable 连接器"

# 方式 B：直接调用本地 HTTP 接口
# POST http://127.0.0.1:8787/api/deals/batch
# Body: {"deals": [...], "news": [...], "source_name": "Muse Keenable 连接器"}
```

## 二、按优先级自动领取闭环

1. **取下一条最高优先级任务**：
   ```bash
   python3 backend/cli.py queue-next
   ```
2. **标记执行中**：
   ```bash
   python3 backend/cli.py queue-update <deal_id> --status running --log "正在打开官方页面检查登录状态"
   ```
3. **执行与强制安全闸门**：
   - 仅使用 Muse 浏览器中用户已登录的会话；
   - **遇到以下任意情况，立即停止并标记 `needs_approval` 通知用户接管**：未登录/登录失效、验证码/人机校验、绑卡支付、实名认证、充值/交易门槛、需接受付费条款；
   - 不绕过平台限制，不使用多账号薅取。
   ```bash
   python3 backend/cli.py queue-update <deal_id> --status needs_approval --log "遇到验证码或需确认绑卡，请在浏览器接管"
   ```
4. **回写结果（试用顺手登记续费提醒）**：
   ```bash
   python3 backend/cli.py queue-update <deal_id> --status done --log "已领取 $25 额度" --renew-at 2027-01-16 --monthly-cost "$20/月"
   ```

## 三、常驻健康检查与日常命令

```bash
# 检查概览、待领队列、续费提醒
python3 backend/cli.py summary
python3 backend/cli.py queue-list
python3 backend/cli.py trials

# 核实单条用户发来的链接并入队
python3 backend/cli.py intake "<URL>" --notes "<说明>" --enqueue

# 批量复核临期和未核实活动
python3 backend/cli.py verify-batch --max 8
```

- 默认画像为保守安全配置（仅开启 AI 赛道、默认无外卡且不接受实名），须与用户确认真实条件后再更新 `POST /api/profile`。
- 每天检查一次 `trials`，扣费前 3 天主动提醒用户取消续费或锁卡。
- 若 `http://127.0.0.1:8787/api/health` 不可达，通过系统级 `systemd` 或 `bash muse/deploy_to_muse.sh` 自动拉起。
