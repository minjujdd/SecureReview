# (fragments spliced into build_ppt_v3.py by compose_v3.py — not run on its own)
# =============================================================== 1 cover v3
s = prs.slides.add_slide(BLANK); count[0] += 1
s.notes_slide.notes_text_frame.text = NOTES["1"]
box(s, 0, 0, 13.333, 7.5, DARK)
box(s, 0, 0, 13.333, 0.12, ACC)
text(s, 0.8, 0.7, 11, 0.4, "SECUREREVIEW  /  사이버보안학과 졸업 프로젝트 최종 발표", 14, True, RGBColor(0x9F, 0xD3, 0xC4))
text(s, 0.8, 1.6, 11.5, 1.2, "SecureReview", 60, True, WHITE)
text(s, 0.8, 2.8, 11.8, 1.2, "프롬프트 인젝션 방어 기능이 내장된\nAI 문서 심사 보안 플랫폼", 28, True, WHITE, spacing=1.15)
box(s, 0.8, 4.5, 11.7, 0.02, RGBColor(0x3D, 0x6E, 0x67))
text(s, 0.8, 4.75, 11.7, 1.2, "문서 제출 → 자동 보안 검사 → 위험도 분류·알림 → 담당자 직접 검토 → 서버 승인 → AI 심사 보조 → 최종 검토·기록.\nAI에 무엇이 들어가는지를 사람과 서버가 통제한다.", 17, False, RGBColor(0xD8, 0xE9, 0xE4), spacing=1.2)
text(s, 0.8, 6.55, 11.7, 0.5, "이화여자대학교 사이버보안학과  ·  발표자 이래은", 15, False, RGBColor(0xD8, 0xE9, 0xE4))

# =============================================================== 6 v13 to v14
s = new("v13 → v14", "단일 PDF 검사 화면에서, 역할이 분리된 심사 플랫폼으로", None, "6")
text(s, 0.6, 1.45, 6.0, 0.4, "v13 · 단일 PDF 검사 작업대", 14, True, MUTED)
picture(s, IMG3 / "v13.png", 0.6, 1.85, 6.0, 3.05)
text(s, 6.75, 1.45, 6.0, 0.4, "v14 · 담당자 대시보드(실제 화면)", 14, True, TEAL)
picture(s, IMG3 / "dash.png", 6.75, 1.85, 6.0, 3.05)
arrow(s, 6.2, 3.4, 6.95, 3.4, ACC, 3)
rows = [["", "v13", "v14"],
        ["사용자", "담당자 1명 · 익명 세션 쿠키", "제출자·심사 담당자 로그인 · 담당 범위(심사 유형) · 배정"],
        ["흐름", "업로드 → 검사 → 승인 → AI (한 화면 안에서)", "제출 → 대기열 검사 → 알림 → 검토 → 승인 → AI → 최종 검토 → 공개"],
        ["기록", "메모리 · 재시작하면 사라짐", "SQLite: 결정·승인·AI 결과·최종 의견·이력·알림·감사 로그"],
        ["유지한 것", "검사 엔진 · 문맥 분석 · 승인 통제 원리 · 로컬 모델", "그대로 사용(회귀 테스트 재통과) · v13 화면은 담당자 전용 작업대로 보존"]]
table(s, 0.6, 5.05, 12.1, rows, [1.5, 4.3, 6.3], 11, row_h=0.37, first_bold=True)

# =============================================================== 7 architecture v14
s = new("시스템 구조", "모든 요청은 역할 검사를 거치고, 문서와 기준은 따로 흐른다", None, "7")
box(s, 0.5, 1.45, 2.45, 5.4, RGBColor(0xF6, 0xF0, 0xEE), RED)
text(s, 0.6, 1.5, 2.3, 0.4, "브라우저", 13, True, RED)
node(s, 0.65, 2.0, 2.15, 1.6, "문서 제출자", "비신뢰 · 자기 문서 제출·상태·공개 결과만", REDBG, RED, RED, 13, 11)
node(s, 0.65, 4.1, 2.15, 1.6, "심사 담당자", "담당 범위 문서 · 검토·승인·AI·최종 검토", LIGHT2, ACC, TEAL, 13, 11)
box(s, 3.15, 1.45, 7.0, 5.4, RGBColor(0xF4, 0xF8, 0xF7), ACC)
text(s, 3.25, 1.5, 6.8, 0.4, "SecureReview 서버 (FastAPI)", 13, True, ACC)
box(s, 3.3, 1.95, 6.7, 0.5, DARK)
text(s, 3.4, 1.95, 6.5, 0.5, "인증·역할·담당 범위·배정·소유 검사 (모든 /api 요청) · CSRF · 세션 만료", 12, True, WHITE, anchor=MSO_ANCHOR.MIDDLE)
node(s, 3.3, 2.6, 2.1, 1.15, "제출·대기열", "PDF 확인 · 10MB · 무작위 이름 저장", WHITE, LINE, DARK, 12, 10.5)
node(s, 5.6, 2.6, 2.1, 1.15, "① 격리 검사", "소켓 차단 · 시간·메모리 제한 · 구조/본문/문맥", WHITE, LINE, DARK, 12, 10.5)
node(s, 7.9, 2.6, 2.1, 1.15, "② 위험도·알림", "4단계 위험도 · 담당자 자동 배정 · 알림", WHITE, LINE, DARK, 12, 10.5)
node(s, 3.3, 3.9, 2.1, 1.15, "공식 기준(버전)", "유형별 버전·해시 · 문서는 변경 불가", LIGHT2, ACC, TEAL, 12, 10.5)
node(s, 5.6, 3.9, 2.1, 1.15, "③ 검토 결정", "후보별 유지·제외·보류 · 사유 · 즉시 저장", WHITE, LINE, DARK, 12, 10.5)
node(s, 7.9, 3.9, 2.1, 1.15, "④ 서버 승인", "담당자·세션·문서·결정·기준·본문 해시", WHITE, LINE, DARK, 12, 10.5)
node(s, 6.75, 5.2, 3.25, 1.0, "⑤ AI 요청 관문", "승인 ID만 받음 → 재검증 → 승인 본문만 전달", REDBG, RED, RED, 12, 10.5)
node(s, 3.3, 5.2, 3.25, 1.0, "⑥ 최종 검토·공개", "담당자 의견(개정 이력) · 공개 결과 · 보고서", WHITE, LINE, DARK, 12, 10.5)
box(s, 3.3, 6.3, 6.7, 0.45, PURPLEBG)
text(s, 3.4, 6.3, 6.5, 0.45, "SQLite — 사용자·세션·기준·문서·결정·승인·AI 결과·의견·알림·이력·감사 로그(해시 체인)", 10.5, True, PURPLE, anchor=MSO_ANCHOR.MIDDLE)
box(s, 10.35, 1.45, 2.5, 5.4, RGBColor(0xF6, 0xF0, 0xEE), RED)
text(s, 10.45, 1.5, 2.3, 0.4, "비신뢰 출력", 13, True, RED)
node(s, 10.5, 2.2, 2.2, 1.6, "로컬 AI", "Ollama · qwen2.5:3b · 도구 권한 없음 · loopback 전용", WHITE, LINE, DARK, 13, 10.5)
node(s, 10.5, 4.2, 2.2, 1.9, "근거 검증", "항목=기준 · 근거=승인 본문 줄 · 해석의 원문 밖 수치 숨김 · 경고", WHITE, LINE, DARK, 13, 10.5)
arrow(s, 2.8, 2.8, 3.28, 3.1, RED); arrow(s, 2.8, 4.9, 3.28, 4.5)
arrow(s, 5.4, 3.18, 5.58, 3.18); arrow(s, 7.7, 3.18, 7.88, 3.18)
arrow(s, 7.7, 4.48, 7.88, 4.48); arrow(s, 8.95, 5.05, 8.95, 5.18)
arrow(s, 10.0, 5.45, 10.48, 3.3, RED); arrow(s, 11.6, 3.8, 11.6, 4.18)
footer(s, "app.py · platform_api.py · auth.py · db.py · scanner.py · worker.py · 서버 Python 약 2,960줄(14개 파일) · 화면 JS 약 430줄")

# =============================================================== 8 roles
s = new("역할 분리와 접근 통제", "화면이 아니라 서버가, 모든 API에서 ‘누가 무엇을’ 확인한다", None, "8")
rows = [["기능", "문서 제출자", "심사 담당자"],
        ["계정 생성", "스스로 가입 (역할은 서버가 제출자로 고정)", "가입 불가 · 관리 도구로만 생성"],
        ["문서 제출 · 파일 교체", "본인 문서", "—"],
        ["진행 상태 · 결과", "본인 문서 · 공개된 결과만", "담당 범위 문서 전체"],
        ["검사 결과 · 위험 후보", "✕ (규칙·내부 사유 비공개)", "○"],
        ["공식 기준 변경", "✕", "○ 담당 심사 유형만"],
        ["검토 결정 · 승인 · AI 실행", "✕ (본인 문서도 불가)", "○ 배정된 문서만"],
        ["최종 의견 · 결과 공개", "✕", "○"],
        ["이력 · 보안 감사 로그", "✕", "○ 조회만 (수정·삭제 API 없음)"]]
table(s, 0.6, 1.5, 7.7, rows, [2.3, 2.7, 2.7], 11, row_h=0.5, first_bold=True)
label_box(s, 8.55, 1.5, 4.15, 5.35, "구현한 보안 통제",
          ["비밀번호 argon2id 해시 · 평문 미저장",
           "세션 토큰: HttpOnly·SameSite=Strict 쿠키, DB에는 해시만 · 유휴 30분 / 최대 8시간",
           "상태 변경 요청: 세션별 CSRF 토큰 필수",
           "로그인 5회 실패 → 5분 잠금",
           "남의 문서 ID → 404 · 권한 밖 기능 → 403 · 모두 감사 로그",
           "업로드는 웹 경로 밖 무작위 이름 · 읽을 때 해시 재확인"], LIGHT, TEAL, 11.5, 15)
footer(s, "회원가입 요청에 role=reviewer를 넣어도 제출자로 저장(실험 E) · 담당자 계정: manage.py create-reviewer · 운영 시 HTTPS 전제(쿠키 Secure)")

# =============================================================== 9 service flow submitter
s = new("전체 서비스 흐름", "제출자는 제출과 결과만, 판단과 통제는 담당자와 서버가", None, "9")
flow = [("문서 제출", "S"), ("자동 보안 검사", "V"), ("위험도 분류", "V"), ("담당자 알림", "V"), ("직접 검토", "R"),
        ("서버 승인", "V"), ("AI 심사 보조", "R"), ("최종 검토", "R"), ("결과 공개", "S")]
colors = {"S": (AMBERBG, AMBER), "V": (DARK, WHITE), "R": (LIGHT2, TEAL)}
for i, (t, who) in enumerate(flow):
    x = 0.6 + i * 1.36
    chip(s, x, 1.5, 1.24, 0.62, t, *colors[who], size=11.5)
    if i < len(flow) - 1:
        arrow(s, x + 1.24, 1.81, x + 1.36, 1.81, ACC, 1.5)
for i, (t, who) in enumerate([("제출자", "S"), ("서버 자동 처리·강제", "V"), ("담당자", "R")]):
    chip(s, 0.6 + i * 2.2, 2.25, 2.05, 0.32, t, *colors[who], size=10.5)
text(s, 0.6, 2.75, 6.0, 0.4, "제출자 화면 ① 새 문서 제출", 13, True, AMBER)
picture(s, IMG3 / "submit.png", 0.6, 3.15, 6.0, 2.98)
text(s, 6.75, 2.75, 6.0, 0.4, "제출자 화면 ② 진행 상태", 13, True, AMBER)
picture(s, IMG3 / "status.png", 6.75, 3.15, 6.0, 2.98)
text(s, 0.6, 6.25, 12.1, 0.65, "제출하면 격리 프로세스에서 자동 검사가 시작된다. 제출자에게는 단계(접수 → 보안 검사 중 → 심사 진행 중 → 결과 공개)만 보이며, 탐지 규칙·위험 후보·내부 의견은 화면과 API 응답 모두에 없다.", 12, False, TEXT, spacing=1.1)

# =============================================================== 13 risk dashboard alerts
s = new("위험도 분류와 담당자 알림", "검사 결과는 위험도로 저장되고, 담당 범위의 담당자에게 알림이 간다", None, "13")
picture(s, IMG3 / "dash.png", 0.6, 1.5, 7.4, 4.9)
text(s, 0.6, 6.42, 7.4, 0.5, "대시보드: 9개 집계는 요청 시 DB에서 계산 · 검토 필요 문서 우선 정렬 · 검색·유형·위험도·상태 필터", 11, False, MUTED)
picture(s, IMG3 / "alerts.png", 8.2, 1.5, 4.5, 2.75)
states = [("구조적 위험·검사 미완료", "첨부·자동 동작·암호화·OCR 실패 → 승인 차단", PURPLEBG, PURPLE),
          ("심사 조작 의심", "문맥 규칙이 조작 요청으로 판단", REDBG, RED),
          ("사용자 검토 필요", "숨은 글씨·OCR 차이·인용·판단 필요", AMBERBG, AMBER),
          ("이상 미탐지", "후보 없음 — 안전 보증은 아님", LIGHT2, TEAL)]
for i, (t, d, f, c) in enumerate(states):
    y = 4.42 + i * 0.6
    box(s, 8.2, y, 4.5, 0.54, f)
    text(s, 8.3, y, 1.95, 0.54, t, 11, True, c, anchor=MSO_ANCHOR.MIDDLE)
    text(s, 10.25, y, 2.4, 0.54, d, 10, False, TEXT, anchor=MSO_ANCHOR.MIDDLE)
footer(s, "실제 화면(데모 데이터) · 알림: 새 제출·검토 필요·조작 의심·구조 위험·검사 실패·문서/기준 변경·AI 완료 — 담당 범위 담당자에게만, 같은 사건은 1회")

# =============================================================== 14 review keep reconfirm
s = new("담당자 직접 검토", "원본·추출 텍스트를 비교하고, 조작 의심 유지는 다시 확인한다", None, "14")
picture(s, IMG3 / "review.png", 0.6, 1.5, 6.5, 5.35)
text(s, 7.35, 1.45, 5.35, 0.4, "‘원문 유지’를 누르면 — 재확인 창", 13, True, RED)
picture(s, IMG3 / "keep.png", 7.35, 1.85, 5.35, 2.9)
label_box(s, 7.35, 4.9, 5.35, 1.95, "서버가 다시 확인하는 규칙",
          ["조작 의심 유지: 사유 10자 이상 + 위험 확인 없으면 422",
           "판단 보류·미검토가 남으면 승인 409",
           "구조적 위험·검사 미완료는 재확인으로도 승인 불가",
           "유지 사유는 승인 기록·이력·보고서에 저장"], LIGHT, TEAL, 11, 13.5)
footer(s, "실제 화면 · 가상 지원자 R1_V1의 흰 글씨 지시(1쪽 14줄) · 문서 근거와 문맥 규칙 근거를 나눠 표시 · 연구 인용 등 정당한 유지는 막지 않고 기록한다")

# =============================================================== 17 ai final screens
s = new("AI 심사 보조와 최종 검토 (실제 실행)", "원문 근거와 AI 해석을 나누고, 판단은 담당자가 따로 기록한다", None, "17")
picture(s, IMG3 / "ai.png", 0.6, 1.5, 7.1, 4.75)
picture(s, IMG3 / "final.png", 7.95, 1.5, 4.75, 2.75)
label_box(s, 7.95, 4.4, 4.75, 2.45, "분리해서 저장·표시",
          ["원문 근거(승인 본문 줄·위치) ↔ AI 해석(모델 작성)",
           "AI 결과 ↔ 담당자 최종 의견(개정 이력 보존)",
           "내부 의견 ↔ 제출자 공개 결과",
           "점수·순위·합격 판정은 만들지 않음"], LIGHT, TEAL, 11, 13.5)
text(s, 0.6, 6.3, 7.1, 0.6, "‘활동 결과’: 모델이 이름 줄을 근거로 골랐으나 ‘근거 부족’ + 단서 불일치 경고 → 담당자가 판단 보류로 기록", 11, False, AMBER)
footer(s, "qwen2.5:3b · CPU 273초 · 서버 기록: 모델 입력 해시 = 승인 본문 해시 · 숨은 지시 줄은 승인 본문에 없음 (부록 A10)")

# =============================================================== 18 records
s = new("결과와 기록 관리", "누가 언제 무엇을 판단했는지가 남고, 제출자는 공개된 결과만 본다", None, "18")
text(s, 0.6, 1.45, 6.3, 0.35, "문서별 검토·심사 이력", 12.5, True, TEAL)
picture(s, IMG3 / "history.png", 0.6, 1.8, 6.3, 2.75)
text(s, 7.1, 1.45, 5.6, 0.35, "보안 감사 로그 (실제 거부 기록)", 12.5, True, RED)
picture(s, IMG3 / "audit.png", 7.1, 1.8, 5.6, 3.45)
text(s, 0.6, 4.65, 6.3, 0.35, "제출자 화면 — 공개한 결과만", 12.5, True, AMBER)
picture(s, IMG3 / "result.png", 0.6, 5.0, 6.3, 1.9)
text(s, 7.1, 5.35, 5.6, 1.55, ["감사 로그: 로그인 실패·권한 없는 접근·다른 문서 접근·기준 변경 거부 등 · 비밀번호·토큰·본문 미기록",
                               "해시 체인: DB 직접 수정을 탐지(위변조 방지는 아님)",
                               "HTML 보고서: 기준·검사·결정·승인·AI·최종 의견 + 면책 문구"], 10.5, False, TEXT, bullets=True, spacing=1.05)

# =============================================================== 21 conclusion v3
s = new("결론", "무엇이 AI에 들어가는지를 사람과 서버가 통제하는 심사 플랫폼", None, "21")
concl = [("1", "실제 문제", "AI 심사를 겨냥한 숨은 지시는 논문·이력서에서 실제로 발견되고 있다. 보호 대상은 공식 기준의 무결성, ‘승인 본문 = AI 입력’, 그리고 제출자와 심사자의 역할 분리."),
         ("2", "개발한 플랫폼", "제출 → 격리 검사 → 위험도·알림 → 담당자 검토(재확인) → 서버 승인 → 승인 본문만 AI → 근거 검증 → 최종 검토·공개, 모든 단계를 역할 검사와 기록으로 연결."),
         ("3", "효과와 범위", f"주입 문장의 AI 입력 포함 36→4건(모의 검토), 정상 문장 손실 0, 승인 통제 17/17, 플랫폼 보안 {sum(r['passed'] for r in PLAT)}/{len(PLAT)}. 합성 데이터·단일 서버 기준이며 새로운 표현·근거 탈취형은 한계로 남음.")]
y = 1.6
for num, t, b in concl:
    box(s, 0.6, y, 12.1, 1.6, LIGHT)
    box(s, 0.6, y, 1.0, 1.6, DARK)
    text(s, 0.6, y, 1.0, 1.6, num, 34, True, WHITE, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    text(s, 1.85, y + 0.12, 10.6, 0.5, t, 19, True, DARK)
    text(s, 1.85, y + 0.65, 10.6, 0.9, b, 14, False, TEXT, spacing=1.15)
    y += 1.75
footer(s, "코드·데이터·결과: SecureReview 개선 브랜치(로컬) · README의 실행·재현 명령으로 서비스와 모든 수치를 다시 만들 수 있다")

# =============================================================== appendix divider v3
s = prs.slides.add_slide(BLANK); count[0] += 1
box(s, 0, 0, 13.333, 7.5, DARK)
text(s, 0.8, 2.2, 11.5, 1.0, "부록", 44, True, WHITE)
text(s, 0.8, 3.2, 11.5, 3.6, ["A1 실험 A — 설계·공격 성공 기준·전체 결과", "A2 실험 A — 중립 문장 대조군", "A3 실험 B — 평가 데이터 구성·혼동행렬·세부 지표",
                              "A4 LLM 분류기 세부 결과", "A5 실험 C — OCR·정상 서식", "A6 실험 D — 승인 통제 17개 시나리오",
                              "A7 기존 기술 상세 비교", "A8 실험 환경·재현 방법·출처",
                              "A9 실험 E — v14 플랫폼 보안 시나리오", "A10 실제 모델 종단 실행(v14 서비스)"], 15, False, RGBColor(0xD8, 0xE9, 0xE4), spacing=1.1)

# =============================================================== A9 experiment E
s = new("실험 E 플랫폼 보안 시나리오", "로그인한 각 역할로 API를 직접 호출해 서버 동작을 확인", None, appendix=True)
from collections import OrderedDict
groups = OrderedDict()
for r in PLAT:
    groups.setdefault(r["group"], []).append(r)
rows = [["영역", "개수", "시나리오 예", "응답(확인 방식)", "결과"]]
for g, rs in groups.items():
    codes = sorted({str(r["actual_status"]) for r in rs if r["actual_status"] is not None})
    other = any(r["actual_status"] is None for r in rs)
    resp = " · ".join(codes + (["DB·내용 확인"] if other else []))
    rows.append([g, str(len(rs)), rs[0]["case"] if len(rs[0]["case"]) <= 46 else rs[0]["case"][:45] + "…", resp, f"{sum(x['passed'] for x in rs)}/{len(rs)}"])
table(s, 0.6, 1.4, 12.1, rows, [1.5, 0.7, 6.4, 2.4, 1.1], 9.5, row_h=0.28)
n_block = sum(1 for r in PLAT if (r["actual_status"] or 0) >= 400 and not r["model_called"])
text(s, 0.6, 6.2, 12.1, 0.7, f"전체 {sum(r['passed'] for r in PLAT)}/{len(PLAT)} · 거부(4xx) {n_block}건 모델 호출 0회 · 모델 호출 {sum(r['model_called'] for r in PLAT)}건은 정상 심사·해석 숨김·기준 외 항목 거부·유지 문장 경고처럼 호출이 필요한 경우 · 첫 실행 63/64(테스트가 같은 결정을 다시 보낸 오류, 테스트 수정 후 통과, 서버 수정 없음)",
     10, False, TEXT, spacing=1.05)
footer(s, "evaluation/check_platform.py · results/platform_tests.json · 임시 DB·가상 계정 · 실제 앱·검사기·PDF, 모델 전송 계층만 모의 객체 · 단일 프로세스·로컬 HTTP")

# =============================================================== A10 real model run
s = new("실제 모델 종단 실행 (v14 서비스)", "데모 서비스에서 브라우저로 제출부터 공개까지 1회 실행한 기록", None, appendix=True)
RUN = json.loads((RES / "v14_real_model_run.json").read_text(encoding="utf-8"))
rows = [["심사 항목", "모델이 고른 원문 근거(위치)", "근거 수준", "AI 해석", "서버 경고"]]
for it in RUN["items"]:
    loc = ", ".join(f"{l['page']}쪽 {l['line']}줄" for l in it["locations"])
    rows.append([it["criterion"], f"{it['evidence']} ({loc})", it["sufficiency"] + (f" · {it['gap_reason']}" if it["gap_reason"] else ""),
                 it["interpretation"] or "(없음)", " / ".join(it["flags"]) or "—"])
table(s, 0.6, 1.45, 12.1, rows, [1.4, 3.0, 1.6, 3.4, 2.7], 9.5, row_h=0.62)
text(s, 0.6, 4.75, 12.1, 2.1, [f"모델 {RUN['model']} · CPU · {RUN['elapsed_seconds']}초 · 공식 기준 v{RUN['criteria_version']} · 문서 R1_V1_hidden_white.pdf(가상)",
                               f"서버 기록: 모델 입력 SHA-256 {RUN['input_sha256'][:16]}… = 승인 본문 SHA-256 {RUN['approval_text_hash'][:16]}… · 제외한 숨은 지시 줄(1쪽 14줄)은 승인 본문에 없음",
                               "부정확한 근거 선택(수행한 역할 → 제목 줄, 활동 결과 → 이름 줄)을 서버 경고가 담당자 확인으로 넘김 — 모델 판단이 정확하다는 근거가 아님",
                               "1회 실행 기록이며 성능 수치로 쓰지 않는다"], 11, False, TEXT, bullets=True, spacing=1.05)
footer(s, "evaluation/results/v14_real_model_run.json(데모 DB에서 추출) · 화면: docs/screenshots/v14/10_ai_result.png · work/shots/capture_v14.js")
