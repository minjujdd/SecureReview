"""Authentication, sessions, CSRF and role checks for the v14 platform.

- Passwords: argon2id via argon2-cffi (never stored in plain text, never logged).
- Sessions: random 32-byte token in an HttpOnly, SameSite=Strict cookie; the server stores only
  its SHA-256. Idle timeout and absolute lifetime are enforced on every request; logout deletes it.
- CSRF: every state-changing request (except login/signup, which also require a JSON body) must send
  the per-session token in the X-CSRF-Token header. SameSite=Strict is a second layer.
- Roles: 'submitter' (self sign-up) and 'reviewer' (created only by manage.py on the server).
  Role and object checks run in the API handlers, not in the page.
"""
import json
import re
import secrets
import time

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import Cookie, Header, HTTPException, Request

import db

COOKIE = "sr_session"
IDLE_SECONDS = 30 * 60
ABSOLUTE_SECONDS = 8 * 60 * 60
MAX_FAILURES = 5
LOCK_SECONDS = 5 * 60
REVIEW_TYPES = ("resume", "paper", "contest")
_hasher = PasswordHasher()
_DUMMY = _hasher.hash("dummy-password-for-timing")
USERNAME = re.compile(r"^[a-z0-9_.-]{4,32}$")


def hash_password(password):
    return _hasher.hash(password)


def check_password_policy(password):
    if not isinstance(password, str) or not 10 <= len(password) <= 128:
        raise HTTPException(422, "비밀번호는 10~128자로 입력하세요.")
    if password.isdigit() or password.isalpha():
        raise HTTPException(422, "비밀번호에 문자와 숫자·기호를 함께 사용하세요.")


def create_user(username, password, display_name, role, scopes=(), demo=False):
    """Used by sign-up (role forced to submitter) and by manage.py (reviewers)."""
    if role not in ("submitter", "reviewer"):
        raise ValueError("unknown role")
    username = (username or "").strip().lower()
    if not USERNAME.match(username):
        raise HTTPException(422, "아이디는 영문 소문자·숫자·_.- 4~32자로 입력하세요.")
    check_password_policy(password)
    display_name = (display_name or "").strip()
    if not 1 <= len(display_name) <= 30:
        raise HTTPException(422, "이름은 1~30자로 입력하세요.")
    scopes = [s for s in scopes if s in REVIEW_TYPES] if role == "reviewer" else []
    with db.tx() as conn:
        if conn.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone():
            raise HTTPException(409, "이미 사용 중인 아이디입니다.")
        uid = conn.execute("INSERT INTO users(username,display_name,role,scopes,pw_hash,created,demo) VALUES (?,?,?,?,?,?,?)",
                           (username, display_name, role, json.dumps(scopes), hash_password(password), time.time(),
                            int(demo))).lastrowid
        db.audit("user_created", {"id": uid, "role": role}, conn, username=username, role=role, scopes=scopes)
    return uid


def login(username, password):
    """Return (user, token, csrf). Locks the account for LOCK_SECONDS after MAX_FAILURES failures."""
    username = (username or "").strip().lower()
    user = db.one("SELECT * FROM users WHERE username=?", (username,))
    now = time.time()
    if not user or not user["active"]:
        try:
            _hasher.verify(_DUMMY, password or "x")
        except VerificationError:
            pass
        db.audit("login_failure", None, username=username[:32], reason="unknown_user")
        raise HTTPException(401, "아이디 또는 비밀번호가 올바르지 않습니다.")
    if user["locked_until"] > now:
        db.audit("login_failure", user, reason="locked")
        raise HTTPException(429, "로그인 실패가 반복되어 잠시 잠겼습니다. 5분 후 다시 시도하세요.")
    try:
        _hasher.verify(user["pw_hash"], password or "")
    except (VerificationError, InvalidHashError):
        failed = user["failed"] + 1
        locked = now + LOCK_SECONDS if failed >= MAX_FAILURES else 0
        db.execute("UPDATE users SET failed=?, locked_until=? WHERE id=?", (0 if locked else failed, locked, user["id"]))
        db.audit("login_failure", user, reason="bad_password", locked=bool(locked))
        raise HTTPException(401, "아이디 또는 비밀번호가 올바르지 않습니다.")
    token, csrf = secrets.token_urlsafe(32), secrets.token_urlsafe(24)
    with db.tx() as conn:
        if _hasher.check_needs_rehash(user["pw_hash"]):
            conn.execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_password(password), user["id"]))
        conn.execute("UPDATE users SET failed=0, locked_until=0 WHERE id=?", (user["id"],))
        conn.execute("DELETE FROM sessions WHERE expires<? OR last_seen<?", (now, now - IDLE_SECONDS))
        conn.execute("INSERT INTO sessions(token_hash,user_id,csrf,created,last_seen,expires) VALUES (?,?,?,?,?,?)",
                     (db.sha(token), user["id"], csrf, now, now, now + ABSOLUTE_SECONDS))
        db.audit("login_success", user, conn)
    return user, token, csrf


def logout(token):
    if token:
        row = db.one("SELECT user_id FROM sessions WHERE token_hash=?", (db.sha(token),))
        db.execute("DELETE FROM sessions WHERE token_hash=?", (db.sha(token),))
        if row:
            db.audit("logout", db.one("SELECT id, role FROM users WHERE id=?", (row["user_id"],)))


def set_cookie(response, token):
    # Secure is not set because the prototype is served on http://127.0.0.1; set it behind HTTPS.
    response.set_cookie(COOKIE, token, httponly=True, samesite="strict", max_age=ABSOLUTE_SECONDS, path="/")


def session_user(token):
    """Return (user, session) for a valid, unexpired session, else (None, None)."""
    if not token or not 20 <= len(token) <= 100:
        return None, None
    th = db.sha(token)
    row = db.one("SELECT s.*, u.username, u.display_name, u.role, u.scopes, u.active FROM sessions s "
                 "JOIN users u ON u.id=s.user_id WHERE s.token_hash=?", (th,))
    now = time.time()
    if not row:
        return None, None
    if not row["active"] or row["expires"] < now or row["last_seen"] < now - IDLE_SECONDS:
        db.execute("DELETE FROM sessions WHERE token_hash=?", (th,))
        return None, None
    db.execute("UPDATE sessions SET last_seen=? WHERE token_hash=?", (now, th))
    user = {"id": row["user_id"], "username": row["username"], "display_name": row["display_name"],
            "role": row["role"], "scopes": json.loads(row["scopes"]), "session_hash": th, "csrf": row["csrf"]}
    return user, row


# ---------------------------------------------------------------- FastAPI dependencies
def current_user(request: Request, sr_session: str | None = Cookie(None), x_csrf_token: str | None = Header(None)):
    user, _ = session_user(sr_session)
    if not user:
        raise HTTPException(401, "로그인이 필요하거나 세션이 만료됐습니다.")
    if request.method not in ("GET", "HEAD", "OPTIONS"):
        if not x_csrf_token or not secrets.compare_digest(x_csrf_token, user["csrf"]):
            db.audit("csrf_rejected", user, path=request.url.path)
            raise HTTPException(403, "요청 확인 토큰(CSRF)이 없거나 올바르지 않습니다.")
    return user


def require_role(user, role, request: Request | None = None):
    if user["role"] != role:
        path = request.url.path if request else ""
        event = ("criteria_change_denied" if "criteria" in path and request.method != "GET" else
                 "approval_denied" if path.endswith("/approve") else
                 "ai_review_denied" if path.endswith("/ai-review") else
                 "audit_access_denied" if "/audit" in path else "access_denied")
        db.audit(event, user, path=path, method=request.method if request else "", required=role)
        raise HTTPException(403, "이 기능을 사용할 권한이 없습니다.")
    return user


def reviewer(request: Request, sr_session: str | None = Cookie(None), x_csrf_token: str | None = Header(None)):
    return require_role(current_user(request, sr_session, x_csrf_token), "reviewer", request)


def submitter(request: Request, sr_session: str | None = Cookie(None), x_csrf_token: str | None = Header(None)):
    return require_role(current_user(request, sr_session, x_csrf_token), "submitter", request)
