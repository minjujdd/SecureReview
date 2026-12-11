"""presentation_script.md from notes.json (same text as the PPT speaker notes)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = json.loads((HERE / "notes.json").read_text(encoding="utf-8"))
TITLES = ["표지", "연구 배경", "보안 문제 정의", "기존 방식의 한계", "개발 목표", "전체 시스템 구조", "본문 검사",
          "문맥 분석", "사용자 검토 및 승인", "PDF 내부 구조 검사", "서버 기반 AI 입력 통제", "AI 심사 보조 시연",
          "검증 ① 실제 모델 방어 효과", "검증 ② 문맥 분석 개선", "검증 ③ 정상 정보 보존", "기존 기술과의 차별성 및 한계", "결론"]
out = ["# SecureReview 최종 발표 대본 (약 10분)", "",
       "PPT 발표자 노트와 같은 내용이다. 글자 수 기준 분당 약 330자로 잡았다. 수치는 `evaluation/results/summary.json`과 일치한다.", ""]
total = 0
for i, title in enumerate(TITLES, 1):
    body = NOTES[str(i)]
    total += len(body.replace(" ", ""))
    sec = round(len(body.replace(" ", "")) / 330 * 60)
    out += [f"## {i}. {title}  (약 {sec}초)", "", body, ""]
out.insert(3, f"전체 {total}자(공백 제외) · 예상 {total / 330:.1f}분")
out.insert(4, "")
target = HERE.parents[1] / "docs" / "presentation_script.md"
target.write_text("\n".join(out), encoding="utf-8")
print(target, total, round(total / 330, 1))
