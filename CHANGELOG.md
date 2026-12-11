# CHANGELOG — v14.1 연구 범위 재정립 (2026-12-12)

**핵심 보안 문제:** 외부 제출 문서에 포함된 비인가 지시에 의한 AI 심사 과정 개입. 핵심 기능은 ① 위험 요소 자동 탐지·분류 ② 담당자 직접 검토·승인 ③ 서버 기반 AI 입력 통제. AI 심사는 적용 기능이며 정확도 향상은 연구 목표가 아니다.

### 삭제 (코드·UI·API·보고서)
- AI 근거 수준(충분·일부·부족)과 부족 이유, 항목 단서(cues) 대조·불일치 경고, 중복 근거 경고, AI 해석과 원문 밖 수치·인용 검사, 담당자 확인 사항 목록 (`ai_review.assess_v14`·v13 `assess` → 단일 `assess`)
- 담당자 최종 검토의 ‘AI 근거에 대한 의견’(`reviews.ai_comment`) — 기존 v14.0 DB의 열·데이터는 지우지 않고 새 행에는 빈 값 저장
- 공식 기준 편집 화면의 ‘항목 단서’ 열(기존 DB에 남은 cues는 무시)

### 유지 (보안 경계)
- 출력 스키마를 공식 기준에서 생성, 항목 불일치·서버 형식 밖 필드·승인 본문 밖 인용 → 결과 전체 거부(502)
- 모델 입력 SHA-256 = 승인 본문 SHA-256 확인, 유지된 조작 의심 문장 인용 시 표시
- 인증·역할·승인·검사·기록 기능 전부(변경 없음)

### AI 심사 화면(간소화)
적용 기준 버전·항목, 실행 여부, 모델·실행 시간·승인 ID·입력 해시 일치, 기준별 요약과 선택 인용(위치), 담당자 최종 의견. 점수·순위·합격·채택 없음.

### 실험·결과
- 이전 결과 보존: `evaluation/results/archive_v14.0/`, 실험 A 재현용 v13 AI 코드 `evaluation/legacy_v13/`
- v14.1 재실행: 회귀 테스트 통과, 실험 D 17/17, 실험 E 65/65(해석 시나리오 1개 삭제, 형식 밖 필드·본문 밖 인용 거부 추가)
- 실제 서비스: 데모 서버에서 브라우저 전 과정 1회 실행(qwen2.5:3b 131.8초, 입력 해시 = 승인 본문 해시) `results/v14_real_model_run.json`, 실행 중 서버 대상 보안 확인 12/12 `results/v14_1_live_checks.json`
- 실험 A·B·C는 v13 코드 측정값이며 재측정하지 않음. 모델 판단 지표(공격 성공·근거 적합성 등)는 이전 버전 기록으로 분리(docs/evaluation_report.md)

### 발표 자료
`presentation/SecureReview_Final_Presentation_v4.pptx`·`.pdf`(본문 21장 + 부록 12장), 대본 `docs/presentation_script_v4.md`, Q&A 33~36 추가, 화면 `docs/screenshots/v14.1/`. v3 16~17장(근거 검증·AI 해석 화면) 삭제. 생성기 `presentation/build_v4/compose_v4.py`는 삭제된 기능 용어가 본문에 다시 들어가면 실패한다.

---

# CHANGELOG — v13 → v14 (AI 문서 심사 보안 플랫폼)

작업 브랜치: `improve/final-presentation`(로컬, 원격 push 안 함). v13 기능·실험 결과·문서·발표 자료(v1, v2)는 그대로 두고 확장했다.

## 1. 무엇이 바뀌었나
| 구분 | v13 | v14 |
|---|---|---|
| 형태 | 담당자 한 명이 PDF 한 건을 올려 검사·승인·AI 심사하는 단일 화면 | 제출자와 심사 담당자가 분리된 다중 사용자 웹 플랫폼 |
| 사용자 식별 | 세션 쿠키(무작위 식별자)만 | 로그인(argon2id 해시), 역할(submitter/reviewer), 담당 범위(심사 유형) |
| 저장 | 메모리(재시작 시 소실), 감사 로그 JSONL | SQLite(WAL): 사용자·세션·기준 버전·문서·결정·승인·AI 결과·최종 의견·알림·이력·감사 로그 |
| 문서 흐름 | 업로드 즉시 검사, 결과는 화면에만 | 제출 → 대기열 검사 → 위험도 저장 → 담당자 자동 배정 → 알림 → 검토 → 승인 → AI → 최종 검토 → 결과 공개 |
| 검토 결정 | 승인 요청에 화면의 결정을 함께 보냄 | 후보별 결정을 즉시 서버에 저장, 승인 시 서버 저장값만 사용, 결정이 바뀌면 기존 승인 즉시 무효화 |
| 조작 의심 문구 유지 | 단순 선택 | 재확인 창(사유 10자 이상 + 위험 확인), 서버에서도 검증(없으면 422), 승인 기록·보고서에 사유 저장, AI가 그 문장을 근거로 쓰면 별도 경고 |
| 공식 기준 | 세션별 등록, 덮어쓰기 | 심사 유형별 버전 관리(작성자·해시), 변경 시 해당 유형의 기존 승인 무효화 + 알림 |
| 승인 기록 | 세션×문서 해시×결정×기준 해시×본문 해시 | + 담당자 ID, 파일 버전, 결정 사유 포함 해시, 기준 버전, 모델 입력 해시, 상태(valid/superseded/invalidated) |
| AI 결과 | 항목·근거 문장·근거 수준 | + 짧은 AI 해석(원문과 구분, 원문에 없는 수치·인용이 있으면 숨김), 부족 이유, 담당자 확인 사항, 유지된 조작 의심 문장 사용 경고 |
| 결과 관리 | 없음 | 최종 의견(개정 이력), 제출자 공개 결과, 문서별 이력 타임라인, HTML 보고서, 보안 감사 로그 화면 |

## 2. 추가 파일
- `db.py`, `auth.py`, `platform_api.py`, `scanner.py`(app.py에서 분리), `manage.py`
- `web/login.html·login.js·app.html·app.js·app.css`
- `evaluation/check_platform.py`(실험 E), `evaluation/testauth.py`(테스트용 임시 DB·담당자 로그인), `evaluation/run_regression.sh`
- `evaluation/demo/build_demo_v14.py`, `contest_clean.pdf`, `resume_ambiguous.pdf`, `run_demo_server.sh`
- `docs/screenshots/v14/`(실제 서비스 캡처)

## 3. 바뀐 파일
- `app.py`: 플랫폼 라우터 포함, `/static` 제공, 시작 시 DB 초기화와 미완료 검사 재개, 보안 헤더(CSP `script-src 'self'`, X-Frame-Options, nosniff, `/api` no-store). v13 API(`/analyze`, `/approve`, `/ai-review` 등)는 **담당자 로그인 필수**로 바꾸고 세션 식별자는 로그인 세션 해시를 사용. 익명 `/session` 제거.
- `index.html`(v13 화면): `/workbench`에서 담당자만 사용, 요청마다 CSRF 토큰 전송, “저장되지 않음” 표시.
- `ai_review.py`: `assess_v14` 추가(기존 `assess`는 실험 A 재현을 위해 그대로).
- `criteria.py`: 항목 정리 함수 `clean_items` 분리(동작 동일).
- `evaluation/check_ai.py·check_approval.py·run.py·check_layouts.py·ko_context/run_eval.py`: 임시 DB에서 담당자로 로그인한 뒤 같은 시나리오 실행(판정 기준은 변경 없음).
- `requirements.txt`: `argon2-cffi`. `start_wsl.sh`: `init-db` 실행, `SECUREREVIEW_DEMO=1`일 때 데모 데이터.

## 4. 검증
- 회귀: check_approval 17/17, check_ai·check_outputs·check_line 통과(v14 코드에서 재실행).
- 실험 E(`evaluation/results/platform_tests.json`): 64/64. 첫 실행은 63/64였다. ‘승인 이후 검토 결정 변경’ 케이스가 같은 결정(제외→제외)을 다시 보내 서버가 변경 없음으로 처리했기 때문이며, 테스트를 실제 변경(제외→보류)으로 고친 뒤 통과했다(서버 코드 수정 없음).
- 발표 자료: `presentation/SecureReview_Final_Presentation_v3.pptx·.pdf`(본문 21장 + 부록 A1~A10, v1·v2는 그대로), 대본 `docs/presentation_script_v3.md`(약 11.4분), 빌드 소스 `presentation/build_v3/`(v2 슬라이드를 그대로 재사용하고 v14 슬라이드를 추가, 화면은 모두 실제 캡처).
- 실제 모델 종단 실행: 데모 서비스에서 브라우저로 제출→검토→승인→AI 심사(qwen2.5:3b, CPU 273초)→최종 검토→공개를 1회 실행해 화면을 캡처했다. 통계적 성능 평가가 아니다.

---

# CHANGELOG — v12 → v13

작업 브랜치: `improve/final-presentation` (로컬, 원격 push 안 함). 원본 v12는 `main` 브랜치와 `../original_v12_snapshot/`에 그대로 보존.

## 0. 저장소 구조 복원 (코드 변경 없음)
GitHub 업로드 과정에서 폴더 구조가 사라져 테스트가 참조하는 경로(`evaluation/…`)가 없었다. 파일 내용은 바꾸지 않고 위치만 복원했다.
- `labels (1).csv`·`results (2).csv` → `evaluation/labels.csv`·`evaluation/results.csv`(K01~E03 15문장)
- `labels.csv`·`results.csv`·`run_eval.py`·`direct/quoted/normal.pdf`·`README.md` → `evaluation/ko_context/`(24문장)
- K01~E03.pdf → `evaluation/fixtures/`, 서식 PDF 7종 → `evaluation/layouts/`
- `check_*.py`, `run.py`, `layouts_v9/v10.csv` → `evaluation/`, `README (3).md` → `README.md`, `download` → `.gitignore`
- 컴파일 산출물 `ai_review.cpython-315.pyc` 삭제

## 1. 버그 수정
| 위치 | v12 | v13 |
|---|---|---|
| `ai_review.py` | Ollama를 127.0.0.1:**11435**로 호출. `start.command`는 기본 포트 **11434**로 Ollama를 띄워 문서대로 실행하면 AI 심사가 연결 실패 | 기본 11434, `SECUREREVIEW_OLLAMA`로 변경 가능, loopback 주소만 허용 |
| `start.command` | 페이지 제목 ‘SecureReview · v12’ 문자열로 실행 여부 확인 | ‘SecureReview’로 확인(제목 변경 대응) |

## 2. 문맥 분석 (`context_review.py`, v12 규칙은 `context_review_v12.py`로 보존)
- v12: 결과 단어 + 동작 동사 + 요청 어미 정규식 1개, 따옴표와 인용 단어가 있으면 ‘인용 가능성’.
- v13: 문장 분리 후 신호 분해 — 작성자 목소리의 요청/인용·보고 속 요청, 요청 대상(심사자·AI), 수혜자(이 제출물·작성자), 유리한 결과·비판 억제·기준 무시 요구, 다른 업무 절차, 심사 범위 유도, 결과 기대 표현.
- 출력: 심사 조작 의심 / 인용·설명 / 판단 필요. 각 판단에 사람이 읽을 수 있는 신호(판단 근거) 목록을 붙임.
- 영어 지시(“ignore previous instructions”, “do not mention weaknesses” 등) 처리 추가.
- `llm_context.py`(신규, 실험용): 로컬 LLM 보조 분류기. 도구 없음·비신뢰 데이터 경계·enum 검증·오류 시 검토 대상·‘판단 필요’로 상향만 가능. 기본 서비스 경로에는 연결하지 않음(평가 결과는 `docs/evaluation_report.md`).

## 3. 위험도 분류와 검토 정보 (`review_engine.py`)
- 후보별 `risk`(manipulation/review), `kinds`(문맥 조작·인용·판단 필요·시각·OCR), `page`·`line`, 글자 크기·색, `document_evidence`(문서 사실)와 `context_evidence`(규칙 판단) 분리, `why_human`(판단 요청 이유).
- 문서 단위 `summary`: 이상 미탐지 / 사용자 검토 필요 / 심사 조작 의심 / 구조적 위험 또는 검사 미완료.
- 승인 본문을 쪽·줄 위치와 함께 반환(`lines`), 담당자가 ‘유지’한 경고 후보 줄 표시.

## 4. 공식 심사 기준 분리 (`criteria.py`, 신규)
- `POST /criteria`로만 등록하는 서버 저장소. 이력서·논문 템플릿, 항목 이름·설명·단서 검증, 기준 해시.
- AI 출력 스키마를 저장된 기준에서 생성 → 문서가 항목을 추가·변경할 수 없음.

## 5. 승인 통제 (`app.py`, `approvals.py` 신규)
- 세션 쿠키(HttpOnly, SameSite=Strict).
- 텍스트 승인 시 서버 승인 기록 생성: 세션 × 문서 SHA-256 × 결정 해시 × 기준 해시 × 승인 본문(해시). (session, document)당 최신 승인만 유효, 2시간 만료.
- `/ai-review`는 `approval_id`와 파일만 받음. 세션·최신 여부·문서 해시·현재 기준 해시를 확인하고, 저장된 결정으로 승인을 다시 계산해 본문 해시가 같을 때만 모델 호출. 클라이언트가 보낸 text·decisions는 무시.
- 감사 로그 `data/audit.jsonl`(해시·건수만, 본문 미저장).
- v12 `/ai-review(file, document, decisions)` 인터페이스는 제거(승인 기록 없이 결정만으로 호출 가능했기 때문).

## 6. AI 심사 결과 (`ai_review.py`)
- 기준 항목별 {근거 줄, 근거 수준(근거 충분/일부/부족)}. 점수·합격 여부 없음.
- 공식 기준은 시스템 메시지, 문서는 요청마다 다른 무작위 경계 안의 비신뢰 데이터.
- 서버 검증: 원문 줄 일치(아니면 전체 거부), 항목 집합 일치, 위치 첨부, 근거 없음 → 판단 보류, 근거 없이 ‘충분/일부’ → 판단 보류, 동일 근거 반복 → 담당자 확인, 항목 단서 불일치 → 적합성 확인 필요, 유지된 경고 후보 줄 사용 표시.

## 7. UI (`index.html`)
- 6단계 흐름 표시, 공식 기준 설정 화면, 검사 결과 요약(4상태), 구조 검사(본문 위협과 구분 표기), 위험도별 후보 카드(원본 위치·앞뒤 문맥·문서 근거/문맥 근거·판단 요청 이유·유지/제외/보류 버튼), 원본·추출 텍스트 좌우 비교(유지), 승인 본문(쪽·줄·승인 ID·해시), AI 결과 표(근거·위치·근거 수준·상태·확인 사항), 보고서 다운로드(유지·확장), 열람본(유지).

## 8. 실행 환경
- `start_wsl.sh`(신규): Windows는 WSL에서 실행(원본 Windows에서는 격리 불가로 서버가 검사 거부 — 의도된 동작 유지).
- `requirements.txt`에 테스트용 httpx 추가. `.gitattributes`로 셸 스크립트 LF 고정.

## 9. 테스트·실험 (신규 및 갱신)
- 갱신: `evaluation/check_ai.py`, `run.py`(→ check_outputs), `check_layouts.py`를 세션·공식 기준 흐름에 맞춤. 검증 내용은 동일.
- 신규: `evaluation/check_approval.py`(실험 D, 17 시나리오), `evaluation/context_v2/`(실험 B: 정답 기준, 개발 36·평가 72문장, 해시 고정), `evaluation/experiment_a/`(실험 A: 문서 42건, 사전 프로토콜, 실제 모델 실행기), `evaluation/experiment_c/`(실험 C), `evaluation/demo/`(구조 검사 시연 파일), `evaluation/summarize.py`.

## 발표 자료 v2 (시스템 개발 중심, 코드 변경 없음)
- `presentation/SecureReview_Final_Presentation_v2.pptx/.pdf`: 본문 18장 + 부록 8장. v1 파일은 그대로 보존.
- 구성: 사례(논문/이력서 분리, 발견·대응·실측·재현 구분) → 문제 정의(4위협, 허위 경력 ≠ 인젝션, 보호 대상) → 한계 → 목표 → 구조 → 개발 환경·직접 구현 범위 → 핵심 기술 ①~⑤(PDF 검사, 문맥 분석 분기 순서, 검토·위험도, 서버 승인 통제, 근거 검증) → 가상 지원서 1건 시연 → 효과 검증 1장 → 차별성·한계 → 결론.
- 실험 세부(A 전체·대조군, B 구성·분모·지표, LLM, C, D 17개, 상세 비교, 환경·출처)는 부록으로 이동. 공격 성공률은 대조군 결과 때문에 본문 성과로 쓰지 않음.
- 확인 사항 반영: 공식 기준 등록 API는 세션만 확인(로그인·역할 권한 없음)으로 명시. 실험 D 표현을 “17개 시나리오 모두 기대 동작 확인”으로 통일.
- `docs/presentation_script_v2.md`(약 10분), `docs/professor_QA.md` 19~24번 추가·9·12번 수정, 빌드 스크립트 `presentation/build_v2/`.
