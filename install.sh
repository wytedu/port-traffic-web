#!/bin/bash
set -e

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[0;33m'; NC='\033[0m'
INSTALL_DIR="/opt/port-traffic-dashboard"
SERVICE_NAME="port-traffic-dashboard"
TRAFFIC_DIR="/etc/port-traffic-dog"
REPO_URL="https://raw.githubusercontent.com/wytedu/port-traffic-web/main"

if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}Root လိုအပ်ပါတယ်${NC}"; exit 1
fi

echo -e "${GREEN}=== Port Traffic Dashboard Installer ===${NC}"

# 1. Dependencies
echo -e "${YELLOW}[1/7] System packages စစ်ဆေးခြင်း...${NC}"
apt update -qq
apt install -y python3 python3-pip python3-venv wget
if ! command -v nft >/dev/null 2>&1; then
    apt install -y nftables
fi
if ! command -v jq >/dev/null 2>&1; then
    apt install -y jq
fi

# 2. Backend Init (Directories & Config)
echo -e "${YELLOW}[2/7] Backend Data နှင့် Config ဖန်တီးခြင်း...${NC}"
mkdir -p "$TRAFFIC_DIR/logs"
if [ ! -f "$TRAFFIC_DIR/config.json" ]; then
    cat > "$TRAFFIC_DIR/config.json" << 'JSONEOF'
{
  "global": { "billing_mode": "double" },
  "ports": {},
  "nftables": { "table_name": "port_traffic_monitor", "family": "inet" },
  "notifications": { "telegram": { "enabled": false }, "webhook": { "enabled": false } }
}
JSONEOF
fi

# 3. nftables Base Setup
echo -e "${YELLOW}[3/7] nftables စနစ် ချိတ်ဆက်ခြင်း...${NC}"
nft add table inet port_traffic_monitor 2>/dev/null || true
nft add chain inet port_traffic_monitor input '{ type filter hook input priority 0; }' 2>/dev/null || true
nft add chain inet port_traffic_monitor output '{ type filter hook output priority 0; }' 2>/dev/null || true
nft add chain inet port_traffic_monitor forward '{ type filter hook forward priority 0; }' 2>/dev/null || true

# 4. Download Web Files from GitHub
echo -e "${YELLOW}[4/7] Web Files များကို ဒေါင်းလုဒ်ဆွဲခြင်း...${NC}"
mkdir -p "$INSTALL_DIR/templates" "$INSTALL_DIR/static"
wget -qO "$INSTALL_DIR/app.py" "$REPO_URL/app.py"
wget -qO "$INSTALL_DIR/config.py" "$REPO_URL/config.py"
wget -qO "$INSTALL_DIR/database.py" "$REPO_URL/database.py"
wget -qO "$INSTALL_DIR/traffic_reader.py" "$REPO_URL/traffic_reader.py"
wget -qO "$INSTALL_DIR/requirements.txt" "$REPO_URL/requirements.txt"
wget -qO "$INSTALL_DIR/templates/index.html" "$REPO_URL/templates/index.html"
wget -qO "$INSTALL_DIR/static/app.js" "$REPO_URL/static/app.js"
wget -qO "$INSTALL_DIR/static/style.css" "$REPO_URL/static/style.css"

# 5. Python venv & Web Setup
echo -e "${YELLOW}[5/7] Python venv တည်ဆောက်ခြင်း...${NC}"
cd "$INSTALL_DIR"
python3 -m venv venv
./venv/bin/pip install --quiet --upgrade pip
./venv/bin/pip install --quiet -r requirements.txt

if [ ! -f "$INSTALL_DIR/.env" ]; then
    SECRET=$(head -c 32 /dev/urandom | base64 | tr -d '/+=' | head -c 32)
    cat > "$INSTALL_DIR/.env" << ENVEOF
SECRET_KEY="$SECRET"
DASHBOARD_PORT="8080"
DASHBOARD_USER="admin"
DASHBOARD_PASS="changeme123"
TRAFFIC_DOG_DIR="/etc/port-traffic-dog"
ENVEOF
    chmod 600 "$INSTALL_DIR/.env"
    echo -e "${YELLOW}⚠ Default password: changeme123 - .env မှာ ပြောင်းပါ${NC}"
fi

# 6. Background VPS Traffic Collector
echo -e "${YELLOW}[6/7] VPS Traffic Collector သတ်မှတ်ခြင်း...${NC}"
wget -qO "$INSTALL_DIR/backend-dog.sh" https://raw.githubusercontent.com/zywe03/realm-xwPF/main/port-traffic-dog.sh
chmod +x "$INSTALL_DIR/backend-dog.sh"
(crontab -l 2>/dev/null | grep -v "port-traffic-dashboard-vps-collect"; echo "* * * * * $INSTALL_DIR/backend-dog.sh --collect-vps-traffic >/dev/null 2>&1 # port-traffic-dashboard-vps-collect") | crontab -

# 7. Systemd Service
echo -e "${YELLOW}[7/7] Systemd Service တပ်ဆင်ခြင်း...${NC}"
cat > /etc/systemd/system/$SERVICE_NAME.service << SVCEEOF
[Unit]
Description=Port Traffic Dashboard
After=network.target

[Service]
Type=simple
WorkingDirectory=$INSTALL_DIR
EnvironmentFile=$INSTALL_DIR/.env
ExecStart=$INSTALL_DIR/venv/bin/gunicorn -w 1 -b 0.0.0.0:\${DASHBOARD_PORT} app:app
Restart=always
RestartSec=5
User=root

[Install]
WantedBy=multi-user.target
SVCEEOF

systemctl daemon-reload
systemctl enable $SERVICE_NAME
systemctl restart $SERVICE_NAME

IP=$(hostname -I | awk '{print $1}')
PORT=$(grep DASHBOARD_PORT "$INSTALL_DIR/.env" | cut -d= -f2 | tr -d '"')
echo
echo -e "${GREEN}✓ Dashboard: http://$IP:$PORT${NC}"
echo -e "${GREEN}✓ User: admin / Pass: changeme123${NC}"
echo -e "${GREEN}✓ အားလုံး အဆင်သင့် ဖြစ်ပါပြီ။${NC}"
