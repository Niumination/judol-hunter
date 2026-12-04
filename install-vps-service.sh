#!/usr/bin/env bash
set -euo pipefail

# Pasang systemd service di Linux VPS agar Judol-Hunter Autopilot jalan 24/7
# walau SSH ditutup atau VPS restart!
# Jalankan dengan: sudo bash install-vps-service.sh

APP_DIR="$(cd "$(dirname "$0")" && pwd)"
RUN_USER="${SUDO_USER:-$USER}"
SERVICE_FILE="/etc/systemd/system/judol-hunter.service"

if [ ! -f "$APP_DIR/.venv/bin/python3" ]; then
  echo "[ERROR] Jalankan 'bash setup.sh' dulu sebelum install service!"
  exit 1
fi

cat <<EOF > "$SERVICE_FILE"
[Unit]
Description=Judol-Hunter 24/7 Passive OSINT Autopilot & Command Center
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$RUN_USER
WorkingDirectory=$APP_DIR
EnvironmentFile=-$APP_DIR/.env
ExecStart=$APP_DIR/.venv/bin/python3 $APP_DIR/cli.py autopilot --host 127.0.0.1 --port 8080
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable judol-hunter
systemctl restart judol-hunter

echo ""
echo "✅ Service 'judol-hunter' AKTIF 24/7 di VPS!"
echo "   • Cek status : sudo systemctl status judol-hunter"
echo "   • Cek log    : journalctl -u judol-hunter -f"
echo ""
echo "🔐 Cara buka Dashboard dengan AMAN dari ThinkPad Hackintosh kamu:"
echo "   Jalankan di Terminal Mac:"
echo "     ssh -L 8080:127.0.0.1:8080 <user>@<IP-VPS-KAMU>"
echo "   Lalu buka Chrome/Safari ke: http://localhost:8080"
