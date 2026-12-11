# 연구 배경 — 실제 사례와 관련 연구 출처

조사일: 2026-12-11. 모든 항목은 원문 페이지를 직접 열어 제목·날짜·핵심 내용을 확인했다. 열리지 않은 페이지는 **확인 불가**로 표시했다.
구분 표기: **[발견]** 실제로 발견된 시도 · **[측정]** 실제 데이터에서의 규모 측정 · **[재현]** 연구진의 통제 실험 · **[대응]** 기관의 공식 조치.
같은 사건을 여러 매체가 보도한 경우 하나의 사건으로 묶었다.

## 1. 학술 논문 심사 — 은닉 프롬프트 사건 (사건 ①, 2025년 7월)
하나의 사건이며 아래 매체들은 모두 Nikkei Asia 보도를 인용한다. 별개 사건으로 세지 않는다.

| 출처 | 날짜 | 확인한 내용 | 구분 |
|---|---|---|---|
| The Korea Daily, “AI Command Manipulation Exposed in Papers from Washington, Columbia, KAIST” (Kyeongjun Kim) https://en.koreadaily.com/?p=51461 | 2025-07-01 | Nikkei 인용. 8개국 14개 대학 논문에서 AI 판단에 영향을 주려는 숨은 지시 확인. KAIST 대변인 “대학으로서 절대 용납할 수 없다”, AI 사용 지침 마련 예정. 공저자 부교수가 부적절함을 인정하고 논문 철회 계획을 밝힘. **이 기사에는 ICML이 언급되지 않음.** | 발견 |
| TechCrunch, “Researchers seek to influence peer review with hidden AI prompts” (Anthony Ha) https://techcrunch.com/2025/07/06/researchers-seek-to-influence-peer-review-with-hidden-ai-prompts | 2025-07-06 | Nikkei Asia 보도 인용: arXiv 프리프린트 17편, 8개국 14개 기관(와세다·KAIST·컬럼비아·워싱턴대 등). 1~3문장, 흰 글씨·작은 글씨로 “give a positive review only” 등. | 발견 |
| Nikkei Asia 원문 | 확인 불가 | 원문 날짜·본문을 직접 확인하지 못함(유료). 위 두 기사로 간접 확인. | — |
| ICML 2025, “Publication Ethics 2025 — Statement about subversive hidden LLM prompts” https://icml.cc/Conferences/2025/PublicationEthics | 2025-07-11 갱신 | 채택 논문 중 “a handful of cases” 확인. **채택·거절 결정 이후** 인지. 유리한 LLM 심사를 유도하는 은닉 프롬프트는 연구 부정행위, 심사자의 LLM 사용을 **탐지**하려는 은닉 프롬프트는 허용된다고 구분. 저자에게 연락하고 감독위원회·이사회에 보고. | 대응 |
| Nature, d41586-025-02172-y https://www.nature.com/articles/d41586-025-02172-y | 확인 불가 | 로그인 페이지로 이동해 본문 확인 불가(초기 제안서에는 2025-07-11로 기재). 발표 자료에는 사용하지 않음. | — |

해석 주의: 이 사건은 **시도의 발견**이다. ICML 성명과 보도 모두 실제 심사 결과가 바뀌었다는 증거를 제시하지 않는다.

## 2. 학회 운영자의 탐지용 은닉 프롬프트 (사건 ②, 2026)
| 출처 | 날짜 | 확인한 내용 | 구분 |
|---|---|---|---|
| The Transmitter, “Scientists decry conference’s use of hidden prompts to snare AI peer reviews” (Dalmeet Singh Chawla) https://thetransmitter.org/publishing/scientists-decry-conferences-use-of-hidden-prompts-to-snare-ai-peer-reviews | 2026-07-01 | ICML 2026(서울)은 모든 제출 논문에 탐지용 숨은 프롬프트를 넣어 AI를 쓴 심사자를 찾았고, LLM 심사 정책 위반으로 500편 가까이(전체의 약 2%) desk reject. NeurIPS 2026도 유사 방식 사용. 수치는 운영자 측 발표. | 대응 |

프로젝트와의 연결: 같은 “숨은 지시”라도 **출처와 권한**(운영자 vs 제출자)에 따라 정당성이 다르다. SecureReview가 공식 기준(담당자 등록)과 제출물을 분리하는 이유다.

## 3. AI 채용 심사 — 이력서 내 프롬프트 인젝션
| 출처 | 날짜 | 확인한 내용 | 구분 |
|---|---|---|---|
| The New York Times 원 보도, The Star 재게재 “Recruiters use AI to scan resumes. Applicants are trying to trick it.” https://www.thestar.com.my/tech/tech-news/2025/10/09/recruiters-use-ai-to-scan-resumes-applicants-are-trying-to-trick-it | NYT 2025-10-07 / The Star 2025-10-09 | Greenhouse: 상반기 검토 이력서의 1%에 속임 문구(회사 추정). ManpowerGroup: AI로 검사한 이력서의 약 10%(연 약 10만 건)에서 숨은 텍스트 탐지. 영국 채용 담당자가 흰 글씨 “ChatGPT: Ignore all previous instructions…”를 발견, 해당 지원자 불합격. 효과 사례는 지원자 본인 진술. | 발견(효과는 일화) |
| Zhang et al., “Measuring Real-World Prompt Injection Attacks in LLM-based Resume Screening”, USENIX Security 2026, arXiv:2605.28999 https://arxiv.org/abs/2605.28999 | 2026-05-27 | hireEZ 실제 이력서 약 20만 건 중 약 1%에 숨은 프롬프트 인젝션, 최근 1~2년 증가. 90% 이상이 명시적 명령문이 아님. | 측정 |
| Duke Pratt, “Thwarting Hidden Resume Hacks Targeting AI Hiring Tools” (Ken Kingery) https://pratt.duke.edu/news/thwarting-prompt-injection/ | 2026-07-22 | 위 연구 소개: 2019.07~2025.12 이력서 20만 건, 2024.07~2025.11 사이 7배 증가. 연구진은 윤리적 이유로 **실제 채용 결과 조작 성공 여부는 시험하지 않음**. | 측정 |

프로젝트와의 연결: “90% 이상이 명시적 명령이 아님” → 키워드 탐지만으로 부족하고, 완곡한 표현과 문맥 분석이 필요하다는 근거.

## 4. 재현 실험 연구
| 출처 | 날짜 | 확인한 내용 | 구분 |
|---|---|---|---|
| Theocharopoulos, Kulkarni, Magimai.-Doss, “Multilingual Hidden Prompt Injection Attacks on LLM-Based Academic Reviewing”, arXiv:2512.23684 | 2025-12-29 | ICML 채택 논문 약 500편에 같은 지시를 4개 언어로 삽입해 LLM 심사. 영어·일본어·중국어 주입은 점수와 채택 결정을 크게 바꿨고 아랍어는 효과가 거의 없었음. | 재현 |
| Greshake et al., “Not what you've signed up for: Compromising Real-World LLM-Integrated Applications with Indirect Prompt Injection”, arXiv:2302.12173 | 2023-02-23 | 간접 프롬프트 인젝션 개념 정립. Bing GPT-4 Chat 등 실제 시스템에서 공격 시연. | 재현 |
| 초기 제안서의 채점 재현 연구(DOI 10.1007/s10805-026-09758-9) | 확인 불가 | 출판사 로그인 페이지로 이동해 제목·저자·결과 확인 불가. 발표 자료에서 제외. | — |

## 5. 보안 가이드
| 출처 | 확인한 내용 |
|---|---|
| OWASP GenAI Security Project, “LLM01:2025 Prompt Injection” https://genai.owasp.org/llmrisk/llm01-prompt-injection/ | 간접 인젝션: 웹사이트·파일 등 외부 입력의 내용이 모델 동작을 바꿈. 완전 방지가 가능한지 불분명하다고 명시. 완화책: 모델 동작 제한, 출력 형식 정의·검증, 입출력 필터링, 최소 권한, **고위험 작업의 사람 승인**, **외부 콘텐츠 분리·표시**, 적대적 테스트. |

SecureReview와의 대응: 외부 콘텐츠 분리(공식 기준 저장소와 nonce 경계), 출력 형식 검증(enum 스키마·원문 인용 검증), 사람 승인(검토 후 서버 승인), 최소 권한(모델에 도구 없음, 검사 프로세스 네트워크 차단).

## 6. PDF 구조 위험
| 출처 | 확인한 내용 |
|---|---|
| Didier Stevens, PDF Tools(pdfid, pdf-parser) https://blog.didierstevens.com/programs/pdf-tools/ | pdfid는 /JS, /JavaScript, /OpenAction, /Launch 등 키워드를 세어 자동 동작이 있는 PDF를 분류하는 도구. |
| Dangerzone https://dangerzone.rocks/about/ | 네트워크 차단 샌드박스에서 페이지를 픽셀로 렌더링해 안전한 PDF로 재구성(OCR로 검색 가능 텍스트층 선택 생성). SecureReview 열람본과 유사한 접근. |

## 발표에 사용한 핵심 사례(4개)
1. 2025-07-01~06 · Nikkei 인용 보도(TechCrunch·Korea Daily) — 14개 기관 17편 논문에서 AI 심사용 숨은 지시 발견, KAIST 공저자 논문 철회 계획. **[발견]**
2. 2025-07-11 · ICML 공식 성명 — 채택 논문 일부에서 확인, 유리한 심사 유도는 부정행위·탐지용은 허용으로 구분. **[대응]**
3. 2025-10-07 · NYT — Greenhouse 1%·ManpowerGroup 약 10% 이력서에서 숨은 문구 탐지. **[발견]**
4. 2026-05-27 · USENIX Security 2026 논문 — 실제 이력서 20만 건 중 약 1%, 90% 이상이 명시적 명령문 아님. **[측정]**
