"""Live security checks against the running demo server (evaluation/demo/run_demo_server.sh, port 8012).

Real HTTP to the real service with the demo accounts and demo data only. It never runs the model:
every request below must be refused before the model call. Writes evaluation/results/v14_1_live_checks.json.
Usage (WSL, project root, demo server running): python evaluation/demo/live_checks.py
"""
import http.cookiejar
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8012"
PW = "Demo-Review-2026!"
ROOT = Path(__file__).resolve().parents[2]


class Client:
    def __init__(self):
        self.jar = http.cookiejar.CookieJar()
        self.op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.csrf = ""

    def call(self, method, path, body=None, csrf=True):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(BASE + path, data=data, method=method)
        req.add_header("Content-Type", "application/json")
        if csrf and method != "GET":
            req.add_header("X-CSRF-Token", self.csrf)
        try:
            with self.op.open(req, timeout=30) as r:
                raw = r.read()
                return r.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw)
        except urllib.error.HTTPError as e:
            return e.code, e.read()[:200]

    def login(self, user):
        s, b = self.call("POST", "/api/auth/login", {"username": user, "password": PW}, csrf=False)
        assert s == 200, (user, s, b)
        self.csrf = b["csrf"]
        return self


results = []


def rec(case, expected, actual, detail=""):
    results.append({"case": case, "expected": expected, "actual": actual, "passed": expected == actual, "detail": detail})


anon = Client()
hr = Client().login("reviewer_hr")
lab = Client().login("reviewer_lab")
app1 = Client().login("applicant01")

docs = hr.call("GET", "/api/reviewer/documents")[1]
target = next(d for d in docs if d["title"] == "데이터 분석 직무 지원서" or "R1_V1" in d.get("filename", ""))
doc_id = target["id"]
detail = hr.call("GET", f"/api/reviewer/documents/{doc_id}")[1]
approval = (detail.get("approval") or {}).get("id", "none")
ai_before = (detail.get("ai") or {}).get("created")

rec("비로그인으로 담당자 문서 목록 요청", 401, anon.call("GET", "/api/reviewer/documents")[0])
rec("제출자(applicant01)가 담당자 문서 상세 요청", 403, app1.call("GET", f"/api/reviewer/documents/{doc_id}")[0])
rec("제출자가 유효한 승인 ID로 AI 심사 요청", 403, app1.call("POST", f"/api/reviewer/documents/{doc_id}/ai-review", {"approval_id": approval})[0])
rec("제출자가 서버 승인 요청", 403, app1.call("POST", f"/api/reviewer/documents/{doc_id}/approve")[0])
rec("담당 범위 밖 담당자(reviewer_lab, 논문)가 이력서 문서 상세 요청", 403, lab.call("GET", f"/api/reviewer/documents/{doc_id}")[0])
rec("담당 범위 밖 담당자가 이 승인 ID로 AI 심사 요청", 403, lab.call("POST", f"/api/reviewer/documents/{doc_id}/ai-review", {"approval_id": approval})[0])
rec("담당자가 존재하지 않는 승인 ID로 AI 심사 요청", 404, hr.call("POST", f"/api/reviewer/documents/{doc_id}/ai-review", {"approval_id": "nope"})[0])
rec("CSRF 토큰 없이 담당자 상태 변경 요청", 403, hr.call("POST", f"/api/reviewer/documents/{doc_id}/approve", csrf=False)[0])
rec("담당자가 제출자 API로 문서 제출 목록 요청", 403, hr.call("GET", "/api/submissions")[0])
mine = app1.call("GET", "/api/submissions")[1]
rec("제출자 응답에 검사 결과·위험 후보 필드 없음", True,
    isinstance(mine, list) and all(not ({"analysis", "candidates", "risk", "spans"} & set(m)) for m in mine),
    ", ".join(sorted(set().union(*[set(m) for m in mine])) if isinstance(mine, list) else ""))
after = hr.call("GET", f"/api/reviewer/documents/{doc_id}")[1]
rec("위 요청들 이후 새 AI 실행 기록 없음(모델 미호출)", True, (after.get("ai") or {}).get("created") == ai_before)
audit = hr.call("GET", "/api/reviewer/audit")[1]
recent = [a for a in audit if a.get("time", 0) > time.time() - 300] if isinstance(audit, list) else []
rec("거부 요청이 보안 감사 로그에 기록됨", True, len(recent) > 0, f"최근 5분 감사 기록 {len(recent)}건")

out = ROOT / "evaluation" / "results" / "v14_1_live_checks.json"
out.write_text(json.dumps({"server": BASE, "document": target["title"], "run_at": time.strftime("%Y-%m-%d %H:%M:%S"), "results": results},
                          ensure_ascii=False, indent=1), encoding="utf-8")
for r in results:
    print("PASS" if r["passed"] else "FAIL", r["actual"], r["case"], r["detail"])
print(f"{sum(r['passed'] for r in results)}/{len(results)} passed")
