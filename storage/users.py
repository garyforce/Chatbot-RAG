import os, json, sqlite3, datetime

DB_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'app.db')
DB_PATH = os.path.abspath(DB_PATH)

def _conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute('''CREATE TABLE IF NOT EXISTS user_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id TEXT,
        timestamp TEXT,
        name TEXT,
        email TEXT,
        income TEXT,
        consent_collected INTEGER DEFAULT 0,
        raw_chat_json TEXT
    )''')
    conn.commit()
    return conn

def upsert_field(session_id: str, field: str, value: str):
    conn = _conn()
    cur = conn.cursor()
    ts = datetime.datetime.utcnow().isoformat()
    cur.execute("SELECT id FROM user_profiles WHERE session_id=? ORDER BY id DESC LIMIT 1", (session_id,))
    row = cur.fetchone()
    if row:
        cur.execute(f"UPDATE user_profiles SET {field}=?, timestamp=? WHERE id=?", (value, ts, row[0]))
    else:
        cur.execute("INSERT INTO user_profiles(session_id, timestamp, {} ) VALUES(?,?,?)".format(field), (session_id, ts, value))
    conn.commit()
    conn.close()

def get_latest_record(session_id: str):
    conn = _conn()
    cur = conn.cursor()
    cur.execute("SELECT session_id,timestamp,name,email,income,consent_collected FROM user_profiles WHERE session_id=? ORDER BY id DESC LIMIT 1", (session_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
        return None
    return {"session_id": row[0], "timestamp": row[1], "name": row[2], "email": row[3], "income": row[4], "consent_collected": bool(row[5])}

def get_all_records():
    conn = _conn()
    cur = conn.cursor()
    cur.execute("SELECT session_id,timestamp,name,email,income,consent_collected FROM user_profiles ORDER BY id DESC")
    rows = cur.fetchall()
    conn.close()
    recs = []
    for r in rows:
        recs.append({"session_id": r[0], "timestamp": r[1], "name": r[2], "email": r[3], "income": r[4], "consent_collected": bool(r[5])})
    return recs

def export_csv(path: str):
    import csv
    recs = get_all_records()
    if not recs:
        open(path, 'w').write('')
        return path
    keys = list(recs[0].keys())
    with open(path, 'w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(recs)
    return path

def export_json(path: str):
    recs = get_all_records()
    with open(path, 'w') as f:
        json.dump(recs, f, indent=2)
    return path
