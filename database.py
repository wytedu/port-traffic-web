import sqlite3, time
from config import DB_FILE

def init_db():
    conn = sqlite3.connect(DB_FILE)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ts INTEGER NOT NULL,
            port TEXT NOT NULL,
            in_bytes INTEGER NOT NULL,
            out_bytes INTEGER NOT NULL
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ts ON snapshots(ts)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_port ON snapshots(port)")
    conn.commit()
    conn.close()

def save_snapshot(port, in_b, out_b):
    conn = sqlite3.connect(DB_FILE)
    conn.execute(
        "INSERT INTO snapshots(ts, port, in_bytes, out_bytes) VALUES(?,?,?,?)",
        (int(time.time()), port, in_b, out_b)
    )
    conn.commit()
    conn.close()

def get_history(port, hours=24):
    since = int(time.time()) - hours * 3600
    conn = sqlite3.connect(DB_FILE)
    rows = conn.execute(
        "SELECT ts, in_bytes, out_bytes FROM snapshots "
        "WHERE port=? AND ts>=? ORDER BY ts",
        (port, since)
    ).fetchall()
    conn.close()
    return [{"ts": r[0], "in": r[1], "out": r[2]} for r in rows]

def cleanup_old(days=30):
    cutoff = int(time.time()) - days * 86400
    conn = sqlite3.connect(DB_FILE)
    conn.execute("DELETE FROM snapshots WHERE ts < ?", (cutoff,))
    conn.commit()
    conn.close()
