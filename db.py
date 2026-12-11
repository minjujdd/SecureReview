"""SQLite persistence for the v14 review platform (users, documents, decisions, approvals, ...).

One connection per call (WAL mode) so the request threads and the background analysis thread
never share a cursor. Uploaded PDFs are stored under data/uploads with random names; nothing in
that directory is served by the web app. Audit rows carry a SHA-256 hash chain so that edits made
through the database file can be *detected* by /api/reviewer/audit/verify; this is tamper
evidence for a prototype, not tamper-proof logging (whoever controls the file can rewrite the chain).
"""
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import threading
import time

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("SECUREREVIEW_DATA", BASE / "data"))
DB_PATH = Path(os.environ.get("SECUREREVIEW_DB", DATA / "securereview.db"))
UPLOADS = Path(os.environ.get("SECUREREVIEW_UPLOADS", DATA / "uploads"))
_audit_lock = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
  id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT UNIQUE NOT NULL, display_name TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('submitter','reviewer')), scopes TEXT NOT NULL DEFAULT '[]',
  pw_hash TEXT NOT NULL, created REAL NOT NULL, failed INTEGER NOT NULL DEFAULT 0, locked_until REAL NOT NULL DEFAULT 0,
  active INTEGER NOT NULL DEFAULT 1, demo INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS sessions (
  token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), csrf TEXT NOT NULL,
  created REAL NOT NULL, last_seen REAL NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS criteria (
  id TEXT PRIMARY KEY, review_type TEXT NOT NULL, version INTEGER NOT NULL, title TEXT NOT NULL,
  items TEXT NOT NULL, hash TEXT NOT NULL, created_by INTEGER, created REAL NOT NULL, active INTEGER NOT NULL,
  UNIQUE (review_type, version));
CREATE TABLE IF NOT EXISTS documents (
  id TEXT PRIMARY KEY, submitter_id INTEGER NOT NULL REFERENCES users(id), title TEXT NOT NULL,
  review_type TEXT NOT NULL, filename TEXT NOT NULL, stored_name TEXT NOT NULL, sha256 TEXT NOT NULL,
  size INTEGER NOT NULL, version INTEGER NOT NULL DEFAULT 1, submitted REAL NOT NULL, updated REAL NOT NULL,
  stage TEXT NOT NULL, risk TEXT, risk_label TEXT, candidate_count INTEGER, manipulation_count INTEGER,
  assigned_reviewer_id INTEGER REFERENCES users(id), analysis TEXT, analyzed REAL, analysis_error TEXT);
CREATE TABLE IF NOT EXISTS decisions (
  document_id TEXT NOT NULL REFERENCES documents(id), span_id TEXT NOT NULL, decision TEXT NOT NULL,
  reason TEXT NOT NULL DEFAULT '', acknowledged INTEGER NOT NULL DEFAULT 0, decided_by INTEGER NOT NULL,
  decided_at REAL NOT NULL, PRIMARY KEY (document_id, span_id));
CREATE TABLE IF NOT EXISTS approvals (
  id TEXT PRIMARY KEY, document_id TEXT NOT NULL REFERENCES documents(id), reviewer_id INTEGER NOT NULL,
  session_hash TEXT NOT NULL, document_sha TEXT NOT NULL, file_version INTEGER NOT NULL,
  scan_status TEXT NOT NULL, scan_complete INTEGER NOT NULL, decisions TEXT NOT NULL, decisions_hash TEXT NOT NULL,
  keep_reasons TEXT NOT NULL, criteria_id TEXT NOT NULL, criteria_version INTEGER NOT NULL, criteria_hash TEXT NOT NULL,
  text TEXT NOT NULL, text_hash TEXT NOT NULL, lines TEXT NOT NULL, input_hash TEXT NOT NULL,
  created REAL NOT NULL, expires REAL NOT NULL, state TEXT NOT NULL DEFAULT 'valid', invalid_reason TEXT);
CREATE TABLE IF NOT EXISTS ai_results (
  id TEXT PRIMARY KEY, document_id TEXT NOT NULL, approval_id TEXT NOT NULL, reviewer_id INTEGER NOT NULL,
  result TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT NOT NULL, reviewer_id INTEGER NOT NULL, revision INTEGER NOT NULL,
  opinion TEXT NOT NULL, followup TEXT NOT NULL, completed INTEGER NOT NULL,
  public_result TEXT NOT NULL, published INTEGER NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, document_id TEXT, kind TEXT NOT NULL,
  message TEXT NOT NULL, created REAL NOT NULL, read INTEGER NOT NULL DEFAULT 0, dedup TEXT NOT NULL UNIQUE);
CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT, document_id TEXT NOT NULL, actor_id INTEGER, event TEXT NOT NULL,
  detail TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS audit (
  id INTEGER PRIMARY KEY AUTOINCREMENT, time REAL NOT NULL, event TEXT NOT NULL, actor_id INTEGER, actor_role TEXT,
  detail TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS idx_docs_type ON documents(review_type);
CREATE INDEX IF NOT EXISTS idx_docs_submitter ON documents(submitter_id);
CREATE INDEX IF NOT EXISTS idx_events_doc ON events(document_id);
CREATE INDEX IF NOT EXISTS idx_notif_user ON notifications(user_id, read);
"""


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=30, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA busy_timeout=30000")
    return conn


@contextmanager
def tx():
    """A write transaction (BEGIN IMMEDIATE ... COMMIT); rolled back on any exception."""
    conn = connect()
    try:
        conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.execute("COMMIT")
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    finally:
        conn.close()


def one(sql, params=()):
    conn = connect()
    try:
        row = conn.execute(sql, params).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def all_rows(sql, params=()):
    conn = connect()
    try:
        return [dict(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def execute(sql, params=()):
    with tx() as conn:
        return conn.execute(sql, params).lastrowid


def init():
    DATA.mkdir(parents=True, exist_ok=True)
    UPLOADS.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.executescript(SCHEMA)
        # v14.0 databases still have reviews.ai_comment (removed in v14.1); old rows are kept, new rows store ''.
        global REVIEWS_LEGACY_AI_COMMENT
        REVIEWS_LEGACY_AI_COMMENT = any(r[1] == "ai_comment" for r in conn.execute("PRAGMA table_info(reviews)"))
    finally:
        conn.close()


REVIEWS_LEGACY_AI_COMMENT = False


def sha(value):
    if isinstance(value, str):
        value = value.encode()
    return hashlib.sha256(value).hexdigest()


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


# ---------------------------------------------------------------- audit (security log)
SENSITIVE = {"password", "token", "session", "csrf", "text", "pw_hash"}


def audit(event, actor=None, conn=None, **detail):
    """Append a security audit row. Never pass passwords, tokens or document text."""
    detail = {k: v for k, v in detail.items() if k not in SENSITIVE}
    actor_id = actor["id"] if actor else None
    role = actor["role"] if actor else None
    now = time.time()
    body = dumps(detail)

    def write(c):
        prev = c.execute("SELECT hash FROM audit ORDER BY id DESC LIMIT 1").fetchone()
        prev_hash = prev["hash"] if prev else "0" * 64
        digest = sha(dumps([prev_hash, round(now, 6), event, actor_id, role, body]))
        c.execute("INSERT INTO audit(time,event,actor_id,actor_role,detail,prev_hash,hash) VALUES (?,?,?,?,?,?,?)",
                  (round(now, 6), event, actor_id, role, body, prev_hash, digest))

    with _audit_lock:
        if conn is not None:
            write(conn)
        else:
            with tx() as c:
                write(c)


def verify_audit():
    rows = all_rows("SELECT * FROM audit ORDER BY id")
    prev = "0" * 64
    for row in rows:
        expected = sha(dumps([prev, row["time"], row["event"], row["actor_id"], row["actor_role"], row["detail"]]))
        if row["prev_hash"] != prev or row["hash"] != expected:
            return {"ok": False, "rows": len(rows), "broken_at": row["id"]}
        prev = row["hash"]
    return {"ok": True, "rows": len(rows), "broken_at": None}


# ---------------------------------------------------------------- document history and notifications
def event(conn, document_id, actor_id, name, **detail):
    conn.execute("INSERT INTO events(document_id,actor_id,event,detail,created) VALUES (?,?,?,?,?)",
                 (document_id, actor_id, name, dumps(detail), time.time()))


def notify(conn, review_type, document_id, kind, message, dedup):
    """One in-app notification per reviewer whose scope covers the document type (deduplicated)."""
    reviewers = conn.execute("SELECT id, scopes FROM users WHERE role='reviewer' AND active=1").fetchall()
    for r in reviewers:
        if review_type in json.loads(r["scopes"]):
            conn.execute("INSERT OR IGNORE INTO notifications(user_id,document_id,kind,message,created,dedup) "
                         "VALUES (?,?,?,?,?,?)", (r["id"], document_id, kind, message, time.time(), f"{r['id']}:{dedup}"))
