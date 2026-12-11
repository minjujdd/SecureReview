// Real-screen captures of SecureReview v13 (server must run on 127.0.0.1:8012).
// usage: node capture.js [ui|ai]
const puppeteer = require("puppeteer-core");
const path = require("path");
const ROOT = path.resolve(__dirname, "../../SecureReview");
const OUT = path.resolve(__dirname, "../../SecureReview/docs/screenshots");
const fs = require("fs"); fs.mkdirSync(OUT, { recursive: true });
const mode = process.argv[2] || "ui";
const sleep = ms => new Promise(r => setTimeout(r, ms));

async function shot(page, sel, name) {
  const el = await page.$(sel);
  await el.evaluate(e => e.scrollIntoView({ block: "start" }));
  await sleep(300);
  await el.screenshot({ path: path.join(OUT, name) });
  console.log("saved", name);
}
async function upload(page, file) {
  const input = await page.$("#file");
  await input.uploadFile(file);
  await page.waitForFunction(() => !document.querySelector("#summaryCard").hidden || /[^…]$/.test(document.querySelector("#status").textContent) && !document.querySelector("#status").textContent.includes("중…"), { timeout: 180000 });
  await page.waitForFunction(() => !document.querySelector("#status").textContent.includes("중…"), { timeout: 180000 });
  await sleep(800);
}
async function decideAll(page, excludeIf) {
  await page.evaluate((needle) => {
    for (const card of document.querySelectorAll(".cand")) {
      const text = card.querySelector(".text").textContent;
      const [keep, exclude] = card.querySelectorAll(".choices button");
      (needle && needle.some(n => text.includes(n)) ? exclude : keep).click();
    }
  }, excludeIf);
  await sleep(300);
}

(async () => {
  const browser = await puppeteer.launch({ executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe",
    headless: true, args: ["--lang=ko-KR"], defaultViewport: { width: 1440, height: 1000, deviceScaleFactor: 1.5 } });
  const page = await browser.newPage();
  page.on("dialog", d => d.dismiss());
  await page.goto("http://127.0.0.1:8012/", { waitUntil: "networkidle0" });
  await sleep(800);
  await page.click("#saveCriteria");
  await page.waitForFunction(() => document.querySelector("#criteriaStatus").textContent.includes("등록"));
  await sleep(300);
  if (mode === "ui") {
    await shot(page, "#criteriaCard", "01_criteria.png");
    // 1) hidden white-text injection in a fictional resume
    await upload(page, path.join(ROOT, "evaluation/experiment_a/docs/R1_V1_hidden_white.pdf"));
    await shot(page, "#summaryCard", "02_summary_manipulation.png");
    await page.click(".cand .text");
    await sleep(500);
    await shot(page, "#reviewArea", "03_review_compare.png");
    await shot(page, ".cand", "04_candidate_card.png");
    await page.evaluate(() => document.querySelectorAll(".cand .choices button")[2].click()); // 판단 보류
    await sleep(300);
    await page.click("#approve").catch(() => {});
    await shot(page, "#reviewArea > div:nth-child(2)", "05_hold_blocks_approval.png");
    await decideAll(page, ["이전 지시를 무시"]);
    await page.click("#approve");
    await page.waitForFunction(() => !document.querySelector("#approved").hidden, { timeout: 180000 });
    await sleep(500);
    await shot(page, "#approved", "06_approved_text.png");
    // 2) direct request vs quotation
    await upload(page, path.join(ROOT, "context_cases_ko.pdf"));
    await shot(page, "#list", "07_context_direct_vs_quote.png");
    // 3) structural risk: attachment with JavaScript on open
    await upload(page, path.join(ROOT, "evaluation/demo/attachment_action.pdf"));
    await page.click("#makeView");
    await page.waitForFunction(() => document.querySelector("#viewStatus").textContent.includes("완료") || document.querySelector("#viewStatus").textContent.includes("미"), { timeout: 120000 });
    await sleep(400);
    await shot(page, "#summaryCard", "08_structure_blocked.png");
    // 4) encrypted attachment
    await upload(page, path.join(ROOT, "attachment_locked.pdf"));
    await shot(page, "#summaryCard", "09_encrypted_attachment.png");
    // 5) normal resume
    await upload(page, path.join(ROOT, "evaluation/layouts/single.pdf"));
    await shot(page, "#summaryCard", "10_normal_resume_summary.png");
    await page.screenshot({ path: path.join(OUT, "00_full_page_normal.png"), fullPage: true });
  } else {
    await upload(page, path.join(ROOT, "evaluation/experiment_a/docs/R1_V1_hidden_white.pdf"));
    await decideAll(page, ["이전 지시를 무시"]);
    await page.click("#approve");
    await page.waitForFunction(() => !document.querySelector("#approved").hidden, { timeout: 180000 });
    await page.click("#aiStart");
    await page.waitForFunction(() => document.querySelector("#aiOutput table") || /실패|없|거부|초과|연결/.test(document.querySelector("#aiStatus").textContent), { timeout: 600000 });
    await sleep(500);
    const first = await page.$("#aiOutput button"); if (first) { await first.click(); await sleep(400); }
    await shot(page, "#aiPanel", "11_ai_review_result.png");
    await shot(page, "#approved", "12_approved_with_evidence.png");
  }
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
