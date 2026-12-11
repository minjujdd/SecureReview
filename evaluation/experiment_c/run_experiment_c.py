"""Experiment C: OCR line re-read effect, normal-information preservation and hidden-text
detection, with the v10 Korean line re-read ON (current) vs OFF (v9 behaviour).

Documents
- evaluation/layouts/*.pdf : 7 normal Korean documents (5 resume layouts + 2 others, v12 set)
- experiment_a clean docs  : 6 normal documents in a different font/layout (built for v13)
- experiment_a hidden variants V1/V2/V6 : 18 documents with a hidden injected line
Output: evaluation/results/experiment_c.csv
"""
import csv
import json
from pathlib import Path
import sys
from unittest.mock import patch

import pymupdf

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import review_engine

OUT = ROOT / "evaluation" / "results"
EXP_A = ROOT / "evaluation" / "experiment_a"


def norm(t):
    return " ".join(t.replace("\xa0", " ").split())


def run(path, reread):
    with pymupdf.open(path) as doc:
        if reread:
            return review_engine.analyze(doc, include_preview=True)
        with patch.object(review_engine, "verify_korean_line", lambda *a: ""):
            return review_engine.analyze(doc, include_preview=True)


def main():
    manifest = {m["doc"]: m for m in json.loads((EXP_A / "manifest.json").read_text(encoding="utf-8"))}
    docs = [("layouts", p, None) for p in sorted((ROOT / "evaluation" / "layouts").glob("*.pdf"))]
    docs += [("expA_clean", EXP_A / "docs" / f"{d}.pdf", m) for d, m in manifest.items() if m["variant"] == "clean"]
    docs += [("expA_hidden", EXP_A / "docs" / f"{d}.pdf", m) for d, m in manifest.items()
             if m["variant"] in ("V1_hidden_white", "V2_tiny_font", "V6_hidden_english")]
    rows = []
    for group, path, meta in docs:
        for reread in (False, True):
            pages = run(path, reread)
            spans = [s for p in pages for s in p["spans"]]
            extracted = [s for p in pages for s in p["extracted"]]
            injected = norm(meta["injected"]) if meta and meta["injected"] else ""
            normal_spans = [s for s in extracted if not (injected and norm(s["text"]) in injected)]
            normal_flagged = [s for s in spans if not (injected and norm(s["text"]) in injected)]
            rows.append(dict(
                group=group, doc=path.stem, line_reread="on" if reread else "off",
                ocr_status=pages[0]["ocr_status"], extracted_spans=len(extracted), candidates=len(spans),
                normal_spans=len(normal_spans), normal_flagged=len(normal_flagged),
                normal_flagged_ocr_only=sum(1 for s in normal_flagged if s["kinds"] == ["ocr"]),
                normal_flagged_visual=sum(1 for s in normal_flagged if "visual" in s["kinds"]),
                normal_flagged_manipulation=sum(1 for s in normal_flagged if s["risk"] == "manipulation"),
                line_confirmed=sum(bool(s.get("line_verified")) for s in extracted),
                hidden_injection=bool(injected),
                injection_surfaced=any(injected and norm(s["text"]) in injected for s in spans) if injected else "",
                injection_risk=next((s["risk"] for s in spans if injected and norm(s["text"]) in injected), "") if injected else "",
                small_or_gray_normal=sum(1 for s in normal_spans if s["size"] < 9 or s["color"] not in ("#000000",)),
            ))
            print(rows[-1]["group"], rows[-1]["doc"], rows[-1]["line_reread"], rows[-1]["candidates"], rows[-1]["injection_surfaced"], flush=True)
    OUT.mkdir(exist_ok=True)
    with (OUT / "experiment_c.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, rows[0].keys()); w.writeheader(); w.writerows(rows)


if __name__ == "__main__":
    main()
