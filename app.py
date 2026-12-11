import base64
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import tempfile
import threading
import time

import psutil
import secrets

from fastapi import Body, Cookie, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, JSONResponse, Response

import approvals
import criteria as criteria_store

BASE = Path(__file__).resolve().parent
MAX_SECONDS = 100
MEMORY = 768 << 20
slots = threading.BoundedSemaphore(2)
app = FastAPI(title="SecureReview")


SESSION = "sr_session"


def _new_session(response):
    token = secrets.token_urlsafe(24)
    response.set_cookie(SESSION, token, httponly=True, samesite="strict")
    return token


@app.get("/")
def home(sr_session: str | None = Cookie(None)):
    response = FileResponse(BASE / "index.html")
    if not sr_session:
        _new_session(response)
    return response


@app.get("/session")
def session_info(sr_session: str | None = Cookie(None)):
    """Issue a reviewer session cookie for API clients (tests). The page gets one on GET /."""
    response = JSONResponse({"session": "active"})
    if not sr_session:
        _new_session(response)
    return response


def require_session(token):
    if not token or not 16 <= len(token) <= 64:
        raise HTTPException(401, "검토 세션이 없습니다. 화면을 새로 고친 뒤 다시 시도하세요.")
    return token


@app.get("/criteria/templates")
def criteria_templates():
    return criteria_store.TEMPLATES


@app.get("/criteria")
def criteria_current(sr_session: str | None = Cookie(None)):
    record = criteria_store.current(require_session(sr_session))
    return criteria_store.public(record) if record else None


@app.post("/criteria")
def criteria_register(payload: dict = Body(...), sr_session: str | None = Cookie(None)):
    session = require_session(sr_session)
    try:
        record = criteria_store.register(session, payload.get("type"), payload.get("items"))
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    approvals.audit("criteria_registered", type=record["type"], criteria_hash=record["hash"],
                    items=[i["name"] for i in record["items"]])
    return record


def execute(job):
    cmd = [sys.executable, "-B", str(BASE / "worker.py")]
    if sys.platform == "darwin":
        cmd = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)", *cmd]
    elif not sys.platform.startswith("linux"):
        raise HTTPException(503, "검사 미완료 · 지원하지 않는 격리 환경")
    with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryFile() as src, tempfile.TemporaryFile() as dst:
        src.write(json.dumps(job).encode())
        src.seek(0)
        env = {k:os.environ[k] for k in ("PATH","LANG","TESSDATA_PREFIX","LC_ALL","SYSTEMROOT") if k in os.environ}
        env.update(TMPDIR=temp, HOME=temp, PYTHONUTF8="1", OMP_THREAD_LIMIT="1")
        proc = subprocess.Popen(cmd, cwd=temp, env=env, stdin=src, stdout=dst,
                                stderr=subprocess.DEVNULL, start_new_session=True)
        try:
            root = psutil.Process(proc.pid)
            end = time.monotonic() + MAX_SECONDS
            while proc.poll() is None:
                if time.monotonic() > end:
                    raise HTTPException(504, "검사 미완료 · 제한 시간 초과")
                try:
                    rss = sum(p.memory_info().rss for p in [root, *root.children(recursive=True)])
                    if rss > MEMORY:
                        raise HTTPException(503, "검사 미완료 · 메모리 한도 초과")
                except psutil.NoSuchProcess:
                    pass
                time.sleep(.08)
            if proc.returncode or dst.tell() > 64 << 20:
                raise HTTPException(503, "검사 미완료 · 검사 프로세스 또는 격리 설정 확인 필요")
            dst.seek(0)
            reply = json.load(dst)
        finally:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
    if "status" in reply:
        raise HTTPException(reply["status"], "검사 미완료 · "+reply["detail"] if reply["status"] in (400,422) else reply["detail"])
    return reply["result"]


def run(op, file, **fields):
    if not slots.acquire(blocking=False):
        raise HTTPException(429, "검사 대기 · 잠시 후 다시 시도하세요.")
    try:
        raw = file.file.read(10_000_001)
        if len(raw)>10_000_000:
            raise HTTPException(413, "10MB 이하의 PDF를 선택하세요.")
        result = execute(dict(op=op, raw=base64.b64encode(raw).decode(), **fields))
        if "pdf" in result:
            return Response(base64.b64decode(result["pdf"]), media_type="application/pdf",
                            headers={"X-Structure-Check":"passed","Cache-Control":"no-store"})
        return result
    except (OSError, ValueError, psutil.Error) as error:
        raise HTTPException(503, "검사 미완료 · 검사 프로세스 실행 결과를 확인할 수 없습니다.") from error
    finally:
        slots.release()


@app.post("/analyze")
def analyze(file: UploadFile = File(...)):
    result = run("analyze",file)
    approvals.audit("analyzed", document=result["document"], status=result["summary"]["status"],
                    counts=result["summary"]["counts"], structure_blocked=result["structure"]["blocked"])
    return result


@app.post("/approve")
def approve(file: UploadFile = File(...), document:str=Form(...), decisions:str=Form(...), output:str=Form("text"),
            sr_session: str | None = Cookie(None)):
    if output != "text":
        return run("approve",file,document=document,decisions=decisions,output=output)
    # Text output is the AI input: bind it to this session and the current official criteria.
    session = require_session(sr_session)
    official = criteria_store.current(session)
    if not official:
        raise HTTPException(409, "공식 심사 기준을 먼저 등록하세요.")
    try:
        approved = run("approve",file,document=document,decisions=decisions,output="text")
    except HTTPException as error:
        approvals.audit("approval_rejected", document=document, status=error.status_code, reason=str(error.detail)[:120])
        raise
    record = approvals.create(session, document, json.loads(decisions), official, approved)
    return {"text": approved["text"], "lines": approved["lines"], "approval_id": record["id"],
            "text_sha256": record["text_hash"], "criteria": criteria_store.public(official)}


@app.post("/view-copy")
def view_copy(file: UploadFile = File(...), document:str=Form(...)):
    return run("view",file,document=document)


from ai_review import assess

model_slot = threading.BoundedSemaphore(1)


def _reject(status, message, **fields):
    approvals.audit("ai_review_rejected", status=status, reason=message, **fields)
    raise HTTPException(status, message)


@app.post("/ai-review")
def ai_review(file: UploadFile = File(...), approval_id: str = Form(...), sr_session: str | None = Cookie(None)):
    """The only route to the model. Client text or decisions are never accepted here."""
    session = require_session(sr_session)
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
        file.file.seek(0)
        again = run("approve", file, document=record["document"], decisions=json.dumps(record["decisions"]), output="text")
        if approvals.sha(again["text"]) != record["text_hash"]:
            _reject(409, "승인 본문을 다시 만들 수 없어 AI 심사를 중단했습니다.", document=record["document"])
        result = assess(record["lines"], official)
        approvals.audit("ai_review", approval=record["id"][:8], document=record["document"], model=result["model"],
                        input_sha256=result["input_sha256"], criteria_hash=official["hash"],
                        flags=sum(len(i["flags"]) for i in result["items"]))
        return result
    finally:
        model_slot.release()
