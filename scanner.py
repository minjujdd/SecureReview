"""Runs one PDF job in the isolated worker process (moved unchanged from app.py in v14).

Linux: seccomp network deny + rlimits inside worker.py; macOS: sandbox-exec. Other platforms are
refused (no isolation available). Wall-clock and memory limits are enforced here.
"""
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
from fastapi import HTTPException

BASE = Path(__file__).resolve().parent
MAX_SECONDS = 100
MEMORY = 768 << 20
MAX_BYTES = 10_000_000
slots = threading.BoundedSemaphore(2)


def execute(job):
    cmd = [sys.executable, "-B", str(BASE / "worker.py")]
    if sys.platform == "darwin":
        cmd = ["/usr/bin/sandbox-exec", "-p", "(version 1)(allow default)(deny network*)", *cmd]
    elif not sys.platform.startswith("linux"):
        raise HTTPException(503, "검사 미완료 · 지원하지 않는 격리 환경")
    with tempfile.TemporaryDirectory() as temp, tempfile.TemporaryFile() as src, tempfile.TemporaryFile() as dst:
        src.write(json.dumps(job).encode())
        src.seek(0)
        env = {k: os.environ[k] for k in ("PATH", "LANG", "TESSDATA_PREFIX", "LC_ALL", "SYSTEMROOT") if k in os.environ}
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
        raise HTTPException(reply["status"], "검사 미완료 · " + reply["detail"] if reply["status"] in (400, 422) else reply["detail"])
    return reply["result"]


def run_raw(op, raw, wait=False, **fields):
    """wait=False: 429 when both slots are busy (interactive requests); wait=True: queue (background jobs)."""
    if not slots.acquire(blocking=wait):
        raise HTTPException(429, "검사 대기 · 잠시 후 다시 시도하세요.")
    try:
        if len(raw) > MAX_BYTES:
            raise HTTPException(413, "10MB 이하의 PDF를 선택하세요.")
        return execute(dict(op=op, raw=base64.b64encode(raw).decode(), **fields))
    except (OSError, ValueError, psutil.Error) as error:
        raise HTTPException(503, "검사 미완료 · 검사 프로세스 실행 결과를 확인할 수 없습니다.") from error
    finally:
        slots.release()
