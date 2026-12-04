import os
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change-me")
DASHBOARD_PORT = int(os.getenv("DASHBOARD_PORT", "8080"))
DASHBOARD_USER = os.getenv("DASHBOARD_USER", "admin")
DASHBOARD_PASS = os.getenv("DASHBOARD_PASS", "changeme123")
TRAFFIC_DOG_DIR = os.getenv("TRAFFIC_DOG_DIR", "/etc/port-traffic-dog")

CONFIG_FILE = f"{TRAFFIC_DOG_DIR}/config.json"
VPS_DATA_FILE = f"{TRAFFIC_DOG_DIR}/vps_traffic.json"
DB_FILE = f"{TRAFFIC_DOG_DIR}/dashboard.db"
