"""Server-side approval records and an append-only audit log.

An approval binds, on the server:
  session  x  document SHA-256  x  reviewer decisions  x  official-criteria hash  x  approved text.
The AI endpoint accepts only an approval id; it never accepts text or decisions from the client.
Only the newest approval per (session, document) is valid. Records expire after TTL seconds.
The audit log stores hashes and counts, not document text.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import threading
import time

TTL = 2 * 60 * 60
_lock = threading.Lock()
_records = {}
_latest = {}
LOG = Path(os.environ.get("SECUREREVIEW_AUDIT", Path(__file__).resolve().parent / "data" / "audit.jsonl"))


def sha(value):
    if isinstance(value, str):
        value = value.encode()
    return hashlib.sha256(value).hexdigest()


def audit(event, **fields):
    entry = {"time": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "event": event, **fields}
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with _lock, LOG.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass  # Logging failure must not turn a rejection into an approval.


def create(session, document, decisions, criteria, approved):
    record = {
        "id": secrets.token_urlsafe(16), "session": session, "document": document,
        "decisions": decisions, "decisions_hash": sha(json.dumps(decisions, sort_keys=True)),
        "criteria_id": criteria["id"], "criteria_hash": criteria["hash"],
        "text": approved["text"], "text_hash": sha(approved["text"]), "lines": approved["lines"],
        "created": time.time(),
    }
    with _lock:
        previous = _latest.get((session, document))
        if previous in _records:
            _records[previous]["superseded"] = True
        _records[record["id"]] = record
        _latest[(session, document)] = record["id"]
    audit("approval_created", approval=record["id"][:8], document=document, decisions_hash=record["decisions_hash"],
          kept=sum(v == "keep" for v in decisions.values()), excluded=sum(v == "exclude" for v in decisions.values()),
          criteria_hash=criteria["hash"], text_hash=record["text_hash"])
    return record


def lookup(approval_id, session):
    """Return (record, error). error is (status, message) when the approval is not usable."""
    with _lock:
        record = _records.get(approval_id) if isinstance(approval_id, str) else None
    if not record:
        return None, (404, "승인 기록이 없습니다. 검토 결과를 다시 생성하세요.")
    if record["session"] != session:
        return None, (403, "다른 세션의 승인 기록은 사용할 수 없습니다.")
    if record.get("superseded"):
        return None, (409, "더 최근의 검토 결정이 있어 이 승인은 무효입니다.")
    if time.time() - record["created"] > TTL:
        return None, (409, "승인 유효 시간이 지났습니다. 다시 검토하세요.")
    return record, None
