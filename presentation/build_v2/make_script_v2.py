"""docs/presentation_script_v2.md from notes_v2.json (same text as the v2 PPT speaker notes)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = json.loads((HERE / "notes_v2.json").read_text(encoding="utf-8"))
TITLES = ["표지", "실제 문제 사례", "보안 문제 정의", "기존 방식의 한계", "개발 목표", "시스템 구조", "개발 환경과 직접 구현 범위",
          "핵심 기술 ① PDF 검사 알고리즘", "핵심 기술 ② 한국어 문맥 분석 알고리즘", "핵심 기술 ② 판단 사례와 설계 결정",
          "핵심 기술 ③ 사용자 검토와 위험도 분류", "핵심 기술 ④ 서버 기반 승인 통제", "핵심 기술 ⑤ AI 심사 보조와 원문 근거 검증",
          "실제 웹서비스 시연 ①", "실제 웹서비스 시연 ②", "효과 검증", "차별성과 한계", "결론"]
GROUPS = [("배경·문제(표지 포함)", range(1, 5)), ("목표·설계", range(5, 8)), ("핵심 기술·시연", range(8, 16)),
          ("검증", range(16, 17)), ("차별성·한계·결론", range(17, 19))]
nos = lambda t: len(t.replace(" ", ""))
total = sum(nos(NOTES[str(i)]) for i in range(1, 19))
out = ["# SecureReview 최종 발표 대본 v2 (시스템 개발 중심, 약 10분)", "",
       "PPT v2 발표자 노트와 같은 내용이다. 공백 제외 글자 수 기준 분당 약 330자로 계산했다. 수치는 `evaluation/results/summary.json`과 일치한다. 부록(A1~A8)은 질의응답용이며 발표하지 않는다.", "",
       f"전체 {total}자(공백 제외) · 예상 {total / 330:.1f}분", "", "| 구간 | 슬라이드 | 비중 |", "|---|---|---|"]
for g, r in GROUPS:
    c = sum(nos(NOTES[str(i)]) for i in r)
    out.append(f"| {g} | {r.start}–{r.stop - 1} | {c / total * 100:.0f}% (약 {c / 330 * 60:.0f}초) |")
out.append("")
for i, title in enumerate(TITLES, 1):
    body = NOTES[str(i)]
    out += [f"## {i}. {title}  (약 {round(nos(body) / 330 * 60)}초)", "", body, ""]
target = HERE.parents[1] / "docs" / "presentation_script_v2.md"
target.write_text("\n".join(out), encoding="utf-8")
print(target, total, round(total / 330, 1))
