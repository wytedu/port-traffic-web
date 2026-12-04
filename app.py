from flask import Flask, jsonify, render_template, request, Response
from functools import wraps
from config import SECRET_KEY, DASHBOARD_USER, DASHBOARD_PASS
import traffic_reader, database
import threading, time, subprocess, json, re

app = Flask(__name__)
app.secret_key = SECRET_KEY

def check_auth(u, p):
    return u == DASHBOARD_USER and p == DASHBOARD_PASS

def requires_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.authorization
        if not auth or not check_auth(auth.username, auth.password):
            return Response("Login required", 401,
                {"WWW-Authenticate": 'Basic realm="Dashboard"'})
        return f(*args, **kwargs)
    return decorated

@app.route("/")
@requires_auth
def index():
    return render_template("index.html")

@app.route("/api/data")
@requires_auth
def api_data():
    return jsonify(traffic_reader.get_dashboard_data())

@app.route("/api/history/<port>")
@requires_auth
def api_history(port):
    hours = int(request.args.get("hours", 24))
    return jsonify(database.get_history(port, hours))

@app.route("/api/port/add", methods=["POST"])
@requires_auth
def api_add_port():
    port = request.json.get("port")
    billing = request.json.get("billing", "double")
    if not port:
        return jsonify({"status": "error", "msg": "Port required"}), 400
    
    billing_mode = "double" if billing == "1" else "single"
    
    success, msg = traffic_reader.add_port_direct(port, billing_mode)
    if success:
        return jsonify({"status": "success", "msg": msg})
    else:
        return jsonify({"status": "error", "msg": msg}), 400

@app.route("/api/port/remove", methods=["POST"])
@requires_auth
def api_remove_port():
    port = request.json.get("port")
    success, msg = traffic_reader.remove_port_direct(port)
    if success:
        return jsonify({"status": "success", "msg": msg})
    else:
        return jsonify({"status": "error", "msg": msg}), 400

@app.route("/api/port/<port>/bandwidth", methods=["POST"])
@requires_auth
def api_set_bandwidth(port):
    rate = request.json.get("rate", "0")
    try:
        if rate == "0" or rate.lower() == "unlimited":
            traffic_reader.set_port_bandwidth(port, "unlimited")
            return jsonify({"status": "success", "msg": "Bandwidth limit removed"})
        else:
            if not re.match(r'^[0-9]+(kbps|mbps|gbps)$', rate, re.IGNORECASE):
                return jsonify({"status": "error", "msg": "Invalid format. Use e.g. 100Mbps"}), 400
            traffic_reader.set_port_bandwidth(port, rate)
            return jsonify({"status": "success", "msg": f"Limit set to {rate}"})
    except Exception as e:
        return jsonify({"status": "error", "msg": str(e)}), 500

@app.route("/api/port/<port>/quota", methods=["POST"])
@requires_auth
def api_set_quota(port):
    quota = request.json.get("quota", "unlimited")
    try:
        if quota == "0" or quota.lower() == "unlimited":
            traffic_reader.set_port_quota(port, "unlimited")
            return jsonify({"status": "success", "msg": "Quota removed"})
        else:
            if not re.match(r'^[0-9]+(mb|gb|tb|m|g|t)$', quota, re.IGNORECASE):
                return jsonify({"status": "error", "msg": "Invalid format. Use e.g. 50GB"}), 400
            traffic_reader.set_port_quota(port, quota)
            return jsonify({"status": "success", "msg": f"Quota set to {quota}"})
    except Exception as e:
        return jsonify({"status": "error", "msg": str(e)}), 500

def snapshot_loop():
    while True:
        try:
            data = traffic_reader.get_dashboard_data()
            for p in data["ports"]:
                database.save_snapshot(p["port"], p["in_bytes"], p["out_bytes"])
            database.cleanup_old(30)
        except Exception as e:
            pass
        time.sleep(60)

database.init_db()
threading.Thread(target=snapshot_loop, daemon=True).start()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=False)
