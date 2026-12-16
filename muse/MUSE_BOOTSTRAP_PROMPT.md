# 直接发给 Meta Muse 的部署与接管指令

把下面这段话发给 Meta Muse，并通过 Muse 凭据或 `.env` 放入你的 `KEENABLE_API_KEY`（可选配 `DEEPSEEK_API_KEY` 用于自动中文化精炼）：

---

> 请帮我在 Muse 虚拟机里部署并常驻运行「优惠雷达」，后续按优先级帮我自动领取高匹配优惠：
>
> 1. 克隆仓库到 `~/muse-deal-radar`：`git clone https://github.com/feiyu-labs/muse-deal-radar.git ~/muse-deal-radar`。
> 2. 将我的 `KEENABLE_API_KEY`（以及可选的 `DEEPSEEK_API_KEY`）写入 `.env` 并设权限 `chmod 600 .env`，不要在聊天里回显密钥。
> 3. 运行 `bash muse/deploy_to_muse.sh`（会自动配置 `systemd --user` 或 `crontab` 重启自启、初始化免费云端监控，并在 `http://127.0.0.1:8787` 启动看板和定时扫描）。
> 4. 把 `http://127.0.0.1:8787` 固定为我的侧边栏 Space，名称叫「优惠雷达」。
> 5. 加载 `muse/SKILL.md` 作为常驻技能并按以下规则协同工作：
>    - 我会在你的内置浏览器里提前登录好常用账号（Google、GitHub、AI 平台等）；
>    - 每当我在看板把优惠「派给 Muse」或你定期检查 `python3 backend/cli.py queue-next` 时，按 P0 → P1 → P2 顺序去领；
>    - 凡是遇到未登录、验证码、绑卡支付、实名认证或充值门槛，立即暂停、写回 `needs_approval` 并通知我接管；
>    - 领完免费试用后顺手用 `--renew-at` 记入续费提醒；每天检查一次 `trials`，扣费前 3 天主动提醒我退订。
