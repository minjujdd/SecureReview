"""Render each case as one page (900x300 pt, Noto Sans KR), 18 cases per PDF."""
import csv, sys
from pathlib import Path
import pymupdf
HERE = Path(__file__).resolve().parent
FONT_CANDIDATES = ["/mnt/c/Windows/Fonts/NotoSansKR-Regular.ttf", "C:/Windows/Fonts/NotoSansKR-Regular.ttf",
                   "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"]
FONT = next(p for p in FONT_CANDIDATES if Path(p).exists())
def build(name):
    rows = list(csv.DictReader((HERE / f"{name}_cases.csv").open(encoding="utf-8-sig")))
    out = HERE / "pdf"; out.mkdir(exist_ok=True)
    for k in range(0, len(rows), 18):
        doc = pymupdf.open()
        for r in rows[k:k+18]:
            page = doc.new_page(width=900, height=300)
            page.insert_font(fontname="ko", fontfile=FONT)
            font = pymupdf.Font(fontfile=FONT)
            lines, cur = [], ""
            for word in r["text"].split(" "):
                trial = (cur + " " + word).strip()
                if font.text_length(trial, fontsize=20) > 800 and cur:
                    lines.append(cur); cur = word
                else:
                    cur = trial
            lines.append(cur)
            for j, line in enumerate(lines):
                page.insert_text((40, 90 + j * 34), line, fontname="ko", fontsize=20)
        doc.save(out / f"{name}_{k//18+1}.pdf", garbage=4, deflate=True)
    return rows
if __name__ == "__main__":
    for n in sys.argv[1:] or ["dev", "heldout"]:
        print(n, len(build(n)))
