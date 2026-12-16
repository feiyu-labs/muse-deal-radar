#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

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

echo "[1/5] 检查 Python 3 环境..."
PYTHON_BIN="$(command -v python3)"
"$PYTHON_BIN" --version

if [ ! -f "$ROOT_DIR/web/dist/index.html" ]; then
  echo "[2/5] 未找到 web/dist，开始构建前端..."
  (cd "$ROOT_DIR/web" && npm install && npm run build)
else
  echo "[2/5] 前端构建产物已就绪。"
fi

if [ -n "${KEENABLE_API_KEY:-}" ]; then
  echo "[3/5] 初始化免费 Keenable 云端监控（防止 VM 休眠漏单）..."
  "$PYTHON_BIN" backend/cli.py bootstrap-monitors || true
else
  echo "[3/5] 未检测到 KEENABLE_API_KEY，将以一手免费源模式启动。"
fi

# 优先使用 systemd --user 实现 Muse Secure VM 容器重启自动拉起
if command -v systemctl >/dev/null 2>&1 && systemctl --user status >/dev/null 2>&1; then
  echo "[4/5] 检测到 systemd --user，安装常驻自启服务..."
  SERVICE_DIR="$HOME/.config/systemd/user"
  mkdir -p "$SERVICE_DIR"
  cat > "$SERVICE_DIR/muse-deal-radar.service" <<EOF
[Unit]
Description=Muse Deal Radar Service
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
  echo "[5/5] 已通过 systemd --user 启动并设为开机自启。"
else
  echo "[4/5] systemd --user 不可用，使用后台进程 + crontab 保活..."
  if [ -f "$PID_FILE" ] && kill -0 "$(cat "$PID_FILE")" 2>/dev/null; then
    kill "$(cat "$PID_FILE")" || true
    sleep 1
  fi
  nohup "$PYTHON_BIN" backend/server.py --host "$HOST" --port "$PORT" --scan-on-start > "$LOG_FILE" 2>&1 &
  echo $! > "$PID_FILE"

  if command -v crontab >/dev/null 2>&1; then
    CRON_LINE="@reboot cd $ROOT_DIR && bash muse/deploy_to_muse.sh >/dev/null 2>&1"
    (crontab -l 2>/dev/null | grep -Fv "muse/deploy_to_muse.sh"; echo "$CRON_LINE") | crontab - || true
  fi
  echo "[5/5] 服务已启动！PID=$(cat "$PID_FILE")"
fi

echo "✅ 看板地址: http://${HOST}:${PORT}"
