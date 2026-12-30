"""Password and session helpers for the local MedFlow demo."""
import hashlib
import hmac
import os
import secrets
import time

ROLES = ('admin', 'receptionist', 'clinician', 'billing', 'inventory')
ROLE_PAGES = {
    'admin': ('*',),
    'receptionist': ('patients','doctors','appointments','rooms','beds','stays','queue','transport','calendar','scheduling','notifications'),
    'clinician': ('patients','doctors','appointments','departments','doctor_schedules','rooms','beds','stays','queue','calendar','scheduling','medications','prescriptions'),
    'billing': ('patients','appointments','bills','payments','claims','expenses','departments','reports'),
    'inventory': ('inventory','stock_usage','notifications','forecasts','medications','prescriptions'),
}
ROLE_DATA = {
    'admin': '*',
    'receptionist': {'patients','doctors','appointments','rooms','beds','stays','queue','transport','doctor_schedules','departments'},
    'clinician': {'patients','appointments','doctors','rooms','beds','stays','queue','departments','doctor_schedules','medications','prescriptions'},
    'billing': {'patients','appointments','bills','payments','claims','expenses','departments'},
    'inventory': {'inventory','stock_usage','medications','prescriptions'},
}
SESSION_SECONDS = 12 * 60 * 60


def initialize(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        username TEXT NOT NULL UNIQUE COLLATE NOCASE,
        full_name TEXT NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('admin','receptionist','clinician','billing','inventory')),
        active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
        created_at INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS auth_sessions (
        token_hash TEXT PRIMARY KEY,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        expires_at INTEGER NOT NULL
    );
    CREATE TABLE IF NOT EXISTS activity_log (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        actor_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
        actor_name TEXT NOT NULL,
        actor_role TEXT NOT NULL,
        action TEXT NOT NULL,
        entity TEXT NOT NULL,
        entity_id INTEGER,
        occurred_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
    );
    CREATE INDEX IF NOT EXISTS idx_auth_sessions_expiry ON auth_sessions(expires_at);
    CREATE INDEX IF NOT EXISTS idx_activity_log_order ON activity_log(id DESC);
    """)
    username = os.environ.get('MEDFLOW_ADMIN_USERNAME', '').strip()
    password = os.environ.get('MEDFLOW_ADMIN_PASSWORD', '')
    if not username and not password:
        return
    if not username or not password:
        return
    if not 3 <= len(username) <= 80 or any(c.isspace() for c in username) or not 12 <= len(password) <= 256:
        return
    if db.execute('SELECT 1 FROM users WHERE username=?', (username,)).fetchone():
        return
    create_user(db, username, 'MedFlow Administrator', password, 'admin')


def hash_password(password):
    salt = secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode('utf-8'), salt=salt, n=2**14, r=8, p=1, dklen=32)
    return 'scrypt$' + salt.hex() + '$' + digest.hex()


def verify_password(password, encoded):
    try:
        scheme, salt_hex, digest_hex = encoded.split('$')
        if scheme != 'scrypt':
            return False
        digest = hashlib.scrypt(password.encode('utf-8'), salt=bytes.fromhex(salt_hex),
                                n=2**14, r=8, p=1, dklen=len(bytes.fromhex(digest_hex)))
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, TypeError):
        return False


def create_user(db, username, full_name, password, role):
    if not all(isinstance(value, str) for value in (username, full_name, password, role)):
        raise ValueError('Enter text for the username, name, password, and role.')
    username = username.strip()
    full_name = full_name.strip()
    if not 3 <= len(username) <= 80 or any(c.isspace() for c in username):
        raise ValueError('Username must be 3 to 80 characters with no spaces.')
    if not 2 <= len(full_name) <= 100:
        raise ValueError('Enter a name between 2 and 100 characters.')
    if len(password) < 12 or len(password) > 256:
        raise ValueError('Password must be between 12 and 256 characters.')
    if role not in ROLES:
        raise ValueError('Choose a valid role.')
    db.execute('INSERT INTO users (username,full_name,password_hash,role,active,created_at) VALUES (?,?,?,?,1,?)',
               (username,full_name,hash_password(password),role,int(time.time())))


def issue_session(db, user_id):
    db.execute('DELETE FROM auth_sessions WHERE expires_at<?', (int(time.time()),))
    token = secrets.token_urlsafe(32)
    expires = int(time.time()) + SESSION_SECONDS
    db.execute('INSERT INTO auth_sessions (token_hash,user_id,expires_at) VALUES (?,?,?)',
               (hashlib.sha256(token.encode()).hexdigest(),user_id,expires))
    return token, expires


def find_session(db, token):
    if not token:
        return None
    digest = hashlib.sha256(token.encode()).hexdigest()
    row = db.execute('''SELECT u.id,u.username,u.full_name,u.role,u.active,s.expires_at
                        FROM auth_sessions s JOIN users u ON u.id=s.user_id
                        WHERE s.token_hash=?''', (digest,)).fetchone()
    if not row or not row['active'] or row['expires_at'] < int(time.time()):
        if row:
            db.execute('DELETE FROM auth_sessions WHERE token_hash=?', (digest,))
        return None
    return dict(row)


def revoke_session(db, token):
    if token:
        db.execute('DELETE FROM auth_sessions WHERE token_hash=?',
                   (hashlib.sha256(token.encode()).hexdigest(),))


def update_password(db, user_id, current_token, password):
    db.execute('UPDATE users SET password_hash=? WHERE id=?', (hash_password(password), user_id))
    digest = hashlib.sha256(current_token.encode()).hexdigest() if current_token else ''
    db.execute('DELETE FROM auth_sessions WHERE user_id=? AND token_hash<>?', (user_id, digest))


def can_access(role, resource):
    allowed = ROLE_DATA.get(role, set())
    return allowed == '*' or resource in allowed


def can_open(role, page):
    allowed = ROLE_PAGES.get(role, ())
    return '*' in allowed or page in allowed
