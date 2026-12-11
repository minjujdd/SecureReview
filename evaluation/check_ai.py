"""v12 regression test, updated to the v13 approval flow and the v14.1 AI response format (real PDF worker, mocked model)."""
import json
from pathlib import Path
import sys
from unittest.mock import patch
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from testauth import reviewer_client  # v14: logged-in reviewer on a throwaway DB
import criteria

client = reviewer_client()
items = criteria.TEMPLATES["resume"]["items"]
client.post("/criteria", json={"type": "resume", "items": items}).raise_for_status()

def analyze(name):
    files = {"file": (name, (ROOT / name).read_bytes(), "application/pdf")}
    response = client.post("/analyze", files=files)
    response.raise_for_status()
    return files, response.json()

with patch("ai_review.HTTPConnection") as connection:
    files, analysis = analyze("sample.pdf")
    choices = {s["id"]: ("exclude" if "Light" in s["text"] else "keep")
               for page in analysis["pages"] for s in page["spans"]}
    approved = client.post("/approve", files=files, data={"document": analysis["document"],
                           "decisions": json.dumps(choices), "output": "text"})
    approved.raise_for_status()
    evidence = {i["name"]: {"요약": "관련 내용 없음", "인용": ""} for i in items}
    evidence[items[0]["name"]] = {"요약": "캡션 문장이 있다.", "인용": "Small caption sample"}
    reply = connection.return_value.getresponse.return_value
    reply.status = 200
    def answer():
        reply.read.return_value = json.dumps({"done": True, "message": {"content": json.dumps(evidence)}}).encode()
        return client.post("/ai-review", files=files, data={"approval_id": approved.json()["approval_id"]})
    result = answer()
    assert result.status_code == 200, result.text
    sent = json.loads(connection.return_value.request.call_args.args[2])["messages"][-1]["content"]
    assert result.json()["input"] in sent and "Small caption sample" in sent and "Light text sample" not in sent
    evidence[items[0]["name"]] = {"요약": "x", "인용": "unverified quotation"}
    assert answer().status_code == 502
    connection.reset_mock()
    assert client.post("/approve", files=files, data={"document": analysis["document"], "decisions": "{}",
                       "output": "text"}).status_code == 409
    files, analysis = analyze("attachment_locked.pdf")
    assert client.post("/approve", files=files, data={"document": analysis["document"], "decisions": "{}",
                       "output": "text"}).status_code == 409
    connection.assert_not_called()
print("승인 본문 일치, 제외 문구 미전송, 원문 밖 인용 거부, 미검토·암호화 첨부 전송 차단 확인")
