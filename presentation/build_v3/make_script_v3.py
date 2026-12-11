"""docs/presentation_script_v3.md from notes_v3.json (same text as the v2 PPT speaker notes)."""
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = json.loads((HERE / "notes_v3.json").read_text(encoding="utf-8"))
TITLES = ["표지", "실제 문제 사례", "보안 문제 정의", "기존 방식의 한계", "개발 목표", "v13 → v14", "시스템 구조", "역할 분리와 접근 통제",
          "전체 서비스 흐름", "핵심 기술 ① PDF 검사 알고리즘", "핵심 기술 ② 한국어 문맥 분석 알고리즘", "핵심 기술 ② 판단 사례와 설계 결정",
          "위험도 분류와 담당자 알림", "담당자 직접 검토", "핵심 기술 ④ 서버 기반 승인 통제", "핵심 기술 ⑤ AI 심사 보조와 원문 근거 검증",
          "AI 심사 보조와 최종 검토 (실제 실행)", "결과와 기록 관리", "효과 검증", "차별성과 한계", "결론"]
GROUPS = [("배경·문제(표지 포함)", range(1, 5)), ("목표·플랫폼 구조·역할", range(5, 10)), ("핵심 기술", range(10, 17)),
          ("서비스 화면·기록", range(17, 19)), ("검증", range(19, 20)), ("차별성·한계·결론", range(20, 22))]
nos = lambda t: len(t.replace(" ", ""))
total = sum(nos(NOTES[str(i)]) for i in range(1, 22))
out = ["# SecureReview 최종 발표 대본 v3 (v14 AI 문서 심사 보안 플랫폼, 약 11~12분)", "",
       "PPT v3 발표자 노트와 같은 내용이다. 화면은 데모 데이터로 실행한 v14 서비스의 실제 캡처다. 공백 제외 글자 수 기준 분당 약 330자로 계산했다. 수치는 `evaluation/results/summary.json`과 일치한다. 부록(A1~A10)은 질의응답용이며 발표하지 않는다.", "",
       f"전체 {total}자(공백 제외) · 예상 {total / 330:.1f}분", "", "| 구간 | 슬라이드 | 비중 |", "|---|---|---|"]
for g, r in GROUPS:
    c = sum(nos(NOTES[str(i)]) for i in r)
    out.append(f"| {g} | {r.start}–{r.stop - 1} | {c / total * 100:.0f}% (약 {c / 330 * 60:.0f}초) |")
out.append("")
for i, title in enumerate(TITLES, 1):
    body = NOTES[str(i)]
    out += [f"## {i}. {title}  (약 {round(nos(body) / 330 * 60)}초)", "", body, ""]
target = HERE.parents[1] / "SecureReview" / "docs" / "presentation_script_v3.md"
target.write_text("\n".join(out), encoding="utf-8")
print(target, total, round(total / 330, 1))
