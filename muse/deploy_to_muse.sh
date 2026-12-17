#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

# Optional .env for standalone Linux servers; on Meta Muse prefer Secure Vault connector (no .env secrets needed)
if [ -f .env ]; then
  chmod 600 .env || true
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

HOST="${GDH_HOST:-127.0.0.1}"
PORT="${GDH_PORT:-8787}"
PID_FILE="$ROOT_DIR/data/server.pid"
LOG_FILE="$ROOT_DIR/data/server.log"

mkdir -p "$ROOT_DIR/data"

echo "[1/4] 检查 Python 3 环境..."
PYTHON_BIN="$(command -v python3)"
"$PYTHON_BIN" --version

if [ ! -f "$ROOT_DIR/web/dist/index.html" ]; then
  echo "[2/4] 未找到 web/dist，开始构建前端..."
  (cd "$ROOT_DIR/web" && npm install && npm run build)
else
  echo "[2/4] 前端构建产物已就绪。"
fi

if [ -n "${KEENABLE_API_KEY:-}" ]; then
  echo "[3/4] 检测到环境变量 KEENABLE_API_KEY，同步云端监控..."
  "$PYTHON_BIN" backend/cli.py bootstrap-monitors || true
else
  echo "[3/4] 传感器模式（无本地密钥）：可通过 Meta Muse Secure Vault 连接器推送数据至 POST /api/deals/batch 或 ingest-stdin。"
fi

# 1) 系统级 systemd（适配 Meta Muse Secure VM：无 systemd --user 与 crontab）
if command -v systemctl >/dev/null 2>&1 && [ "$(id -u)" -eq 0 ] && systemctl status >/dev/null 2>&1; then
  echo "[4/4] 安装系统级 systemd 服务 muse-deal-radar.service..."
  cat > /etc/systemd/system/muse-deal-radar.service <<EOF
[Unit]
Description=Muse Deal Radar Sensor & Queue Engine
After=network.target

[Service]
Type=simple
WorkingDirectory=$ROOT_DIR
EnvironmentFile=-$ROOT_DIR/.env
ExecStart=$PYTHON_BIN $ROOT_DIR/backend/server.py --host $HOST --port $PORT
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
  systemctl daemon-reload
  systemctl enable --now muse-deal-radar.service
  echo "✅ 已通过系统级 systemd 常驻启动：http://${HOST}:${PORT}"
# 2) systemd --user（普通桌面/服务器 Linux）
elif command -v systemctl >/dev/null 2>&1 && systemctl --user status >/dev/null 2>&1; then
  echo "[4/4] 安装用户级 systemd 服务..."
  SERVICE_DIR="$HOME/.config/systemd/user"
  mkdir -p "$SERVICE_DIR"
  cat > "$SERVICE_DIR/muse-deal-radar.service" <<EOF
[Unit]
Description=Muse Deal Radar Sensor & Queue Engine
After=network.target

[Service]
Type=simple
WorkingDirectory=$ROOT_DIR
EnvironmentFile=-$ROOT_DIR/.env
ExecStart=$PYTHON_BIN $ROOT_DIR/backend/server.py --host $HOST --port $PORT
Restart=always
RestartSec=5

[Install]
WantedBy=default.target
EOF
  systemctl --user daemon-reload
  systemctl --user enable --now muse-deal-radar.service
  loginctl enable-linger "$USER" 2>/dev/null || true
  echo "✅ 已通过 systemd --user 常驻启动：http://${HOST}:${PORT}"
# 3) 兜底后台进程（建议在 Muse 侧配合原生定时健康检查自动拉起）
else
  echo "[4/4] 启动后台守护进程（若在容器内无 systemd/crontab，请配合 Muse 定时任务检查端口并拉起）..."
  if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    kill "$(cat "$PID_FILE")" || true
    sleep 1
  fi
  nohup "$PYTHON_BIN" backend/server.py --host "$HOST" --port "$PORT" > "$LOG_FILE" 2>&1 &
  echo $! > "$PID_FILE"
  if command -v crontab >/dev/null 2>&1; then
    CRON_LINE="@reboot cd $ROOT_DIR && bash muse/deploy_to_muse.sh >/dev/null 2>&1"
    (crontab -l 2>/dev/null | grep -Fv "muse/deploy_to_muse.sh"; echo "$CRON_LINE") | crontab - || true
  fi
  echo "✅ 服务已启动 PID=$(cat "$PID_FILE")：http://${HOST}:${PORT}"
fi
