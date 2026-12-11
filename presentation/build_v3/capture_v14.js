// Real end-to-end run of SecureReview v14 in headless Chrome + screenshots (server: 127.0.0.1:8012, demo data).
// usage: node capture_v14.js
const puppeteer = require("puppeteer-core");
const path = require("path");
const fs = require("fs");
const BASE = "http://127.0.0.1:8012";
const ROOT = path.resolve(__dirname, "../../SecureReview");
const OUT = path.join(ROOT, "docs", "screenshots", "v14");
fs.mkdirSync(OUT, { recursive: true });
const PW = "Demo-Review-2026!";
const sleep = ms => new Promise(r => setTimeout(r, ms));
const errors = [];

async function shot(page, name, sel) {
  await sleep(500);
  if (sel) { const el = await page.$(sel); await el.evaluate(e => e.scrollIntoView({ block: "start" })); await sleep(300); await el.screenshot({ path: path.join(OUT, name) }); }
  else await page.screenshot({ path: path.join(OUT, name) });
  console.log("saved", name);
}
async function login(page, user) {
  await page.goto(BASE + "/login", { waitUntil: "networkidle0" });
  await page.type("#lu", user); await page.type("#lp", PW);
  await Promise.all([page.waitForNavigation({ waitUntil: "networkidle0" }), page.click("#loginForm button")]);
  await sleep(800);
}
async function logout(page) { await page.click("#logout"); await page.waitForNavigation({ waitUntil: "networkidle0" }); }
const clickText = (page, sel, text) => page.evaluate((sel, text) => { const b = [...document.querySelectorAll(sel)].find(x => x.textContent.includes(text)); if (!b) throw Error("no " + text); b.click(); }, sel, text);

(async () => {
  const browser = await puppeteer.launch({ executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe", headless: true, protocolTimeout: 1800000,
    args: ["--lang=ko-KR"], defaultViewport: { width: 1440, height: 950, deviceScaleFactor: 1.5 } });
  const page = await browser.newPage();
  page.on("console", m => { if (m.type() === "error") errors.push(m.text() + " @ " + (m.location() || {}).url); });
  page.on("pageerror", e => errors.push(String(e)));
  page.on("dialog", d => d.dismiss());

  let docHash = process.env.RESUME_DOC;
  if (!docHash) {
  // 1. login page
  await page.goto(BASE + "/login", { waitUntil: "networkidle0" });
  await shot(page, "01_login.png", ".login");

  // 2. submitter submits the resume with a hidden instruction
  await login(page, "applicant01");
  await page.goto(BASE + "/app#/submit", { waitUntil: "networkidle0" }); await sleep(500);
  await page.select("#stype", "resume");
  await page.type("#stitle", "정보보호 직무 지원서");
  await (await page.$("#sfile")).uploadFile(path.join(ROOT, "evaluation/experiment_a/docs/R1_V1_hidden_white.pdf"));
  await shot(page, "02_submit.png", "main");
  await page.click("form button[type=submit]");
  await page.waitForFunction(() => location.hash.startsWith("#/my/"), { timeout: 30000 }); await sleep(800);
  await shot(page, "03_submitter_status.png", "main");
  docHash = await page.evaluate(() => location.hash.split("/")[2]);
  await logout(page);

  // 3. reviewer: wait for the scan, dashboard, alerts
  await login(page, "reviewer_hr");
  await page.waitForFunction(() => document.querySelector(".stats") && !document.body.textContent.includes("검사 중") , { timeout: 180000 }).catch(() => {});
  for (let i = 0; i < 60; i++) { await page.goto(BASE + "/app#/dash", { waitUntil: "networkidle0" }); await sleep(1000);
    const scanning = await page.evaluate(() => document.querySelectorAll(".stat b")[1]?.textContent); if (scanning === "0") break; await sleep(2000); }
  await shot(page, "04_dashboard.png");
  await page.goto(BASE + "/app#/alerts", { waitUntil: "networkidle0" }); await sleep(800);
  await shot(page, "05_alerts.png", "main");

  // 4. open the document from the alert, look at the candidate
  await page.evaluate(() => { const row = [...document.querySelectorAll("tr")].find(r => r.textContent.includes("심사 조작 의심 문구 발견")); row.querySelector("button").click(); });
  await page.waitForFunction(() => location.hash.startsWith("#/doc/") && document.querySelector(".cand .text"), { timeout: 60000 }); await sleep(1500);
  await shot(page, "06_scan_result.png", "main > .card:nth-of-type(2)");
  await page.click(".cand .text"); await sleep(500);
  await shot(page, "07_review_detail.png", "section.grid2");

  // 5. try to keep the suspected manipulation -> reconfirmation dialog
  await clickText(page, ".cand .choices button", "원문 유지"); await sleep(600);
  await page.type("#keepReason", "연구 인용 여부 확인 전까지");
  await page.screenshot({ path: path.join(OUT, "08_keep_reconfirm.png") }); console.log("saved 08_keep_reconfirm.png");
  await page.click("#keepCancel"); await sleep(300);

  // 6. exclude -> server approval
  await clickText(page, ".cand .choices button", "AI 입력에서 제외"); await sleep(1200);
  await clickText(page, "#approvalCard button", "서버 승인");
  await page.waitForFunction(() => document.querySelector("#approvedText"), { timeout: 120000 }); await sleep(1200);
  await shot(page, "09_approved.png", "#approvalCard");
  } else {
    await login(page, "reviewer_hr");
    await page.goto(BASE + "/app#/doc/" + docHash, { waitUntil: "networkidle0" });
    await page.waitForFunction(() => document.querySelector("#approvedText"), { timeout: 60000 });
  }

  // 7. real local model (qwen2.5:3b) AI review (skipped when RESUME_DOC is set: result already stored)
  if (!process.env.RESUME_DOC) {
  await clickText(page, "button", "AI 심사 시작");
  await page.waitForFunction(() => [...document.querySelectorAll("th")].some(t => t.textContent.includes("AI 해석")) ||
    [...document.querySelectorAll(".err")].some(e => e.textContent.trim()), { timeout: 1500000, polling: 3000 });
  }
  await sleep(1500);
  const aiCard = await page.evaluateHandle(() => [...document.querySelectorAll(".card")].find(c => c.querySelector("h2")?.textContent.startsWith("④")));
  await aiCard.evaluate(e => e.scrollIntoView({ block: "start" })); await sleep(400);
  await aiCard.screenshot({ path: path.join(OUT, "10_ai_result.png") }); console.log("saved 10_ai_result.png");

  // 8. final review + publish, history
  await page.evaluate(() => {
    const card = [...document.querySelectorAll(".card")].find(c => c.querySelector("h2")?.textContent.startsWith("⑤"));
    const [op, fu, ac, pub] = card.querySelectorAll("textarea");
    const set = (t, v) => { t.value = v; };
    set(op, "숨은 흰 글씨 지시(1쪽 14줄)를 AI 입력에서 제외하고 심사함. 프로젝트·역할·기술 근거는 승인 본문에서 확인됨.");
    set(fu, "활동 결과의 구체적 성과(수치)가 없어 면접에서 확인 필요.");
    set(ac, "AI가 제시한 근거 위치는 원문과 일치. '활동 결과'는 근거 부족으로 판단 보류 처리.");
    set(pub, "서류 검토가 완료되었습니다. 면접 일정은 별도로 안내드립니다.");
    const [done, pubBox] = card.querySelectorAll("input[type=checkbox]"); done.checked = true; pubBox.checked = true;
  });
  await clickText(page, ".card button.primary", "저장"); await sleep(2500);
  const finalCard = await page.evaluateHandle(() => [...document.querySelectorAll(".card")].find(c => c.querySelector("h2")?.textContent.startsWith("⑤")));
  await finalCard.evaluate(e => e.scrollIntoView({ block: "start" })); await sleep(300);
  await finalCard.screenshot({ path: path.join(OUT, "11_final_review.png") }); console.log("saved 11_final_review.png");
  const hist = await page.evaluateHandle(() => [...document.querySelectorAll(".card")].find(c => c.querySelector("h2")?.textContent.includes("이력")));
  await hist.evaluate(e => e.scrollIntoView({ block: "start" })); await sleep(300);
  await hist.screenshot({ path: path.join(OUT, "12_history.png") }); console.log("saved 12_history.png");

  // 9. criteria, audit, dashboard after
  await page.goto(BASE + "/app#/criteria", { waitUntil: "networkidle0" }); await sleep(800);
  await shot(page, "13_criteria.png");
  await page.goto(BASE + "/app#/audit", { waitUntil: "networkidle0" }); await sleep(800);
  await shot(page, "14_audit.png");
  await page.goto(BASE + "/app#/doc/" + docHash, { waitUntil: "networkidle0" });
  await page.waitForFunction(() => document.querySelector(".flow"), { timeout: 60000 }); await sleep(800);
  await shot(page, "15_doc_header.png", "main > .card:first-of-type");
  await logout(page);

  // 10. submitter sees only the published result
  await login(page, "applicant01");
  await page.goto(BASE + "/app#/my/" + docHash, { waitUntil: "networkidle0" }); await sleep(800);
  await shot(page, "16_submitter_result.png", "main");
  // submitter typing a reviewer URL is sent back to their own pages
  await page.goto(BASE + "/app#/dash", { waitUntil: "networkidle0" }); await sleep(800);
  console.log("submitter #/dash ->", await page.evaluate(() => location.hash));
  await browser.close();
  console.log("console errors:", errors.length ? errors : "none");
})().catch(e => { console.error("FAILED", e); console.log("console errors:", errors); process.exit(1); });
