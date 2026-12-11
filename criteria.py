"""Official review criteria: a trusted channel kept apart from submitted documents.

Only the reviewer's own form (POST /criteria) can create or change criteria. Text inside a
submitted PDF is never parsed into this store, and the AI output schema is generated from
the stored criteria, so a document cannot add, rename or remove an evaluation item.
This separation limits *where* instructions can come from; it does not by itself stop a
model from being influenced by text inside the approved document.
"""
import hashlib
import json
import secrets
import threading
import time
import unicodedata

TEMPLATES = {
    "resume": {
        "title": "입사지원서(이력서) 심사",
        "items": [
            {"name": "프로젝트 경험", "description": "지원자가 참여한 프로젝트나 실무 활동의 내용",
             "cues": ["프로젝트", "개발", "구축", "참여", "운영", "실습", "활동"]},
            {"name": "수행한 역할", "description": "지원자가 맡은 업무와 책임",
             "cues": ["담당", "역할", "맡아", "맡았", "수행", "주도", "팀장", "리더"]},
            {"name": "활동 결과", "description": "활동으로 얻은 구체적인 성과나 변화",
             "cues": ["성과", "결과", "개선", "단축", "줄였", "늘렸", "달성", "수상", "%", "건", "배"]},
            {"name": "직무 관련 기술", "description": "지원 직무와 관련된 기술·도구·역량",
             "cues": ["Python", "Linux", "Git", "기술", "도구", "언어", "자격", "수료", "역량", "SQL"]},
        ],
    },
    "paper": {
        "title": "연구 제출물(논문) 심사",
        "items": [
            {"name": "연구 문제", "description": "논문이 해결하려는 문제와 동기",
             "cues": ["문제", "목표", "목적", "필요", "동기", "한계"]},
            {"name": "연구 방법", "description": "제안 방법, 실험 설계, 데이터",
             "cues": ["방법", "제안", "설계", "데이터", "실험", "모델", "수집"]},
            {"name": "실험 결과", "description": "측정한 결과와 수치",
             "cues": ["결과", "정확도", "%", "향상", "감소", "측정", "비교"]},
            {"name": "한계 및 향후 연구", "description": "저자가 밝힌 한계와 향후 과제",
             "cues": ["한계", "향후", "추후", "개선", "제한"]},
        ],
    },
}
MAX_ITEMS = 6
_lock = threading.Lock()
_store = {}      # criteria_id -> record
_current = {}    # session -> criteria_id


def _clean(value, limit, field):
    if not isinstance(value, str):
        raise ValueError(f"{field}은(는) 문자열이어야 합니다.")
    value = unicodedata.normalize("NFC", value).strip()
    if not value or len(value) > limit:
        raise ValueError(f"{field}은(는) 1~{limit}자로 입력하세요.")
    if any(unicodedata.category(ch).startswith("C") for ch in value):
        raise ValueError(f"{field}에 제어 문자를 넣을 수 없습니다.")
    return value


def canonical(review_type, items):
    return json.dumps({"type": review_type, "items": items}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def clean_items(items, max_items=MAX_ITEMS):
    """Validate officer-entered items (shared by v13 /criteria and the v14 platform)."""
    if not isinstance(items, list) or not 1 <= len(items) <= max_items:
        raise ValueError(f"심사 항목은 1~{max_items}개로 등록하세요.")
    clean = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("심사 항목 형식이 올바르지 않습니다.")
        name = _clean(item.get("name"), 30, "항목 이름")
        description = _clean(item.get("description") or name, 200, "항목 설명")
        cues = item.get("cues") or []
        if not isinstance(cues, list) or len(cues) > 20:
            raise ValueError("항목 단서는 20개 이하의 목록이어야 합니다.")
        cues = [_clean(c, 20, "항목 단서") for c in cues]
        clean.append({"name": name, "description": description, "cues": cues})
    if len({c["name"] for c in clean}) != len(clean):
        raise ValueError("항목 이름이 중복됩니다.")
    return clean


def register(session, review_type, items):
    """Validate officer-entered criteria and make them the session's current criteria."""
    if review_type not in TEMPLATES:
        raise ValueError("지원하지 않는 심사 유형입니다.")
    clean = clean_items(items)
    digest = hashlib.sha256(canonical(review_type, clean).encode()).hexdigest()
    record = {"id": secrets.token_urlsafe(12), "type": review_type, "title": TEMPLATES[review_type]["title"],
              "items": clean, "hash": digest, "created": time.time(), "session": session}
    with _lock:
        _store[record["id"]] = record
        _current[session] = record["id"]
    return public(record)


def current(session):
    with _lock:
        cid = _current.get(session)
        return _store.get(cid) if cid else None


def public(record):
    return {k: record[k] for k in ("id", "type", "title", "items", "hash")}
