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
