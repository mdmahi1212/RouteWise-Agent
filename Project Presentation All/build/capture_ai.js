// Screenshot of the AI tab with a real conversation, for the deck.
const puppeteer = require("puppeteer-core");
const path = require("path");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    headless: "new",
    args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1600, height: 1000, deviceScaleFactor: 2 });
  await page.evaluateOnNewDocument(() => localStorage.clear());
  await page.goto("http://127.0.0.1:5000", { waitUntil: "networkidle0" });
  await wait(2000);
  await page.$eval("#planBtn", (el) => el.click());
  await wait(1500);
  await page.$eval('[data-tab="ai"]', (el) => el.click());
  await wait(6000);
  const ask = async (provider, model, question) => {
    await page.evaluate((provider, model, question) => {
      const p = document.getElementById("aiProvider");
      p.value = provider;
      p.dispatchEvent(new Event("change"));
      if (model) document.getElementById("aiModel").value = model;
      document.getElementById("aiInput").value = question;
      document.getElementById("aiSend").click();
    }, provider, model, question);
    for (let i = 0; i < 90; i++) {
      await wait(1000);
      if (!(await page.$(".ai-msg.pending"))) break;
    }
  };
  await ask("opencode", "", "Block row 2 from column 8 to column 11 with obstacles, switch to the 2D map and replan with A*. Keep your reply to one sentence.");
  await wait(500);
  const panel = await page.$(".panel-right");
  await panel.screenshot({ path: path.join(__dirname, "img", "ai_panel.png") });
  console.log("saved ai_panel");
  await browser.close();
})();
