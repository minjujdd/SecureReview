"""SecureReview v14 web app.

- /api/...           v14 review platform (platform_api.py): submitters and reviewers, persisted in SQLite.
- /analyze, /approve, /ai-review, /view-copy, /criteria
                      v13 single-PDF workbench API, unchanged in behaviour but now restricted to logged-in
                      reviewers (+ CSRF). The v13 approval records stay in memory and are bound to the
                      reviewer's login session.
- /login, /app       platform pages; /workbench the v13 page (reviewers only).
"""
import json
from pathlib import Path
import threading

from fastapi import Body, Cookie, Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles

import approvals
import auth
import criteria as criteria_store
from ai_review import assess
from platform_api import init_platform, router
from scanner import MAX_SECONDS, MEMORY, execute, run_raw, slots  # noqa: F401  (re-exported for older scripts)

BASE = Path(__file__).resolve().parent
WEB = BASE / "web"
app = FastAPI(title="SecureReview")
app.include_router(router)
app.mount("/static", StaticFiles(directory=WEB), name="static")


@app.on_event("startup")
def _startup():
    init_platform()


CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
       "frame-src 'self' blob:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    csp = CSP.replace("script-src 'self'", "script-src 'self' 'unsafe-inline'") if request.url.path == "/workbench" else CSP
    response.headers.setdefault("Content-Security-Policy", csp)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("X-Frame-Options", "DENY")
    if request.url.path.startswith("/api/"):
        response.headers.setdefault("Cache-Control", "no-store")
    return response


# ---------------------------------------------------------------- pages
def _who(token):
    user, _ = auth.session_user(token)
    return user


@app.get("/")
def home(sr_session: str | None = Cookie(None)):
    return RedirectResponse("/app" if _who(sr_session) else "/login", 303)


@app.get("/login")
def login_page():
    return FileResponse(WEB / "login.html")


@app.get("/app")
def app_page(sr_session: str | None = Cookie(None)):
    if not _who(sr_session):
        return RedirectResponse("/login", 303)
    return FileResponse(WEB / "app.html")


@app.get("/workbench")
def workbench(sr_session: str | None = Cookie(None)):
    user = _who(sr_session)
    if not user or user["role"] != "reviewer":
        return RedirectResponse("/login", 303)
    return FileResponse(BASE / "index.html")


# ---------------------------------------------------------------- v13 workbench API (reviewers only)
def session_of(user):
    return user["session_hash"]


@app.get("/criteria/templates")
def criteria_templates(user=Depends(auth.reviewer)):
    return criteria_store.TEMPLATES


@app.get("/criteria")
def criteria_current(user=Depends(auth.reviewer)):
    record = criteria_store.current(session_of(user))
    return criteria_store.public(record) if record else None


@app.post("/criteria")
def criteria_register(payload: dict = Body(...), user=Depends(auth.reviewer)):
    try:
        record = criteria_store.register(session_of(user), payload.get("type"), payload.get("items"))
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    approvals.audit("criteria_registered", type=record["type"], criteria_hash=record["hash"],
                    items=[i["name"] for i in record["items"]])
    return record


def run(op, file, **fields):
    raw = file.file.read(10_000_001)
    if len(raw) > 10_000_000:
        raise HTTPException(413, "10MB 이하의 PDF를 선택하세요.")
    result = run_raw(op, raw, **fields)
    if isinstance(result, dict) and "pdf" in result:
        import base64
        return Response(base64.b64decode(result["pdf"]), media_type="application/pdf",
                        headers={"X-Structure-Check": "passed", "Cache-Control": "no-store"})
    return result


@app.post("/analyze")
def analyze(file: UploadFile = File(...), user=Depends(auth.reviewer)):
    result = run("analyze", file)
    approvals.audit("analyzed", document=result["document"], status=result["summary"]["status"],
                    counts=result["summary"]["counts"], structure_blocked=result["structure"]["blocked"])
    return result


@app.post("/approve")
def approve(file: UploadFile = File(...), document: str = Form(...), decisions: str = Form(...), output: str = Form("text"),
            user=Depends(auth.reviewer)):
    if output != "text":
        return run("approve", file, document=document, decisions=decisions, output=output)
    # Text output is the AI input: bind it to this login session and the current official criteria.
    session = session_of(user)
    official = criteria_store.current(session)
    if not official:
        raise HTTPException(409, "공식 심사 기준을 먼저 등록하세요.")
    try:
        approved = run("approve", file, document=document, decisions=decisions, output="text")
    except HTTPException as error:
        approvals.audit("approval_rejected", document=document, status=error.status_code, reason=str(error.detail)[:120])
        raise
    record = approvals.create(session, document, json.loads(decisions), official, approved)
    return {"text": approved["text"], "lines": approved["lines"], "approval_id": record["id"],
            "text_sha256": record["text_hash"], "criteria": criteria_store.public(official)}


@app.post("/view-copy")
def view_copy(file: UploadFile = File(...), document: str = Form(...), user=Depends(auth.reviewer)):
    return run("view", file, document=document)


model_slot = threading.BoundedSemaphore(1)


def _reject(status, message, **fields):
    approvals.audit("ai_review_rejected", status=status, reason=message, **fields)
    raise HTTPException(status, message)


@app.post("/ai-review")
def ai_review(file: UploadFile = File(...), approval_id: str = Form(...), user=Depends(auth.reviewer)):
    """The only v13 route to the model. Client text or decisions are never accepted here."""
    session = session_of(user)
    record, error = approvals.lookup(approval_id, session)
    if error:
        _reject(*error)
    raw = file.file.read(10_000_001)
    if approvals.sha(raw) != record["document"]:
        _reject(409, "승인한 문서와 현재 파일이 다릅니다. 다시 분석하세요.", document=record["document"])
    official = criteria_store.current(session)
    if not official or official["hash"] != record["criteria_hash"]:
        _reject(409, "승인 이후 공식 심사 기준이 변경됐습니다. 검토 결과를 다시 생성하세요.", document=record["document"])
    if not model_slot.acquire(blocking=False):
        raise HTTPException(429, "다른 AI 심사가 진행 중입니다.")
    try:
        # Re-run the full approval check on the file with the stored decisions and require
        # the same approved text: a server-state mix-up cannot widen what reaches the model.
        again = run_raw("approve", raw, document=record["document"], decisions=json.dumps(record["decisions"]), output="text")
        if approvals.sha(again["text"]) != record["text_hash"]:
            _reject(409, "승인 본문을 다시 만들 수 없어 AI 심사를 중단했습니다.", document=record["document"])
        result = assess(record["lines"], official)
        approvals.audit("ai_review", approval=record["id"][:8], document=record["document"], model=result["model"],
                        input_sha256=result["input_sha256"], criteria_hash=official["hash"],
                        flags=sum(len(i["flags"]) for i in result["items"]))
        return result
    finally:
        model_slot.release()
