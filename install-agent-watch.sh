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

cat > /etc/systemd/system/judol-pr-review.service <<EOF
[Unit]
Description=Judol-Hunter auto-review + merge agent PRs
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=root
WorkingDirectory=$APP_DIR
EnvironmentFile=-$APP_DIR/.env
ExecStart=$PY $APP_DIR/arena303/pr_review.py --merge --notify
TimeoutStartSec=900
EOF

cat > /etc/systemd/system/judol-pr-review.timer <<'EOF'
[Unit]
Description=Run Judol-Hunter PR auto-review every 5 minutes

[Timer]
OnBootSec=60s
OnUnitActiveSec=5min
AccuracySec=30s
Persistent=true
Unit=judol-pr-review.service

[Install]
WantedBy=timers.target
EOF

cat > /etc/systemd/system/judol-taildrop-checker.service <<EOF
[Unit]
Description=Judol-Hunter Taildrop report checker
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
User=root
WorkingDirectory=$APP_DIR
EnvironmentFile=-$APP_DIR/.env
ExecStart=$PY $APP_DIR/arena303/taildrop_checker.py --notify
TimeoutStartSec=180
EOF

cat > /etc/systemd/system/judol-taildrop-checker.timer <<'EOF'
[Unit]
Description=Run Judol-Hunter Taildrop checker every 2 minutes

[Timer]
OnBootSec=20s
OnUnitActiveSec=2min
AccuracySec=15s
Persistent=true
Unit=judol-taildrop-checker.service

[Install]
WantedBy=timers.target
EOF

systemctl daemon-reload
systemctl enable --now judol-agent-watch.timer
systemctl enable --now judol-takedown-guard.timer
systemctl enable --now judol-pr-review.timer
systemctl enable --now judol-taildrop-checker.timer
systemctl restart judol-agent-watch.timer judol-takedown-guard.timer judol-pr-review.timer judol-taildrop-checker.timer

echo "installed:"
systemctl list-timers 'judol-*' --no-pager | head -5
