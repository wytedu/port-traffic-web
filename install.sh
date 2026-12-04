#!/bin/bash
set -e

RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[0;33m'; NC='\033[0m'
INSTALL_DIR="/opt/port-traffic-dashboard"
SERVICE_NAME="port-traffic-dashboard"

if [ "$EUID" -ne 0 ]; then
    echo -e "${RED}Root လိုအပ်ပါတယ်${NC}"; exit 1
fi

echo -e "${GREEN}=== Port Traffic Dashboard Installer ===${NC}"

echo -e "${YELLOW}[1/6] System packages စစ်ဆေးခြင်း...${NC}"
if ! command -v python3 >/dev/null 2>&1; then
    apt update -qq && apt install -y python3 python3-pip python3-venv
fi
if ! command -v nft >/dev/null 2>&1; then
    apt install -y nftables
fi
if ! command -v jq >/dev/null 2>&1; then
    apt install -y jq
fi

echo -e "${YELLOW}[2/6] Files ကို $INSTALL_DIR သို့ ကူးယူခြင်း...${NC}"
mkdir -p "$INSTALL_DIR"
cp -r app.py config.py database.py traffic_reader.py \
      templates static requirements.txt "$INSTALL_DIR/"

echo -e "${YELLOW}[3/6] Python venv တည်ဆောက်ခြင်း...${NC}"
cd "$INSTALL_DIR"
python3 -m venv venv
./venv/bin/pip install --quiet --upgrade pip
./venv/bin/pip install --quiet -r requirements.txt

echo -e "${YELLOW}[4/6] Config ဖန်တီးခြင်း...${NC}"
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

echo -e "${YELLOW}[5/6] Systemd service တပ်ဆင်ခြင်း...${NC}"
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

echo -e "${YELLOW}[6/6] ပြီးစီးပါပြီ${NC}"
IP=$(hostname -I | awk '{print $1}')
PORT=$(grep DASHBOARD_PORT "$INSTALL_DIR/.env" | cut -d= -f2 | tr -d '"')
echo
echo -e "${GREEN}✓ Dashboard: http://$IP:$PORT${NC}"
echo -e "${GREEN}✓ User: admin / Pass: changeme123${NC}"
echo -e "${YELLOW}⚠ Password ကို $INSTALL_DIR/.env မှာ ပြောင်းပါ${NC}"
