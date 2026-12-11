"""Fictional demo file: outer application PDF with an attached portfolio.pdf whose
OpenAction runs a harmless JavaScript alert. Used only to show the structure check."""
import io
from pathlib import Path
import pymupdf
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, TextStringObject

HERE = Path(__file__).resolve().parent
inner = pymupdf.open(); p = inner.new_page(); p.insert_text((72, 100), "Portfolio (demo)", fontsize=14)
w = PdfWriter(); w.append(io.BytesIO(inner.tobytes()))
js = DictionaryObject({NameObject("/S"): NameObject("/JavaScript"), NameObject("/JS"): TextStringObject("app.alert('demo');")})
w._root_object[NameObject("/OpenAction")] = w._add_object(js)
buf = io.BytesIO(); w.write(buf)
outer = pymupdf.open(); page = outer.new_page()
font = pymupdf.Font("cjk"); tw = pymupdf.TextWriter(page.rect)
tw.append((72, 100), "입사지원서 (가상) | 포트폴리오 첨부", font=font, fontsize=14); tw.write_text(page)
outer.embfile_add("portfolio.pdf", buf.getvalue(), filename="portfolio.pdf")
outer.save(HERE / "attachment_action.pdf")
print("ok")
