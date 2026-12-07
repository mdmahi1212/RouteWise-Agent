const puppeteer = require("puppeteer-core");
const path = require("path");
const OUT = path.join(__dirname, "img");
const wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const browser = await puppeteer.launch({ executablePath: "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", headless: "new", args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] });
  const page = await browser.newPage();
  await page.setViewport({ width: 1600, height: 900, deviceScaleFactor: 2 });
  await page.evaluateOnNewDocument(() => localStorage.clear());
  await page.goto("http://127.0.0.1:5000", { waitUntil: "networkidle0" });
  await wait(2500);
  const click = (sel) => page.$eval(sel, (el) => el.click());
  const preset = (name) => page.$eval("#presetSelect", (el, v) => { el.value = v; el.dispatchEvent(new Event("change")); }, name);
  const shot = async (name) => { await (await page.$("#viewport")).screenshot({ path: path.join(OUT, name + ".png") }); console.log("saved", name); };
  await preset("demo"); await wait(800);
  await click('#viewModes [data-view="map"]'); await wait(600);
  await click('[data-tab="search"]'); await wait(300);
  await page.evaluate(() => { const g = document.getElementById("searchGoal"); const far = [...g.options].find((o) => /far/i.test(o.textContent)) || g.options[g.options.length - 1]; g.value = far.value; g.dispatchEvent(new Event("change")); });
  for (const a of ["bfs", "astar"]) {
    await click(`#searchAlgos [data-algo="${a}"]`);
    await click("#searchBtn");
    await wait(9000);
    await shot("search_" + a);
    console.log(a, await page.$eval("#sExplored", (e) => e.textContent), await page.$eval("#sDistance", (e) => e.textContent));
  }
  await click("#clearSearchBtn");
  await preset("fleet"); await wait(800);
  await click('#viewModes [data-view="orbit"]'); await wait(500);
  await click("#planBtn"); await wait(1500);
  await click("#playBtn"); await wait(4000);
  await click('#followModes [data-follow="1"]'); await wait(2500);
  await click("#playBtn"); await wait(800);
  await shot("follow3d");
  await browser.close();
})();
