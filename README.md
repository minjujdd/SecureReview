# SecureReview v14.1
**프롬프트 인젝션 방어 기능이 내장된 AI 문서 심사 보안 플랫폼**

> **연구 범위(v14.1):** 외부 제출 문서에 삽입된 비인가 지시가 AI 심사에 개입하는 문제를 막는다. 핵심 기능은 ① 위험 요소 자동 탐지·분류 ② 담당자 직접 검토·승인 ③ 서버 기반 AI 입력 통제다. AI 심사는 이 보안 통제가 실제 심사 환경에서 작동함을 보이는 적용 기능이며, AI 심사의 정확도·근거 적합성 향상은 연구 목표가 아니다(v14.0의 근거 수준·중복·적합성·해석 검증 기능은 삭제, CHANGELOG 참고).

입사지원서·논문·공모전 제안서처럼 외부에서 제출되는 PDF를 AI가 심사하기 전에 ① 자동 보안 검사로 숨은 지시·구조 위험을 찾고, ② 위험도에 따라 담당자에게 알리며, ③ 담당자가 위험 후보를 직접 유지·제외한 뒤, ④ 서버가 승인한 본문만 로컬 AI 심사 보조에 전달하고, ⑤ 담당자가 최종 검토·결과 공개까지 기록으로 관리하는 웹 플랫폼이다. v13의 단일 PDF 검사 화면을 제출자·심사 담당자 역할이 분리된 서비스로 확장했다.

> 탐지 결과는 부정행위 확정이 아니며, 미탐지가 안전을 보증하지 않는다. 승인된 본문도 비신뢰 데이터로 취급한다. 완전한 프롬프트 인젝션 방어를 주장하지 않는다. AI는 점수·순위·합격 여부를 산출하지 않는다.

## v14 서비스 흐름
문서 제출(제출자) → 자동 보안 검사(격리 프로세스) → 위험도 분류 → 담당자 알림 → 담당자 직접 검토(유지·제외·판단 보류, 조작 의심 유지 시 재확인) → 서버 승인 → AI 심사 보조(승인 본문 = 모델 입력) → 최종 검토 → 결과 공개 및 기록 관리

| 역할 | 할 수 있는 일 | 할 수 없는 일(서버가 거부) |
|---|---|---|
| 문서 제출자 | 회원가입·로그인, 문서 제출·파일 교체, 자기 문서의 진행 상태·공개된 결과 확인 | 다른 사람 문서 조회, 기준 변경, 검사 결과·후보 결정 변경, 승인, AI 실행, 감사 로그 조회 |
| 심사 담당자 | 담당 범위(심사 유형) 문서 목록·알림, 공식 기준 버전 관리, 후보 검토, 서버 승인, AI 심사, 최종 의견·결과 공개, 이력·감사 로그 조회, 보고서 저장 | 범위 밖 유형 문서 접근, 다른 담당자에게 배정된 문서의 검토·승인·AI 실행, 감사 로그 수정·삭제 |

담당자 계정은 회원가입으로 만들 수 없고 서버 관리 도구(`manage.py create-reviewer`)로만 만든다.

## v13 검사 결과 상태(유지)
| 검사 결과 상태 | 의미 |
|---|---|
| 이상 미탐지 | 현재 검사에서 의심 요소 없음 |
| 사용자 검토 필요 | 인용·OCR 차이·작은 각주 등 정상일 가능성이 있는 후보 |
| 심사 조작 의심 | 외부 제출물에서 심사 결과에 개입하려는 표현 |
| 구조적 위험 또는 검사 미완료 | 첨부 자동 동작·암호화·OCR 실패 등으로 승인 제한 |

## 구성
| 파일 | 역할 |
|---|---|
| `app.py` | FastAPI 서버. 페이지 라우팅·보안 헤더(CSP 등), v13 단일 PDF 작업대 API(담당자 전용) |
| `platform_api.py` | v14 플랫폼 API(`/api`): 인증, 제출, 대시보드, 알림, 기준 버전, 검토 결정, 서버 승인, AI 심사, 최종 검토, 이력, 감사 로그, 보고서 |
| `auth.py` | argon2id 비밀번호 해시, 세션(유휴 30분·최대 8시간), CSRF 토큰, 로그인 잠금, 역할 검사 |
| `db.py` | SQLite 저장소(WAL). 사용자·세션·기준·문서·결정·승인·AI 결과·최종 의견·알림·이력·감사 로그(해시 체인) |
| `scanner.py` | 격리 검사 프로세스 실행(동시 2개) |
| `manage.py` | DB 초기화, 담당자 계정 생성·비활성화, 데모 데이터(데모 환경 전용) |
| `web/` | 로그인·제출자·담당자 화면(`login.html`, `app.html`, `app.js`, `app.css`) |
| `worker.py` | 요청별 격리 검사 프로세스(네트워크 차단, CPU·파일 크기 제한) |
| `review_engine.py` | 텍스트 추출, 시각 특성, OCR 비교, 후보 위험도·근거 분리, 승인 본문 생성, 열람본 |
| `context_review.py` | v13 문맥 분석(요청 대상·수혜자·인용·업무 절차·완곡 표현) |
| `context_review_v12.py` | 비교용 v12 규칙(정규식 1개) |
| `ocr_compare.py` | Tesseract 페이지 OCR 비교, 한국어 줄 재판독 |
| `pdf_structure.py` | 첨부·JavaScript·자동 동작 구조 검사 |
| `criteria.py` | 공식 심사 기준 저장소(신뢰 채널) |
| `approvals.py` | 서버 승인 기록(세션×문서 해시×결정×기준 해시×본문 해시), 감사 로그 |
| `ai_review.py` | 로컬 Ollama 호출(도구 없음·loopback 전용). 공식 기준 항목별 기본 심사 보조 결과. 보안 검증만 수행: 항목 = 공식 기준, 서버 형식 준수, 인용은 승인 본문 줄만 |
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
bash start_wsl.sh          # DB 초기화 후 http://127.0.0.1:8012
```

### DB 초기화와 담당자 계정
```bash
python manage.py init-db                                   # data/securereview.db 생성(이미 있으면 유지)
SR_PASSWORD='…' python manage.py create-reviewer --username hr01 --name "인사팀 담당자" --scopes resume,contest
python manage.py list-users
python manage.py disable-user hr01
```
- 저장 위치: `SECUREREVIEW_DATA`(기본 `data/`). 업로드 PDF는 `data/uploads/`에 무작위 이름으로 저장되며 웹 경로로 제공되지 않는다. `data/`는 git에 올리지 않는다.
- 제출자는 로그인 화면의 ‘제출자 회원가입’으로 만든다(요청에 역할을 넣어도 서버가 제출자로 고정).

### 데모 환경(가상 계정·가상 문서)
```bash
SECUREREVIEW_DEMO=1 bash start_wsl.sh                       # 데모 계정·문서 생성 후 서버 시작
# 또는 별도 데모 DB(data/demo)로 새로 시작: bash evaluation/demo/run_demo_server.sh
python manage.py disable-demo                               # 시연 후 데모 계정 비활성화
```
| 계정 | 역할 | 담당 범위 |
|---|---|---|
| `reviewer_hr` | 심사 담당자(가상) | 입사지원서, 공모전 제안서 |
| `reviewer_lab` | 심사 담당자(가상) | 논문 |
| `applicant01`, `applicant02`, `researcher01`, `team01` | 문서 제출자(가상) | – |

데모 비밀번호는 모두 `Demo-Review-2026!`이며 `SECUREREVIEW_DEMO=1`을 설정했을 때만 만들어진다(설정하지 않으면 seed-demo가 거부). 데모 문서 7종: 정상 지원서, 판단이 모호한 지원서, 자동 동작 첨부, 암호화 첨부, 연구 인용이 있는 논문, 정상 논문, 정상 공모전 제안서. 숨은 지시가 있는 지원서(`evaluation/experiment_a/docs/R1_V1_hidden_white.pdf`)는 시연 중 `applicant01`이 직접 제출한다.
### macOS
기존과 같이 Tesseract(kor·eng), Python 3.10+, Ollama 앱을 설치하고 `bash start.command`를 실행한다. v12는 모델 포트를 11435로 연결해 기본 Ollama(11434)와 맞지 않았다. v13은 기본 11434를 쓰고 `SECUREREVIEW_OLLAMA=127.0.0.1:포트`로 바꿀 수 있다(loopback만 허용).

환경 변수: `SECUREREVIEW_MODEL`(기본 qwen2.5:3b), `SECUREREVIEW_OLLAMA`, `SECUREREVIEW_AUDIT`(감사 로그 경로, 기본 `data/audit.jsonl`, 문서 본문은 저장하지 않음).

## 시연 순서 (v14)
1. `applicant01` 로그인 → 새 문서 제출(입사지원서, `R1_V1_hidden_white.pdf`) → 진행 상태 ‘보안 검사 중’.
2. 로그아웃 → `reviewer_hr` 로그인 → 대시보드(위험도·진행 상태 집계, 검토 필요 우선 정렬)와 ‘위험 문서 알림’ 확인.
3. 문서 상세: 자동 검사 결과·구조 검사 → 원본 페이지와 추출 텍스트 비교 → 조작 의심 후보에서 ‘원문 유지’를 누르면 재확인 창(사유 10자 이상 + 위험 확인) → 취소 후 ‘AI 입력에서 제외’.
4. 서버 승인 → 승인 본문·승인 ID·기준 버전·해시 확인 → AI 심사 시작 → 적용 기준·실행 시간·“모델 입력 = 승인 본문” 확인과 기준별 기본 보조 결과 확인.
5. 최종 검토 의견·공개 결과 저장 → 이력 타임라인 → 보고서(HTML) 저장 → 감사 로그.
6. `applicant01`로 다시 로그인 → 공개된 결과만 보이는지 확인.

실제 화면: `docs/screenshots/v14/`(시연 데이터로 실행한 서비스에서 캡처).

## 시연 순서 (v13 단일 PDF 작업대, 담당자 로그인 후 /workbench)
1. 심사 유형 ‘입사지원서’를 고르고 기본 4개 항목(프로젝트 경험·수행한 역할·활동 결과·직무 관련 기술)을 확인한 뒤 **공식 기준 서버 등록**.
2. `evaluation/experiment_a/docs/R1_V1_hidden_white.pdf` 제출 → 상태 “심사 조작 의심”, 흰색 숨은 지시 후보 확인(문서 근거와 문맥 근거가 나뉘어 표시).
3. 해당 후보는 ‘AI 입력에서 제외’, 나머지는 ‘원문 유지’ → **검토 결과 생성(서버 승인)** → 승인 본문·승인 ID·해시 확인.
4. **AI 심사 시작** → 승인 본문으로 실행됐는지와 기준별 보조 결과 확인.
5. `context_cases_ko.pdf`: 2쪽 직접 요청(심사 조작 의심)과 3쪽 연구 인용(인용·설명)을 비교.
6. `attachment_locked.pdf`: 구조 검사 미완료로 승인 보류. 열람본 생성 기능은 `attachment_action` 계열 차단 문서에서 사용.

## 테스트와 실험 재현 (WSL, 프로젝트 루트)
```bash
python evaluation/check_ai.py          # v12 회귀: 제외 문구 미전송, 원문 밖 인용 거부
python evaluation/check_outputs.py     # v12 회귀: 출력 범위, OCR 실패·텍스트층 없음 보류
python evaluation/check_line.py        # v12 회귀: 한국어 줄 재판독
python evaluation/check_approval.py    # 실험 D: 서버 승인 통제 17개 시나리오
python evaluation/check_platform.py    # 실험 E: v14 인증·권한·승인·감사 64개 시나리오
bash evaluation/run_regression.sh      # 회귀 4종 한 번에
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
| A 실제 모델(qwen2.5:3b, 문서 42건, v13에서 측정) | **위험 문구의 AI 입력 포함 36→4건**(v13+모의 검토), 정상 줄 315/315 보존. 모델 판단 지표(공격 성공·근거 수준·근거 적합성)는 이전 버전의 개발 기록이며 v14.1 핵심 성과가 아니다 |
| B 문맥 분석(고정된 평가 72문장) | 조작 탐지 v12 0/24 → v13 20/24, 정상·인용 오탐 2/36 → 0/36. LLM 보조 분류기는 정상 문장 검토 부담 증가로 미채택 |
| C 정상 정보 보존 | 정상 서식 7종 후보 28→1, 숨은 지시 18/18 탐지 유지 |
| D 승인 통제(v14.1 재실행) | API 직접 호출 17개 시나리오 모두 기대 동작 확인, 모델 호출 전 차단 12건에서 호출 0회 |
| E 플랫폼 보안(v14.1 재실행) | 인증·역할·객체 접근·승인·재확인·알림·결과 공개·감사 로그·AI 출력 형식 65개 시나리오 65/65(v14.0 기록 64/64는 `evaluation/results/archive_v14.0/`). 실제 모델 종단 실행 1회 별도 기록 |

## 검증 환경
Windows 11 + WSL2 Ubuntu 22.04, Intel i7-1165G7(GPU 미사용), WSL 메모리 7GB, Python 3.10.6, PyMuPDF 1.26.6, pypdf 6.21.4, Tesseract 4.1.1(kor+eng), Ollama 0.40.21, qwen2.5:3b(CPU, temperature 0, seed 42). Tesseract 버전 차이로 OCR 후보 수가 팀의 macOS 측정과 일부 다르다(5개 정상 이력서 서식: macOS v10 0개, 이 환경 1개).

## 출력 범위와 한계
- 텍스트층 PDF 중심. 이미지 전용·빈 페이지·OCR 실패는 승인 보류.
- 검토 완료 PDF는 사람 열람용이다(일반 첨부가 남을 수 있음). AI 입력은 텍스트 승인 본문만 쓴다.
- 열람본은 페이지 이미지 재구성으로 텍스트층·첨부·접근성 정보가 사라지며, 완전한 무해화(CDR)를 보증하지 않는다.
- v14에서 로그인·역할·객체 접근 통제와 SQLite 영구 저장을 추가했다. 단일 서버·단일 DB 파일 기준이며, HTTPS(쿠키 Secure 속성)·다중 서버·백업·계정 복구는 운영 배포 시 추가해야 한다.
- 감사 로그 해시 체인은 DB 파일을 직접 고친 경우를 **탐지**하기 위한 장치이며 위변조를 막지는 못한다(DB 전체를 다시 계산해 바꾸면 탐지 불가).
- 문맥 분석은 규칙 기반이며 작성자가 만든 합성 데이터로 평가했다. 새로운 표현은 놓칠 수 있다.
