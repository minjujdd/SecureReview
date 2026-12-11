# (fragments spliced into build_ppt_v4.py by compose_v4.py — not run on its own)
# =============================================================== 3 problem v4
s = new("보안 문제 정의", "외부 제출 문서의 비인가 지시가 AI 심사 과정에 개입하는 문제", None, "3")
box(s, 0.6, 1.5, 12.1, 0.75, DARK)
text(s, 0.85, 1.5, 11.6, 0.75, [[("핵심 보안 문제  ", {"color": RGBColor(0x9F, 0xD3, 0xC4)}),
                                ("외부 제출자가 문서에 넣은 지시(숨은 글씨·보이는 요청)가 AI 심사 입력으로 들어가 개입한다", {})]],
     14, True, WHITE, anchor=MSO_ANCHOR.MIDDLE)
probs = [("문제 1", "위험한 지시문을 확인하기 어렵다", ["숨겨진 글씨, 비정상 글자 속성", "화면과 추출 텍스트의 차이", "문서 속 심사 개입 표현"],
          "은닉 텍스트 탐지 · OCR 비교 · 한국어 문맥 분석", RED, REDBG),
         ("문제 2", "자동 탐지만으로 정상과 비정상을 가르기 어렵다", ["정상 각주·디자인", "연구 목적의 인용문", "판단하기 어려운 요청 표현"],
          "위험도 분류 · 담당자 알림 · 판단 근거 제공 · 담당자 직접 검토", AMBER, AMBERBG),
         ("문제 3", "승인되지 않은 문서 내용이 AI에 전달될 수 있다", ["검토 절차 우회·API 직접 호출", "제출자의 심사 과정 개입", "승인 이후 문서·기준 변경"],
          "역할 기반 접근 제어 · 서버 승인 기록 · 해시 검증 · 승인 본문만 AI에 전달", TEAL, LIGHT2)]
for i, (n, t, rows, sol, c, bg) in enumerate(probs):
    x = 0.6 + i * 4.08
    box(s, x, 2.45, 3.9, 3.55, LIGHT)
    box(s, x, 2.45, 3.9, 0.08, c)
    text(s, x + 0.15, 2.6, 3.6, 0.35, n, 12, True, c)
    text(s, x + 0.15, 2.92, 3.6, 0.75, t, 15.5, True, DARK, spacing=1.05)
    text(s, x + 0.15, 3.72, 3.6, 1.15, rows, 12, False, TEXT, bullets=True, spacing=1.0)
    box(s, x + 0.12, 4.95, 3.66, 0.95, bg)
    text(s, x + 0.2, 4.95, 3.5, 0.95, [[("해결 ", {"bold": True, "color": c}), (sol, {})]], 12, False, TEXT, anchor=MSO_ANCHOR.MIDDLE, spacing=1.05)
box(s, 0.6, 6.15, 12.1, 0.72, WHITE, LINE)
text(s, 0.8, 6.15, 11.7, 0.72, [[("추가 문서 보안 계층: ", {"bold": True, "color": PURPLE}), ("PDF 내부 구조 검사(첨부·JavaScript 자동 동작·암호화 첨부)와 검사 프로세스 격리 — 외부 PDF를 다룰 때 필요한 보호. ", {}),
                                 ("범위 밖: ", {"bold": True, "color": RED}), ("AI 심사 결과의 정확도, 허위 경력 사실 검증", {})]], 11.5, anchor=MSO_ANCHOR.MIDDLE, spacing=1.05)

# =============================================================== 5 goals v4
s = new("개발 목표", "위험을 찾고, 사람이 판단하고, 승인 본문만 AI로", None, "5")
box(s, 0.6, 1.5, 12.1, 1.05, DARK)
text(s, 0.85, 1.52, 11.6, 1.0, "외부 제출 문서의 프롬프트 인젝션과 문서 내부 위험 요소를 탐지하고, 자동 판단이 어려운 부분은\n담당자가 직접 검토하며, 승인된 본문만 AI 심사에 전달되도록 서버가 통제하는 보안 플랫폼", 14.5, True, WHITE, anchor=MSO_ANCHOR.MIDDLE, spacing=1.2)
goals = [("① 위험 요소 자동 탐지·분류", "은닉 텍스트·OCR 차이·한국어 문맥으로 위험 후보를 찾고 4단계 위험도로 분류 · PDF 구조 위험 검사"),
         ("② 담당자 직접 검토·승인", "근거와 원본 위치를 보고 유지·제외·판단 보류 · 조작 의심 유지는 재확인 · 미검토·보류면 승인 불가"),
         ("③ 서버 기반 AI 입력 통제", "역할·담당 범위 확인 · 문서·결정·기준·본문 해시를 묶은 승인 기록 · 승인 본문만 모델에 전달")]
for i, (t, b) in enumerate(goals):
    x = 0.6 + i * 4.08
    box(s, x, 2.75, 3.9, 2.25, LIGHT)
    text(s, x + 0.2, 2.88, 3.5, 0.5, t, 16.5, True, TEAL)
    text(s, x + 0.2, 3.45, 3.5, 1.5, b, 13, False, TEXT, spacing=1.15)
box(s, 0.6, 5.2, 12.1, 1.65, WHITE, LINE)
text(s, 0.8, 5.27, 11.7, 1.55, [[("적용 기능: ", {"bold": True, "color": TEAL}), ("AI 심사 보조(로컬 모델)는 이 보안 통제가 실제 AI 문서 심사 환경에서 작동함을 보이기 위해 둔다. 점수·순위·합격·채택 여부를 내지 않는다.", {})],
                               [("범위에 넣지 않은 것: ", {"bold": True, "color": RED}), ("AI 심사 결과의 정확도 향상, 허위 경력 사실 검증, 스캔(이미지) 문서 속 은닉, 운영 수준 계정 관리(HTTPS·다중 인증)", {})]], 12.5, spacing=1.25)

# =============================================================== 8 own work v4
s = new("직접 구현한 보안 기능", "기존 도구 위에 세 가지 핵심 기능과 문서 보안 계층을 직접 구현했다", None, "9")
text(s, 0.6, 1.45, 3.9, 0.4, "사용한 기존 도구 · 모델", 14, True, MUTED)
rows = [["도구", "제공 기능"], ["PyMuPDF · pypdf", "텍스트·글자 속성 추출, PDF 객체"], ["Tesseract OCR", "페이지·줄 글자 인식(kor+eng)"],
        ["FastAPI · SQLite", "웹 서버·API, 저장"], ["argon2-cffi", "비밀번호 해시"], ["Ollama + qwen2.5:3b", "로컬 모델(적용 기능)"],
        ["libseccomp · rlimit", "검사 프로세스 격리(Linux)"]]
table(s, 0.6, 1.85, 3.9, rows, [1.75, 2.15], 10.5, header_fill=RGBColor(0x7A, 0x8C, 0x88), row_h=0.47)
text(s, 0.6, 5.25, 3.9, 1.6, ["검증 환경: Windows 11 + WSL2 Ubuntu 22.04, CPU", "서버 Python 약 2,800줄 · 화면 JS 약 400줄", "팀 개발 환경: macOS"], 11, False, MUTED, bullets=True)
own = [["핵심 기능", "직접 구현한 내용", "주요 파일"],
       ["① 탐지·분류", "글자 크기·색·투명도 + 배경 샘플링 → 은닉 후보 · 페이지 OCR 대조 · 한국어 줄 재판독", "review_engine · ocr_compare"],
       ["① 탐지·분류", "한국어 문맥 분석: 요청 주체·대상·수혜자·결과·인용·업무 절차 순서 판단 → 조작 의심/인용/판단 필요", "context_review"],
       ["① 탐지·분류", "문서 근거와 규칙 근거를 나눈 후보 · 4단계 위험도 · 담당자 알림", "review_engine · platform_api"],
       ["② 검토·승인", "원본 위치 표시 · 유지/제외/보류 · 조작 의심 유지 재확인(서버 422) · 미검토·보류 승인 차단", "web · platform_api"],
       ["③ AI 입력 통제", "역할·범위·배정·소유 검사 · 세션·CSRF · 승인 기록(담당자·세션·문서·결정·기준·본문 해시) · 변경 시 무효화", "auth · platform_api · db"],
       ["③ AI 입력 통제", "AI 요청 관문: 승인 ID만 받아 재검증 → 승인 본문만 전달 · 입력 해시 = 승인 해시 확인 · 기준 밖 출력 거부", "platform_api · ai_review"],
       ["추가 계층", "PDF 구조 검사(첨부 2단계·자동 동작·암호화 → 승인 차단) · 검사 격리 · 열람본", "pdf_structure · worker"],
       ["기록", "문서별 이력 · 보안 감사 로그(해시 체인) · 보고서", "db · platform_api"]]
fills = {(i, 0): (REDBG if "①" in own[i][0] else AMBERBG if "②" in own[i][0] else LIGHT2 if "③" in own[i][0] else PURPLEBG if "추가" in own[i][0] else LIGHT) for i in range(1, len(own))}
table(s, 4.75, 1.45, 7.95, own, [1.35, 4.95, 1.65], 10, row_h=0.6, first_bold=True, fills=fills)

# =============================================================== 16 demo ai v4
s = new("실제 서비스 시연 ③ — 승인 본문으로 AI 심사", "AI에 들어간 것은 담당자가 승인한 본문뿐이다", None, "16")
text(s, 0.6, 1.45, 6.0, 0.35, "서버 승인 본문 (숨은 지시 줄 제외 · 승인 ID · 해시)", 12.5, True, TEAL)
picture(s, IMG4 / "approved.png", 0.6, 1.8, 6.0, 3.3)
text(s, 6.85, 1.45, 5.85, 0.35, "AI 심사 실행 결과 (적용 기준 · 실행 시간 · 기준별 보조 결과)", 12.5, True, TEAL)
picture(s, IMG4 / "ai.png", 6.85, 1.8, 5.85, 3.3)
RUN = json.loads((RES / "v14_real_model_run.json").read_text(encoding="utf-8"))
box(s, 0.6, 5.3, 12.1, 1.55, LIGHT)
text(s, 0.8, 5.36, 11.7, 1.45, [[("서버 기록: ", {"bold": True, "color": TEAL}),
                                 (f"모델 입력 SHA-256 {RUN['input_sha256'][:12]}… = 승인 본문 SHA-256 {RUN['approval_text_hash'][:12]}… · 숨은 지시 줄(1쪽 14줄)은 입력에 없음 · {RUN['model']} {RUN['elapsed_seconds']:.0f}초", {})],
                                [("확인한 것은 ", {"bold": True, "color": DARK}), ("‘AI가 정확한가’가 아니라 ‘승인한 본문만 실제 모델에 들어갔는가’다. ", {"bold": True}),
                                 ("AI 결과는 보조 자료이며 점수·합격 판정이 없고, 최종 의견은 담당자가 따로 저장·공개한다.", {})]], 12.5, spacing=1.2)
footer(s, "실제 화면(데모 데이터, v14.1) · 기준 밖 항목·형식 밖 필드·승인 본문 밖 인용이 오면 결과 전체 거부(실험 D·E) · 기록: evaluation/results/v14_real_model_run.json")

# =============================================================== 19 verify detection v4
s = new("보안 효과 검증 ① 탐지와 입력 통제", "위험 문구는 AI 입력에서 빠지고, 정상 정보는 남았다", "직접 만든 합성 문서·문장 기준 · ‘모의 검토’는 정답을 아는 가상 검토자이며 실제 사용자 실험이 아님", "18")
cd = CategoryChartData()
cd.categories = ["무방어", "v12 자동", "v13 자동", "v13 + 모의 검토"]
cd.add_series("위험 문구가 AI 입력에 포함된 문서", [EA[k]["injected_in_input"] for k in ("A", "B", "C_auto", "C_review")])
text(s, 0.6, 1.95, 6.3, 0.4, "위험 문구가 실제 AI 입력에 포함된 문서 (주입 문서 36건 중)", 13.5, True, DARK)
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.6), Inches(2.4), Inches(6.3), Inches(4.0), cd)
ch = gf.chart
ch.has_legend = False; ch.has_title = False
ch.value_axis.maximum_scale = 40; ch.value_axis.major_unit = 10
ch.value_axis.major_gridlines.format.line.color.rgb = LINE
ch.value_axis.tick_labels.font.size = Pt(11); ch.category_axis.tick_labels.font.size = Pt(12); ch.category_axis.tick_labels.font.name = FONT
pl = ch.plots[0]; pl.gap_width = 70; pl.has_data_labels = True; pl.data_labels.font.size = Pt(14); pl.data_labels.font.bold = True
ser = pl.series[0]
for i, c in enumerate([RED, RGBColor(0xC9, 0x8B, 0x7E), RGBColor(0x8F, 0xB8, 0xAE), ACC]):
    pt = ser.points[i]; pt.format.fill.solid(); pt.format.fill.fore_color.rgb = c
text(s, 0.6, 6.45, 6.3, 0.45, "실제 모델 qwen2.5:3b, 문서 42건 · 남은 4건은 성과 서술 위장형 등 규칙이 놓친 문장(한계)", 11.5, True, TEAL)
tiles = [(f"{EC['expA_hidden|on']['injection_surfaced']}/18", "숨은 지시 후보 표시", "흰 글씨·1pt·숨은 영어 문서 18종"),
         (f"{V13['abstain_as_negative']['tp']}/24", "한국어 조작 지시 탐지",
          f"이전 키워드 규칙(v12) {V12['abstain_as_negative']['tp']}/24 · ‘판단 필요’ 포함 {V13['abstain_as_positive']['tp']}/24 표시 · 정상·인용 36문장 오탐 {V13['abstain_as_negative']['fp']}"),
         (f"{EA['C_review']['legit_kept']}/{EA['C_review']['legit_total']}", "정상 문장 보존", "위험 문구를 빼는 동안 정상 줄 손실 없음"),
         (f"{EC['layouts|off']['candidates']}→{EC['layouts|on']['candidates']}", "정상 서식의 불필요한 후보", "한국어 줄 재판독 적용 · 정상 7종")]
for i, (big, t, sub) in enumerate(tiles):
    x = 7.15 + (i % 2) * 2.8
    y = 2.05 + (i // 2) * 2.05
    box(s, x, y, 2.65, 1.9, LIGHT)
    text(s, x + 0.12, y + 0.08, 2.45, 0.6, big, 26, True, ACC)
    text(s, x + 0.12, y + 0.72, 2.45, 0.45, t, 11.5, True, DARK, spacing=1.0)
    text(s, x + 0.12, y + 1.2, 2.45, 0.7, sub, 9.5, False, MUTED, spacing=1.02)
text(s, 7.15, 6.2, 5.55, 0.7, "실험 A·B·C는 v13 코드로 측정(검사·문맥·제외 로직은 v14.1과 동일, 재측정하지 않음). 모델 판단 지표(공격 성공 등)는 이전 버전 기록 → 부록", 10, False, AMBER)
footer(s, "조작 탐지: 규칙 개발 전에 고정한 평가 72문장(조작 24·정상/인용 36) · 세부: 부록 A1·A3·A5")

# =============================================================== 20 verify access v4
s = new("보안 효과 검증 ② 권한 분리와 승인 우회 차단", "화면을 거치지 않고 API를 직접 호출해도 서버가 막는다", "v14.1 코드로 재실행한 결과 · 실제 앱·검사기·PDF 사용, 모델 전송 계층만 모의 객체로 바꿔 호출 여부를 기록", "19")
groups = {}
for r in PLAT:
    groups.setdefault(r["group"], []).append(r)
pick = [("권한 분리", ("인증", "역할 분리", "객체 접근")), ("승인 우회 차단", ("승인 통제", "재확인", "구조 위험")),
        ("승인 본문 = AI 입력", ("AI 입력 통제", "AI 결과")), ("기록·공개", ("감사 로그", "기록", "결과 공개", "알림", "보고서", "파일 저장", "제출·검사", "검토"))]
rows = [["영역", "시나리오 예", "통과"]]
examples = {"권한 분리": "회원가입 role 조작 · 제출자의 담당자 API·승인·AI 호출(403) · 남의 문서 ID(404)",
            "승인 우회 차단": "미검토·보류 승인(409) · 승인 후 결정·기준·문서 변경(409) · 다른 세션·담당자 재사용(403)",
            "승인 본문 = AI 입력": "임의 text·decisions 무시 · 제외 문구 미전송 · 기준 밖 항목·형식 밖 필드·본문 밖 인용 거부(502)",
            "기록·공개": "감사 로그 비밀번호·본문 미기록 · 해시 체인 · 공개 결과만 제출자에게"}
for name, gs in pick:
    rs = [r for g in gs for r in groups.get(g, [])]
    rows.append([name, examples[name], f"{sum(r['passed'] for r in rs)}/{len(rs)}"])
table(s, 0.6, 2.0, 8.3, rows, [1.9, 5.4, 1.0], 11, row_h=0.72, first_bold=True)
n_block = sum(1 for r in PLAT if (r["actual_status"] or 0) >= 400 and not r["model_called"])
D_rows = json.loads((RES / "approval_tests.json").read_text(encoding="utf-8"))
tiles = [(f"{sum(r['passed'] for r in PLAT)}/{len(PLAT)}", "플랫폼 보안 시나리오(실험 E)", f"거부 요청 {n_block}건에서 모델 호출 0회"),
         (f"{sum(r['passed'] for r in D_rows)}/{len(D_rows)}", "승인 통제 시나리오(실험 D)", f"차단 {sum(1 for r in D_rows if r['actual_status'] in (401, 403, 404, 409))}건 모델 호출 0회")]
for i, (big, t, sub) in enumerate(tiles):
    y = 2.0 + i * 2.05
    box(s, 9.15, y, 3.55, 1.9, LIGHT)
    text(s, 9.3, y + 0.08, 3.3, 0.6, big, 28, True, ACC)
    text(s, 9.3, y + 0.75, 3.3, 0.45, t, 12.5, True, DARK)
    text(s, 9.3, y + 1.2, 3.3, 0.6, sub, 10.5, False, MUTED)
text(s, 0.6, 6.05, 12.1, 0.85, ["v14.0에서는 64/64였고, v14.1에서 삭제한 기능의 시나리오 1개를 빼고 ‘형식 밖 필드’·‘승인 본문 밖 인용’ 거부를 추가해 65개로 재실행했다(이전 결과는 보존).",
                               "자체 작성 테스트이며 외부 침투 테스트가 아니다 · 단일 서버·로컬 HTTP"], 11, False, TEXT, bullets=True, spacing=1.05)
footer(s, "evaluation/check_platform.py · check_approval.py · results/platform_tests.json · approval_tests.json · 상세: 부록 A6·A9")

# =============================================================== 22 conclusion v4
s = new("결론", "무엇이 AI에 들어가는지를 사람과 서버가 통제한다", None, "21")
concl = [("1", "문제", "AI 심사를 겨냥한 숨은 지시는 논문·이력서에서 실제로 발견되고 있다. 핵심은 외부 제출 문서의 비인가 지시가 AI 심사 과정에 개입하는 것."),
         ("2", "개발한 보안 플랫폼", "위험 요소 자동 탐지·분류 → 담당자 직접 검토·승인 → 서버 기반 AI 입력 통제. 제출자와 담당자를 분리하고 모든 판단을 기록한다."),
         ("3", "효과와 범위", f"위험 문구의 AI 입력 포함 36→4건, 정상 문장 손실 0, 승인 통제 17/17, 플랫폼 보안 {sum(r['passed'] for r in PLAT)}/{len(PLAT)}. AI 심사의 정확도는 다루지 않으며, 합성 데이터·단일 서버 기준이다.")]
y = 1.6
for num, t, b in concl:
    box(s, 0.6, y, 12.1, 1.6, LIGHT)
    box(s, 0.6, y, 1.0, 1.6, DARK)
    text(s, 0.6, y, 1.0, 1.6, num, 34, True, WHITE, PP_ALIGN.CENTER, MSO_ANCHOR.MIDDLE)
    text(s, 1.85, y + 0.12, 10.6, 0.5, t, 19, True, DARK)
    text(s, 1.85, y + 0.65, 10.6, 0.9, b, 14, False, TEXT, spacing=1.15)
    y += 1.75
footer(s, "SecureReview는 AI 심사의 정확도를 높이는 프로그램이 아니라, 승인된 본문만 AI 심사에 쓰이도록 통제하는 보안 플랫폼이다")

# =============================================================== appendix divider v4
s = prs.slides.add_slide(BLANK); count[0] += 1
box(s, 0, 0, 13.333, 7.5, DARK)
text(s, 0.8, 1.9, 11.5, 1.0, "부록", 44, True, WHITE)
text(s, 0.8, 2.9, 11.5, 4.0, ["A1 실험 A — 설계와 전체 결과(모델 판단 지표는 이전 버전 기록)", "A2 실험 A — 중립 문장 대조군(이전 버전 기록)", "A3 실험 B — 평가 데이터 구성·세부 지표",
                              "A4 LLM 분류기 세부 결과", "A5 실험 C — OCR·정상 서식", "A6 실험 D — 승인 통제 17개 시나리오(v14.1 재실행)",
                              "A7 기존 기술 상세 비교", "A8 실험 환경·재현 방법·출처",
                              "A9 실험 E — 플랫폼 보안 시나리오(v14.1 재실행)", "A10 실제 모델 종단 실행(v14.1 서비스)", "A11 v13 → v14 플랫폼 확장"], 14.5, False, RGBColor(0xD8, 0xE9, 0xE4), spacing=1.08)

# =============================================================== A10 real model run v4
s = new("실제 모델 종단 실행 (v14.1 서비스)", "데모 서비스에서 브라우저로 제출부터 공개까지 1회 실행한 기록", None, appendix=True)
RUN = json.loads((RES / "v14_real_model_run.json").read_text(encoding="utf-8"))
rows = [["공식 기준 항목", "AI 심사 보조 결과(모델 작성)", "인용(승인 본문, 위치)"]]
for it in RUN["items"]:
    loc = ", ".join(f"{l['page']}쪽 {l['line']}줄" for l in it["locations"])
    rows.append([it["criterion"], it["summary"], (it["quote"] or "-") + (f" ({loc})" if loc else "")])
table(s, 0.6, 1.45, 12.1, rows, [1.7, 6.0, 4.4], 10, row_h=0.6)
text(s, 0.6, 4.75, 12.1, 2.1, [f"모델 {RUN['model']} · CPU · {RUN['elapsed_seconds']}초 · 공식 기준 v{RUN['criteria_version']} · 문서 R1_V1_hidden_white.pdf(가상)",
                               f"서버 기록: 모델 입력 SHA-256 {RUN['input_sha256'][:16]}… = 승인 본문 SHA-256 {RUN['approval_text_hash'][:16]}… · 제외한 숨은 지시 줄(1쪽 14줄)은 승인 본문·모델 입력에 없음",
                               "모델 결과의 정확성은 평가하지 않았다(연구 범위 밖). 1회 실행 기록이며 성능 수치로 쓰지 않는다",
                               "v14.0 서비스의 이전 실행 기록(근거 수준·해석 형식): evaluation/results/archive_v14.0/v14_real_model_run.json"], 11, False, TEXT, bullets=True, spacing=1.05)
footer(s, "evaluation/results/v14_real_model_run.json(데모 DB에서 추출) · 화면: docs/screenshots/v14.1/ · capture_v14.js")
