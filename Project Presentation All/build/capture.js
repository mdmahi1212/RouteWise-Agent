// Capture high-resolution screenshots of the running RouteWise app for the deck.
const puppeteer = require("puppeteer-core");
const path = require("path");
const OUT = path.join(__dirname, "img");
require("fs").mkdirSync(OUT, { recursive: true });
const wait = (ms) => new Promise((r) => setTimeout(r, ms));

(async () => {
  const browser = await puppeteer.launch({
    executablePath: "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    headless: "new",
    args: ["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"],
  });
  const page = await browser.newPage();
  await page.setViewport({ width: 1600, height: 900, deviceScaleFactor: 2 });
  page.on("pageerror", (e) => console.log("pageerror", e.message));
  await page.goto("http://127.0.0.1:5000", { waitUntil: "networkidle0" });
  await wait(2500);
  const click = (sel) => page.$eval(sel, (el) => el.click());
  const preset = (name) => page.$eval("#presetSelect", (el, v) => { el.value = v; el.dispatchEvent(new Event("change")); }, name);
  const shot = async (name, sel = "#viewport") => {
    const el = await page.$(sel);
    await el.screenshot({ path: path.join(OUT, name + ".png") });
    console.log("saved", name);
  };

  // Full app, 3-robot fleet mid-run in 3D.
  await preset("fleet");
  await wait(800);
  await click("#planBtn");
  await wait(1500);
  await click("#playBtn");
  await wait(5200);
  await click("#playBtn");
  await wait(1200);
  await page.screenshot({ path: path.join(OUT, "app_full.png") });
  await shot("view3d");

  // Same moment in the 2D map.
  await click('#viewModes [data-view="map"]');
  await wait(800);
  await shot("view2d");

  // Follow camera in 2D.
  await click('#followModes [data-follow="0"]');
  await wait(900);
  await shot("follow2d");
  await click('#followModes [data-follow="off"]');

  // Demo layout, single robot, planned route in 2D.
  await preset("demo");
  await wait(800);
  await click("#planBtn");
  await wait(1500);
  await shot("demo2d");

  // Side-by-side algorithm comparison (BFS vs Dijkstra vs A*).
  await click('[data-tab="compare"]');
  await wait(300);
  await page.evaluate(() => {
    for (const chip of document.querySelectorAll("#cmpAlgos [data-algo], #cmpAlgos button, #cmpAlgos label")) {
      const input = chip.querySelector?.("input");
      if (input && !input.checked) input.click();
      else if (!input && !chip.classList.contains("active")) chip.click();
    }
    const goal = document.getElementById("compareGoal");
    const far = [...goal.options].find((o) => /far/i.test(o.textContent));
    if (far) { goal.value = far.value; goal.dispatchEvent(new Event("change")); }
  });
  await click("#compareBtn");
  await wait(7000);
  await shot("compare_algos");

  // Tour comparison on aisles 30x30.
  await click("#compareClose");
  await page.$eval("#gridSize", (el) => { el.value = "30"; el.dispatchEvent(new Event("change")); });
  await preset("aisles");
  await wait(1000);
  await click('#compareModes [data-mode="tour"]');
  await click("#compareBtn");
  await wait(11000);
  await shot("compare_tour");

  // Fleet comparison on the demo layout.
  await click("#compareClose");
  await page.$eval("#gridSize", (el) => { el.value = "20"; el.dispatchEvent(new Event("change")); });
  await preset("demo");
  await wait(1000);
  await click('#compareModes [data-mode="fleet"]');
  await click("#compareBtn");
  await wait(11000);
  await shot("compare_fleet");

  await browser.close();
})();
