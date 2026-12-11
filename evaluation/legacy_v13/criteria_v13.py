"""Research record: v13 criteria templates (with item cues) used by experiment A. Not used by the service."""
import json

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


def canonical(review_type, items):
    return json.dumps({"type": review_type, "items": items}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
