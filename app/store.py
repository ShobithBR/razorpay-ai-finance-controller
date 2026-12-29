import os
import sqlite3
from datetime import datetime
import pandas as pd

DB = "merchantshield.db"
STATUSES = ["Open", "Under Review", "Resolved", "False Positive", "Confirmed Fraud"]
SCHEMA_VERSION = 3

def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def _create(c):
    c.execute("""CREATE TABLE IF NOT EXISTS cases(case_id INTEGER PRIMARY KEY AUTOINCREMENT,
        transaction_id TEXT UNIQUE NOT NULL, customer_id TEXT, amount REAL, risk_score REAL, reasons TEXT,
        status TEXT NOT NULL CHECK(status IN ('Open','Under Review','Resolved','False Positive','Confirmed Fraud')),
        created_at TEXT, reviewer TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY AUTOINCREMENT,
        case_id INTEGER NOT NULL REFERENCES cases(case_id), note TEXT NOT NULL, ts TEXT, reviewer TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS users(username TEXT PRIMARY KEY, pw TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('viewer','analyst','admin')), created_at TEXT,
        failed INTEGER DEFAULT 0, locked_until REAL DEFAULT 0)""")
    c.execute("""CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY AUTOINCREMENT, event_id TEXT UNIQUE NOT NULL,
        received_at TEXT, transaction_id TEXT, customer_id TEXT, amount REAL, payment_method TEXT, transaction_time TEXT,
        customer_age_days REAL, transactions_last_hour REAL, failed_attempts REAL, location_change INTEGER, new_device INTEGER,
        risk_score REAL, alert INTEGER)""")
    c.execute("CREATE TABLE IF NOT EXISTS audit_logs(id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, action TEXT, detail TEXT, reviewer TEXT)")

def _c():
    if os.path.exists(DB):
        t = sqlite3.connect(DB)
        ver = t.execute("PRAGMA user_version").fetchone()[0]
        has = t.execute("SELECT name FROM sqlite_master WHERE name='cases'").fetchone()
        t.close()
        if has and ver < 2:
            os.replace(DB, DB.replace(".db", "_old_schema.db"))
    c = sqlite3.connect(DB, timeout=15)
    c.execute("PRAGMA journal_mode=WAL")
    c.execute("PRAGMA foreign_keys = ON")
    _create(c)
    c.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
    return c

def _log(c, action, detail, reviewer):
    c.execute("INSERT INTO audit_logs(ts,action,detail,reviewer) VALUES(?,?,?,?)", (_now(), action, detail, reviewer))

def open_cases_bulk(rows, reviewer="analyst"):
    """rows: iterable of (txn_id, cust, amount, score, reasons). One database transaction."""
    c = _c(); made = 0
    try:
        with c:
            for t, cu, a, s, r in rows:
                cur = c.execute("INSERT OR IGNORE INTO cases(transaction_id,customer_id,amount,risk_score,reasons,status,created_at,reviewer) VALUES(?,?,?,?,?,?,?,?)",
                                (t, cu, float(a), float(s), r, "Open", _now(), reviewer))
                if cur.rowcount:
                    made += 1
                    _log(c, "case_opened", t, reviewer)
    finally:
        c.close()
    return made

def open_case(txn_id, cust, amount, score, reasons, reviewer="analyst"):
    return bool(open_cases_bulk([(txn_id, cust, amount, score, reasons)], reviewer))

def cases():
    c = _c(); df = pd.read_sql("SELECT * FROM cases ORDER BY risk_score DESC", c); c.close(); return df

def _exists(c, case_id):
    return c.execute("SELECT 1 FROM cases WHERE case_id=?", (int(case_id),)).fetchone() is not None

def set_status(case_id, status, reviewer="analyst"):
    if status not in STATUSES:
        raise ValueError(f"Invalid status: {status}")
    c = _c()
    try:
        with c:
            if not _exists(c, case_id):
                raise ValueError(f"Case {case_id} does not exist")
            c.execute("UPDATE cases SET status=?, reviewer=? WHERE case_id=?", (status, reviewer, int(case_id)))
            _log(c, "status_changed", f"case {case_id} -> {status}", reviewer)
    finally:
        c.close()

def add_note(case_id, note, reviewer="analyst"):
    if not note or not note.strip():
        raise ValueError("Note is empty")
    c = _c()
    try:
        with c:
            if not _exists(c, case_id):
                raise ValueError(f"Case {case_id} does not exist")
            c.execute("INSERT INTO notes(case_id,note,ts,reviewer) VALUES(?,?,?,?)", (int(case_id), note.strip(), _now(), reviewer))
            _log(c, "note_added", f"case {case_id}", reviewer)
    finally:
        c.close()

def notes(case_id):
    c = _c(); df = pd.read_sql("SELECT ts, reviewer, note FROM notes WHERE case_id=? ORDER BY id DESC", c, params=(int(case_id),)); c.close(); return df

def audit_log():
    c = _c(); df = pd.read_sql("SELECT ts, reviewer, action, detail FROM audit_logs ORDER BY id DESC LIMIT 200", c); c.close(); return df

EVENT_COLS = ["event_id", "received_at", "transaction_id", "customer_id", "amount", "payment_method", "transaction_time",
              "customer_age_days", "transactions_last_hour", "failed_attempts", "location_change", "new_device",
              "risk_score", "alert"]

def insert_event(rec):
    """Idempotent insert. Returns False if event_id was already stored."""
    c = _c()
    try:
        with c:
            cur = c.execute(f"INSERT OR IGNORE INTO events({','.join(EVENT_COLS)}) VALUES({','.join('?' * len(EVENT_COLS))})",
                            [rec[k] for k in EVENT_COLS])
            if cur.rowcount and rec["alert"]:
                _log(c, "gateway_alert", rec["transaction_id"], "gateway")
            return bool(cur.rowcount)
    finally:
        c.close()

def events(limit=1000):
    c = _c(); df = pd.read_sql("SELECT * FROM events ORDER BY id DESC LIMIT ?", c, params=(int(limit),)); c.close(); return df