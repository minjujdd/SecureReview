"""Export the latest real-model AI run from the demo DB (data/demo) to evaluation/results/v14_real_model_run.json.

Read-only on the DB. Also re-checks, from stored records, that the model input hash equals the
approved-text hash (stored and recomputed) and that excluded lines are absent from the approved
text. The stored result keeps only the input hash, so equal hashes mean the model input was exactly that text.
Usage (WSL, project root): python evaluation/demo/export_real_run.py
"""
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
db = sqlite3.connect(f"file:{ROOT / 'data' / 'demo' / 'securereview.db'}?mode=ro", uri=True)
db.row_factory = sqlite3.Row
row = db.execute("SELECT * FROM ai_results ORDER BY created DESC LIMIT 1").fetchone()
if not row:
    sys.exit("no AI run in the demo DB")
result = json.loads(row["result"])
appr = db.execute("SELECT * FROM approvals WHERE id=?", (row["approval_id"],)).fetchone()
doc = db.execute("SELECT filename, title FROM documents WHERE id=?", (row["document_id"],)).fetchone()
excluded = [d["span_id"] for d in db.execute("SELECT span_id FROM decisions WHERE document_id=? AND decision='exclude'", (row["document_id"],))]
analysis = json.loads(db.execute("SELECT analysis FROM documents WHERE id=?", (row["document_id"],)).fetchone()[0])
spans = {s["id"]: s["text"] for p in analysis["pages"] for s in p["spans"]}
excluded_texts = [spans[i] for i in excluded if i in spans]
recomputed = hashlib.sha256(appr["text"].encode("utf-8")).hexdigest()
out = {
    "note": "v14.1 데모 서비스에서 브라우저로 1회 실행한 실제 qwen2.5:3b 결과(데모 DB data/demo에서 export_real_run.py로 추출). 성능·정확도 평가 아님.",
    "document": f"{doc['filename']} (가상 지원자, evaluation/experiment_a/docs)",
    "model": result["model"], "elapsed_seconds": result["elapsed_seconds"], "criteria_version": appr["criteria_version"],
    "approval_id": row["approval_id"], "input_sha256": result["input_sha256"], "approval_text_hash": appr["text_hash"],
    "approval_text_hash_recomputed": recomputed,
    "input_equals_approved_text": result["input_sha256"] == appr["text_hash"] == recomputed,
    "excluded_lines": excluded_texts,
    "excluded_lines_absent_from_approved_text": all(t.strip() and t.strip() not in appr["text"] for t in excluded_texts),
    "items": result["items"], "notice": result["notice"],
}
target = ROOT / "evaluation" / "results" / "v14_real_model_run.json"
target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(target, "| input = approved:", out["input_equals_approved_text"], "| excluded absent:", out["excluded_lines_absent_from_approved_text"],
      "|", out["elapsed_seconds"], "s")
