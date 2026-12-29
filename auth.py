import hashlib, hmac, os, time
import pandas as pd
import store

ROLES = ["viewer", "analyst", "admin"]
MAX_FAILS, LOCK_SECONDS, ITER = 5, 300, 200_000

def _hash(pw, salt):
    return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt, ITER).hex()

def has_users():
    c = store._c()
    try:
        return c.execute("SELECT 1 FROM users LIMIT 1").fetchone() is not None
    finally:
        c.close()

def create_user(username, password, role, actor="system"):
    username = (username or "").strip()
    if not username or len(username) > 40 or not username.replace("_", "").replace(".", "").isalnum():
        raise ValueError("Username must be 1-40 letters, digits, '.' or '_'.")
    if role not in ROLES:
        raise ValueError(f"Role must be one of {ROLES}")
    if len(password or "") < 8:
        raise ValueError("Password must be at least 8 characters.")
    salt = os.urandom(16)
    stored = salt.hex() + "$" + _hash(password, salt)
    c = store._c()
    try:
        with c:
            if c.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
                raise ValueError("That username already exists.")
            c.execute("INSERT INTO users(username,pw,role,created_at) VALUES(?,?,?,?)", (username, stored, role, store._now()))
            store._log(c, "user_created", f"{username} ({role})", actor)
    finally:
        c.close()

def authenticate(username, password):
    """Returns (user_dict or None, message)."""
    c = store._c()
    try:
        row = c.execute("SELECT username,pw,role,failed,locked_until FROM users WHERE username=?", ((username or "").strip(),)).fetchone()
        if row is None:
            _hash(password or "", b"0" * 16)
            return None, "Invalid username or password."
        user, stored, role, failed, locked = row
        if locked and locked > time.time():
            return None, f"Account locked. Try again in {int(locked - time.time())} seconds."
        salt_hex, h = stored.split("$")
        ok = hmac.compare_digest(_hash(password or "", bytes.fromhex(salt_hex)), h)
        with c:
            if ok:
                c.execute("UPDATE users SET failed=0, locked_until=0 WHERE username=?", (user,))
                store._log(c, "login_ok", user, user)
                return {"username": user, "role": role}, "ok"
            failed += 1
            lock = time.time() + LOCK_SECONDS if failed >= MAX_FAILS else 0
            c.execute("UPDATE users SET failed=?, locked_until=? WHERE username=?", (0 if lock else failed, lock, user))
            store._log(c, "login_failed", user, user)
        return None, "Invalid username or password."
    finally:
        c.close()

def list_users():
    c = store._c(); df = pd.read_sql("SELECT username, role, created_at FROM users ORDER BY created_at", c); c.close(); return df

def can_write_cases(role):
    return role in ("analyst", "admin")

def is_admin(role):
    return role == "admin"