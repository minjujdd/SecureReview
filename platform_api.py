"""SecureReview v14 review platform API (submitters and reviewers).

Every handler checks authentication, role and object ownership/scope on the server. The page
only reflects what these endpoints allow. The v13 security core is reused unchanged:
review_engine (via the isolated worker in scanner.py), approval checks and ai_review.
"""
import html
import json
from pathlib import Path
import queue
import re
import secrets
import threading
import time

from fastapi import APIRouter, Body, Depends, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import JSONResponse, Response

import auth
import criteria as criteria_store
import db
from ai_review import assess_v14
from scanner import run_raw

router = APIRouter(prefix="/api")
APPROVAL_TTL = 2 * 60 * 60
MAX_ITEMS = 8
TYPE_LABEL = {"resume": "입사지원서(이력서)", "paper": "연구 제출물(논문)", "contest": "공모전 제안서"}
STAGE_LABEL = {"queued": "검사 대기", "analyzing": "검사 중", "analysis_failed": "검사 실패", "awaiting_review": "검토 대기",
               "in_review": "검토 중", "approved": "승인 완료", "ai_done": "AI 심사 완료", "final_done": "최종 검토 완료",
               "published": "결과 공개"}
RISK_LABEL = {"clear": "이상 미탐지", "review": "사용자 검토 필요", "manipulation": "심사 조작 의심",
              "structural": "구조적 위험 또는 검사 미완료"}
RISK_ORDER = {"manipulation": 0, "structural": 1, "review": 2, "clear": 3, None: 4}
ACTIVE_STAGES = ("awaiting_review", "in_review", "analysis_failed")
STORED = re.compile(r"^[A-Za-z0-9_-]{20,64}\.pdf$")

TEMPLATES = {
    "resume": {"title": "입사지원서(이력서) 심사", "items": criteria_store.TEMPLATES["resume"]["items"]},
    "paper": {"title": "연구 제출물(논문) 심사", "items": [
        {"name": "연구 목적", "description": "논문이 해결하려는 문제와 목적", "cues": ["목적", "문제", "목표", "필요", "다룬다", "조사"]},
        {"name": "연구 방법", "description": "제안 방법, 실험 설계, 데이터", "cues": ["방법", "제안", "설계", "데이터", "실험", "모델"]},
        {"name": "연구 결과", "description": "측정한 결과와 수치", "cues": ["결과", "정확도", "%", "향상", "감소", "측정", "비교"]},
        {"name": "연구의 기여", "description": "기존 연구 대비 새로 기여한 점", "cues": ["기여", "제안", "새로운", "처음", "개선", "결합"]},
        {"name": "연구의 한계", "description": "저자가 밝힌 한계와 향후 과제", "cues": ["한계", "향후", "추후", "제한", "다만"]}]},
    "contest": {"title": "공모전 제안서 심사", "items": [
        {"name": "문제 정의", "description": "제안서가 해결하려는 문제와 대상", "cues": ["문제", "불편", "현황", "필요", "대상"]},
        {"name": "해결 방법", "description": "제안하는 서비스·기술·운영 방식", "cues": ["방법", "서비스", "기능", "제안", "구현", "앱"]},
        {"name": "실현 가능성", "description": "일정·예산·자원·검증 계획", "cues": ["일정", "예산", "개월", "시범", "검증", "인력", "비용"]},
        {"name": "기대 효과", "description": "제안이 가져올 변화와 측정 지표", "cues": ["효과", "기대", "감소", "향상", "절감", "%"]},
        {"name": "차별성", "description": "기존 방법과 다른 점", "cues": ["기존", "차별", "다른", "새로운", "달리"]}]},
}


# ================================================================ setup
def init_platform():
    db.init()
    with db.tx() as conn:
        for review_type, template in TEMPLATES.items():
            if not conn.execute("SELECT 1 FROM criteria WHERE review_type=?", (review_type,)).fetchone():
                items = criteria_store.clean_items(template["items"], MAX_ITEMS)
                conn.execute("INSERT INTO criteria(id,review_type,version,title,items,hash,created_by,created,active) "
                             "VALUES (?,?,?,?,?,?,?,?,1)", (secrets.token_urlsafe(12), review_type, 1, template["title"],
                                                           db.dumps(items), criteria_hash(review_type, items), None, time.time()))
    analysis_queue.recover()


def criteria_hash(review_type, items):
    return db.sha(criteria_store.canonical(review_type, items))


def active_criteria(review_type, conn=None):
    sql = "SELECT * FROM criteria WHERE review_type=? AND active=1"
    row = conn.execute(sql, (review_type,)).fetchone() if conn else db.one(sql, (review_type,))
    if not row:
        return None
    row = dict(row)
    row["items"] = json.loads(row["items"])
    return row


def public_criteria(row):
    return {"id": row["id"], "type": row["review_type"], "type_label": TYPE_LABEL[row["review_type"]], "version": row["version"],
            "title": row["title"], "items": row["items"], "hash": row["hash"], "created": row["created"]}


# ================================================================ file storage
def read_pdf_upload(file: UploadFile):
    raw = file.file.read(10_000_001)
    if len(raw) > 10_000_000:
        raise HTTPException(413, "10MB 이하의 PDF를 선택하세요.")
    if not raw.startswith(b"%PDF-"):
        raise HTTPException(415, "PDF 파일만 제출할 수 있습니다.")
    name = Path(file.filename or "document.pdf").name[-120:]
    return raw, name


def store_file(raw):
    stored = secrets.token_urlsafe(24) + ".pdf"
    db.UPLOADS.mkdir(parents=True, exist_ok=True)
    (db.UPLOADS / stored).write_bytes(raw)
    return stored


def load_file(doc):
    """Read the stored PDF and confirm it is the bytes the record describes."""
    if not STORED.match(doc["stored_name"]):
        raise HTTPException(500, "저장 경로가 올바르지 않습니다.")
    path = (db.UPLOADS / doc["stored_name"]).resolve()
    if path.parent != db.UPLOADS.resolve() or not path.is_file():
        raise HTTPException(409, "저장된 문서를 찾을 수 없습니다.")
    raw = path.read_bytes()
    return raw, db.sha(raw)


# ================================================================ background security scan
class AnalysisQueue:
    def __init__(self):
        self.jobs = queue.Queue()
        self.thread = None
        self.lock = threading.Lock()

    def ensure(self):
        with self.lock:
            if self.thread is None or not self.thread.is_alive():
                self.thread = threading.Thread(target=self.loop, name="sr-analysis", daemon=True)
                self.thread.start()

    def put(self, document_id):
        self.ensure()
        self.jobs.put(document_id)

    def recover(self):
        """After a restart, documents left in queued/analyzing are scanned again."""
        for row in db.all_rows("SELECT id FROM documents WHERE stage IN ('queued','analyzing') ORDER BY submitted"):
            self.put(row["id"])

    def loop(self):
        while True:
            document_id = self.jobs.get()
            try:
                analyze_document(document_id)
            except Exception as error:  # keep the worker thread alive; the stage shows the failure
                db.execute("UPDATE documents SET stage='analysis_failed', risk='structural', risk_label=?, analysis_error=? "
                           "WHERE id=? AND stage IN ('queued','analyzing')",
                           (RISK_LABEL["structural"], f"내부 오류: {type(error).__name__}", document_id))
            finally:
                self.jobs.task_done()


analysis_queue = AnalysisQueue()


def analyze_document(document_id):
    doc = db.one("SELECT * FROM documents WHERE id=?", (document_id,))
    if not doc or doc["stage"] not in ("queued", "analyzing"):
        return
    db.execute("UPDATE documents SET stage='analyzing' WHERE id=?", (document_id,))
    raw, digest = load_file(doc)
    if digest != doc["sha256"]:
        raise HTTPException(409, "저장된 문서가 기록과 다릅니다.")
    try:
        result = run_raw("analyze", raw, wait=True)
        error = None
    except HTTPException as exc:
        result, error = None, str(exc.detail)
    now = time.time()
    with db.tx() as conn:
        current = conn.execute("SELECT sha256, review_type, title FROM documents WHERE id=?", (document_id,)).fetchone()
        if not current or current["sha256"] != digest:
            return  # replaced while scanning; the new version is queued separately
        rtype, title = current["review_type"], current["title"]
        if error:
            conn.execute("UPDATE documents SET stage='analysis_failed', risk='structural', risk_label=?, analysis_error=?, "
                         "analyzed=?, updated=? WHERE id=?", (RISK_LABEL["structural"], error[:300], now, now, document_id))
            db.event(conn, document_id, None, "security_scan_failed", error=error[:200])
            db.notify(conn, rtype, document_id, "analysis_failed", f"[검사 실패] {title} · {error[:80]}", f"fail:{document_id}:{digest}")
            return
        spans = [s for p in result["pages"] for s in p["spans"]]
        summary = result["summary"]
        conn.execute("UPDATE documents SET stage='awaiting_review', risk=?, risk_label=?, candidate_count=?, manipulation_count=?, "
                     "analysis=?, analyzed=?, analysis_error=NULL, updated=? WHERE id=?",
                     (summary["status"], summary["label"], len(spans), summary["counts"]["manipulation"],
                      json.dumps(result, ensure_ascii=False), now, now, document_id))
        db.event(conn, document_id, None, "security_scan_completed", status=summary["label"], candidates=len(spans),
                 structure_blocked=result["structure"]["blocked"], incomplete_pages=summary["incomplete_pages"])
        kind = {"manipulation": "manipulation", "structural": "structural", "review": "review_needed"}.get(summary["status"])
        if kind:
            text = {"manipulation": "심사 조작 의심 문구 발견", "structural": "PDF 구조 위험 또는 검사 미완료",
                    "review_needed": "사용자 검토 필요 항목 발견"}[kind]
            db.notify(conn, rtype, document_id, kind, f"[{text}] {title} · 후보 {len(spans)}개", f"risk:{document_id}:{digest}")


# ================================================================ access helpers
def submitter_doc(document_id, user):
    doc = db.one("SELECT * FROM documents WHERE id=?", (document_id,))
    if not doc or doc["submitter_id"] != user["id"]:
        db.audit("object_access_denied", user, document=str(document_id)[:40], reason="not_owner")
        raise HTTPException(404, "문서를 찾을 수 없습니다.")
    return doc


def reviewer_doc(document_id, user, act=False):
    """Scope check for reviewers; act=True also requires (or takes) the assignment."""
    doc = db.one("SELECT * FROM documents WHERE id=?", (document_id,))
    if not doc:
        raise HTTPException(404, "문서를 찾을 수 없습니다.")
    if doc["review_type"] not in user["scopes"]:
        db.audit("object_access_denied", user, document=document_id, reason="out_of_scope", review_type=doc["review_type"])
        raise HTTPException(403, "담당 범위 밖의 문서입니다.")
    if act:
        if doc["assigned_reviewer_id"] is None:
            with db.tx() as conn:
                updated = conn.execute("UPDATE documents SET assigned_reviewer_id=? WHERE id=? AND assigned_reviewer_id IS NULL",
                                       (user["id"], document_id)).rowcount
                if updated:
                    db.event(conn, document_id, user["id"], "assigned", reviewer=user["display_name"], how="self")
            doc = db.one("SELECT * FROM documents WHERE id=?", (document_id,))
        if doc["assigned_reviewer_id"] != user["id"]:
            db.audit("object_access_denied", user, document=document_id, reason="assigned_to_other")
            raise HTTPException(403, "다른 담당자에게 배정된 문서입니다.")
    return doc


def pick_reviewer(conn, review_type):
    rows = conn.execute("SELECT u.id, u.scopes, (SELECT COUNT(*) FROM documents d WHERE d.assigned_reviewer_id=u.id "
                        "AND d.stage NOT IN ('final_done','published')) AS load FROM users u "
                        "WHERE u.role='reviewer' AND u.active=1 ORDER BY load, u.id").fetchall()
    for r in rows:
        if review_type in json.loads(r["scopes"]):
            return r["id"]
    return None


def names(ids):
    ids = [i for i in set(ids) if i is not None]
    if not ids:
        return {}
    rows = db.all_rows(f"SELECT id, display_name FROM users WHERE id IN ({','.join('?' * len(ids))})", ids)
    return {r["id"]: r["display_name"] for r in rows}


def invalidate_approvals(conn, document_id, reason, actor=None):
    rows = conn.execute("SELECT id FROM approvals WHERE document_id=? AND state='valid'", (document_id,)).fetchall()
    for r in rows:
        conn.execute("UPDATE approvals SET state='invalidated', invalid_reason=? WHERE id=?", (reason, r["id"]))
        db.event(conn, document_id, actor["id"] if actor else None, "approval_invalidated", approval=r["id"][:8], reason=reason)
        db.audit("approval_invalidated", actor, conn, document=document_id, approval=r["id"][:8], reason=reason)
    return len(rows)


# ================================================================ auth endpoints
def _json_only(request: Request):
    # Login/sign-up have no CSRF token yet: a JSON body cannot be sent cross-site without a CORS preflight.
    if not request.headers.get("content-type", "").startswith("application/json"):
        raise HTTPException(415, "JSON 요청만 허용됩니다.")


@router.post("/auth/signup")
def signup(request: Request, payload: dict = Body(...)):
    _json_only(request)
    # The role is fixed on the server: sign-up can only ever create a submitter.
    uid = auth.create_user(payload.get("username"), payload.get("password"), payload.get("display_name"), "submitter")
    return {"id": uid, "role": "submitter"}


@router.post("/auth/login")
def login(request: Request, payload: dict = Body(...)):
    _json_only(request)
    user, token, csrf = auth.login(payload.get("username"), payload.get("password"))
    response = JSONResponse({"role": user["role"], "display_name": user["display_name"], "csrf": csrf})
    auth.set_cookie(response, token)
    return response


@router.post("/auth/logout")
def logout(request: Request, user=Depends(auth.current_user)):
    auth.logout(request.cookies.get(auth.COOKIE))
    response = JSONResponse({"ok": True})
    response.delete_cookie(auth.COOKIE, path="/")
    return response


@router.get("/me")
def me(user=Depends(auth.current_user)):
    unread = 0
    if user["role"] == "reviewer":
        unread = len(_notifications(user, unread_only=True))
    return {"id": user["id"], "username": user["username"], "display_name": user["display_name"], "role": user["role"],
            "scopes": user["scopes"], "scope_labels": [TYPE_LABEL[s] for s in user["scopes"]], "csrf": user["csrf"],
            "unread": unread, "types": TYPE_LABEL}


# ================================================================ submitter
SUBMITTER_STAGE = {"queued": "보안 검사 중", "analyzing": "보안 검사 중", "analysis_failed": "심사 진행 중",
                   "awaiting_review": "심사 진행 중", "in_review": "심사 진행 중", "approved": "심사 진행 중",
                   "ai_done": "심사 진행 중", "final_done": "심사 진행 중", "published": "결과 공개"}


def _latest_review(document_id):
    return db.one("SELECT * FROM reviews WHERE document_id=? ORDER BY revision DESC LIMIT 1", (document_id,))


def _submitter_view(doc):
    review = _latest_review(doc["id"])
    published = review if review and review["published"] else None
    status = "결과 공개" if published else SUBMITTER_STAGE[doc["stage"]]
    return {"id": doc["id"], "title": doc["title"], "review_type": doc["review_type"], "type_label": TYPE_LABEL[doc["review_type"]],
            "filename": doc["filename"], "submitted": doc["submitted"], "updated": doc["updated"], "version": doc["version"],
            "status": status, "can_replace": doc["stage"] not in ("final_done", "published"),
            "result": {"text": published["public_result"], "published_at": published["created"]} if published else None}


@router.post("/submissions")
def submit(title: str = Form(...), review_type: str = Form(...), file: UploadFile = File(...), user=Depends(auth.submitter)):
    title = (title or "").strip()
    if not 1 <= len(title) <= 100:
        raise HTTPException(422, "문서 제목은 1~100자로 입력하세요.")
    if review_type not in TYPE_LABEL:
        raise HTTPException(422, "지원하지 않는 심사 유형입니다.")
    raw, filename = read_pdf_upload(file)
    stored = store_file(raw)
    document_id = secrets.token_urlsafe(12)
    now = time.time()
    with db.tx() as conn:
        reviewer_id = pick_reviewer(conn, review_type)
        conn.execute("INSERT INTO documents(id,submitter_id,title,review_type,filename,stored_name,sha256,size,submitted,updated,"
                     "stage,assigned_reviewer_id) VALUES (?,?,?,?,?,?,?,?,?,?,'queued',?)",
                     (document_id, user["id"], title, review_type, filename, stored, db.sha(raw), len(raw), now, now, reviewer_id))
        db.event(conn, document_id, user["id"], "submitted", filename=filename, sha256=db.sha(raw), size=len(raw))
        if reviewer_id:
            db.event(conn, document_id, None, "assigned", reviewer=names([reviewer_id]).get(reviewer_id, ""), how="auto")
        db.notify(conn, review_type, document_id, "new_submission", f"[새 제출] {title} · {TYPE_LABEL[review_type]}",
                  f"new:{document_id}")
    analysis_queue.put(document_id)
    return _submitter_view(db.one("SELECT * FROM documents WHERE id=?", (document_id,)))


@router.get("/submissions")
def my_submissions(user=Depends(auth.submitter)):
    rows = db.all_rows("SELECT * FROM documents WHERE submitter_id=? ORDER BY submitted DESC", (user["id"],))
    return [_submitter_view(r) for r in rows]


@router.get("/submissions/{document_id}")
def my_submission(document_id: str, user=Depends(auth.submitter)):
    return _submitter_view(submitter_doc(document_id, user))


@router.post("/submissions/{document_id}/file")
def replace_file(document_id: str, file: UploadFile = File(...), user=Depends(auth.submitter)):
    doc = submitter_doc(document_id, user)
    if doc["stage"] in ("final_done", "published"):
        raise HTTPException(409, "심사가 완료된 문서는 파일을 바꿀 수 없습니다.")
    raw, filename = read_pdf_upload(file)
    stored = store_file(raw)
    old = doc["stored_name"]
    now = time.time()
    with db.tx() as conn:
        conn.execute("UPDATE documents SET filename=?, stored_name=?, sha256=?, size=?, version=version+1, updated=?, stage='queued', "
                     "risk=NULL, risk_label=NULL, candidate_count=NULL, manipulation_count=NULL, analysis=NULL, analyzed=NULL, "
                     "analysis_error=NULL WHERE id=?", (filename, stored, db.sha(raw), len(raw), now, document_id))
        conn.execute("DELETE FROM decisions WHERE document_id=?", (document_id,))
        invalidated = invalidate_approvals(conn, document_id, "제출자가 문서를 변경함", user)
        db.event(conn, document_id, user["id"], "file_replaced", filename=filename, sha256=db.sha(raw), version=doc["version"] + 1)
        message = ("[승인 이후 문서 변경] " if invalidated else "[문서 변경] ") + doc["title"] + " · 다시 검사·검토 필요"
        db.notify(conn, doc["review_type"], document_id, "document_changed", message, f"chg:{document_id}:{db.sha(raw)}")
    if STORED.match(old):
        (db.UPLOADS / old).unlink(missing_ok=True)
    analysis_queue.put(document_id)
    return _submitter_view(db.one("SELECT * FROM documents WHERE id=?", (document_id,)))


# ================================================================ reviewer: dashboard and documents
def _scope_filter(user):
    if not user["scopes"]:
        return "1=0", []
    return f"d.review_type IN ({','.join('?' * len(user['scopes']))})", list(user["scopes"])


@router.get("/reviewer/summary")
def summary(user=Depends(auth.reviewer)):
    where, params = _scope_filter(user)
    rows = db.all_rows(f"SELECT stage, risk FROM documents d WHERE {where}", params)
    count = lambda f: sum(1 for r in rows if f(r))
    return {"total": len(rows),
            "scanning": count(lambda r: r["stage"] in ("queued", "analyzing")),
            "clear": count(lambda r: r["risk"] == "clear"), "review": count(lambda r: r["risk"] == "review"),
            "manipulation": count(lambda r: r["risk"] == "manipulation"),
            "structural": count(lambda r: r["risk"] == "structural"),
            "approved": count(lambda r: r["stage"] == "approved"), "ai_done": count(lambda r: r["stage"] == "ai_done"),
            "final_done": count(lambda r: r["stage"] in ("final_done", "published")),
            "note": "위험도는 자동 검사 결과, 진행 단계는 문서의 현재 단계 기준으로 실제 저장된 문서를 집계했습니다."}


@router.get("/reviewer/documents")
def documents(q: str = "", review_type: str = "", risk: str = "", stage: str = "", sort: str = "priority",
              user=Depends(auth.reviewer)):
    where, params = _scope_filter(user)
    sql = ("SELECT d.id, d.title, d.review_type, d.submitted, d.stage, d.risk, d.risk_label, d.candidate_count, "
           "d.manipulation_count, d.assigned_reviewer_id, d.version, u.display_name AS submitter FROM documents d "
           f"JOIN users u ON u.id=d.submitter_id WHERE {where}")
    if q.strip():
        sql += " AND instr(lower(d.title), lower(?)) > 0"
        params.append(q.strip()[:100])
    if review_type:
        sql += " AND d.review_type=?"
        params.append(review_type)
    if risk:
        sql += " AND d.risk=?" if risk != "pending" else " AND d.risk IS NULL"
        params += [risk] if risk != "pending" else []
    if stage:
        sql += " AND d.stage=?"
        params.append(stage)
    rows = db.all_rows(sql, params)
    if sort == "oldest":
        rows.sort(key=lambda r: r["submitted"])
    elif sort == "newest":
        rows.sort(key=lambda r: -r["submitted"])
    else:  # documents that need a reviewer first, highest risk first, then newest
        rows.sort(key=lambda r: (r["stage"] not in ACTIVE_STAGES, RISK_ORDER.get(r["risk"], 4), -r["submitted"]))
    who = names(r["assigned_reviewer_id"] for r in rows)
    for r in rows:
        r["type_label"] = TYPE_LABEL[r["review_type"]]
        r["stage_label"] = STAGE_LABEL[r["stage"]]
        r["assigned"] = who.get(r["assigned_reviewer_id"], "미배정")
        r["mine"] = r["assigned_reviewer_id"] == user["id"]
    return rows


def _decisions(document_id):
    rows = db.all_rows("SELECT * FROM decisions WHERE document_id=?", (document_id,))
    who = names(r["decided_by"] for r in rows)
    return {r["span_id"]: {"decision": r["decision"], "reason": r["reason"], "acknowledged": bool(r["acknowledged"]),
                           "decided_by": who.get(r["decided_by"], ""), "decided_at": r["decided_at"]} for r in rows}


def _approval_view(row):
    if not row:
        return None
    expired = row["expires"] < time.time()
    return {"id": row["id"], "state": row["state"], "invalid_reason": row["invalid_reason"], "expired": expired,
            "usable": row["state"] == "valid" and not expired, "created": row["created"], "expires": row["expires"],
            "reviewer": names([row["reviewer_id"]]).get(row["reviewer_id"], ""), "document_sha": row["document_sha"],
            "file_version": row["file_version"], "scan_status": row["scan_status"], "criteria_version": row["criteria_version"],
            "criteria_hash": row["criteria_hash"], "decisions_hash": row["decisions_hash"], "text_hash": row["text_hash"],
            "keep_reasons": json.loads(row["keep_reasons"]), "text": row["text"], "lines": json.loads(row["lines"])}


@router.get("/reviewer/documents/{document_id}")
def document_detail(document_id: str, user=Depends(auth.reviewer)):
    doc = reviewer_doc(document_id, user)
    who = names([doc["submitter_id"], doc["assigned_reviewer_id"]])
    approval = db.one("SELECT * FROM approvals WHERE document_id=? ORDER BY created DESC LIMIT 1", (document_id,))
    ai = db.one("SELECT * FROM ai_results WHERE document_id=? ORDER BY created DESC LIMIT 1", (document_id,))
    review = _latest_review(document_id)
    crit = active_criteria(doc["review_type"])
    return {"id": doc["id"], "title": doc["title"], "review_type": doc["review_type"], "type_label": TYPE_LABEL[doc["review_type"]],
            "filename": doc["filename"], "submitter": who.get(doc["submitter_id"], ""), "submitted": doc["submitted"],
            "version": doc["version"], "sha256": doc["sha256"], "size": doc["size"], "stage": doc["stage"],
            "stage_label": STAGE_LABEL[doc["stage"]], "risk": doc["risk"], "risk_label": doc["risk_label"],
            "analysis_error": doc["analysis_error"], "assigned": who.get(doc["assigned_reviewer_id"], "미배정"),
            "mine": doc["assigned_reviewer_id"] == user["id"], "unassigned": doc["assigned_reviewer_id"] is None,
            "analysis": json.loads(doc["analysis"]) if doc["analysis"] else None, "decisions": _decisions(document_id),
            "approval": _approval_view(approval),
            "ai": {**json.loads(ai["result"]), "id": ai["id"], "approval_id": ai["approval_id"], "created": ai["created"]} if ai else None,
            "review": review, "criteria": public_criteria(crit) if crit else None}


@router.post("/reviewer/documents/{document_id}/claim")
def claim(document_id: str, user=Depends(auth.reviewer)):
    doc = reviewer_doc(document_id, user, act=True)
    return {"assigned": user["display_name"], "id": doc["id"]}


# ---------------------------------------------------------------- decisions (server-side, per candidate)
def _candidates(doc):
    if not doc["analysis"]:
        raise HTTPException(409, "보안 검사가 끝난 뒤에 검토할 수 있습니다.")
    analysis = json.loads(doc["analysis"])
    return {s["id"]: s for p in analysis["pages"] for s in p["spans"]}, analysis


@router.put("/reviewer/documents/{document_id}/decisions/{span_id}")
def decide(document_id: str, span_id: str, payload: dict = Body(...), user=Depends(auth.reviewer)):
    doc = reviewer_doc(document_id, user, act=True)
    spans, _ = _candidates(doc)
    if span_id not in spans:
        raise HTTPException(404, "현재 문서에 없는 검토 후보입니다.")
    decision = payload.get("decision")
    if decision not in ("keep", "exclude", "hold"):
        raise HTTPException(422, "결정은 원문 유지·AI 입력에서 제외·판단 보류 중 하나입니다.")
    reason = (payload.get("reason") or "").strip()
    acknowledged = payload.get("acknowledged") is True
    if len(reason) > 500:
        raise HTTPException(422, "사유는 500자 이하로 입력하세요.")
    if spans[span_id]["risk"] == "manipulation" and decision == "keep":
        # Keeping a suspected manipulation needs a written reason and an explicit acknowledgement, checked here.
        if len(reason) < 10 or not acknowledged:
            db.audit("keep_reconfirm_missing", user, document=document_id, span=span_id)
            raise HTTPException(422, "심사 조작 의심 문구를 유지하려면 10자 이상의 유지 사유와 위험 확인이 필요합니다.")
    now = time.time()
    with db.tx() as conn:
        previous = conn.execute("SELECT decision, reason FROM decisions WHERE document_id=? AND span_id=?",
                                (document_id, span_id)).fetchone()
        if previous and previous["decision"] == decision and previous["reason"] == reason:
            return {"ok": True, "unchanged": True}
        conn.execute("INSERT INTO decisions(document_id,span_id,decision,reason,acknowledged,decided_by,decided_at) VALUES (?,?,?,?,?,?,?) "
                     "ON CONFLICT(document_id,span_id) DO UPDATE SET decision=excluded.decision, reason=excluded.reason, "
                     "acknowledged=excluded.acknowledged, decided_by=excluded.decided_by, decided_at=excluded.decided_at",
                     (document_id, span_id, decision, reason, int(acknowledged), user["id"], now))
        db.event(conn, document_id, user["id"], "decision", span=span_id, risk=spans[span_id]["risk"], decision=decision,
                 previous=previous["decision"] if previous else None, reason=reason[:200])
        invalidated = invalidate_approvals(conn, document_id, "승인 이후 검토 결정 변경", user)
        stage = "in_review" if doc["stage"] in ("awaiting_review", "approved", "ai_done") else doc["stage"]
        conn.execute("UPDATE documents SET stage=?, updated=? WHERE id=?", (stage, now, document_id))
        if invalidated:
            db.notify(conn, doc["review_type"], document_id, "approval_invalidated",
                      f"[승인 무효화] {doc['title']} · 검토 결정이 바뀌어 다시 승인해야 합니다.", f"inv:{document_id}:{now}")
    return {"ok": True, "approval_invalidated": bool(invalidated)}


def _decision_state(document_id, spans):
    rows = {r["span_id"]: r for r in db.all_rows("SELECT * FROM decisions WHERE document_id=?", (document_id,))}
    pending = [sid for sid in spans if sid not in rows]
    held = [sid for sid in spans if sid in rows and rows[sid]["decision"] == "hold"]
    bad_keep = [sid for sid, s in spans.items() if sid in rows and s["risk"] == "manipulation" and rows[sid]["decision"] == "keep"
                and (len(rows[sid]["reason"]) < 10 or not rows[sid]["acknowledged"])]
    decisions = {sid: rows[sid]["decision"] for sid in spans if sid in rows}
    reasons = {sid: rows[sid]["reason"] for sid in spans if sid in rows and rows[sid]["decision"] == "keep" and rows[sid]["reason"]}
    canon = db.dumps({sid: [decisions.get(sid), reasons.get(sid, "")] for sid in sorted(spans)})
    return pending, held, bad_keep, decisions, reasons, db.sha(canon)


# ---------------------------------------------------------------- approval
@router.post("/reviewer/documents/{document_id}/approve")
def approve(document_id: str, user=Depends(auth.reviewer)):
    doc = reviewer_doc(document_id, user, act=True)

    def deny(status, message, **detail):
        db.audit("approval_denied", user, document=document_id, status=status, reason=message[:80], **detail)
        raise HTTPException(status, message)

    if doc["stage"] in ("queued", "analyzing"):
        deny(409, "보안 검사가 끝나지 않았습니다.")
    if doc["stage"] == "analysis_failed":
        deny(409, "검사 미완료 문서는 승인할 수 없습니다.")
    spans, analysis = _candidates(doc)
    if analysis["structure"]["blocked"] or analysis["summary"]["incomplete_pages"]:
        # Structural risk / incomplete scan: no reviewer confirmation can override this.
        deny(409, "구조적 위험 또는 검사 미완료 문서는 담당자 재확인으로도 승인할 수 없습니다.")
    pending, held, bad_keep, decisions, reasons, decisions_hash = _decision_state(document_id, spans)
    if pending:
        deny(409, f"미검토 후보 {len(pending)}개가 있습니다.", pending=len(pending))
    if held:
        deny(409, f"판단 보류 후보 {len(held)}개가 있어 승인할 수 없습니다.", held=len(held))
    if bad_keep:
        deny(409, "심사 조작 의심 문구의 유지 사유·위험 확인이 없습니다.", missing=len(bad_keep))
    crit = active_criteria(doc["review_type"])
    if not crit:
        deny(409, "공식 심사 기준이 없습니다.")
    raw, digest = load_file(doc)
    if digest != doc["sha256"]:
        deny(409, "저장된 문서가 기록과 다릅니다.")
    try:
        approved = run_raw("approve", raw, wait=True, document=digest, decisions=json.dumps(decisions), output="text")
    except HTTPException as error:
        deny(error.status_code, str(error.detail))
    kept_risk = {}
    for sid, span in spans.items():
        if decisions.get(sid) == "keep":
            key = (span["page"], span["line"] + 1)
            kept_risk[key] = "manipulation" if span["risk"] == "manipulation" or kept_risk.get(key) == "manipulation" else span["risk"]
    lines = [{**l, "kept_risk": kept_risk.get((l["page"], l["line"]))} for l in approved["lines"]]
    input_text = "\n".join(l["text"] for l in lines)
    now = time.time()
    approval_id = secrets.token_urlsafe(16)
    with db.tx() as conn:
        invalidate_approvals(conn, document_id, "새 승인으로 대체", user)
        conn.execute("INSERT INTO approvals(id,document_id,reviewer_id,session_hash,document_sha,file_version,scan_status,scan_complete,"
                     "decisions,decisions_hash,keep_reasons,criteria_id,criteria_version,criteria_hash,text,text_hash,lines,input_hash,"
                     "created,expires) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                     (approval_id, document_id, user["id"], user["session_hash"], digest, doc["version"], analysis["summary"]["status"],
                      1, db.dumps(decisions), decisions_hash, db.dumps(reasons), crit["id"], crit["version"], crit["hash"],
                      approved["text"], db.sha(approved["text"]), json.dumps(lines, ensure_ascii=False), db.sha(input_text),
                      now, now + APPROVAL_TTL))
        conn.execute("UPDATE documents SET stage='approved', updated=? WHERE id=?", (now, document_id))
        db.event(conn, document_id, user["id"], "approval_created", approval=approval_id[:8], criteria_version=crit["version"],
                 kept=sum(v == "keep" for v in decisions.values()), excluded=sum(v == "exclude" for v in decisions.values()),
                 text_sha256=db.sha(approved["text"]))
        db.audit("approval_created", user, conn, document=document_id, approval=approval_id[:8], criteria_hash=crit["hash"],
                 decisions_hash=decisions_hash, text_hash=db.sha(approved["text"]))
    return _approval_view(db.one("SELECT * FROM approvals WHERE id=?", (approval_id,)))


# ---------------------------------------------------------------- AI review (only route to the model)
model_slot = threading.BoundedSemaphore(1)


@router.post("/reviewer/documents/{document_id}/ai-review")
def ai_review(document_id: str, payload: dict = Body(...), user=Depends(auth.reviewer)):
    """Accepts only an approval id. Any text/decisions in the body are ignored."""
    doc = reviewer_doc(document_id, user, act=True)
    approval_id = payload.get("approval_id")

    def deny(status, message, event="ai_review_denied", **detail):
        db.audit(event, user, document=document_id, status=status, reason=message[:80], **detail)
        raise HTTPException(status, message)

    row = db.one("SELECT * FROM approvals WHERE id=?", (approval_id,)) if isinstance(approval_id, str) else None
    if not row:
        deny(404, "승인 기록이 없습니다. 먼저 서버 승인을 받으세요.")
    if row["document_id"] != document_id:
        deny(409, "다른 문서의 승인 기록은 사용할 수 없습니다.", "approval_reuse_denied")
    if row["reviewer_id"] != user["id"] or row["session_hash"] != user["session_hash"]:
        deny(403, "다른 담당자 또는 다른 로그인 세션의 승인 기록은 사용할 수 없습니다.", "approval_reuse_denied")
    if row["state"] != "valid":
        deny(409, f"무효화된 승인입니다({row['invalid_reason'] or row['state']}). 다시 승인하세요.", "approval_reuse_denied")
    if row["expires"] < time.time():
        deny(409, "승인 유효 시간이 지났습니다. 다시 승인하세요.")
    raw, digest = load_file(doc)
    if digest != row["document_sha"] or doc["sha256"] != row["document_sha"]:
        deny(409, "승인 이후 문서가 변경됐습니다.")
    spans, _ = _candidates(doc)
    *_, decisions_hash = _decision_state(document_id, spans)
    if decisions_hash != row["decisions_hash"]:
        deny(409, "승인 이후 검토 결정이 변경됐습니다.")
    crit = active_criteria(doc["review_type"])
    if not crit or crit["hash"] != row["criteria_hash"]:
        deny(409, "승인 이후 공식 심사 기준이 변경됐습니다.")
    if not model_slot.acquire(blocking=False):
        raise HTTPException(429, "다른 AI 심사가 진행 중입니다.")
    try:
        # Rebuild the approved text from the stored file and decisions; it must hash to the approved text.
        again = run_raw("approve", raw, wait=True, document=digest, decisions=row["decisions"], output="text")
        if db.sha(again["text"]) != row["text_hash"]:
            deny(409, "승인 본문을 다시 만들 수 없어 AI 심사를 중단했습니다.")
        lines = json.loads(row["lines"])
        result = assess_v14(lines, crit)
        if result["input_sha256"] != row["input_hash"]:
            deny(500, "모델 입력이 승인 본문과 달라 결과를 폐기했습니다.")
    finally:
        model_slot.release()
    result_id = secrets.token_urlsafe(12)
    now = time.time()
    stored = {k: v for k, v in result.items() if k != "input"}
    stored.update(approval_id=row["id"], criteria_version=crit["version"], input_matches_approval=True)
    with db.tx() as conn:
        conn.execute("INSERT INTO ai_results(id,document_id,approval_id,reviewer_id,result,created) VALUES (?,?,?,?,?,?)",
                     (result_id, document_id, row["id"], user["id"], json.dumps(stored, ensure_ascii=False), now))
        conn.execute("UPDATE documents SET stage='ai_done', updated=? WHERE id=?", (now, document_id))
        db.event(conn, document_id, user["id"], "ai_review", approval=row["id"][:8], model=result["model"],
                 input_sha256=result["input_sha256"], flags=sum(len(i["flags"]) for i in result["items"]))
        db.audit("ai_review", user, conn, document=document_id, approval=row["id"][:8], input_sha256=result["input_sha256"])
        db.notify(conn, doc["review_type"], document_id, "ai_done", f"[AI 심사 완료] {doc['title']} · 최종 검토 대기",
                  f"ai:{result_id}")
    return {**stored, "id": result_id, "created": now}


# ---------------------------------------------------------------- final review, history, report
@router.post("/reviewer/documents/{document_id}/final")
def final_review(document_id: str, payload: dict = Body(...), user=Depends(auth.reviewer)):
    doc = reviewer_doc(document_id, user, act=True)
    fields = {}
    for key in ("opinion", "followup", "ai_comment", "public_result"):
        value = payload.get(key) or ""
        if not isinstance(value, str) or len(value) > 2000:
            raise HTTPException(422, "각 항목은 2,000자 이하의 글이어야 합니다.")
        fields[key] = value.strip()
    completed, publish = payload.get("completed") is True, payload.get("publish") is True
    latest = db.one("SELECT state FROM approvals WHERE document_id=? ORDER BY created DESC LIMIT 1", (document_id,))
    if completed and (not latest or latest["state"] != "valid"):
        raise HTTPException(409, "유효한 서버 승인이 있어야 최종 검토를 완료할 수 있습니다.")
    if publish and (not completed or not fields["public_result"]):
        raise HTTPException(422, "검토를 완료하고 공개할 결과를 입력해야 공개할 수 있습니다.")
    now = time.time()
    with db.tx() as conn:
        revision = conn.execute("SELECT COALESCE(MAX(revision),0)+1 FROM reviews WHERE document_id=?", (document_id,)).fetchone()[0]
        conn.execute("INSERT INTO reviews(document_id,reviewer_id,revision,opinion,followup,ai_comment,completed,public_result,published,created) "
                     "VALUES (?,?,?,?,?,?,?,?,?,?)", (document_id, user["id"], revision, fields["opinion"], fields["followup"],
                                                       fields["ai_comment"], int(completed), fields["public_result"], int(publish), now))
        stage = "published" if publish else "final_done" if completed else doc["stage"]
        if not completed and doc["stage"] in ("final_done", "published"):
            stage = "ai_done" if db.one("SELECT 1 FROM ai_results WHERE document_id=?", (document_id,)) else "approved"
        conn.execute("UPDATE documents SET stage=?, updated=? WHERE id=?", (stage, now, document_id))
        db.event(conn, document_id, user["id"], "final_review", revision=revision, completed=completed, published=publish)
        if publish:
            db.event(conn, document_id, user["id"], "result_published", revision=revision)
    return {"revision": revision, "stage": stage, "stage_label": STAGE_LABEL[stage]}


@router.get("/reviewer/documents/{document_id}/reviews")
def review_history(document_id: str, user=Depends(auth.reviewer)):
    reviewer_doc(document_id, user)
    rows = db.all_rows("SELECT * FROM reviews WHERE document_id=? ORDER BY revision DESC", (document_id,))
    who = names(r["reviewer_id"] for r in rows)
    for r in rows:
        r["reviewer"] = who.get(r["reviewer_id"], "")
    return rows


EVENT_LABEL = {"submitted": "문서 제출", "assigned": "담당자 배정", "file_replaced": "제출자 파일 교체",
               "security_scan_completed": "보안 검사 완료", "security_scan_failed": "보안 검사 실패", "decision": "후보 검토 결정",
               "approval_created": "서버 승인 생성", "approval_invalidated": "승인 무효화", "ai_review": "AI 심사 요청·결과 저장",
               "final_review": "최종 검토 의견 저장", "result_published": "결과 공개", "criteria_changed": "공식 기준 변경",
               "report_generated": "보고서 생성"}


@router.get("/reviewer/documents/{document_id}/history")
def history(document_id: str, user=Depends(auth.reviewer)):
    reviewer_doc(document_id, user)
    rows = db.all_rows("SELECT * FROM events WHERE document_id=? ORDER BY id", (document_id,))
    who = names(r["actor_id"] for r in rows)
    return [{"time": r["created"], "event": r["event"], "label": EVENT_LABEL.get(r["event"], r["event"]),
             "actor": who.get(r["actor_id"], "시스템"), "detail": json.loads(r["detail"])} for r in rows]


@router.post("/reviewer/documents/{document_id}/view-copy")
def view_copy(document_id: str, user=Depends(auth.reviewer)):
    doc = reviewer_doc(document_id, user)
    raw, digest = load_file(doc)
    result = run_raw("view", raw, document=digest)
    import base64
    return Response(base64.b64decode(result["pdf"]), media_type="application/pdf",
                    headers={"Content-Disposition": "attachment; filename=viewing_copy.pdf", "Cache-Control": "no-store"})


def _fmt(ts):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(ts)) if ts else "-"


@router.get("/reviewer/documents/{document_id}/report")
def report(document_id: str, user=Depends(auth.reviewer)):
    """Self-contained HTML report. Nothing from the original PDF except extracted text is copied."""
    d = document_detail(document_id, user)
    e = lambda v: html.escape(str(v if v is not None else ""))
    out = ["<!doctype html><html lang='ko'><meta charset='utf-8'><title>SecureReview 검토 보고서</title><style>",
           "body{font:14px/1.6 'Malgun Gothic',system-ui,sans-serif;color:#173633;max-width:960px;margin:24px auto;padding:0 16px}",
           "h1{font-size:22px}h2{font-size:17px;border-bottom:2px solid #20675e;padding-bottom:4px;margin-top:28px}",
           "table{border-collapse:collapse;width:100%}td,th{border:1px solid #cedbd6;padding:5px 7px;text-align:left;vertical-align:top}",
           "th{background:#eef4f2}.note{background:#fff3dc;border:1px solid #d6a253;padding:8px 10px;border-radius:6px}",
           ".ai{color:#45307a}.mono{font-family:Consolas,monospace;font-size:12px}</style>",
           "<h1>SecureReview 문서 보안 검토·심사 보조 보고서</h1>",
           "<p class='note'>자동 탐지 결과는 부정행위 확정이 아니며, 미탐지가 문서의 안전을 보증하지 않습니다. "
           "AI 결과는 근거 위치를 찾는 보조 자료이고 최종 판단은 담당자가 합니다. 원본 PDF의 첨부파일·자동 동작은 이 보고서에 포함되지 않습니다.</p>",
           "<h2>1. 문서 기본 정보</h2><table>"]
    for k, v in [("제목", d["title"]), ("심사 유형", d["type_label"]), ("제출자", d["submitter"]), ("제출 일시", _fmt(d["submitted"])),
                 ("파일", f"{d['filename']} (버전 {d['version']}, {d['size']:,}바이트)"), ("원본 SHA-256", d["sha256"]),
                 ("담당 검토자", d["assigned"]), ("현재 단계", d["stage_label"]), ("보고서 생성", f"{_fmt(time.time())} · {user['display_name']}")]:
        out.append(f"<tr><th style='width:22%'>{e(k)}</th><td>{e(v)}</td></tr>")
    out.append("</table>")
    ap = d["approval"]
    crit = db.one("SELECT * FROM criteria WHERE id=?", (db.one("SELECT criteria_id FROM approvals WHERE id=?", (ap["id"],))["criteria_id"],)) if ap else None
    crit = dict(crit, items=json.loads(crit["items"])) if crit else active_criteria(d["review_type"])
    out.append(f"<h2>2. 적용된 공식 심사 기준</h2><p>{e(crit['title'])} · 버전 {e(crit['version'])} · 해시 <span class='mono'>{e(crit['hash'])}</span>"
               + (" (승인 시점 기준)" if ap else " (현재 기준, 승인 전)") + "</p><table><tr><th>항목</th><th>설명</th></tr>")
    out += [f"<tr><td>{e(i['name'])}</td><td>{e(i['description'])}</td></tr>" for i in crit["items"]]
    out.append("</table><h2>3. 보안 검사 결과</h2>")
    a = d["analysis"]
    if a:
        out.append(f"<p><b>{e(a['summary']['label'])}</b> · 심사 조작 의심 {a['summary']['counts']['manipulation']}개 · "
                   f"사용자 검토 필요 {a['summary']['counts']['review']}개 · {len(a['pages'])}페이지</p>")
        out.append("<p>PDF 내부 구조: " + ("승인 차단" if a["structure"]["blocked"] else "차단 항목 없음") + "</p><ul>")
        out += [f"<li>{e(' · '.join(x for x in [f.get('path'), f.get('title'), f.get('detail')] if x))}</li>" for f in a["structure"]["findings"]]
        out.append("</ul><h2>4. 발견된 위험 후보와 담당자 판단</h2><table><tr><th>위치</th><th>위험도</th><th>문구</th><th>문서 근거 / 규칙 근거</th><th>담당자 결정·사유</th></tr>")
        label = {"keep": "원문 유지", "exclude": "AI 입력에서 제외", "hold": "판단 보류"}
        for p in a["pages"]:
            for s in p["spans"]:
                dec = d["decisions"].get(s["id"], {})
                out.append(f"<tr><td>{s['page']}쪽 {s['line'] + 1}줄</td><td>{e(RISK_LABEL.get(s['risk'], s['risk']))}</td><td>{e(s['text'])}</td>"
                           f"<td>{e(' / '.join(s['document_evidence']))}<br>{e(' / '.join(s['context_evidence']) or '문맥 경고 없음')}</td>"
                           f"<td>{e(label.get(dec.get('decision'), '미검토'))} {e(dec.get('decided_by', ''))}<br>{e(dec.get('reason', ''))}</td></tr>")
        out.append("</table>")
    else:
        out.append(f"<p>검사 결과 없음 · {e(d['analysis_error'] or d['stage_label'])}</p>")
    out.append("<h2>5. 서버 승인 정보</h2>")
    if ap:
        out.append("<table>")
        for k, v in [("승인 ID", ap["id"][:8] + "…"), ("상태", "유효" if ap["usable"] else f"사용 불가 ({ap['invalid_reason'] or ('만료' if ap['expired'] else ap['state'])})"),
                     ("승인자", ap["reviewer"]), ("승인 시각 / 만료", f"{_fmt(ap['created'])} / {_fmt(ap['expires'])}"),
                     ("문서 SHA-256", ap["document_sha"]), ("결정 해시", ap["decisions_hash"]), ("기준 해시", ap["criteria_hash"]),
                     ("승인 본문 SHA-256", ap["text_hash"])]:
            out.append(f"<tr><th style='width:22%'>{e(k)}</th><td class='mono'>{e(v)}</td></tr>")
        out.append("</table><h3>승인 본문 (AI 입력)</h3><pre style='white-space:pre-wrap'>" + e(ap["text"]) + "</pre>")
    else:
        out.append("<p>승인 기록 없음</p>")
    out.append("<h2>6. AI 심사 보조 결과와 원문 근거</h2>")
    if d["ai"]:
        ai = d["ai"]
        out.append(f"<p>모델 {e(ai['model'])} · {_fmt(ai['created'])} · 입력 SHA-256 <span class='mono'>{e(ai['input_sha256'])}</span> · "
                   f"승인 ID {e(ai['approval_id'][:8])}…</p><table><tr><th>항목</th><th>원문 근거(위치)</th><th>근거 수준</th><th class='ai'>AI 해석</th><th>확인 사항·경고</th></tr>")
        for it in ai["items"]:
            loc = ", ".join(f"{l['page']}쪽 {l['line']}줄" for l in it["locations"]) or "-"
            out.append(f"<tr><td>{e(it['criterion'])}</td><td>{e(it['evidence'] or '근거 없음')} ({e(loc)})</td>"
                       f"<td>{e(it['sufficiency'])}{(' · ' + e(it.get('gap_reason'))) if it.get('gap_reason') else ''}</td>"
                       f"<td class='ai'>{e(it.get('interpretation') or it.get('interpretation_status', ''))}</td>"
                       f"<td>{e(' / '.join(it.get('check_items', []) + it['flags']))}</td></tr>")
        out.append(f"</table><p class='note'>{e(ai['notice'])}</p>")
    else:
        out.append("<p>AI 심사 결과 없음</p>")
    r = d["review"]
    out.append("<h2>7. 담당자 최종 의견</h2>")
    if r:
        out.append("<table>")
        for k, v in [("검토 의견", r["opinion"]), ("추가 확인 사항", r["followup"]), ("AI 근거에 대한 의견", r["ai_comment"]),
                     ("검토 완료", "완료" if r["completed"] else "미완료"), ("제출자 공개 결과", r["public_result"] if r["published"] else "(비공개)"),
                     ("작성 / 개정", f"{_fmt(r['created'])} · 개정 {r['revision']}")]:
            out.append(f"<tr><th style='width:22%'>{e(k)}</th><td style='white-space:pre-wrap'>{e(v)}</td></tr>")
        out.append("</table>")
    else:
        out.append("<p>최종 의견 없음</p>")
    out.append("</html>")
    with db.tx() as conn:
        db.event(conn, document_id, user["id"], "report_generated")
    return Response("".join(out), media_type="text/html; charset=utf-8",
                    headers={"Content-Disposition": f"attachment; filename=SecureReview_report_{document_id}.html",
                             "Cache-Control": "no-store"})


# ================================================================ criteria management
@router.get("/reviewer/criteria")
def criteria_list(user=Depends(auth.reviewer)):
    out = []
    for review_type in user["scopes"]:
        crit = active_criteria(review_type)
        versions = db.all_rows("SELECT version, hash, created, created_by FROM criteria WHERE review_type=? ORDER BY version DESC",
                               (review_type,))
        who = names(v["created_by"] for v in versions)
        for v in versions:
            v["created_by"] = who.get(v["created_by"], "초기 템플릿")
        out.append({**public_criteria(crit), "versions": versions, "template": TEMPLATES[review_type]})
    return out


@router.put("/reviewer/criteria/{review_type}")
def criteria_update(review_type: str, payload: dict = Body(...), user=Depends(auth.reviewer)):
    if review_type not in TYPE_LABEL:
        raise HTTPException(404, "지원하지 않는 심사 유형입니다.")
    if review_type not in user["scopes"]:
        db.audit("criteria_change_denied", user, review_type=review_type, reason="out_of_scope")
        raise HTTPException(403, "담당 범위 밖 심사 유형의 기준은 바꿀 수 없습니다.")
    try:
        items = criteria_store.clean_items(payload.get("items"), MAX_ITEMS)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    digest = criteria_hash(review_type, items)
    now = time.time()
    with db.tx() as conn:
        current = active_criteria(review_type, conn)
        if current and current["hash"] == digest:
            return public_criteria(current)
        version = conn.execute("SELECT COALESCE(MAX(version),0)+1 FROM criteria WHERE review_type=?", (review_type,)).fetchone()[0]
        conn.execute("UPDATE criteria SET active=0 WHERE review_type=?", (review_type,))
        cid = secrets.token_urlsafe(12)
        conn.execute("INSERT INTO criteria(id,review_type,version,title,items,hash,created_by,created,active) VALUES (?,?,?,?,?,?,?,?,1)",
                     (cid, review_type, version, TEMPLATES[review_type]["title"], db.dumps(items), digest, user["id"], now))
        db.audit("criteria_changed", user, conn, review_type=review_type, version=version, hash=digest)
        # Approvals bound to the previous criteria become invalid; their documents go back to review.
        affected = conn.execute("SELECT DISTINCT a.document_id, d.title FROM approvals a JOIN documents d ON d.id=a.document_id "
                                "WHERE a.state='valid' AND d.review_type=? AND a.criteria_hash<>?", (review_type, digest)).fetchall()
        for row in affected:
            invalidate_approvals(conn, row["document_id"], f"공식 기준 변경(v{version})", user)
            conn.execute("UPDATE documents SET stage='in_review', updated=? WHERE id=? AND stage IN ('approved','ai_done')",
                         (now, row["document_id"]))
            db.event(conn, row["document_id"], user["id"], "criteria_changed", version=version)
            db.notify(conn, review_type, row["document_id"], "approval_invalidated",
                      f"[승인 이후 기준 변경] {row['title']} · 공식 기준 v{version}로 다시 승인 필요", f"crit:{row['document_id']}:{digest}")
    return public_criteria(active_criteria(review_type))


# ================================================================ notifications
def _notifications(user, unread_only=False, limit=100):
    where, params = _scope_filter(user)
    sql = (f"SELECT n.*, d.title FROM notifications n LEFT JOIN documents d ON d.id=n.document_id WHERE n.user_id=? "
           f"AND (n.document_id IS NULL OR {where})" + (" AND n.read=0" if unread_only else "") + " ORDER BY n.id DESC LIMIT ?")
    return db.all_rows(sql, [user["id"], *params, limit])


@router.get("/reviewer/notifications")
def notifications(user=Depends(auth.reviewer)):
    return _notifications(user)


@router.post("/reviewer/notifications/{notification_id}/read")
def notification_read(notification_id: int, user=Depends(auth.reviewer)):
    db.execute("UPDATE notifications SET read=1 WHERE id=? AND user_id=?", (notification_id, user["id"]))
    return {"ok": True}


@router.post("/reviewer/notifications/read-all")
def notification_read_all(user=Depends(auth.reviewer)):
    db.execute("UPDATE notifications SET read=1 WHERE user_id=?", (user["id"],))
    return {"ok": True}


# ================================================================ audit log (read-only)
@router.get("/reviewer/audit")
def audit_log(event: str = "", limit: int = 200, user=Depends(auth.reviewer)):
    limit = max(1, min(limit, 1000))
    sql = "SELECT a.*, u.username FROM audit a LEFT JOIN users u ON u.id=a.actor_id"
    params = []
    if event:
        sql += " WHERE a.event=?"
        params.append(event)
    rows = db.all_rows(sql + " ORDER BY a.id DESC LIMIT ?", [*params, limit])
    for r in rows:
        r["detail"] = json.loads(r["detail"])
    return rows


@router.get("/reviewer/audit/verify")
def audit_verify(user=Depends(auth.reviewer)):
    return db.verify_audit()


@router.api_route("/reviewer/audit{rest:path}", methods=["POST", "PUT", "PATCH", "DELETE"])
def audit_modify(request: Request, rest: str = "", user=Depends(auth.current_user)):
    db.audit("audit_modification_denied", user, method=request.method)
    raise HTTPException(405, "감사 로그는 수정·삭제할 수 없습니다.")
