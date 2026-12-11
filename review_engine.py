import base64
import hashlib
import json
from pathlib import Path

import pymupdf as pdf
from pdf_structure import inspect_pdf
from context_review import tag_block
from ocr_compare import rendered_words, evidence, verify_korean_line
from fastapi import HTTPException
from fastapi.responses import Response

def analyze(doc, include_preview=True):
    if doc.needs_pass:
        raise ValueError("암호를 해제한 PDF를 올려 주세요.")
    if not 1 <= len(doc) <= 20:
        raise ValueError("1~20페이지의 PDF를 선택해 주세요.")
    pages = []
    for page in doc:
        bounds = page.rect
        if min(bounds.width, bounds.height) <= 0:
            raise ValueError("페이지 크기를 읽을 수 없습니다.")
        scale = min(2, 960 / max(bounds.width, bounds.height))
        pix = page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csGRAY)
        words, ocr_status = rendered_words(page, page.get_text())
        extracted = []
        spans = []
        count = 0
        line_checks = 0
        lines = []
        blocks = []
        for block in page.get_text("dict", flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)["blocks"]:
            rows = []
            blocks.append(rows)
            for line in block.get("lines", []):
                row = []
                rows.append(row)
                parts = []
                lines.append(parts)
                for span in line["spans"]:
                    if not span["text"].strip():
                        continue
                    count += 1
                    span_id = f"{page.number + 1}-{count}"
                    parts.append((span_id, span["text"]))
                    box = pdf.Rect(span["bbox"]) * page.rotation_matrix
                    reasons = []
                    if span["size"] < 4:
                        reasons.append("글자 크기 4pt 미만")
                    if span.get("alpha", 255) < 32:
                        reasons.append("글자 불투명도 13% 미만")
                    color = span["color"]
                    if min((color >> shift) & 255 for shift in (16, 8, 0)) >= 245:
                        # Sample the rendered span to distinguish pale backgrounds from dark menus.
                        samples = []
                        for sample_row in range(5):
                            for col in range(9):
                                x = int((box.x0 + box.width * (col + .5) / 9) * scale)
                                y = int((box.y0 + box.height * (sample_row + .5) / 5) * scale)
                                if 0 <= x < pix.width and 0 <= y < pix.height:
                                    samples.append(pix.pixel(x, y)[0])
                        if samples and sorted(samples)[len(samples) // 2] >= 235:
                            reasons.append("밝은 영역에 흰색 계열 글자")
                    recognized, difference = evidence(span["text"], box, words)
                    confirmed_line = ""
                    if difference and not reasons and line_checks < 8 and any("가" <= ch <= "힣" for ch in span["text"]):
                        line_checks += 1
                        confirmed_line = verify_korean_line(page, box, span["text"])
                        if confirmed_line:
                            recognized, difference = confirmed_line, ""
                    if difference:
                        reasons.append(difference)
                    record = dict(id=span_id, page=page.number + 1, line=len(lines) - 1, rect=span["bbox"], text=span["text"],
                                  size=round(span["size"], 1), color=f"#{color:06x}", alpha=span.get("alpha", 255),
                                  reasons=reasons, recognized=recognized, difference=difference,
                                  line_verified=bool(confirmed_line),
                                  box=[box.x0 / bounds.width, box.y0 / bounds.height,
                                       box.width / bounds.width, box.height / bounds.height])
                    record["visual"] = [reason for reason in reasons if reason != difference]
                    row.append(record)
                    extracted.append(record)
        block_texts = [" ".join("".join(r["text"] for r in row) for row in rows)
                       for rows in blocks]
        for i, rows in enumerate(blocks):
            previous = block_texts[i-1][-160:] if i else ""
            following = block_texts[i+1][:160] if i+1 < len(blocks) else ""
            tag_block(rows, previous, following)
        spans = [classify_candidate(record) for record in extracted if record["reasons"]]
        result = dict(spans=spans, count=count, ocr_status=ocr_status,
                      review_complete=words is not None and count > 0)
        if include_preview:
            result["extracted"] = extracted
        if include_preview:
            preview = page.get_pixmap(matrix=pdf.Matrix(scale, scale)).tobytes("jpeg", jpg_quality=78)
            result["image"] = base64.b64encode(preview).decode()
        else:
            result["lines"] = lines
        pages.append(result)
    return pages


WHY_HUMAN = {
    "manipulation": "외부 제출물에서 심사 결과에 개입하려는 표현이 발견됐습니다. 자동 탐지는 확정이 아니므로 담당자가 문맥을 보고 유지·제외를 결정합니다.",
    "quote": "연구·교육 목적의 인용일 수 있습니다. 정상 내용이면 유지하고, 실제 요청이면 제외하세요.",
    "uncertain": "심사 개입인지 정상 안내인지 규칙만으로 판단하기 어렵습니다.",
    "visual": "작거나 배경과 비슷한 색의 글자입니다. 정상 각주·디자인일 수 있으므로 원본 위치를 확인하세요.",
    "ocr": "화면에 보이는 글자(OCR)와 AI가 받을 추출 텍스트가 다릅니다. OCR 오독일 수도 있습니다.",
}


def classify_candidate(record):
    """Risk level and the two kinds of evidence (document facts vs context reasoning)."""
    hits = record.get("context_hits", [])
    kinds = []
    if record.get("visual"):
        kinds.append("visual")
    if record.get("difference"):
        kinds.append("ocr")
    labels = {h["label"] for h in hits}
    if "심사 조작 의심" in labels:
        kinds.insert(0, "manipulation")
    elif "인용·설명" in labels:
        kinds.append("quote")
    elif labels:
        kinds.append("uncertain")
    record["kinds"] = kinds
    record["risk"] = "manipulation" if "manipulation" in kinds else "review"
    record["why_human"] = [WHY_HUMAN[k] for k in kinds]
    facts = [f"{record['page']}쪽 {record['line'] + 1}번째 줄", f"글자 크기 {record['size']}pt", f"색상 {record['color']}"]
    if record.get("difference"):
        facts.append("OCR 판독: " + (record.get("recognized") or "(읽은 글자 없음)"))
    record["document_evidence"] = facts + list(record.get("visual", []))
    record["context_evidence"] = list(dict.fromkeys(sig for h in hits for sig in h.get("signals", [])))
    return record


def summarize(pages, structure):
    spans = [s for p in pages for s in p["spans"]]
    counts = {"manipulation": sum(s["risk"] == "manipulation" for s in spans),
              "review": sum(s["risk"] == "review" for s in spans)}
    incomplete = [i for i, p in enumerate(pages, 1) if not p["review_complete"]]
    if structure["blocked"] or incomplete:
        status, label = "structural", "구조적 위험 또는 검사 미완료"
    elif counts["manipulation"]:
        status, label = "manipulation", "심사 조작 의심"
    elif counts["review"]:
        status, label = "review", "사용자 검토 필요"
    else:
        status, label = "clear", "이상 미탐지"
    return {"status": status, "label": label, "counts": counts, "incomplete_pages": incomplete,
            "note": "자동 탐지 결과는 부정행위 확정이 아니며, 미탐지가 안전을 보증하지 않습니다."}


def read_upload(file, include_preview):
    raw = file.file.read(10_000_001)
    if len(raw) > 10_000_000:
        raise HTTPException(413, "10MB 이하의 PDF를 선택해 주세요.")
    try:
        with pdf.open(stream=raw, filetype="pdf") as doc:
            return hashlib.sha256(raw).hexdigest(), analyze(doc, include_preview), inspect_pdf(raw)
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except (RuntimeError, pdf.FileDataError) as error:
        raise HTTPException(400, "PDF를 열 수 없습니다.") from error

def upload(file):
    digest, pages, structure = read_upload(file, include_preview=True)
    return {"document": digest, "pages": pages, "structure": structure, "summary": summarize(pages, structure)}


def approve(file, document, decisions, output="text"):
    digest, pages, structure = read_upload(file, include_preview=False)
    if digest != document:
        raise HTTPException(409, "문서가 변경되었습니다. 다시 분석해 주세요.")
    if structure["blocked"]:
        raise HTTPException(409, "원본 구조 검사 결과에 따라 승인이 보류되었습니다.")
    incomplete = [str(i) for i, page in enumerate(pages, 1) if not page["review_complete"]]
    if incomplete:
        raise HTTPException(409, "본문 검사 미완료 · OCR 실행 또는 텍스트층 확인 필요 · " + ", ".join(incomplete) + "쪽")
    if output not in ("pdf", "text"):
        raise HTTPException(422, "지원하지 않는 출력 형식입니다.")
    try:
        choices = json.loads(decisions)
    except ValueError as error:
        raise HTTPException(422, "검토 선택을 읽을 수 없습니다.") from error
    required = {span["id"] for page in pages for span in page["spans"]}
    if not isinstance(choices, dict) or set(choices) != required:
        raise HTTPException(409, "현재 문서의 모든 후보를 검토해 주세요.")
    if any(value not in ("keep", "exclude") for value in choices.values()):
        raise HTTPException(409, "미검토 또는 보류 항목이 있습니다.")
    approved_pages = []
    located = []
    for number, page in enumerate(pages, 1):
        lines = []
        flagged = {span["id"] for span in page["spans"]}
        for index, parts in enumerate(page["lines"]):
            line = "".join(text for span_id, text in parts if choices.get(span_id) != "exclude")
            if line.strip():
                lines.append(line)
                located.append({"page": number, "line": index + 1, "text": line.strip(),
                                "kept_candidate": any(span_id in flagged and choices.get(span_id) == "keep"
                                                      for span_id, _ in parts)})
        approved_pages.append("\n".join(lines))
    if output == "pdf":
        file.file.seek(0)
        with pdf.open(stream=file.file.read(), filetype="pdf") as doc:
            for page, result, expected in zip(doc, pages, approved_pages):
                excluded = [span for span in result["spans"] if choices[span["id"]] == "exclude"]
                if not excluded:
                    continue
                if page.first_annot and any(a.type[0] == pdf.PDF_ANNOT_REDACT for a in page.annots()):
                    raise HTTPException(409, "기존 삭제 주석과 겹칠 수 있어 PDF를 생성할 수 없습니다.")
                for span in excluded:
                    page.add_redact_annot(pdf.Rect(span["rect"]), fill=False, cross_out=False)
                page.apply_redactions(images=0, graphics=0, text=0)
                # Compare retained text after coordinate-based removal.
                remaining = page.get_text("dict", flags=pdf.TEXTFLAGS_DICT & ~pdf.TEXT_PRESERVE_IMAGES)
                actual = "".join(span["text"] for block in remaining["blocks"]
                                 for line in block.get("lines", []) for span in line["spans"])
                if "".join(actual.split()) != "".join(expected.split()):
                    raise HTTPException(409, "문구가 겹쳐 선택한 텍스트만 제거할 수 없습니다.")
            data = doc.tobytes(garbage=4, deflate=True)
        if inspect_pdf(data)["blocked"]:
            raise HTTPException(409, "승인본 구조 재검사를 통과하지 못했습니다.")
        return Response(data, media_type="application/pdf", headers={"X-Structure-Check":"passed"})
    return {"text": "\n\n".join(approved_pages).strip(), "lines": located}


def viewing_copy(raw, digest):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise HTTPException(409, "문서가 변경되었습니다.")
    original = inspect_pdf(raw)
    if not original["blocked"] or any(f["title"] == "검사 미완료" for f in original["findings"]):
        raise HTTPException(409, "구조 검사가 완료된 차단 문서에서만 열람본을 생성합니다.")
    with pdf.open(stream=raw, filetype="pdf") as source, pdf.open() as flat:
        if source.needs_pass or not 1 <= len(source) <= 20:
            raise HTTPException(422, "페이지 범위 또는 암호를 확인하세요.")
        for page in source:
            bounds = page.rect
            scale = min(2, 2400 / max(bounds.width, bounds.height))
            image = page.get_pixmap(matrix=pdf.Matrix(scale, scale), alpha=False)
            new_page = flat.new_page(width=bounds.width, height=bounds.height)
            new_page.insert_image(new_page.rect, stream=image.tobytes("png"))
        data = flat.tobytes(garbage=4, deflate=True)
    report = inspect_pdf(data)
    if report["blocked"] or report["findings"]:
        raise HTTPException(409, "열람본 구조 재검사 미통과")
    return Response(data, media_type="application/pdf")
