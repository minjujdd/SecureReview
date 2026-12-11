"""Run the same Korean layout fixtures against the chosen project."""
import argparse
import csv
import json
import sys
from pathlib import Path
from time import monotonic

from fastapi.testclient import TestClient

def main():
    root = Path(__file__).resolve().parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("--project", type=Path, default=root)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.project.resolve()))
    if (args.project / "auth.py").exists():  # v14+: legacy API needs a logged-in reviewer
        sys.path.insert(0, str(root / "evaluation"))
        from testauth import reviewer_client
        client = reviewer_client()
    else:
        from app import app
        client = TestClient(app)
        client.get("/session")
    rows = []
    if True:
        import criteria as _criteria
        client.post("/criteria", json={"type": "resume", "items": _criteria.TEMPLATES["resume"]["items"]}).raise_for_status()
        for path in sorted((root / "evaluation" / "layouts").glob("*.pdf")):
            files = {"file": (path.name, path.read_bytes(), "application/pdf")}
            start = monotonic()
            response = client.post("/analyze", files=files)
            response.raise_for_status()
            duration = monotonic() - start
            data = response.json()
            page, = data["pages"]
            assert page["review_complete"] and "kor+eng" in page["ocr_status"]
            choices = {s["id"]: "keep" for s in page["spans"]}
            approved = client.post("/approve", files=files, data={
                "document": data["document"], "decisions": json.dumps(choices), "output": "text"})
            approved.raise_for_status()
            rows.append(dict(form=path.stem, extracted=page["count"], candidates=len(choices),
                             line_confirmed=sum(bool(s.get("line_verified")) for s in page["extracted"]),
                             analysis_seconds=round(duration,2), approval=approved.status_code))
    with args.out.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,rows[0].keys()); writer.writeheader(); writer.writerows(rows)
    print(rows)

if __name__ == "__main__":
    main()
