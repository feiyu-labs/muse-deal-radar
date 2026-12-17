# 发给 Meta Muse 的适配部署提示词（原生 Space + Secure Vault 版）

不要把任何 API Key 直接贴在聊天里。先将下面这段提示词发给 **Meta Muse**，再在 Muse 弹出的 **Secure Vault 安全连接页**里填入你的 Keenable API Key：

---

> 请帮我把 `https://github.com/feiyu-labs/muse-deal-radar.git` 克隆到 `~/muse-deal-radar`，并按 Meta Muse 原生架构完成部署，作为我的「优惠雷达」传感器和待领任务队列：
>
> 1. **先走安全连接（Secure Vault）**：帮我创建 Keenable 自定义连接器，弹安全输入页让我填写 `KEENABLE_API_KEY`（不要把密钥写入 `.env`、代码或日志）。连接成功后先做一次只读验证。
> 2. **用 Muse 原生机制常驻本地引擎**：在 `127.0.0.1:8787` 运行 `python3 backend/server.py --host 127.0.0.1 --port 8787`（优先用系统级 `systemd` 托管，并加一个定时恢复检查，防止虚拟机更换或重启后掉线）。
> 3. **传感器与连接器打通**：仓库本身支持零本地密钥运行；你通过 Secure Vault 的 Keenable 连接器搜到新活动后，直接用 `POST http://127.0.0.1:8787/api/deals/batch` 或 `python3 backend/cli.py ingest-stdin` 灌入优惠雷达做去重、去推广参数、中文化精炼、打分和排队。
> 4. **构建原生侧边栏 Space**：为我创建一个名为「优惠雷达」的原生 Muse Space，对接 `http://127.0.0.1:8787/api/*`，展示高匹配优惠、待领队列、执行状态和试用续费预警，并支持我点「派给 Muse」把任务送进执行队列。
> 5. **确认画像与安全闸门**：先和我确认我要关注的赛道和个人条件（地区、外卡、实名、学生邮箱），再更新 `POST /api/profile`。加载 `muse/SKILL.md` 执行待领队列时，凡遇到未登录、验证码、绑卡、支付、充值或实名认证，一律停止并标为 `needs_approval` 等我接管；每天检查一次试用续费提醒，扣费前 3 天通知我。
