#!/usr/bin/env bash
# install-agent-watch.sh — install the two non-overlapping watchers:
#   judol-agent-watch.timer  : every 2 min, PR/branch + live-preview changes
#   judol-takedown-guard.timer: every 2 h, takedown result stall/success only
# Run with: sudo bash install-agent-watch.sh
set -euo pipefail

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
PY="$APP_DIR/.venv/bin/python"

if [ "$(id -u)" -ne 0 ]; then
  echo "[ERROR] jalankan dengan sudo: sudo bash install-agent-watch.sh" >&2
  exit 1
fi
if [ ! -x "$PY" ]; then
  echo "[ERROR] $PY tidak ada; jalankan bash setup.sh dulu" >&2
  exit 1
fi

cat > /etc/systemd/system/judol-agent-watch.service <<EOF
[Unit]
Description=Judol-Hunter agent watch: takedown live + incoming PR/branch Telegram
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=root
WorkingDirectory=$APP_DIR
EnvironmentFile=-$APP_DIR/.env
ExecStart=$PY $APP_DIR/arena303/agent_watch.py --notify --heartbeat-minutes 0
TimeoutStartSec=180
EOF

cat > /etc/systemd/system/judol-agent-watch.timer <<'EOF'
[Unit]
Description=Run Judol-Hunter agent watch every 2 minutes

[Timer]
OnBootSec=30s
OnUnitActiveSec=2min
AccuracySec=15s
Persistent=true
Unit=judol-agent-watch.service

[Install]
WantedBy=timers.target
EOF

cat > /etc/systemd/system/judol-takedown-guard.service <<EOF
[Unit]
Description=Judol-Hunter takedown result guard (2-hour stall check)
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=root
WorkingDirectory=$APP_DIR
EnvironmentFile=-$APP_DIR/.env
ExecStart=$PY $APP_DIR/arena303/takedown_guard.py --notify
TimeoutStartSec=120
EOF

cat > /etc/systemd/system/judol-takedown-guard.timer <<'EOF'
[Unit]
Description=Run Judol-Hunter takedown guard every 2 hours

[Timer]
OnActiveSec=2h
OnUnitActiveSec=2h
AccuracySec=30s
Persistent=true
Unit=judol-takedown-guard.service

[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable --now judol-agent-watch.timer
systemctl enable --now judol-takedown-guard.timer
systemctl restart judol-agent-watch.timer judol-takedown-guard.timer

echo "installed:"
systemctl list-timers 'judol-*' --no-pager | head -5
