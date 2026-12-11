// usage: node shot_one.js <user> <hash> <file> [selector]
const puppeteer = require("puppeteer-core"); const path = require("path");
const [user, hash, file, sel] = process.argv.slice(2);
(async () => {
  const b = await puppeteer.launch({ executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe", headless: true, defaultViewport: { width: 1440, height: 950, deviceScaleFactor: 1.5 } });
  const p = await b.newPage(); const errs = []; p.on("pageerror", e => errs.push(String(e)));
  await p.goto("http://127.0.0.1:8012/login", { waitUntil: "networkidle0" });
  await p.type("#lu", user); await p.type("#lp", "Demo-Review-2026!");
  await Promise.all([p.waitForNavigation({ waitUntil: "networkidle0" }), p.click("#loginForm button")]);
  await new Promise(r => setTimeout(r, 1500)); await p.evaluate(h => { location.hash = h; }, hash); await new Promise(r => setTimeout(r, 2000));
  console.log("hash:", await p.evaluate(() => location.href + " h1=" + document.querySelector("h1")?.textContent));
  const out = path.resolve(__dirname, "../../SecureReview/docs/screenshots/v14/" + file);
  if (sel) await (await p.$(sel)).screenshot({ path: out }); else await p.screenshot({ path: out });
  console.log("saved", file, "errors:", errs); await b.close();
})();
