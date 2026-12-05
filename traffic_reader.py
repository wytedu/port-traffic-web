import json, subprocess, os
from config import CONFIG_FILE, VPS_DATA_FILE

VPS_PORT_ID = "00"

def load_config():
    if not os.path.exists(CONFIG_FILE):
        return {"ports": {}, "nftables": {"table_name": "port_traffic_monitor", "family": "inet"}}
    with open(CONFIG_FILE) as f:
        return json.load(f)

def load_vps_data():
    if not os.path.exists(VPS_DATA_FILE):
        return {}
    try:
        with open(VPS_DATA_FILE) as f:
            return json.load(f)
    except Exception:
        return {}

def parse_nft_table():
    cfg = load_config()
    table = cfg["nftables"]["table_name"]
    family = cfg["nftables"]["family"]
    try:
        r = subprocess.run(
            ["nft", "-j", "list", "table", family, table],
            capture_output=True, text=True, timeout=5
        )
        if r.returncode != 0:
            return {}
        return json.loads(r.stdout)
    except Exception:
        return {}

def extract_counters(nft_json):
    counters = {}
    for item in nft_json.get("nftables", []):
        c = item.get("counter")
        if c and "name" in c:
            counters[c["name"]] = {
                "bytes": int(c.get("bytes", 0)),
                "packets": int(c.get("packets", 0)),
            }
    return counters

def get_vps_totals():
    data = load_vps_data()
    ifaces = data.get("monthly", {}).get("ifaces", {})
    rx = sum(v.get("rx_bytes", 0) for v in ifaces.values())
    tx = sum(v.get("tx_bytes", 0) for v in ifaces.values())
    return rx, tx

def get_port_counters(port, cfg, counters):
    if port == VPS_PORT_ID:
        rx, tx = get_vps_totals()
        return rx, tx

    p = cfg["ports"].get(port, {})
    ck = p.get("counter_key", port)
    billing = p.get("billing_mode", "double")

    in_name = f"port_{ck}_in"
    out_name = f"port_{ck}_out"

    in_bytes = counters.get(in_name, {}).get("bytes", 0) if billing == "double" else 0
    out_bytes = counters.get(out_name, {}).get("bytes", 0)
    return in_bytes, out_bytes

def calc_total(in_b, out_b, billing):
    return (in_b + out_b) if billing == "double" else out_b

def format_bytes(b):
    if b >= 1073741824:
        return f"{b/1073741824:.2f}GB"
    if b >= 1048576:
        return f"{b/1048576:.2f}MB"
    if b >= 1024:
        return f"{b/1024:.2f}KB"
    return f"{b}B"

def parse_size_to_bytes(s):
    if not s or s == "unlimited":
        return 0
    s = s.upper().strip()
    num = ''.join(c for c in s if c.isdigit())
    if not num:
        return 0
    n = int(num)
    if "T" in s:
        return n * 1099511627776
    if "G" in s:
        return n * 1073741824
    if "M" in s:
        return n * 1048576
    return n

def get_dashboard_data():
    cfg = load_config()
    nft_json = parse_nft_table()
    counters = extract_counters(nft_json)

    result_ports = []
    total_all = 0

    vps_rx, vps_tx = get_vps_totals()
    vps_cfg = cfg["ports"].get(VPS_PORT_ID, {})
    vps_billing = vps_cfg.get("billing_mode", "double")
    if vps_billing == "double":
        vps_in, vps_out = vps_rx * 2, vps_tx * 2
    else:
        vps_in, vps_out = 0, vps_tx
    vps_total = calc_total(vps_in, vps_out, vps_billing)
    total_all += vps_total

    vps_ifaces = load_vps_data().get("monthly", {}).get("ifaces", {})
    result_ports.append({
        "port": VPS_PORT_ID,
        "name": "整机流量",
        "is_vps": True,
        "billing_mode": vps_billing,
        "in_bytes": vps_in, "out_bytes": vps_out,
        "total_bytes": vps_total,
        "in_human": format_bytes(vps_in),
        "out_human": format_bytes(vps_out),
        "total_human": format_bytes(vps_total),
        "ifaces": vps_ifaces,
        "quota": None, "usage_pct": 0,
        "bandwidth": {"enabled": False, "rate": "unlimited"}
    })

    for port, p in cfg["ports"].items():
        if port == VPS_PORT_ID:
            continue
        in_b, out_b = get_port_counters(port, cfg, counters)
        billing = p.get("billing_mode", "double")
        total = calc_total(in_b, out_b, billing)
        total_all += total

        quota_str = p.get("quota", {}).get("monthly_limit", "unlimited")
        quota_bytes = parse_size_to_bytes(quota_str) if quota_str != "unlimited" else 0
        usage_pct = (total / quota_bytes * 100) if quota_bytes > 0 else 0

        result_ports.append({
            "port": port,
            "name": p.get("name", f"Port {port}"),
            "is_vps": False,
            "remark": p.get("remark", ""),
            "billing_mode": billing,
            "in_bytes": in_b, "out_bytes": out_b,
            "total_bytes": total,
            "in_human": format_bytes(in_b),
            "out_human": format_bytes(out_b),
            "total_human": format_bytes(total),
            "quota": quota_str,
            "quota_bytes": quota_bytes,
            "usage_pct": round(usage_pct, 1),
            "bandwidth": {
                "enabled": p.get("bandwidth_limit", {}).get("enabled", False),
                "rate": p.get("bandwidth_limit", {}).get("rate", "unlimited"),
            },
            "reset_day": p.get("quota", {}).get("reset_day", 1),
            "expiry": p.get("expiry", {}).get("expire_date"),
        })

    return {
        "ports": result_ports,
        "total_bytes": total_all,
        "total_human": format_bytes(total_all),
        "port_count": len([p for p in result_ports if not p["is_vps"]]),
    }

def run_cmd(cmd):
    subprocess.run(cmd, shell=True, capture_output=True, text=True)

def load_save_config(cfg):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)

def set_port_bandwidth(port, rate):
    cfg = load_config()
    if port not in cfg["ports"]:
        return False, "Port not found in config"
    
    # Interface ကို ရှာခြင်း
    dev = subprocess.run("ip route get 1 | awk '{print $5; exit}'", shell=True, capture_output=True, text=True).stdout.strip()
    if not dev:
        dev = "eth0"

    rule_id = cfg["ports"][port].get("rule_id", 1000)
    tc_class = format(int(rule_id), 'x')

    if rate == "unlimited" or rate == "0":
        cfg["ports"][port]["bandwidth_limit"] = {"enabled": False, "rate": "unlimited"}
        subprocess.run(f"tc class del dev {dev} parent 1: classid 1:{tc_class}", shell=True, stderr=subprocess.DEVNULL)
        load_save_config(cfg)
        return True, "Bandwidth limit removed"
    
    lower = rate.lower()
    if "kbps" in lower: tc_rate = lower.replace("kbps", "kbit")
    elif "mbps" in lower: tc_rate = lower.replace("mbps", "mbit")
    elif "gbps" in lower: tc_rate = lower.replace("gbps", "gbit")
    else: return False, "Invalid rate format"

    # 1. qdisc အခြေခံ ဆောက်ခြင်း (ရှိပြီးသားဆိုရင် ကျော်သွားမယ်)
    subprocess.run(f"tc qdisc add dev {dev} root handle 1: htb default 9999", shell=True, stderr=subprocess.DEVNULL)
    # 2. Default Class ဆောက်ခြင်း (ကျန်တဲ့ traffic တွေ ပုံမှန်အမြန်နှုန်းရဖို့)
    subprocess.run(f"tc class add dev {dev} parent 1: classid 1:9999 htb rate 1000mbit", shell=True, stderr=subprocess.DEVNULL)
    
    # 3. ကိုယ့် Port အတွက် Class ဆောက်ခြင်း
    r = subprocess.run(f"tc class replace dev {dev} parent 1: classid 1:{tc_class} htb rate {tc_rate}", shell=True, capture_output=True, text=True)
    if r.returncode != 0:
        return False, f"TC Class Error: {r.stderr}"

    # 4. Filter သတ်မှတ်ခြင်း (IPv4 နဲ့ IPv6 ပါ ထည့်ထားတယ်)
    ports_list = port.split(",")
    for p in ports_list:
        subprocess.run(f"tc filter add dev {dev} protocol ip parent 1:0 prio 1 u32 match ip dport {p} 0xffff flowid 1:{tc_class}", shell=True)
        subprocess.run(f"tc filter add dev {dev} protocol ip parent 1:0 prio 1 u32 match ip sport {p} 0xffff flowid 1:{tc_class}", shell=True)
        subprocess.run(f"tc filter add dev {dev} protocol ipv6 parent 1:0 prio 1 u32 match ip6 dport {p} 0xffff flowid 1:{tc_class}", shell=True)
        subprocess.run(f"tc filter add dev {dev} protocol ipv6 parent 1:0 prio 1 u32 match ip6 sport {p} 0xffff flowid 1:{tc_class}", shell=True)

    cfg["ports"][port]["bandwidth_limit"] = {"enabled": True, "rate": rate}
    load_save_config(cfg)
    return True, f"Limit set to {rate}"

def set_port_quota(port, quota):
    cfg = load_config()
    if port not in cfg["ports"]:
        return False, "Port not found"
    
    if quota == "unlimited" or quota == "0":
        cfg["ports"][port]["quota"]["monthly_limit"] = "unlimited"
        run_cmd(f"nft delete rule inet port_traffic_monitor output tcp sport {port} 2>/dev/null || true")
        run_cmd(f"nft delete rule inet port_traffic_monitor output udp sport {port} 2>/dev/null || true")
    else:
        cfg["ports"][port]["quota"]["monthly_limit"] = quota
        quota_bytes = parse_size_to_bytes(quota)
        run_cmd(f"nft delete rule inet port_traffic_monitor output tcp sport {port} 2>/dev/null || true")
        run_cmd(f"nft delete rule inet port_traffic_monitor output udp sport {port} 2>/dev/null || true")
        run_cmd(f"nft add rule inet port_traffic_monitor output tcp sport {port} quota over {quota_bytes} bytes drop 2>/dev/null || true")
        run_cmd(f"nft add rule inet port_traffic_monitor output udp sport {port} quota over {quota_bytes} bytes drop 2>/dev/null || true")
        
    load_save_config(cfg)
    return True, "Quota updated"

def add_port_direct(port_str, billing_mode):
    import time
    cfg = load_config()
    port_str = port_str.replace(" ", "")
    
    if port_str in cfg["ports"]:
        return False, "Port already exists"

    ck = port_str.replace("-", "_").replace(",", "_")
    try:
        rule_id = int(''.join(filter(str.isdigit, port_str[:4])))
    except:
        rule_id = 1000

    new_port = {
        "name": f"Port {port_str}",
        "enabled": True,
        "billing_mode": billing_mode,
        "bandwidth_limit": {"enabled": False, "rate": "unlimited"},
        "quota": {"enabled": True, "monthly_limit": "unlimited"},
        "remark": "",
        "counter_key": ck,
        "rule_id": rule_id,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S+08:00")
    }
    
    cfg["ports"][port_str] = new_port
    load_save_config(cfg)

    table = cfg["nftables"]["table_name"]
    family = cfg["nftables"]["family"]
    in_name = f"port_{ck}_in"
    out_name = f"port_{ck}_out"
    
    run_cmd(f"nft add counter {family} {table} {in_name} 2>/dev/null || true")
    run_cmd(f"nft add counter {family} {table} {out_name} 2>/dev/null || true")

    ports_list = port_str.split(",")
    for p in ports_list:
        if billing_mode == "double":
            run_cmd(f"nft add rule {family} {table} input tcp dport {p} counter name {in_name} 2>/dev/null || true")
            run_cmd(f"nft add rule {family} {table} input udp dport {p} counter name {in_name} 2>/dev/null || true")
            run_cmd(f"nft add rule {family} {table} forward tcp dport {p} counter name {in_name} 2>/dev/null || true")
            run_cmd(f"nft add rule {family} {table} forward udp dport {p} counter name {in_name} 2>/dev/null || true")
            
        run_cmd(f"nft add rule {family} {table} output tcp sport {p} counter name {out_name} 2>/dev/null || true")
        run_cmd(f"nft add rule {family} {table} output udp sport {p} counter name {out_name} 2>/dev/null || true")
        run_cmd(f"nft add rule {family} {table} forward tcp sport {p} counter name {out_name} 2>/dev/null || true")
        run_cmd(f"nft add rule {family} {table} forward udp sport {p} counter name {out_name} 2>/dev/null || true")

    return True, "Port added successfully"

def remove_port_direct(port_str):
    cfg = load_config()
    if port_str not in cfg["ports"]:
        return False, "Port not found"
    
    ck = cfg["ports"][port_str].get("counter_key", port_str)
    table = cfg["nftables"]["table_name"]
    family = cfg["nftables"]["family"]
    
    search_pattern = f"port_{ck}_"
    r = subprocess.run(f"nft -a list table {family} {table} | grep 'counter name \"{search_pattern}' | sed -n 's/.*# handle \\([0-9]*\\)$/\\1/p'", shell=True, capture_output=True, text=True)
    handles = r.stdout.strip().split('\n')
    for h in handles:
        if h:
            for chain in ["input", "output", "forward"]:
                run_cmd(f"nft delete rule {family} {table} {chain} handle {h} 2>/dev/null || true")
                
    run_cmd(f"nft delete counter {family} {table} port_{ck}_in 2>/dev/null || true")
    run_cmd(f"nft delete counter {family} {table} port_{ck}_out 2>/dev/null || true")

    del cfg["ports"][port_str]
    load_save_config(cfg)
    return True, "Port removed successfully"
