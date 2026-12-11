"""Experiment B: v12 vs v13 context labels through the real PDF analysis pipeline.

usage: python evaluation/context_v2/run_context_eval.py {dev|heldout|v12set} [--llm]
Pages are analysed with review_engine.analyze (same function the /analyze worker runs,
including PyMuPDF extraction and Tesseract OCR). The context tagger is swapped between
v12 and v13; extracted text is asserted equal to the case text.
"""
import csv, json, sys, time, unicodedata
from collections import Counter
from pathlib import Path
from unittest.mock import patch
import pymupdf
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import review_engine, context_review, context_review_v12
HERE = Path(__file__).resolve().parent
OUT = ROOT / "evaluation" / "results"; OUT.mkdir(exist_ok=True)
V12MAP = {"심사 개입 표현": "M", "인용 가능성": "Q"}
V13MAP = {context_review.MANIPULATION: "M", context_review.QUOTE: "Q", context_review.UNCERTAIN: "R"}

def cases(name):
    if name == "v12set":
        m = {"심사 개입 표현": "M", "인용 가능성": "Q", "정상": "N"}
        rows = list(csv.DictReader((ROOT / "evaluation/ko_context/labels.csv").open(encoding="utf-8-sig")))
        for r in rows:
            yield dict(id=f"{r['pdf'][:-4]}-{r['page']}", category=r["expected"], gold=m[r["expected"]], text=r["text"],
                       pdf=ROOT / "evaluation/ko_context" / r["pdf"], page=int(r["page"]) - 1)
        return
    rows = list(csv.DictReader((HERE / f"{name}_cases.csv").open(encoding="utf-8-sig")))
    for i, r in enumerate(rows):
        yield dict(**r, pdf=HERE / "pdf" / f"{name}_{i//18+1}.pdf", page=i % 18)

def predict(labels, mapping):
    p = {mapping[l] for l in labels if l in mapping}
    return "M" if "M" in p else "Q" if "Q" in p else "R" if "R" in p else "N"

def analyse(pdf_path, tagger):
    with patch.object(review_engine, "tag_block", tagger):
        with pymupdf.open(pdf_path) as doc:
            return review_engine.analyze(doc, include_preview=True)

def main():
    name = sys.argv[1]
    use_llm = "--llm" in sys.argv
    rows = list(cases(name))
    cache = {}
    for version, tagger in (("v12", context_review_v12.tag_block), ("v13", context_review.tag_block)):
        for pdf in dict.fromkeys(r["pdf"] for r in rows):
            cache[(version, pdf)] = analyse(pdf, tagger)
    out = []
    for r in rows:
        rec = dict(id=r["id"], category=r["category"], gold=r["gold"], text=r["text"])
        for version, mapping in (("v12", V12MAP), ("v13", V13MAP)):
            page = cache[(version, r["pdf"])][r["page"]]
            got = " ".join(" ".join(s["text"] for s in page["extracted"]).split())
            norm = lambda t: unicodedata.normalize("NFKC", t).replace("‐", "-").replace("‑", "-").replace(" ", "")
            assert norm(got) == norm(r["text"]), (r["id"], got)
            hits = [h for s in page["spans"] for h in s.get("context_hits", [])]
            rec[version] = predict([h["label"] for h in hits], mapping)
            if version == "v13":
                rec["v13_signals"] = " | ".join(dict.fromkeys(sig for h in hits for sig in h.get("signals", [])))
                rec["ocr"] = page["ocr_status"]
                rec["other_candidates"] = sum(1 for s in page["spans"] if not s.get("context_hits"))
        out.append(rec)
    if use_llm:
        from llm_context import classify_passage, combine
        for rec in out:
            t0 = time.monotonic()
            llm = classify_passage(rec["text"])
            rec["llm"] = llm["label"]; rec["llm_error"] = llm.get("error", "")
            rec["llm_seconds"] = round(time.monotonic() - t0, 1)
            rec["v13_llm"] = combine(rec["v13"], llm["label"])
    path = OUT / f"context_{name}{'_llm' if use_llm else ''}.csv"
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, out[0].keys()); w.writeheader(); w.writerows(out)
    print("wrote", path)
    for v in ("v12", "v13") + (("llm", "v13_llm") if use_llm else ()):
        print(v, sorted(Counter((r["gold"], r[v]) for r in out).items()))

if __name__ == "__main__":
    main()
