"""docs/presentation_script_v4.md from notes_v4.json (same text as the v2 PPT speaker notes)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = json.loads((HERE / "notes_v4.json").read_text(encoding="utf-8"))
TITLES = ["표지", "실제 문제 사례", "보안 문제 정의", "기존 방식의 한계", "개발 목표", "플랫폼 구조", "역할 분리와 접근 통제",
          "전체 서비스 흐름", "직접 구현한 보안 기능", "① 위험 요소 탐지 — PDF 검사 알고리즘", "① 위험 요소 탐지 — 한국어 문맥 분석",
          "① 위험 요소 분류 — 판단 사례와 설계 결정", "③ 서버 기반 AI 입력 통제", "실제 서비스 시연 ① 위험도 분류와 알림",
          "실제 서비스 시연 ② 담당자 직접 검토", "실제 서비스 시연 ③ 승인 본문으로 AI 심사", "실제 서비스 시연 ④ 결과와 기록",
          "보안 효과 검증 ① 탐지와 입력 통제", "보안 효과 검증 ② 권한 분리와 승인 우회 차단", "차별성과 한계", "결론"]
GROUPS = [("문제 사례·문제 정의·한계(표지 포함)", range(1, 5)), ("개발 목표·플랫폼 구조", range(5, 9)), ("직접 구현한 보안 기능", range(9, 14)),
          ("실제 서비스 시연", range(14, 18)), ("보안 효과 검증", range(18, 20)), ("차별성·한계·결론", range(20, 22))]
nos = lambda t: len(t.replace(" ", ""))
total = sum(nos(NOTES[str(i)]) for i in range(1, 22))
out = ["# SecureReview 최종 발표 대본 v4 (연구 범위 재정립 · v14.1)", "",
       "PPT v4 발표자 노트와 같은 내용이다. 핵심 메시지: SecureReview는 외부 제출 문서의 위험 요소를 탐지하고, 담당자가 직접 검토한 뒤 승인된 본문만 AI 심사에 사용되도록 통제하는 보안 플랫폼이다(AI 정확도 향상 도구가 아님). 화면은 데모 데이터로 실행한 v14.1 서비스의 실제 캡처다. 공백 제외 글자 수 기준 분당 약 330자로 계산했다. 수치는 `evaluation/results/summary.json`과 일치한다. 부록(A1~A11)은 질의응답용이며 발표하지 않는다.", "",
       f"전체 {total}자(공백 제외) · 예상 {total / 330:.1f}분", "", "| 구간 | 슬라이드 | 비중 |", "|---|---|---|"]
for g, r in GROUPS:
    c = sum(nos(NOTES[str(i)]) for i in r)
    out.append(f"| {g} | {r.start}–{r.stop - 1} | {c / total * 100:.0f}% (약 {c / 330 * 60:.0f}초) |")
out.append("")
for i, title in enumerate(TITLES, 1):
    body = NOTES[str(i)]
    out += [f"## {i}. {title}  (약 {round(nos(body) / 330 * 60)}초)", "", body, ""]
target = HERE.parents[1] / "SecureReview" / "docs" / "presentation_script_v4.md"
target.write_text("\n".join(out), encoding="utf-8")
print(target, total, round(total / 330, 1))
