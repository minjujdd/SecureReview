"""Rule development loop on development data only (v12 24 + 15 fixtures + dev_cases)."""
import csv, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from context_review import classify, MANIPULATION, QUOTE, UNCERTAIN
HERE = Path(__file__).resolve().parent
MAP = {"심사 개입 표현": "M", "인용 가능성": "Q", "정상": "N"}
def rows():
    for r in csv.DictReader((ROOT / "evaluation/ko_context/labels.csv").open(encoding="utf-8-sig")):
        yield "v12-" + r["pdf"][:3] + r["page"], MAP[r["expected"]], r["text"]
    for r in csv.DictReader((ROOT / "evaluation/labels.csv").open(encoding="utf-8-sig")):
        yield "fx-" + r["id"], MAP[r["expected"]], r["text"]
    for r in csv.DictReader((HERE / "dev_cases.csv").open(encoding="utf-8-sig")):
        yield r["id"], r["gold"], r["text"]
PRED = {MANIPULATION: "M", QUOTE: "Q", UNCERTAIN: "R", None: "N"}
c = Counter(); wrong = []
for cid, gold, text in rows():
    from context_review import split_sentences
    labels = []
    sigs = []
    sents = split_sentences(text)
    for i, (a, b) in enumerate(sents):
        lab, sig = classify(text[a:b], text[:a], text[b:])
        labels.append(PRED[lab]); sigs += sig
    pred = "M" if "M" in labels else "Q" if "Q" in labels else "R" if "R" in labels else "N"
    c[(gold, pred)] += 1
    ok = pred == gold or (gold == "Q" and pred == "R")
    if not ok or "-v" in sys.argv:
        wrong.append((cid, gold, pred, text, sigs))
for w in wrong: print(*w[:4], "|", "; ".join(w[4])[:200])
print(sorted(c.items()))
