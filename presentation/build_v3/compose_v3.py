"""Compose build_ppt_v3.py from build_ppt_v2.py: reuse unchanged v2 slides verbatim, patch changed ones, add v14 platform slides."""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = (HERE / "build_ppt_v2.py").read_text(encoding="utf-8")
parts = re.split(r"(?m)^# =+ (.+)$", src)
prelude, blocks = parts[0], {}
order = []
for name, body in zip(parts[1::2], parts[2::2]):
    blocks[name.strip()] = body
    order.append(name.strip())


def block(name, key=None, newkey=None, subs=()):
    body = blocks[name]
    if key:
        old = f', "{key}")'
        assert old in body, (name, key)
        body = body.replace(old, f', "{newkey}")', 1)
    for a, b in subs:
        assert a in body, (name, a[:60])
        body = body.replace(a, b)
    return f"# {'=' * 63} {name}{body}"


prelude = prelude.replace('"""SecureReview final presentation v2 — system-development centred (main 18 slides + appendix).',
                          '"""SecureReview final presentation v3 — v14 AI document-review security platform (main 21 slides + appendix).\nComposed from build_ppt_v2.py by compose_v3.py (unchanged v2 slides reused verbatim).')
prelude = prelude.replace('notes_v2.json', 'notes_v3.json').replace('SecureReview_Final_Presentation_v2.pptx', 'SecureReview_Final_Presentation_v3.pptx')
prelude = prelude.replace('RES = REPO / "evaluation" / "results"', 'RES = REPO / "evaluation" / "results"\nIMG3 = HERE / "img3"\nPLAT = json.loads((RES / "platform_tests.json").read_text(encoding="utf-8"))')

NEW = (HERE / "v3_new_slides.py").read_text(encoding="utf-8")
new = {}
for name, body in zip(re.split(r"(?m)^# =+ (.+)$", NEW)[1::2], re.split(r"(?m)^# =+ (.+)$", NEW)[2::2]):
    new[name.strip()] = f"# {'=' * 63} {name.strip()}{body}"

out = [prelude,
       new["1 cover v3"],
       block("2 real cases", "2", "2"),
       block("3 problem definition", "3", "3", [
           ('"공격 주체: 외부 제출자(지원자·논문 저자) — PDF의 내용과 구조를 자유롭게 작성할 수 있다"',
            '"③ 역할 분리 — 제출자(공격 가능 주체)는 기준·검토·승인·AI 실행에 개입할 수 없다 · 외부 제출자는 PDF의 내용과 구조를 자유롭게 작성할 수 있다"'),
           ('14, False, WHITE, spacing=1.2)', '13, False, WHITE, spacing=1.15)')]),
       block("4 limits", "4", "4", [('"숨은 글씨 찾기, 키워드 검사, 화면 경고만으로는 부족하다"', '"단순 탐지(숨은 글씨·키워드)와 화면 경고만으로는 부족하다"')]),
       block("5 goals", "5", "5", [
           ('"탐지 → 담당자 판단 → 서버 승인 → 근거 확인을 하나의 서비스로"', '"제출부터 결과 공개까지, AI 입력을 통제하는 심사 플랫폼"'),
           ('"외부 제출 문서의 위험 요소를 탐지하고, 판단이 어려운 부분은 담당자가 직접 확인하며,\\n승인된 본문만 AI 심사에 사용하도록 통제하는 웹서비스"',
            '"외부 제출 문서를 자동 검사해 위험도별로 담당자에게 알리고, 담당자가 확인·승인한 본문만\\nAI 심사에 사용하며, 최종 검토와 모든 판단을 기록하는 역할 분리형 심사 플랫폼"'),
           ('("③ 서버가 강제한다", "공식 기준과 제출 문서를 분리하고, 승인 기록에 묶인 본문만 AI에 전달·근거 재검증")',
            '("③ 서버가 강제한다", "로그인·역할·담당 범위를 API마다 확인하고, 승인 기록에 묶인 본문만 AI에 전달, 모든 단계를 기록")'),
           ('("점수·순위·합격 여부 자동 산출, 허위 경력 사실 검증, 스캔(이미지) 문서 속 은닉, 로그인·역할 권한 관리", {})',
            '("점수·순위·합격 여부 자동 산출, 허위 경력 사실 검증, 스캔(이미지) 문서 속 은닉, 운영 수준 계정 관리(HTTPS·다중 인증·계정 복구)", {})'),
           ('("FastAPI 웹서비스(격리 검사·검토 화면·승인 통제·로컬 AI) + 재현 가능한 테스트·평가 데이터", {})',
            '("FastAPI 웹 플랫폼(제출자·담당자 화면, SQLite 기록, 격리 검사, 승인 통제, 로컬 AI) + 재현 가능한 테스트·평가 데이터", {})')]),
       new["6 v13 to v14"],
       new["7 architecture v14"],
       new["8 roles"],
       new["9 service flow submitter"],
       block("8 PDF inspection algorithm", "8", "10"),
       block("9 context algorithm flow", "9", "11"),
       block("10 examples + design decision", "10", "12"),
       new["13 risk dashboard alerts"],
       new["14 review keep reconfirm"],
       block("12 server approval", "12", "15", [
           ('"A. 승인 생성  POST /approve"', '"A. 승인 생성  POST …/documents/{id}/approve"'),
           ('"현재 문서의 모든 후보에 유지/제외 결정 확인 (미검토·보류면 409)"', '"서버에 저장된 결정만 사용: 미검토·보류·사유 없는 조작 의심 유지면 409"'),
           ('"승인 기록 저장: 세션 × 문서 SHA-256 × 결정 해시 × 기준 해시 × 본문 해시"', '"승인 기록: 담당자·로그인 세션 × 문서 SHA-256 × 결정(사유 포함) × 기준 버전·해시 × 본문 해시"'),
           ('"같은 세션·문서의 이전 승인은 무효화, 2시간 만료, 감사 로그(해시만)"', '"결정·기준·파일이 바뀌면 즉시 무효화 · 2시간 만료 · DB·감사 로그에 기록"'),
           ('"B. AI 호출 직전 재검증  POST /ai-review"', '"B. AI 호출 직전 재검증  POST …/ai-review"'),
           ('("세션 일치", "403")', '("담당자·로그인 세션·배정 일치", "403")'),
           ('("최신 승인·2시간 이내", "409")', '("유효 상태·2시간 이내·같은 문서", "409")'),
           ('("로그인·역할 권한은 없다. 세션은 서버가 쿠키(HttpOnly·SameSite=Strict)로 발급하는 무작위 식별자로, 검토 작업 공간을 분리한다. 공식 기준 등록 API도 세션만 확인하며 ‘담당자 인증’은 하지 않는다.", {})',
            '("v13은 익명 세션만 있었다. v14는 승인을 로그인한 담당자 ID·세션에 묶어, 다른 담당자·다른 세션·다른 문서에서 재사용하면 거부한다(실험 E). 승인 기록은 SQLite에 남아 재시작 후에도 유지된다.", {})'),
           ('"app.py · approvals.py · 검증: 화면 없이 API를 직접 호출하는 17개 시나리오(부록 A6)"',
            '"platform_api.py · 검증: API 직접 호출 — v13 17개 시나리오(부록 A6) + v14 승인·재사용 시나리오(부록 A9)"')]),
       block("13 AI review + evidence check", "13", "16", [
           ('["담당자가 ‘유지’한 경고 후보 줄 사용", "표시"]]', '["담당자가 ‘유지’한 경고 후보 줄 사용", "표시"],\n        ["유지된 조작 의심 줄을 근거로 사용", "별도 경고"],\n        ["AI 해석에 원문 밖 수치·인용", "해석 숨김"]]'),
           ('table(s, 8.8, 2.7, 3.9, rows, [2.55, 1.35], 10.5, row_h=0.42)', 'table(s, 8.8, 2.7, 3.9, rows, [2.55, 1.35], 10, row_h=0.4)'),
           ('"항목 = 등록된 기준\\n근거 = 승인 본문의 줄 중 하나(목록 제한)\\n근거 수준 = 충분·일부·부족"',
            '"항목 = 등록된 기준\\n근거 = 승인 본문의 줄 중 하나(목록 제한)\\n근거 수준 · 부족 이유 = 목록 제한\\nAI 해석 = 120자, 원문과 분리 표시"')]),
       new["17 ai final screens"],
       new["18 records"],
       block("16 verification (single page)", "16", "19", [
           ('''         (f"{EC['layouts|off']['candidates']}→{EC['layouts|on']['candidates']}", "정상 서식의 불필요한 검토 후보",
          f"줄 재판독 적용 · 숨은 지시 탐지 {EC['expA_hidden|on']['injection_surfaced']}/18 유지")]''',
            '''         (f"{sum(r['passed'] for r in PLAT)}/{len(PLAT)}", "v14 플랫폼 보안 시나리오",
          f"역할·객체 접근·승인·재확인·감사 · 거부 요청 {sum(1 for r in PLAT if (r['actual_status'] or 0) >= 400 and not r['model_called'])}건 모델 호출 0회")]'''),
           ('"조작 탐지: 규칙 개발 전에 고정한 평가 72문장 중 조작 24건 · 세부 지표·분모·환경은 부록 A1~A6"',
            '"조작 탐지: 규칙 개발 전에 고정한 평가 72문장 중 조작 24건 · OCR·정상 서식(28→1)은 부록 A5 · 세부 지표·분모는 부록 A1~A6·A9"')]),
       block("17 differentiation & limits", "17", "20", [
           ('"로그인·역할 권한 미구현",', '"HTTPS·다중 서버·계정 복구 등 운영 기능 미구현",\n           "감사 로그 해시 체인은 변조 탐지용(방지 아님)",'),
           ('["근거 탈취형 문장(그럴듯한 가짜 성과)은 규칙으로 구분 어려움",', '["근거 탈취형 문장(가짜 성과)은 규칙으로 구분 어려움",'),
           ('AMBERBG, AMBER, 12, 16)', 'AMBERBG, AMBER, 11.5, 16)'),
           ('"SR의 추가 기여: ① 탐지 → 사람 판단 → 서버 강제의 연결 ② 공식 기준과 제출물의 권한 분리 ③ 본문·구조 위협을 하나의 승인 조건으로 ④ AI 근거의 원문·적합성 구분"',
            '"SR의 추가 기여: ① 탐지 → 사람 판단 → 서버 강제의 연결 ② 제출자·담당자 역할과 공식 기준의 권한 분리 ③ 본문·구조 위협을 하나의 승인 조건으로 ④ AI 근거의 원문·해석·적합성 구분 ⑤ 제출부터 공개까지의 기록"')]),
       new["21 conclusion v3"],
       new["appendix divider v3"],
       block("A1"), block("A2"), block("A3"), block("A4"), block("A5"), block("A6"),
       block("A7", subs=[('["SecureReview v13", "○", "○", "○", "○", "○", "○", "○"]', '["SecureReview v14", "○", "○", "○", "○", "○", "○", "○"]')]),
       block("A8", subs=[('prs.save(OUT)\nprint("saved", OUT, count[0], "slides")\n', ''),
                         ('"python evaluation/check_approval.py — 실험 D",', '"python evaluation/check_approval.py — 실험 D · check_platform.py — 실험 E",')]),
       new["A9 experiment E"],
       new["A10 real model run"],
       "prs.save(OUT)\nprint(\"saved\", OUT, count[0], \"slides\")\n"]
text = "\n".join(out)
(HERE / "build_ppt_v3.py").write_text(text, encoding="utf-8")
print("written build_ppt_v3.py", len(text.splitlines()), "lines")
