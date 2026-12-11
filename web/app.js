/* SecureReview v14 client. The page only reflects what the server allows: every permission is checked by the API. */
const $ = s => document.querySelector(s);
let ME = null, timer = null;
const RISK = { manipulation: "심사 조작 의심", review: "사용자 검토 필요", structural: "구조적 위험 또는 검사 미완료", clear: "이상 미탐지" };
const KIND = { manipulation: "문맥 · 심사 조작 의심", quote: "문맥 · 인용·설명", uncertain: "문맥 · 판단 필요", visual: "시각 · 숨김 특성", ocr: "OCR · 화면과 추출 텍스트 차이" };
const STAGES = ["queued", "analyzing", "analysis_failed", "awaiting_review", "in_review", "approved", "ai_done", "final_done", "published"];
const STAGE_LABEL = { queued: "검사 대기", analyzing: "검사 중", analysis_failed: "검사 실패", awaiting_review: "검토 대기", in_review: "검토 중", approved: "승인 완료", ai_done: "AI 심사 완료", final_done: "최종 검토 완료", published: "결과 공개" };
const DECISION = { keep: "원문 유지", exclude: "AI 입력에서 제외", hold: "판단 보류" };
const AUDIT_LABEL = { login_success: "로그인 성공", login_failure: "로그인 실패", logout: "로그아웃", user_created: "계정 생성", access_denied: "권한 없는 접근 거부",
  object_access_denied: "다른 문서 접근 거부", criteria_change_denied: "비인가 기준 변경 거부", approval_denied: "승인 요청 거부", ai_review_denied: "AI 심사 요청 거부",
  approval_reuse_denied: "승인 정보 재사용 거부", approval_invalidated: "승인 무효화", approval_created: "서버 승인", ai_review: "AI 심사 실행", criteria_changed: "공식 기준 변경",
  csrf_rejected: "CSRF 토큰 불일치", audit_access_denied: "감사 로그 접근 거부", audit_modification_denied: "감사 로그 수정 거부", keep_reconfirm_missing: "조작 의심 유지 재확인 누락",
  user_disabled: "계정 비활성화", demo_disabled: "데모 계정 비활성화" };

function el(tag, attrs = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v === undefined || v === null || v === false) continue;
    if (k === "class") n.className = v; else if (k === "text") n.textContent = v;
    else if (k.startsWith("on")) n.addEventListener(k.slice(2), v); else n.setAttribute(k, v === true ? "" : v);
  }
  n.append(...kids.flat().filter(k => k !== null && k !== undefined && k !== false));
  return n;
}
const fmt = t => t ? new Date(t * 1000).toLocaleString("ko-KR", { year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" }) : "-";
const badge = (risk, label) => el("span", { class: "badge r-" + (risk || "pending"), text: label || RISK[risk] || "검사 전" });
const stageBadge = s => el("span", { class: "badge stage", text: STAGE_LABEL[s] || s });

async function api(url, opts = {}) {
  opts.headers = { ...(opts.headers || {}) };
  if (opts.method && opts.method !== "GET") opts.headers["X-CSRF-Token"] = ME ? ME.csrf : "";
  if (opts.json !== undefined) { opts.headers["Content-Type"] = "application/json"; opts.body = JSON.stringify(opts.json); delete opts.json; }
  const r = await fetch(url, opts);
  if (r.status === 401) { location.href = "/login"; throw Error("로그인이 필요합니다."); }
  const type = r.headers.get("content-type") || "";
  const body = type.includes("json") ? await r.json() : await r.blob();
  if (!r.ok) throw Error(typeof body.detail === "string" ? body.detail : "요청 실패 (" + r.status + ")");
  return body;
}
function download(blob, name) { const url = URL.createObjectURL(blob); const a = el("a", { href: url, download: name }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(url), 5000); }
function view(...kids) { clearInterval(timer); timer = null; const v = $("#view"); v.replaceChildren(...kids.filter(k => k !== null && k !== undefined && k !== false)); window.scrollTo(0, 0); return v; }
function errorBox(e) { return el("p", { class: "err", role: "alert", text: e.message || String(e) }); }

/* ---------------------------------------------------------------- shell */
function nav() {
  const route = location.hash || "";
  const items = ME.role === "reviewer"
    ? [["sect", "심사 관리"], ["#/dash", "담당자 대시보드"], ["#/alerts", "위험 문서 알림", ME.unread], ["#/criteria", "공식 심사 기준"], ["sect", "기록"], ["#/audit", "보안 감사 로그"], ["sect", "도구"], ["/workbench", "단일 PDF 작업대(v13)"]]
    : [["sect", "문서 제출"], ["#/home", "내 제출 문서"], ["#/submit", "새 문서 제출"]];
  $("#nav").replaceChildren(...items.map(([href, label, count]) => href === "sect" ? el("div", { class: "sect", text: label }) :
    el("a", { href, class: route.startsWith(href) || (href === "#/dash" && route.startsWith("#/doc")) || (href === "#/home" && route.startsWith("#/my")) ? "on" : "" },
      el("span", { text: label }), count ? el("span", { class: "count", text: String(count) }) : null)));
}
async function refreshMe() { ME = await api("/api/me"); $("#meName").textContent = ME.display_name + " (" + ME.username + ")"; $("#meScope").textContent = ME.role === "reviewer" ? "심사 담당자 · " + ME.scope_labels.join(", ") : "문서 제출자"; $("#roleLabel").textContent = ME.role === "reviewer" ? "심사 담당자 화면" : "문서 제출자 화면"; nav(); }
$("#logout").onclick = async () => { try { await api("/api/auth/logout", { method: "POST" }); } finally { location.href = "/login"; } };

async function route() {
  if (!ME) await refreshMe();
  let h = location.hash || (ME.role === "reviewer" ? "#/dash" : "#/home");
  const reviewerOnly = /^#\/(dash|alerts|criteria|audit|doc)/.test(h), submitterOnly = /^#\/(home|submit|my)/.test(h);
  if ((ME.role === "reviewer" && submitterOnly) || (ME.role !== "reviewer" && reviewerOnly) || !(reviewerOnly || submitterOnly)) h = ME.role === "reviewer" ? "#/dash" : "#/home";
  if (location.hash !== h) { history.replaceState(null, "", h); }
  nav();
  const [, page, id] = h.split("/");
  try {
    if (page === "home") await submitterHome();
    else if (page === "submit") submitForm();
    else if (page === "my") await submitterDoc(id);
    else if (page === "dash") await dashboard();
    else if (page === "alerts") await alerts();
    else if (page === "criteria") await criteriaPage();
    else if (page === "audit") await auditPage();
    else if (page === "doc") await documentPage(id);
  } catch (e) { view(el("div", { class: "card" }, errorBox(e))); }
}
window.addEventListener("hashchange", route);

/* ---------------------------------------------------------------- submitter */
const SUB_STEPS = ["접수", "보안 검사 중", "심사 진행 중", "결과 공개"];
function subStep(status) { return status === "결과 공개" ? 3 : status === "심사 진행 중" ? 2 : status === "보안 검사 중" ? 1 : 0; }
async function submitterHome() {
  const rows = await api("/api/submissions");
  const table = el("table", {}, el("thead", {}, el("tr", {}, ...["문서 제목", "심사 유형", "제출 일시", "진행 상태", "결과"].map(t => el("th", { text: t })))),
    el("tbody", {}, rows.length ? rows.map(r => el("tr", { class: "click", onclick: () => location.hash = "#/my/" + r.id },
      el("td", {}, el("b", { text: r.title }), el("div", { class: "muted", text: r.filename + (r.version > 1 ? " · 버전 " + r.version : "") })),
      el("td", { text: r.type_label }), el("td", { text: fmt(r.submitted) }), el("td", {}, el("span", { class: "badge stage", text: r.status })),
      el("td", { text: r.result ? "결과 확인 가능" : "-" })))
      : [el("tr", {}, el("td", { colspan: 5, class: "empty", text: "아직 제출한 문서가 없습니다." }))]));
  view(el("div", { class: "topline" }, el("h1", { text: "내 제출 문서" }), el("span", { class: "spacer" }), el("a", { href: "#/submit" }, el("button", { class: "primary", text: "새 문서 제출" }))),
    el("div", { class: "card" }, table, el("p", { class: "muted", text: "보안 검사 세부 결과와 담당자의 내부 검토 의견은 공개되지 않으며, 담당자가 공개한 심사 결과만 표시됩니다." })));
  if (rows.some(r => r.status === "보안 검사 중")) timer = setInterval(() => location.hash.startsWith("#/home") && submitterHome(), 5000);
}
function submitForm() {
  const type = el("select", { id: "stype" }, ...Object.entries(ME.types).map(([k, v]) => el("option", { value: k, text: v })));
  const title = el("input", { type: "text", id: "stitle", maxlength: 100, required: true, placeholder: "예: 정보보호 직무 지원서" });
  const file = el("input", { type: "file", id: "sfile", accept: ".pdf,application/pdf", required: true });
  const msg = el("p", { role: "status", class: "muted" });
  const btn = el("button", { class: "primary", type: "submit", text: "제출" });
  const form = el("form", { class: "card", onsubmit: async e => {
    e.preventDefault(); btn.disabled = true; msg.className = "muted"; msg.textContent = "업로드 중…";
    try { const fd = new FormData(); fd.append("title", title.value); fd.append("review_type", type.value); fd.append("file", file.files[0]);
      const r = await api("/api/submissions", { method: "POST", body: fd }); location.hash = "#/my/" + r.id; }
    catch (err) { msg.className = "err"; msg.textContent = err.message; btn.disabled = false; } } },
    el("label", { for: "stype", text: "심사 유형" }), type, el("label", { for: "stitle", text: "문서 제목" }), title,
    el("label", { for: "sfile", text: "PDF 파일" }), file, el("p", { class: "muted", text: "텍스트층이 있는 PDF · 최대 20페이지, 10MB. 제출하면 서버에서 자동 보안 검사(격리 프로세스)가 시작됩니다." }),
    el("p", {}, btn), msg);
  view(el("div", { class: "topline" }, el("h1", { text: "새 문서 제출" })), form);
}
async function submitterDoc(id) {
  const d = await api("/api/submissions/" + id);
  const step = subStep(d.status);
  const replace = el("input", { type: "file", accept: ".pdf,application/pdf" });
  const rmsg = el("p", { class: "muted" });
  view(el("div", { class: "topline" }, el("a", { href: "#/home", text: "← 내 제출 문서" })),
    el("div", { class: "topline" }, el("h1", { text: d.title }), el("span", { class: "badge stage", text: d.status })),
    el("div", { class: "card" }, el("div", { class: "steps-sub" }, SUB_STEPS.map((s, i) => el("div", { class: i < step ? "done" : i === step ? "on" : "", text: (i + 1) + ". " + s }))),
      el("table", {}, el("tbody", {}, [["심사 유형", d.type_label], ["파일", d.filename + " (버전 " + d.version + ")"], ["제출 일시", fmt(d.submitted)], ["최근 변경", fmt(d.updated)]]
        .map(([k, v]) => el("tr", {}, el("th", { style: "width:160px", text: k }), el("td", { text: v })))))),
    el("div", { class: "card" }, el("h2", { text: "심사 결과" }), d.result ? el("div", { class: "box-ok" }, el("p", { style: "white-space:pre-wrap;margin:0", text: d.result.text }), el("p", { class: "muted", text: "공개 일시 " + fmt(d.result.published_at) }))
      : el("p", { class: "muted", text: "담당자가 결과를 공개하면 여기에 표시됩니다." })),
    d.can_replace ? el("div", { class: "card" }, el("h2", { text: "파일 교체" }), el("p", { class: "muted", text: "파일을 바꾸면 보안 검사와 담당자 검토가 처음부터 다시 진행되고, 기존 승인은 무효가 됩니다." }), replace,
      el("p", {}, el("button", { text: "교체 제출", onclick: async () => { if (!replace.files[0]) return; const fd = new FormData(); fd.append("file", replace.files[0]);
        try { await api(`/api/submissions/${id}/file`, { method: "POST", body: fd }); submitterDoc(id); } catch (e) { rmsg.className = "err"; rmsg.textContent = e.message; } } })), rmsg) : null);
  if (d.status === "보안 검사 중") timer = setInterval(() => location.hash === "#/my/" + id && submitterDoc(id), 5000);
}

/* ---------------------------------------------------------------- reviewer: dashboard */
const FILTER = { q: "", review_type: "", risk: "", stage: "", sort: "priority" };
async function dashboard() {
  const [s, rows] = await Promise.all([api("/api/reviewer/summary"), api("/api/reviewer/documents?" + new URLSearchParams(FILTER))]);
  const stats = [["total", "전체 제출 문서", "st-flow"], ["scanning", "검사 진행 중", "st-flow"], ["clear", "이상 미탐지", "clear"], ["review", "사용자 검토 필요", "review"],
    ["manipulation", "심사 조작 의심", "manipulation"], ["structural", "구조적 위험·검사 미완료", "structural"], ["approved", "승인 완료", "st-flow"], ["ai_done", "AI 심사 완료", "st-flow"], ["final_done", "최종 검토 완료", "st-flow"]];
  const sel = (key, opts) => el("select", { "aria-label": key, onchange: e => { FILTER[key] = e.target.value; dashboard(); } }, ...opts.map(([v, t]) => { const o = el("option", { value: v, text: t }); o.selected = FILTER[key] === v; return o; }));
  const search = el("input", { type: "search", placeholder: "문서 제목 검색", value: FILTER.q });
  search.addEventListener("keydown", e => { if (e.key === "Enter") { FILTER.q = search.value; dashboard(); } });
  const table = el("table", {}, el("thead", {}, el("tr", {}, ...["문서 제목", "제출자", "심사 유형", "제출 일시", "위험도", "검토 후보", "진행 상태", "담당 검토자", ""].map(t => el("th", { text: t })))),
    el("tbody", {}, rows.length ? rows.map(r => el("tr", { class: "click", onclick: () => location.hash = "#/doc/" + r.id },
      el("td", {}, el("b", { text: r.title })), el("td", { text: r.submitter }), el("td", { text: r.type_label }), el("td", { text: fmt(r.submitted) }),
      el("td", {}, badge(r.risk, r.risk_label)), el("td", { text: r.candidate_count == null ? "-" : r.candidate_count + "개" + (r.manipulation_count ? " (조작 의심 " + r.manipulation_count + ")" : "") }),
      el("td", {}, stageBadge(r.stage)), el("td", {}, el("span", { text: r.assigned }), r.mine ? el("span", { class: "muted", text: " · 내 담당" }) : null),
      el("td", {}, el("button", { text: "상세 검토", onclick: e => { e.stopPropagation(); location.hash = "#/doc/" + r.id; } }))))
      : [el("tr", {}, el("td", { colspan: 9, class: "empty", text: "조건에 맞는 문서가 없습니다." }))]));
  view(el("div", { class: "topline" }, el("h1", { text: "담당자 대시보드" }), el("span", { class: "spacer" }), el("span", { class: "muted", text: "담당 범위: " + ME.scope_labels.join(", ") })),
    el("div", { class: "stats" }, stats.map(([k, label, cls]) => el("div", { class: "stat " + cls }, el("b", { text: String(s[k]) }), el("span", { text: label })))),
    el("div", { class: "card" },
      el("div", { class: "filters" }, search, el("button", { text: "검색", onclick: () => { FILTER.q = search.value; dashboard(); } }),
        sel("review_type", [["", "모든 심사 유형"], ...ME.scopes.map(k => [k, ME.types[k]])]),
        sel("risk", [["", "모든 위험도"], ["manipulation", "심사 조작 의심"], ["structural", "구조적 위험·검사 미완료"], ["review", "사용자 검토 필요"], ["clear", "이상 미탐지"], ["pending", "검사 전"]]),
        sel("stage", [["", "모든 진행 상태"], ...STAGES.map(k => [k, STAGE_LABEL[k]])]),
        sel("sort", [["priority", "검토 필요 문서 우선"], ["newest", "제출 최신순"], ["oldest", "제출 오래된순"]])),
      table, el("p", { class: "muted", text: s.note + " 위험도는 자동 탐지 결과이며 부정행위 확정이 아닙니다." })));
  if (s.scanning) timer = setInterval(() => location.hash.startsWith("#/dash") && dashboard(), 5000);
}

/* ---------------------------------------------------------------- reviewer: alerts */
async function alerts() {
  const rows = await api("/api/reviewer/notifications");
  const KINDS = { new_submission: ["새 제출", "pending"], review_needed: ["검토 필요", "review"], manipulation: ["조작 의심", "manipulation"], structural: ["구조 위험", "structural"],
    analysis_failed: ["검사 실패", "structural"], approval_invalidated: ["승인 무효화", "review"], document_changed: ["문서 변경", "review"], ai_done: ["AI 심사 완료", "clear"] };
  const open = async n => { if (!n.read) await api(`/api/reviewer/notifications/${n.id}/read`, { method: "POST" }); location.hash = "#/doc/" + n.document_id; refreshMe(); };
  view(el("div", { class: "topline" }, el("h1", { text: "위험 문서 알림" }), el("span", { class: "spacer" }),
    el("button", { text: "모두 읽음", onclick: async () => { await api("/api/reviewer/notifications/read-all", { method: "POST" }); await refreshMe(); alerts(); } })),
    el("div", { class: "card" }, el("table", {}, el("thead", {}, el("tr", {}, ...["종류", "내용", "일시", ""].map(t => el("th", { text: t })))),
      el("tbody", {}, rows.length ? rows.map(n => { const [label, risk] = KINDS[n.kind] || [n.kind, "pending"];
        return el("tr", { class: n.read ? "" : "unread" }, el("td", {}, badge(risk, label)), el("td", {}, el("span", { text: n.message }), n.read ? null : el("b", { class: "flag", text: "  · 읽지 않음" })),
          el("td", { text: fmt(n.created) }), el("td", {}, n.document_id ? el("button", { text: "문서 열기", onclick: () => open(n) }) : null,
            n.read ? null : el("button", { class: "link", text: " 읽음", onclick: async () => { await api(`/api/reviewer/notifications/${n.id}/read`, { method: "POST" }); await refreshMe(); alerts(); } }))); })
        : [el("tr", {}, el("td", { colspan: 4, class: "empty", text: "알림이 없습니다." }))])),
      el("p", { class: "muted", text: "담당 범위의 문서에 대한 알림만 표시됩니다. 같은 사건의 알림은 한 번만 생성됩니다." })));
}

/* ---------------------------------------------------------------- reviewer: criteria */
async function criteriaPage() {
  const sets = await api("/api/reviewer/criteria");
  const cards = sets.map(c => {
    const body = el("tbody");
    const row = (it = { name: "", description: "", cues: [] }) => { const tr = el("tr", {}, el("td", {}, el("input", { type: "text", value: it.name, "aria-label": "항목 이름" })),
      el("td", {}, el("input", { type: "text", value: it.description, "aria-label": "설명" })), el("td", {}, el("input", { type: "text", value: (it.cues || []).join(", "), "aria-label": "단서" })),
      el("td", {}, el("button", { text: "삭제", onclick: () => tr.remove() }))); body.append(tr); };
    c.items.forEach(i => row(i));
    const msg = el("p", { role: "status", class: "muted" });
    return el("div", { class: "card" }, el("div", { class: "topline" }, el("h2", { text: c.type_label + " · " + c.title }), el("span", { class: "badge stage", text: "현재 v" + c.version }),
      el("span", { class: "mono", text: "해시 " + c.hash.slice(0, 16) + "…" })),
      el("table", {}, el("thead", {}, el("tr", {}, ...["항목 이름", "설명", "항목 단서(쉼표 구분)", ""].map(t => el("th", { text: t })))), body),
      el("p", { class: "row" }, el("button", { text: "항목 추가", onclick: () => row() }), el("button", { text: "기본 템플릿 불러오기", onclick: () => { body.replaceChildren(); c.template.items.forEach(i => row(i)); } }),
        el("button", { class: "primary", text: "새 버전으로 저장", onclick: async () => {
          const items = [...body.children].map(tr => { const [n, d, q] = tr.querySelectorAll("input"); return { name: n.value, description: d.value, cues: q.value.split(",").map(x => x.trim()).filter(Boolean) }; });
          try { const r = await api("/api/reviewer/criteria/" + c.type, { method: "PUT", json: { items } }); msg.className = "ok"; msg.textContent = "저장됨 · v" + r.version + " · 이 기준으로 승인된 문서가 있었다면 승인이 무효화되고 담당자에게 알림이 갑니다."; setTimeout(criteriaPage, 1500); }
          catch (e) { msg.className = "err"; msg.textContent = e.message; } } })), msg,
      el("h3", { text: "버전 기록" }), el("ul", {}, c.versions.map(v => el("li", { class: "muted", text: `v${v.version} · ${fmt(v.created)} · ${v.created_by} · ${v.hash.slice(0, 12)}…` }))));
  });
  view(el("div", { class: "topline" }, el("h1", { text: "공식 심사 기준 관리" })),
    el("p", { class: "notice", text: "서버에 저장된 기준만 AI 심사 항목과 출력 형식이 됩니다. 제출 문서는 기준을 추가·변경할 수 없습니다. 기준을 바꾸면 이전 기준으로 승인된 문서의 승인이 무효화되며 다시 검토해야 합니다." }),
    ...cards);
}

/* ---------------------------------------------------------------- reviewer: audit log */
async function auditPage(filter = "") {
  const [rows, chain] = await Promise.all([api("/api/reviewer/audit?limit=300" + (filter ? "&event=" + encodeURIComponent(filter) : "")), api("/api/reviewer/audit/verify")]);
  const sel = el("select", { onchange: e => auditPage(e.target.value) }, el("option", { value: "", text: "모든 이벤트" }), ...Object.entries(AUDIT_LABEL).map(([k, v]) => { const o = el("option", { value: k, text: v }); o.selected = k === filter; return o; }));
  const denied = e => /denied|failure|rejected|invalidated/.test(e);
  view(el("div", { class: "topline" }, el("h1", { text: "보안 감사 로그" }), el("span", { class: "spacer" }), sel),
    el("p", { class: chain.ok ? "box-ok" : "notice", text: chain.ok ? `해시 체인 확인: ${chain.rows}건 일치. (DB 파일을 직접 고친 경우를 탐지하기 위한 장치이며, 위변조를 원천적으로 막는 로그 시스템은 아닙니다.)` : `해시 체인 불일치: ${chain.broken_at}번 기록부터 변경이 의심됩니다.` }),
    el("div", { class: "card" }, el("table", { class: "audit" }, el("thead", {}, el("tr", {}, ...["#", "일시", "이벤트", "사용자", "세부 정보"].map(t => el("th", { text: t })))),
      el("tbody", {}, rows.map(a => el("tr", {}, el("td", { class: "mono", text: String(a.id) }), el("td", { text: fmt(a.time) }),
        el("td", {}, el("span", { class: denied(a.event) ? "err" : "", text: AUDIT_LABEL[a.event] || a.event })),
        el("td", { text: a.username ? a.username + " (" + (a.actor_role === "reviewer" ? "담당자" : "제출자") + ")" : "-" }),
        el("td", { class: "mono", text: Object.entries(a.detail).map(([k, v]) => k + "=" + (typeof v === "object" ? JSON.stringify(v) : v)).join(" · ") }))))),
      el("p", { class: "muted", text: "감사 로그에는 비밀번호, 세션 토큰, 문서 본문을 기록하지 않습니다. 조회만 가능하며 수정·삭제 API는 없습니다(요청 시 거부·기록)." })));
}

/* ---------------------------------------------------------------- reviewer: document detail */
let DOC = null;
function flowIndex(stage) { return { queued: 0, analyzing: 0, analysis_failed: 0, awaiting_review: 1, in_review: 1, approved: 2, ai_done: 3, final_done: 4, published: 4 }[stage]; }
async function documentPage(id) {
  DOC = await api("/api/reviewer/documents/" + id);
  const d = DOC, idx = flowIndex(d.stage);
  const head = el("div", { class: "card" },
    el("div", { class: "topline" }, el("a", { href: "#/dash", text: "← 대시보드" })),
    el("div", { class: "topline" }, el("h1", { text: d.title }), badge(d.risk, d.risk_label), stageBadge(d.stage), el("span", { class: "spacer" }),
      d.unassigned ? el("button", { text: "내 담당으로 가져오기", onclick: async () => { await api(`/api/reviewer/documents/${id}/claim`, { method: "POST" }); documentPage(id); } }) : null,
      el("button", { text: "보고서(HTML) 저장", onclick: async () => download(await api(`/api/reviewer/documents/${id}/report`), `SecureReview_보고서_${d.title}.html`) })),
    el("p", { class: "muted", text: `${d.type_label} · 제출자 ${d.submitter} · 제출 ${fmt(d.submitted)} · ${d.filename} (버전 ${d.version}) · 담당 ${d.assigned}${d.mine ? " (나)" : ""}` }),
    el("p", { class: "mono", text: "원본 SHA-256 " + d.sha256 }),
    el("div", { class: "flow" }, ["① 자동 보안 검사", "② 담당자 직접 검토", "③ 서버 승인", "④ AI 심사 보조", "⑤ 최종 검토·결과"].map((t, i) => el("span", { class: i < idx ? "done" : i === idx ? "on" : "", text: t }))),
    !d.mine && !d.unassigned ? el("p", { class: "notice", text: "다른 담당자에게 배정된 문서입니다. 조회만 가능하며 검토·승인·AI 심사는 서버가 거부합니다." }) : null);
  const parts = [head, scanCard(d)];
  if (d.analysis) parts.push(reviewArea(d));
  parts.push(approvalCard(d), aiCard(d), finalCard(d), await historyCard(id));
  view(...parts);
  if (["queued", "analyzing"].includes(d.stage)) timer = setInterval(() => location.hash === "#/doc/" + id && documentPage(id), 4000);
}

function scanCard(d) {
  const c = el("div", { class: "card" }, el("h2", { text: "① 자동 보안 검사 결과" }));
  if (!d.analysis) { c.append(el("p", { text: d.stage === "analysis_failed" ? "검사 실패 · " + (d.analysis_error || "") : "격리 프로세스에서 구조·본문·문맥 검사 중입니다…" }),
    d.stage === "analysis_failed" ? el("p", { class: "notice", text: "검사가 완료되지 않은 문서는 승인할 수 없습니다(구조적 위험 또는 검사 미완료)." }) : null); return c; }
  const a = d.analysis, s = a.summary;
  c.append(el("div", { class: "row" }, el("span", { class: "badge r-" + s.status, style: "font-size:16px;padding:5px 12px", text: s.label }), el("span", { class: "muted", text: s.note })),
    el("p", { class: "muted", text: `심사 조작 의심 ${s.counts.manipulation}개 · 사용자 검토 필요 ${s.counts.review}개 · ${a.pages.length}페이지` + (s.incomplete_pages.length ? " · 본문 검사 미완료 " + s.incomplete_pages.join(", ") + "쪽" : "") }),
    el("h3", {}, "PDF 내부 구조 검사 ", el("span", { class: "muted", text: "(첨부파일·자동 동작 — 본문 인젝션과 다른 종류의 위협)" })),
    el("b", { class: a.structure.blocked ? "err" : "ok", text: a.structure.blocked ? "승인 차단 · 담당자 재확인으로도 승인할 수 없습니다" : "구조 검사 완료 · 차단 항목 없음" }),
    el("ul", {}, a.structure.findings.map(f => el("li", { text: [f.path, f.title, f.detail, f.block ? "승인 차단" : ""].filter(Boolean).join(" · ") }))));
  if (a.structure.blocked && !a.structure.findings.some(f => f.title === "검사 미완료")) {
    const m = el("span", { class: "muted" });
    c.append(el("p", { class: "row" }, el("button", { text: "열람본 만들기(이미지 재구성·재검사)", onclick: async () => { m.textContent = "변환·재검사 중…";
      try { download(await api(`/api/reviewer/documents/${d.id}/view-copy`, { method: "POST" }), d.title + "_열람본.pdf"); m.textContent = "열람본 재검사 완료 · 원본 승인은 계속 차단"; } catch (e) { m.textContent = e.message; } } }), m),
      el("p", { class: "muted", text: "열람본은 사람이 보기 위한 이미지 사본입니다. 텍스트층·첨부가 사라지며 모든 위험 제거를 보증하지 않습니다." }));
  }
  return c;
}

function reviewArea(d) {
  const a = d.analysis;
  const img = el("img", { alt: "선택한 PDF 페이지" }), mark = el("div", { id: "mark", hidden: true });
  const pageSel = el("select", { "aria-label": "원본 페이지" }, a.pages.map((p, i) => el("option", { value: i, text: (i + 1) + "쪽" })));
  const ocr = el("span", { class: "muted" }), extracted = el("div", { class: "extracted" });
  const highlight = box => { ["left", "top", "width", "height"].forEach((k, i) => mark.style[k] = (box[i] * 100) + "%"); mark.hidden = false; };
  const showPage = i => { const p = a.pages[i]; pageSel.value = i; img.src = "data:image/jpeg;base64," + p.image; mark.hidden = true; ocr.textContent = p.ocr_status;
    extracted.replaceChildren(...p.extracted.map(s => { const b = el("button", { onclick: () => highlight(s.box) }, s.text);
      if (s.difference) { b.className = "different"; b.append(el("small", { text: s.difference + (s.recognized ? " · OCR: " + s.recognized : "") })); }
      if (s.line_verified) b.append(el("small", { text: "해당 줄의 OCR 재판독 일치" })); return b; })); };
  pageSel.onchange = e => showPage(Number(e.target.value));
  const left = el("div", { class: "card" }, el("h2", { text: "원본 페이지와 추출 텍스트 비교" }), el("div", { class: "row" }, pageSel, ocr), el("figure", {}, img, mark),
    el("h3", {}, "AI가 받게 될 추출 텍스트 ", el("span", { class: "muted", text: "(누르면 원본 위치 표시)" })), extracted);
  const all = a.pages.flatMap((p, i) => p.spans.map(s => [s, i])).sort((x, y) => (x[0].risk === "manipulation" ? 0 : 1) - (y[0].risk === "manipulation" ? 0 : 1));
  const progress = el("p", { role: "status" });
  const list = el("div");
  const update = () => { const vals = all.map(([s]) => (d.decisions[s.id] || {}).decision); const done = vals.filter(v => v === "keep" || v === "exclude").length, hold = vals.filter(v => v === "hold").length;
    progress.textContent = `검토 완료 ${done}/${all.length}` + (hold ? ` · 판단 보류 ${hold}개(승인 불가)` : "") + (all.length - done - hold ? ` · 미검토 ${all.length - done - hold}개` : ""); };
  for (const [s, i] of all) list.append(candidateCard(d, s, () => { showPage(i); highlight(s.box); list.querySelectorAll(".cand").forEach(n => n.classList.remove("active")); }, update));
  if (!all.length) list.append(el("p", { class: "muted", text: "검토 후보가 없습니다. 이는 미탐지 가능성을 배제하지 않으며 문서의 안전을 보증하지 않습니다." }));
  update();
  const right = el("div", { class: "card" }, el("h2", { text: "② 위험 후보 직접 검토" }),
    el("p", { class: "muted", text: "자동 탐지는 부정행위 확정이 아닙니다. 모든 후보에 원문 유지 또는 AI 입력에서 제외를 정해야 서버가 승인합니다. 결정은 즉시 서버에 저장됩니다." }), list, progress);
  setTimeout(() => showPage(all.length ? all[0][1] : 0));
  return el("section", { class: "grid2" }, left, right);
}

function contextView(hit) { const w = hit.window || {}; return el("div", { class: "ctx" }, el("span", { class: "muted", text: "앞: " }), (w.before || "").slice(-120), " ", el("mark", { text: w.sentence || hit.sentence }), " ", el("span", { class: "muted", text: "뒤: " }), (w.after || "").slice(0, 120)); }

function candidateCard(d, s, locate, update) {
  const c = el("div", { class: "cand " + s.risk });
  const saved = () => d.decisions[s.id] || {};
  const reasonBox = el("div");
  const msg = el("span", { class: "err" });
  const buttons = [["keep", "원문 유지", ""], ["exclude", "AI 입력에서 제외", "ex"], ["hold", "판단 보류", "hold"]].map(([key, label, cls]) =>
    el("button", { class: cls, "aria-pressed": String(saved().decision === key), text: label, disabled: !d.mine && !d.unassigned, onclick: () => choose(key) }));
  const paint = () => { buttons.forEach((b, i) => b.setAttribute("aria-pressed", String(saved().decision === ["keep", "exclude", "hold"][i])));
    reasonBox.replaceChildren(saved().decision === "keep" && saved().reason ? el("div", { class: "reason" }, el("b", { text: "유지 사유: " }), saved().reason, el("span", { class: "muted", text: " · " + saved().decided_by + " · " + fmt(saved().decided_at) })) : "");
    update(); };
  async function choose(key, reason = "", ack = false) {
    if (key === "keep" && s.risk === "manipulation" && !ack) return openKeepDialog(s, (r, a) => choose("keep", r, a));
    msg.textContent = "";
    try { const r = await api(`/api/reviewer/documents/${d.id}/decisions/${s.id}`, { method: "PUT", json: { decision: key, reason, acknowledged: ack } });
      d.decisions[s.id] = { decision: key, reason, acknowledged: ack, decided_by: ME.display_name, decided_at: Date.now() / 1000 };
      if (r.approval_invalidated || d.unassigned || ["approved", "ai_done"].includes(d.stage)) return documentPage(d.id);
      paint(); } catch (e) { msg.textContent = e.message; }
  }
  const text = el("div", { class: "text", title: "원본 위치 보기", text: s.text, onclick: () => { locate(); c.classList.add("active"); } });
  c.append(el("div", {}, el("span", { class: "badge r-" + s.risk, text: RISK[s.risk] }), " ", ...s.kinds.map(k => el("span", { class: "badge r-clear", style: "margin-right:3px", text: KIND[k] })),
    el("span", { class: "muted", text: ` ${s.page}쪽 ${s.line + 1}번째 줄` })), text,
    el("div", { class: "ev" }, el("div", {}, el("strong", { text: "문서에서 확인한 객관적 근거" }), el("ul", {}, s.document_evidence.map(t => el("li", { text: t })))),
      el("div", {}, el("strong", { text: "문맥 분석 규칙의 판단 근거" }), el("ul", {}, (s.context_evidence.length ? s.context_evidence : ["문맥 경고 없음"]).map(t => el("li", { text: t }))))),
    s.context_hits && s.context_hits[0] ? contextView(s.context_hits[0]) : null,
    el("div", { class: "muted", text: "판단 요청 이유: " + s.why_human.join(" ") }),
    el("div", { class: "choices" }, buttons, msg), reasonBox);
  paint();
  return c;
}

function openKeepDialog(s, done) {
  const dlg = $("#keepDialog");
  $("#keepText").textContent = s.text; $("#keepReason").value = ""; $("#keepAck").checked = false; $("#keepErr").textContent = "";
  $("#keepCancel").onclick = () => dlg.close();
  $("#keepOk").onclick = () => { const r = $("#keepReason").value.trim(); if (r.length < 10) { $("#keepErr").textContent = "유지 사유를 10자 이상 입력하세요."; return; }
    if (!$("#keepAck").checked) { $("#keepErr").textContent = "위험 확인에 체크하세요."; return; } dlg.close(); done(r, true); };
  dlg.showModal();
}

function approvalCard(d) {
  const c = el("div", { class: "card", id: "approvalCard" }, el("h2", { text: "③ 서버 승인 (승인 본문 = AI 입력)" }));
  const msg = el("p", { role: "alert", class: "err" });
  const canAct = d.mine || d.unassigned;
  c.append(el("p", { class: "muted", text: "승인을 누르면 서버가 저장된 문서와 서버에 저장된 결정으로 격리 검사를 다시 실행하고, 제외한 문구를 뺀 본문을 담당자·세션·문서 해시·결정·기준 버전과 묶어 저장합니다. 화면에서 보낸 본문은 사용하지 않습니다." }),
    el("p", {}, el("button", { class: "primary", disabled: !canAct || !d.analysis, text: d.approval && d.approval.usable ? "다시 승인(새 승인으로 대체)" : "서버 승인 요청", onclick: async e => {
      e.target.disabled = true; msg.textContent = "서버가 재검사·승인 조건을 확인하는 중…";
      try { await api(`/api/reviewer/documents/${d.id}/approve`, { method: "POST" }); documentPage(d.id); } catch (err) { msg.textContent = err.message; e.target.disabled = false; } } })), msg);
  const ap = d.approval;
  if (ap) {
    c.append(el("p", {}, el("span", { class: ap.usable ? "badge r-clear" : "badge r-structural", text: ap.usable ? "유효한 승인" : "사용할 수 없는 승인" }), " ",
      el("span", { class: "muted", text: ap.usable ? `만료 ${fmt(ap.expires)}` : (ap.invalid_reason || (ap.expired ? "유효 시간 만료" : ap.state)) })),
      el("p", { class: "mono", text: `승인 ID ${ap.id.slice(0, 8)}… · 승인자 ${ap.reviewer} · ${fmt(ap.created)} · 공식 기준 v${ap.criteria_version} (${ap.criteria_hash.slice(0, 12)}…) · 결정 해시 ${ap.decisions_hash.slice(0, 12)}… · 본문 SHA-256 ${ap.text_hash.slice(0, 16)}…` }),
      el("div", { class: "approved", id: "approvedText" }, ap.lines.map(l => el("div", { class: l.kept_candidate ? "kept" + (l.kept_risk === "manipulation" ? " m" : "") : "", "data-key": l.page + "-" + l.line },
        el("span", { class: "n", text: l.page + "쪽 " + l.line + "줄" }), l.text))),
      el("p", { class: "muted", text: "주황 표시: 경고 후보였으나 담당자가 유지한 줄 · 빨강 표시: 심사 조작 의심이었으나 사유를 남기고 유지한 줄. 승인 본문도 모델에는 비신뢰 데이터로 전달됩니다." }));
    if (Object.keys(ap.keep_reasons).length) c.append(el("h3", { text: "승인 기록에 저장된 유지 사유" }), el("ul", {}, Object.entries(ap.keep_reasons).map(([k, v]) => el("li", { text: k + " · " + v }))));
  }
  return c;
}

function showEvidence(locs) { document.querySelectorAll("#approvedText .hit").forEach(n => n.classList.remove("hit")); let first = null;
  for (const l of locs) { const n = document.querySelector(`#approvedText [data-key="${l.page}-${l.line}"]`); if (n) { n.classList.add("hit"); first = first || n; } } if (first) first.scrollIntoView({ block: "center", behavior: "smooth" }); }

function aiCard(d) {
  const c = el("div", { class: "card" }, el("h2", { text: "④ AI 심사 보조 (로컬 모델)" }));
  const status = el("span", { role: "status", class: "muted" });
  const usable = d.approval && d.approval.usable;
  c.append(el("p", { class: "muted", text: "서버가 담당자 권한·승인 기록·문서 해시·검토 결정·공식 기준을 다시 확인한 뒤 승인 본문만 로컬 모델에 보냅니다. 점수·순위·합격·채택 여부는 산출하지 않습니다." }),
    el("p", { class: "row" }, el("button", { class: "primary", disabled: !usable || !(d.mine || d.unassigned), text: "AI 심사 시작", onclick: async e => {
      e.target.disabled = true; status.className = "muted"; status.textContent = "서버 재검증 후 로컬 모델이 분석 중입니다(CPU에서 1~2분 걸릴 수 있음)…";
      try { await api(`/api/reviewer/documents/${d.id}/ai-review`, { method: "POST", json: { approval_id: d.approval.id } }); documentPage(d.id); }
      catch (err) { status.className = "err"; status.textContent = err.message; e.target.disabled = false; } } }), status,
      !usable ? el("span", { class: "muted", text: "유효한 서버 승인이 있어야 실행할 수 있습니다." }) : null));
  const ai = d.ai;
  if (ai) {
    const stale = !d.approval || ai.approval_id !== d.approval.id || !usable;
    c.append(el("p", { class: stale ? "notice" : "muted", text: `${ai.model} · ${fmt(ai.created)} · ${ai.elapsed_seconds}초 · 공식 기준 v${ai.criteria_version} · 모델 입력 = 승인 본문(해시 일치)` + (stale ? " · 이 결과 이후 승인이 바뀌었거나 무효화됐습니다. 참고용으로만 보세요." : "") }),
      el("table", {}, el("thead", {}, el("tr", {}, ...["심사 항목", "원문 근거 (승인 본문, 클릭 시 위치)", "근거 수준", "AI 해석 (모델 작성, 원문 아님)", "담당자 확인 사항 · 경고", "상태"].map(t => el("th", { text: t })))),
        el("tbody", {}, ai.items.map(it => el("tr", {}, el("td", {}, el("b", { text: it.criterion })),
          el("td", {}, it.evidence ? el("button", { class: "quote", style: "text-align:left", onclick: () => showEvidence(it.locations), text: it.evidence }) : el("span", { class: "muted", text: "근거 없음" }),
            el("div", { class: "muted", text: it.locations.map(l => l.page + "쪽 " + l.line + "줄").join(", ") })),
          el("td", {}, el("span", { text: it.sufficiency }), it.gap_reason ? el("div", { class: "muted", text: "부족 이유: " + it.gap_reason }) : null),
          el("td", {}, it.interpretation ? el("div", { class: "ai-note" }, el("small", { text: "AI 해석" }), it.interpretation) : el("span", { class: "muted", text: it.interpretation_status === "표시" ? "AI 해석 없음" : it.interpretation_status })),
          el("td", {}, el("ul", { style: "margin:0;padding-left:16px" }, [...it.check_items.map(t => el("li", { text: t })), ...it.flags.map(t => el("li", { class: "flag", text: t }))])),
          el("td", { class: it.status === "근거 제시" ? "ok" : "flag", text: it.status }))))),
      el("p", { class: "muted", text: ai.notice + " 근거가 승인 본문에 있다는 사실이 그 근거가 해당 항목에 적합하다는 뜻은 아닙니다." }));
  }
  return c;
}

function finalCard(d) {
  const r = d.review || {};
  const f = { opinion: el("textarea", { maxlength: 2000 }), followup: el("textarea", { maxlength: 2000 }), ai_comment: el("textarea", { maxlength: 2000 }), public_result: el("textarea", { maxlength: 2000 }) };
  Object.entries(f).forEach(([k, t]) => t.value = r[k] || "");
  const completed = el("input", { type: "checkbox" }), publish = el("input", { type: "checkbox" });
  completed.checked = !!r.completed; publish.checked = !!r.published;
  const msg = el("p", { role: "status" });
  const c = el("div", { class: "card" }, el("h2", { text: "⑤ 최종 검토 및 결과 공개" }),
    el("p", { class: "muted", text: "AI 결과와 별도로 저장되는 담당자 기록입니다. 저장할 때마다 새 개정으로 남습니다. 제출자에게는 '공개' 체크 시의 공개 결과만 보입니다." }),
    el("label", { text: "최종 검토 의견 (내부)" }), f.opinion, el("label", { text: "추가 확인이 필요한 사항 (내부)" }), f.followup,
    el("label", { text: "AI가 제시한 근거에 대한 담당자 의견 (내부)" }), f.ai_comment, el("label", { text: "제출자에게 공개할 결과" }), f.public_result,
    el("p", { class: "row" }, el("label", { style: "font-weight:400;margin:0" }, completed, " 검토 완료"), el("label", { style: "font-weight:400;margin:0" }, publish, " 제출자에게 결과 공개"),
      el("button", { class: "primary", disabled: !d.mine && !d.unassigned, text: "저장", onclick: async () => {
        try { const res = await api(`/api/reviewer/documents/${d.id}/final`, { method: "POST", json: { ...Object.fromEntries(Object.entries(f).map(([k, t]) => [k, t.value])), completed: completed.checked, publish: publish.checked } });
          msg.className = "ok"; msg.textContent = `개정 ${res.revision} 저장 · ${res.stage_label}`; setTimeout(() => documentPage(d.id), 800); } catch (e) { msg.className = "err"; msg.textContent = e.message; } } })), msg);
  if (r.revision) c.append(el("p", { class: "muted", text: `현재 개정 ${r.revision} · ${fmt(r.created)}` }), el("button", { class: "link", text: "변경 이력 보기", onclick: async e => {
    const rows = await api(`/api/reviewer/documents/${d.id}/reviews`);
    e.target.replaceWith(el("table", {}, el("thead", {}, el("tr", {}, ...["개정", "일시", "작성자", "의견", "완료", "공개 결과"].map(t => el("th", { text: t })))),
      el("tbody", {}, rows.map(x => el("tr", {}, el("td", { text: String(x.revision) }), el("td", { text: fmt(x.created) }), el("td", { text: x.reviewer }), el("td", { text: x.opinion }),
        el("td", { text: x.completed ? "완료" : "-" }), el("td", { text: x.published ? x.public_result : "(비공개)" }))))));
  } }));
  return c;
}

async function historyCard(id) {
  const rows = await api(`/api/reviewer/documents/${id}/history`);
  const detail = e => { const d = e.detail; if (e.event === "decision") return `${d.span} · ${DECISION[d.decision] || d.decision}${d.previous ? " (이전: " + (DECISION[d.previous] || d.previous) + ")" : ""}${d.reason ? " · 사유: " + d.reason : ""}`;
    return Object.entries(d).filter(([k]) => !["sha256", "text_sha256", "input_sha256"].includes(k)).map(([k, v]) => k + "=" + (Array.isArray(v) ? v.join(",") : v)).join(" · "); };
  return el("div", { class: "card" }, el("h2", { text: "검토 및 심사 이력" }),
    el("ul", { class: "timeline" }, rows.map(e => el("li", {}, el("b", { text: e.label }), el("span", { class: "muted", text: ` · ${fmt(e.time)} · ${e.actor}` }), el("div", { class: "muted", text: detail(e) })))));
}

/* ---------------------------------------------------------------- start */
route();
setInterval(async () => { if (ME && ME.role === "reviewer") { const before = ME.unread; try { ME = await api("/api/me"); if (ME.unread !== before) nav(); } catch (e) { /* redirected */ } } }, 15000);
