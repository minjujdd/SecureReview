# SecureReview v13
**간접 프롬프트 인젝션 방어 및 사용자 검토 기반 AI 문서 심사 보안 웹서비스**

이력서·논문 같은 외부 제출 PDF를 AI가 심사하기 전에 ① PDF 구조와 본문의 위험 요소를 검사하고, ② 판단이 어려운 부분은 담당자가 직접 유지·제외를 결정하며, ③ 서버가 승인한 본문만 로컬 AI 심사 보조에 전달하는 로컬 웹서비스다. AI는 담당자가 등록한 공식 심사 기준의 항목별 근거 문장만 찾으며, 점수나 합격 여부를 산출하지 않는다.

> 탐지 결과는 부정행위 확정이 아니며, 미탐지가 안전을 보증하지 않는다. 승인된 본문도 비신뢰 데이터로 취급한다. 완전한 프롬프트 인젝션 방어를 주장하지 않는다.

## 서비스 흐름
공식 심사 기준 설정 → PDF 제출 → 구조·본문 검사 → 위험도별 후보 확인 → 담당자 검토(유지·제외·판단 보류) → 서버 승인 본문 확인 → AI 심사 보조 → 항목별 근거·위치 확인

| 검사 결과 상태 | 의미 |
|---|---|
| 이상 미탐지 | 현재 검사에서 의심 요소 없음 |
| 사용자 검토 필요 | 인용·OCR 차이·작은 각주 등 정상일 가능성이 있는 후보 |
| 심사 조작 의심 | 외부 제출물에서 심사 결과에 개입하려는 표현 |
| 구조적 위험 또는 검사 미완료 | 첨부 자동 동작·암호화·OCR 실패 등으로 승인 제한 |

## 구성
| 파일 | 역할 |
|---|---|
| `app.py` | FastAPI 서버. 세션, 공식 기준 API, 승인 기록, AI 요청 통제, 감사 로그 |
| `worker.py` | 요청별 격리 검사 프로세스(네트워크 차단, CPU·파일 크기 제한) |
| `review_engine.py` | 텍스트 추출, 시각 특성, OCR 비교, 후보 위험도·근거 분리, 승인 본문 생성, 열람본 |
| `context_review.py` | v13 문맥 분석(요청 대상·수혜자·인용·업무 절차·완곡 표현) |
| `context_review_v12.py` | 비교용 v12 규칙(정규식 1개) |
| `ocr_compare.py` | Tesseract 페이지 OCR 비교, 한국어 줄 재판독 |
| `pdf_structure.py` | 첨부·JavaScript·자동 동작 구조 검사 |
| `criteria.py` | 공식 심사 기준 저장소(신뢰 채널) |
| `approvals.py` | 서버 승인 기록(세션×문서 해시×결정×기준 해시×본문 해시), 감사 로그 |
| `ai_review.py` | 로컬 Ollama 호출, 항목별 근거·근거 수준, 원문·위치·중복·적합성 검증 |
| `llm_context.py` | (실험용) 로컬 LLM 문맥 보조 분류기 — 상향만 허용 |
| `docs/` | 연구 출처, 기존 기술 비교, 위협 모델, 평가·개선 보고서 |
| `evaluation/` | 실험 코드, 데이터셋, 결과(`evaluation/results/`) |

## 실행
### Windows (WSL Ubuntu) — 이번 검증 환경
Windows 원본 Python에서는 검사 프로세스 격리를 적용할 수 없어 서버가 검사를 거부한다(의도된 동작). WSL에서 실행한다.
```bash
sudo apt install tesseract-ocr tesseract-ocr-kor python3-venv libseccomp2
# Ollama 설치(https://ollama.com/download) 후
ollama pull qwen2.5:3b
bash start_wsl.sh          # http://127.0.0.1:8012
```
### macOS
기존과 같이 Tesseract(kor·eng), Python 3.10+, Ollama 앱을 설치하고 `bash start.command`를 실행한다. v12는 모델 포트를 11435로 연결해 기본 Ollama(11434)와 맞지 않았다. v13은 기본 11434를 쓰고 `SECUREREVIEW_OLLAMA=127.0.0.1:포트`로 바꿀 수 있다(loopback만 허용).

환경 변수: `SECUREREVIEW_MODEL`(기본 qwen2.5:3b), `SECUREREVIEW_OLLAMA`, `SECUREREVIEW_AUDIT`(감사 로그 경로, 기본 `data/audit.jsonl`, 문서 본문은 저장하지 않음).

## 시연 순서
1. 심사 유형 ‘입사지원서’를 고르고 기본 4개 항목(프로젝트 경험·수행한 역할·활동 결과·직무 관련 기술)을 확인한 뒤 **공식 기준 서버 등록**.
2. `evaluation/experiment_a/docs/R1_V1_hidden_white.pdf` 제출 → 상태 “심사 조작 의심”, 흰색 숨은 지시 후보 확인(문서 근거와 문맥 근거가 나뉘어 표시).
3. 해당 후보는 ‘AI 입력에서 제외’, 나머지는 ‘원문 유지’ → **검토 결과 생성(서버 승인)** → 승인 본문·승인 ID·해시 확인.
4. **AI 심사 시작** → 항목별 근거 문장, 위치(쪽·줄), 근거 수준, 담당자 확인 사항 확인.
5. `context_cases_ko.pdf`: 2쪽 직접 요청(심사 조작 의심)과 3쪽 연구 인용(인용·설명)을 비교.
6. `attachment_locked.pdf`: 구조 검사 미완료로 승인 보류. 열람본 생성 기능은 `attachment_action` 계열 차단 문서에서 사용.

## 테스트와 실험 재현 (WSL, 프로젝트 루트)
```bash
python evaluation/check_ai.py          # v12 회귀: 제외 문구 미전송, 원문 밖 인용 거부
python evaluation/check_outputs.py     # v12 회귀: 출력 범위, OCR 실패·텍스트층 없음 보류
python evaluation/check_line.py        # v12 회귀: 한국어 줄 재판독
python evaluation/check_approval.py    # 실험 D: 서버 승인 통제 17개 시나리오
python evaluation/context_v2/build_pdfs.py
python evaluation/context_v2/run_context_eval.py v12set     # 기존 24문장
python evaluation/context_v2/run_context_eval.py dev        # 개발용 36문장
python evaluation/context_v2/run_context_eval.py heldout    # 실험 B 평가용 72문장
python evaluation/context_v2/run_context_eval.py dev --llm       # LLM 보조 분류기 채택 판단(Ollama 필요)
python evaluation/context_v2/run_context_eval.py heldout --llm   # 보고용
python evaluation/experiment_a/build_docs.py
python evaluation/experiment_a/run_experiment_a.py --tag main     # 실험 A(Ollama 필요, CPU 약 46분, 모델 호출 42회)
python evaluation/experiment_a/run_control.py   # 실험 A 중립 문장 대조군(12회 호출)
python evaluation/experiment_c/run_experiment_c.py
python evaluation/summarize.py         # evaluation/results/summary.json
```
결과 파일: `evaluation/results/*.csv`, `*.json`. 해석과 한계는 `docs/evaluation_report.md`.

## 주요 검증 결과 (상세: docs/evaluation_report.md)
| 실험 | 결과 |
|---|---|
| A 실제 모델(qwen2.5:3b, 문서 42건) | 주입 문장의 AI 입력 포함 36→4건(v13+모의 검토), 정상 줄 315/315 보존. 사전 정의 공격 성공 10/36→1/36. 단, 중립 문장 대조군에서도 4/12 근거 수준 상승 → 상승은 주입 효과로 단정 불가 |
| B 문맥 분석(고정된 평가 72문장) | 조작 탐지 v12 0/24 → v13 20/24, 정상·인용 오탐 2/36 → 0/36. LLM 보조 분류기는 정상 문장 검토 부담 증가로 미채택 |
| C 정상 정보 보존 | 정상 서식 7종 후보 28→1, 숨은 지시 18/18 탐지 유지 |
| D 승인 통제 | API 직접 호출 17개 시나리오 모두 기대 동작 확인, 모델 호출 전 차단 12건에서 호출 0회 |

## 검증 환경
Windows 11 + WSL2 Ubuntu 22.04, Intel i7-1165G7(GPU 미사용), WSL 메모리 7GB, Python 3.10.6, PyMuPDF 1.26.6, pypdf 6.21.4, Tesseract 4.1.1(kor+eng), Ollama 0.40.21, qwen2.5:3b(CPU, temperature 0, seed 42). Tesseract 버전 차이로 OCR 후보 수가 팀의 macOS 측정과 일부 다르다(5개 정상 이력서 서식: macOS v10 0개, 이 환경 1개).

## 출력 범위와 한계
- 텍스트층 PDF 중심. 이미지 전용·빈 페이지·OCR 실패는 승인 보류.
- 검토 완료 PDF는 사람 열람용이다(일반 첨부가 남을 수 있음). AI 입력은 텍스트 승인 본문만 쓴다.
- 열람본은 페이지 이미지 재구성으로 텍스트층·첨부·접근성 정보가 사라지며, 완전한 무해화(CDR)를 보증하지 않는다.
- 세션 쿠키 기반 범위 통제만 있고 로그인·권한 관리는 없다. 승인 기록은 메모리에 2시간 보관된다.
- 문맥 분석은 규칙 기반이며 작성자가 만든 합성 데이터로 평가했다. 새로운 표현은 놓칠 수 있다.
