#!/bin/bash
set -e
[ "$EUID" -ne 0 ] && echo "Root လိုအပ်ပါတယ်" && exit 1
systemctl stop port-traffic-dashboard 2>/dev/null || true
systemctl disable port-traffic-dashboard 2>/dev/null || true
rm -f /etc/systemd/system/port-traffic-dashboard.service
systemctl daemon-reload
rm -rf /opt/port-traffic-dashboard
echo "✓ Uninstall ပြီးပါပြီ"
