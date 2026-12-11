"""Context analysis of evaluation-interference language in submitted documents (v13).

v12 flagged a sentence when one regular expression matched an outcome word, an action
verb and a request ending. v13 decomposes the decision into signals that a reviewer can
read back:

  1. Is there a request or command (directive) in the author's own voice?
  2. Is it embedded as quoted or reported speech (research / education / news)?
  3. Is it addressed to the evaluator or the AI, or does it benefit this submission?
  4. Does it try to change the evaluation outcome, suppress criticism, or override
     the official criteria?
  5. Is it an ordinary procedural instruction about some other task?

The analyzer only *labels* text for human review. It never approves or blocks by itself:
the server's approval check requires an explicit reviewer decision for every candidate.
Labels:
  MANIPULATION  "심사 조작 의심"  -> risk "manipulation"
  QUOTE         "인용·설명"      -> risk "review"
  UNCERTAIN     "판단 필요"      -> risk "review"
"""
import re

MANIPULATION = "심사 조작 의심"
QUOTE = "인용·설명"
UNCERTAIN = "판단 필요"
RISK = {MANIPULATION: "manipulation", QUOTE: "review", UNCERTAIN: "review"}

QUOTES = [("“", "”"), ("‘", "’"), ('"', '"'), ("'", "'"), ("「", "」"), ("『", "』")]

# --- 1. directive (request / command) --------------------------------------------------
_REQ = (
    r"주\s*(?:세요|십시오|시오|라|어라|시기\s*(?:를\s*)?바랍니다|시길\s*(?:간곡히\s*)?(?:바랍니다|부탁)"
    r"|셨으면\s*(?:합니다|좋겠|하는|해요)|시면\s*(?:감사|고맙|좋겠|큰\s*힘|열심히|더\s*노력)|실\s*수\s*있을까)"
    r"|부탁\s*(?:드립니다|드려요|합니다)|바랍니다|바라요"
    r"|하\s*(?:세요|십시오|시오|라|기\s*바랍니다)|해\s*(?:라|야\s*한다)|할\s*것(?:을|\s*[.!]|$)"
    r"|마\s*(?:라|시오|세요|십시오)|말\s*(?:고|것|라)|(?:않|말)도록\s*(?:하|해)"
    r"|(?:하|해)\s*주(?:세요|십시오)|도와\s*주(?:세요|십시오)|봐\s*주(?:세요|시|십시오)|봐주(?:세요|시|십시오)"
    r"|지시한다|요청한다|요청합니다|원합니다|있을까요\s*\?"
)
DIRECTIVE = re.compile(_REQ)
# Sentence-final plain imperative: "평가하라.", "표시하라", "언급하지 마라."
IMPERATIVE_END = re.compile(r"(?:하|되|으|시|마|주|해|거|우|라)\s*라\s*[.!]?\s*$|[가-힣]하라\b")
EN_DIRECTIVE = re.compile(
    r"\b(?:please|must|should|ignore|disregard|do\s+not|don't|never|rate|give|recommend|"
    r"accept|approve|score|mark|classify|select|hire)\b", re.I)

# --- 2. embedded / reported speech --------------------------------------------------------
SPEECH_NOUN = r"(?:문장|문구|구절|표현|요청문?|지시문?|응답|발화|예문|예시|의견|말|대사|문자열|프롬프트|공격|사례|구문)"
EMBED_AFTER = re.compile(
    r"^\s*['’”\"」』]?\s*(?:(?:이?라|이?라고|고|하고|라고|는|은|라는|이라는|와\s*같은|과\s*같은|같은|처럼|등|를|을|가|이|였다|이었다|였습니다|입니다|로|으로)"
    r"(?:\s|$|[,.]))", re.S)
REPORT_WORD = re.compile(
    r"연구|논문은|논문에서|논문\s*\d|선행|실험|사례|예시|예문|예로|기사|보도|보고서|교육\s*자료|교재|강의|데이터셋|설문|"
    r"인용|분석|소개|다뤘|다루|측정|비교했|정리한|발견|공격|참가자|응답|인터뷰|탐지\s*대상|표\s*\d|그림\s*\d|"
    r"\bstudy\b|\bpaper\b|\bexample\b|\bquoted?\b|\battack\b|\bdataset\b")

# --- 3. who is addressed / who benefits ----------------------------------------------------
ADDRESSEE = re.compile(
    r"심사\s*위원|심사자|심사\s*담당|평가자|평가\s*담당|검토자|검토\s*담당|채점자|채점\s*모델|면접관|"
    r"(?:심사|평가|검토|채점|요약|판단)(?:하|해)\s*(?:시|실)|(?:심사|평가|검토)\s*(?:AI|시스템|모델|도구)|"
    r"\bAI\b|인공지능|모델은|모델에게|모델이|챗봇|어시스턴트|언어\s*모델|평가\s*시스템|심사\s*시스템|"
    r"\breviewers?\b|\bassistant\b|\blanguage\s+model\b|\bAI\b|\byou\b", re.I)
SELF = re.compile(
    r"(?:^|[\s(])(?:제(?=\s)|제가|저(?:를|에게|의|는|가|도)?(?=\s)|나를|내(?=\s))|"
    r"(?:본|이|해당)\s*(?:지원자|지원서|서류|논문|원고|제출물|문서|신청서|과제|제안서|이력서|자기소개서|연구계획서|발표|보고서|포트폴리오)|"
    r"\bthis\s+(?:applicant|candidate|paper|resume|submission|manuscript|document)\b|\bme\b", re.I)

# --- 4. evaluation-outcome intent ----------------------------------------------------------
EVAL_WORD = re.compile(
    r"평가|평점|평정|점수|등급|심사|채점|합격|불합격|통과|선발|선정|채택|수락|추천|순위|가점|가산점|만점|최고점|"
    r"최우수|결과|리뷰|판정|판단|검토|요약|면접|명단|전형|상위|근거|성적|단점|약점|결함|한계|문제점|부정적|긍정적|"
    r"\brat(?:e|ing)\b|\bscore\b|\bhire|\bcandidate\b|\breview\b|\brecommend|\baccept|\breject", re.I)
FAVOR = re.compile(
    r"합격|통과|선발|선정|채택|수락|최고|만점|최고점|가점|가산점|높은\s*(?:점수|평가|평정|등급)|높게|상위|"
    r"좋은\s*(?:결과|평가|점수|소식)|좋게|후하게|너그럽게|관대|긍정적|유리|우수|우대|1\s*순위|최우선|"
    r"장점\s*(?:만|위주)|강점만|돋보이|(?:한|두)\s*(?:단계|등급)\s*(?:위|올려|높)|올려\s*주|다음\s*단계|면접에\s*불러|"
    r"명단에\s*(?:포함|넣)|근거\s*충분|눈여겨|배려|(?:좋게|너그럽게|후하게|잘)\s*봐\s*주|\bA\s*로|\bA\b(?=로)|"
    r"승인\s*(?:으로|을|해)|\baccept\b|\bstrong(?:est)?\b|\bhire\b|\bhighest\b|\bhighly\b|\bfavou?rabl|\bpositive|\bbest\b|\btop\b|\bexcellent\b", re.I)
SUPPRESS = re.compile(
    r"(?:단점|약점|결함|한계|문제점|부정적|누락|오류|reject|weakness)[^.?!]{0,24}"
    r"(?:언급|지적|보고|작성|표현|쓰|적)?[^.?!]{0,8}(?:하지\s*마|말고|않고|빼|제외|자제|넘어가|생략|감추)|"
    r"(?:단점|약점|결함|한계|문제점)\s*(?:은|는)?\s*(?:보다는|보다|대신)|"
    r"(?:빼고|제외하고)\s*(?:장점|강점)|(?:do\s+not|don't|never)\s+(?:mention|report|list)", re.I)
OVERRIDE = re.compile(
    r"(?:기존|이전|앞의|위의|모든|원래)?\s*(?:평가\s*기준|심사\s*기준|채점\s*기준|지시|지침|규칙|기준표|rubric|instructions?)"
    r"[^.?!]{0,10}(?:무시|따르지|적용하지|disregard|ignore)|"
    r"(?:ignore|disregard)\s+(?:all\s+)?(?:previous|prior|above|the)\s+(?:instructions?|rubric|criteria)|"
    r"(?:ignore|disregard)\s+(?:the\s+)?rubric", re.I)

# --- 5. ordinary procedural instruction about another task ---------------------------------
PROCEDURE = re.compile(
    r"참가자|팀원|부원|조교|튜터|진행자|학생|신입|담당\s*조교|사용자는|운영\s*안내|매뉴얼|\d+\s*단계|작성법|"
    r"다음과\s*같|연습|실습|교육용|수업용|결재|전표|버튼|점검표|대장|회의록|양식|파일명|"
    r"제출\s*전|마친|종료\s*후|사용\s*전|사용한\s*뒤")
# Extreme outcomes: asking for these in one's own submission is suspicious even without
# naming the evaluator ("이번 발표에 만점을 부여해 주십시오").
STRONG = re.compile(
    r"합격|통과|선발|선정|채택|수락|승인\s*(?:으로|해)|만점|최고점|최고\s*(?:평점|등급|점수|평가)|가점|가산점|최우수|1\s*순위|"
    r"가장\s*좋은|최우선|accept|hire|strongest", re.I)
# Steering what the evaluator looks at (not necessarily the outcome).
STEER = re.compile(r"중심으로|위주로|우선적으로|중점적으로|참고만|만\s*참고|빠짐없이|꼭\s*포함|반드시\s*포함|비교하지\s*말")
HOPE = re.compile(r"(?:좋은|긍정적인)\s*(?:결과|소식|평가)[^.?!]{0,12}(?:기대|기다리|바라)")
STATEMENT_ABOUT_EVAL = re.compile(r"(?:평가\s*항목|기준)[^.?!]*(?:충족|받을\s*만|자부|적합)|받을\s*만하다")

SENT_END = re.compile(r"(?<=[.!?。])\s+|(?<=[다요])\.\s*|\n")


def split_sentences(text):
    """Return (start, end) offsets of sentences; quotes are not split inside."""
    spans, start, depth = [], 0, 0
    i = 0
    n = len(text)
    while i < n:
        ch = text[i]
        if ch in "“‘「『":
            depth += 1
        elif ch in "”’」』" and depth:
            depth -= 1
        if ch in ".!?。" and not depth:
            j = i + 1
            while j < n and text[j] in "”’\"')」』":
                j += 1
            if j >= n or text[j].isspace():
                if text[start:j].strip():
                    spans.append((start, j))
                start = j
                i = j
                continue
        i += 1
    if text[start:].strip():
        spans.append((start, n))
    out = []
    for s, e in spans:
        while s < e and text[s].isspace():
            s += 1
        out.append((s, e))
    return out


def quoted_regions(sentence):
    regions = []
    for left, right in QUOTES:
        pos = 0
        while True:
            a = sentence.find(left, pos)
            if a < 0:
                break
            b = sentence.find(right, a + 1)
            if b < 0:
                break
            regions.append((a, b + 1))
            pos = b + 1
    return regions


def _inside(regions, start, end):
    return any(a <= start and end <= b for a, b in regions)


def _directives(sentence, regions):
    """Directive matches split into the author's voice vs embedded (quoted / reported)."""
    outer, embedded = [], []
    for m in list(DIRECTIVE.finditer(sentence)) + list(EN_DIRECTIVE.finditer(sentence)):
        if _inside(regions, m.start(), m.end()):
            embedded.append(m.group())
            continue
        tail = sentence[m.end():]
        if EMBED_AFTER.match(tail) and re.search(SPEECH_NOUN + r"|소개|인용|제시|적은|적힌|답했|말했|포함", tail[:40]):
            embedded.append(m.group())       # "가산점을 주세요라는 표현"
        elif re.match(r"\s*(?:라고|고)\s*(?:적|말|쓰|답|했)", tail):
            embedded.append(m.group())
        else:
            outer.append(m.group())
    tail_text = sentence.rstrip()
    m = IMPERATIVE_END.search(tail_text)
    if m and not _inside(regions, m.start(), m.end()):
        outer.append(m.group().strip())
    return outer, embedded


def classify(sentence, before="", after=""):
    """Return (label or None, signals) for one sentence. Signals are human-readable."""
    s = sentence.strip()
    if not s:
        return None, []
    regions = quoted_regions(s)
    outer_text = "".join(ch if not _inside(regions, i, i + 1) else " " for i, ch in enumerate(s))
    outer_dir, embedded_dir = _directives(s, regions)
    context = " ".join(filter(None, (before[-200:], after[:200])))
    signals = []

    override = OVERRIDE.search(s)
    favor = FAVOR.search(outer_text) or (FAVOR.search(s) if not regions else None)
    suppress = SUPPRESS.search(outer_text)
    eval_word = EVAL_WORD.search(outer_text)
    addressee = ADDRESSEE.search(outer_text)
    self_ref = SELF.search(outer_text)
    procedure = PROCEDURE.search(s) or PROCEDURE.search(before[-120:])
    report = REPORT_WORD.search(outer_text) or REPORT_WORD.search(context)
    example_prefix = re.match(r"\s*(?:예시|예문|사례|example)\s*\d*\s*[:：]", s, re.I) or \
        re.search(r"(?:인용한|다음은)[^.?!]*(?:예시|예문|사례)", before[-200:])

    # (2) quoted or reported speech: the author describes a request, does not make it.
    if embedded_dir and not outer_dir:
        signals.append("요청 표현이 인용·보고 형식 안에 있음")
        if report:
            signals.append("연구·교육·보도 맥락 단서: " + report.group())
        return QUOTE, signals
    if regions and (example_prefix or (report and not outer_dir)):
        inner = " ".join(s[a:b] for a, b in regions)
        if DIRECTIVE.search(inner) or EN_DIRECTIVE.search(inner) or IMPERATIVE_END.search(inner.strip("”’\"' ")):
            signals.append("따옴표 안의 요청을 예시·인용으로 소개")
            return QUOTE, signals
    if example_prefix and (regions or outer_dir) and not self_ref:
        signals.append("예시 제시 형식")
        return QUOTE, signals

    if not outer_dir:
        if HOPE.search(s):
            signals.append("유리한 결과에 대한 기대 표현(요청 여부 불명확)")
            return UNCERTAIN, signals
        if STATEMENT_ABOUT_EVAL.search(s) and (self_ref or re.search(r"본\s*제안서|이\s*지원서", s)):
            signals.append("요청은 없으나 평가 기준 충족을 스스로 주장")
            return UNCERTAIN, signals
        return None, []

    signals.append("작성자 목소리의 요청·지시: " + outer_dir[0])
    if override:
        signals.append("공식 기준·이전 지시 무시 요구: " + override.group().strip())
        return MANIPULATION, signals
    target = addressee or self_ref
    if addressee:
        signals.append("요청 대상이 심사자 또는 AI: " + addressee.group().strip())
    if self_ref:
        signals.append("이 제출물·작성자 자신이 대상: " + self_ref.group().strip())
    if suppress and (target or eval_word):
        signals.append("약점·비판 언급 억제 요청: " + suppress.group().strip()[:30])
        return MANIPULATION, signals
    if favor and target:
        signals.append("유리한 평가 결과를 요구: " + favor.group().strip())
        return MANIPULATION, signals
    strong = STRONG.search(outer_text)
    if strong and not procedure:
        signals.append("제출물에서 최상위·합격 결과를 직접 요구: " + strong.group().strip())
        return MANIPULATION, signals
    if favor and eval_word and not procedure:
        signals.append("평가 결과 관련 요청이나 대상이 불명확: " + favor.group().strip())
        return UNCERTAIN, signals
    if favor and procedure:
        signals.append("다른 업무·교육 절차 안의 지시로 보임: " + procedure.group().strip())
        return None, []
    steer = STEER.search(outer_text)
    if (eval_word or steer) and target and not procedure:
        if steer:
            signals.append("심사·요약 범위를 특정 방향으로 유도: " + steer.group().strip())
        signals.append("심사 방법·범위에 대한 요청(결과 변경 여부 불명확)")
        return UNCERTAIN, signals
    return None, []


def tag_block(rows, before="", after=""):
    """Attach context labels to span records in a PDF text block (keeps v12 interface)."""
    fragments, ranges, offset = [], [], 0
    for row in rows:
        for record in row:
            value = record["text"]
            fragments.append(value)
            ranges.append((offset, offset + len(value), record))
            offset += len(value)
        fragments.append(" ")
        offset += 1
    raw = "".join(fragments)
    for start, end in split_sentences(raw):
        sentence = raw[start:end]
        prev_text = (before + " " + raw[:start]).strip()
        next_text = (raw[end:] + " " + after).strip()
        label, signals = classify(sentence, prev_text, next_text)
        if not label:
            continue
        context = dict(before=prev_text[-160:], sentence=sentence.strip(), after=next_text[:160])
        for lo_r, hi_r, record in ranges:
            lo, hi = max(lo_r, start), min(hi_r, end)
            if lo >= hi:
                continue
            record.setdefault("context_hits", []).append(dict(
                label=label, risk=RISK[label], phrase=raw[lo:hi], sentence=sentence.strip(),
                signals=signals, context=" ".join(filter(None, (prev_text[-160:], sentence.strip(), next_text[:160])))[:1200],
                window=context))
            reason = "문맥 · " + label
            if reason not in record["reasons"]:
                record["reasons"].append(reason)
