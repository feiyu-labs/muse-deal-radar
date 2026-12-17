# 优惠雷达（Muse Deal Radar）

<p align="center">
  <a href="README.md">English</a> · <a href="README.zh-CN.md"><b>简体中文</b></a>
</p>

<p align="center">
  <strong>给 Meta Muse 做的自托管 AI 订阅与羊毛监控看板。自动抓一手优惠、按你的条件过滤噪音，并按优先级把可领活动排给 Muse 去领。</strong>
</p>

<p align="center">
  <a href="https://github.com/feiyu-labs/muse-deal-radar/actions/workflows/ci.yml"><img src="https://github.com/feiyu-labs/muse-deal-radar/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License"></a>
  <img src="https://img.shields.io/badge/后端-Python%203%20零依赖-success" alt="Python 零依赖">
  <img src="https://img.shields.io/badge/前端-React%2019%20%2B%20Tailwind%204-38bdf8" alt="React 19">
</p>

<p align="center">
  <img src="docs/screenshot-light.png" alt="优惠雷达主界面" width="840" />
</p>

## 它做什么

优惠雷达会持续盯着 AI 官方发布流、海外技术社区和实时全网搜索，在新额度、免费试用或折扣传到二手论坛之前先把它们捞出来，整理成简短的中文卡片。

后端只用 Python 3 标准库和 SQLite，不需要安装任何第三方 Python 包。放进 Meta Muse 虚拟机里启动，把 `http://127.0.0.1:8787` 固定成侧边栏 Space，Muse 就能按优先级用你提前登录好的浏览器帮你逐个领取。

| 项目 | 说明 |
| :--- | :--- |
| **后端** | Python 3.10+ 标准库 + SQLite（WAL 模式），零第三方依赖 |
| **前端** | React 19、TypeScript、Tailwind CSS v4、Framer Motion（已预构建至 `web/dist`） |
| **搜索与防休眠** | 一手 RSS / API + Keenable 1.0 实时搜索与免费云端监控（Monitors v2） |
| **开源协议** | MIT |

## 核心功能

- **先抓一手源，不靠搬运二手帖。** 聚合 `e-acc.ai`、`releases.fru.dev`、GitHub Releases、Hacker News、Keenable 1.0 实时检索、可选 Exa 语义检索与开源共享库。
- **Muse 虚拟机休眠也不漏抓，且零额外费用。** 一键开启免费的 Keenable 云端监控后，巡检按计划在云端持续跑，虚拟机醒来自动拉取增量，不需要另买服务器或花 GitHub Actions 费用。
- **只把你能领的排在前面。** 按你的地区、外卡、学生邮箱、实名接受度和关注分类计算匹配度，自动把地区限定和领不了的活动沉底。
- **去掉推广参数，保留官网原文。** 自动剥离 `utm_*`、`ref`、`aff` 等参数，标出奖池瓜分和自动续费风险，并抓取官网条款原文供核对。
- **按优先级派给 Muse 自动去领。** 每条活动自带 `P0` / `P1` / `P2` 优先级和安全判断；免绑卡、免实名且直达官网的会直接入队，涉及绑卡、实名、验证码或登录失效的任务会停在「等你确认」，由你决定是否继续。
- **试用扣费前提前标红提醒。** 记下免费试用的扣费日期和绑卡尾号，到期前 3 天在首页标红预警，避免忘退订被扣费。
- **自动精简为中文卡片。** 清理原始 Markdown 表格和冗长英文标题，整理成一眼看懂的中文短句（配置 `DEEPSEEK_API_KEY` 时启用批量精炼，未配置时自动使用内置规则）。

## 本地快速启动

```bash
git clone https://github.com/feiyu-labs/muse-deal-radar.git
cd muse-deal-radar

# 可选：开启全网实时检索、原文核实与免费云端监控
export KEENABLE_API_KEY="你的密钥"

python3 backend/server.py --port 8787
```

浏览器打开 `http://127.0.0.1:8787`。服务内置三层定时任务：每 30 分钟快扫 AI 优惠、每 2 小时全网更新、每 6 小时复核临期和未核实活动。

## 部署到 Meta Muse

针对真实 Meta Muse Secure VM 的运行机制（无 `crontab` 与 `systemd --user`，侧边栏为原生 Space，密钥存放在 Secure Vault），推荐采用「传感器 + 原生 Space」分工：

1. **密钥留在 Muse Secure Vault**：把 Keenable 接成 Muse 自定义连接器，不把密钥写进聊天记录或 `.env`。
2. **本地引擎做传感器与队列**：在虚拟机内用系统级 `systemd`（`bash muse/deploy_to_muse.sh` 已支持）加 Muse 定时恢复检查托管 `127.0.0.1:8787`。
3. **批量灌入连接器结果**：Muse 用连接器搜到新优惠后，通过 `POST http://127.0.0.1:8787/api/deals/batch` 或 `python3 backend/cli.py ingest-stdin` 写入本地引擎完成去重、去推广参数、打分和排队。
4. **原生 Space 对接**：让 Muse 建一个原生侧边栏 Space 读取本地 API，保留内置 React 页面作为本机或运维看板。

直接参考 [muse/MUSE_BOOTSTRAP_PROMPT.md](muse/MUSE_BOOTSTRAP_PROMPT.md) 与 [muse/SKILL.md](muse/SKILL.md)。仓库默认画像为保守安全配置（默认只开 AI 赛道，不假设外卡或实名），确认你的条件后再按需开启其他分类。

## 安全设计

- 默认只监听 `127.0.0.1`，跨域仅放行本机来源。
- 提交新链接前先做 SSRF 校验，拦截本机、内网和云主机元数据地址（如 `169.254.169.254`）。
- 所有密钥只从环境变量或 `600` 权限的 `.env` 读取，不会写入数据库或前端代码。

## 测试与开发

```bash
# 运行后端与接口测试
python3 -m unittest discover -s tests -v

# 修改前端后重新打包
cd web && npm install && npm run build
```
