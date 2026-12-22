// Loads the extension in Chromium and checks what a web page sees.
const assert = require("assert");
const http = require("http");
const os = require("os");
const fs = require("fs");
const path = require("path");
const { chromium } = require("playwright");

const root = path.join(__dirname, "..");
const REAL = { latitude: 10, longitude: 20 };

(async () => {
  const server = http.createServer((req, res) => {
    res.setHeader("Content-Type", "text/html");
    if (req.url === "/rewrites") {
      return res.end(`<script>setTimeout(() => {
        document.open(); document.write("<p id=new>new page"); document.close();
      })</script>`);
    }
    // Asks at once, before the extension can have read its storage.
    res.end(`<script>
      window.seen = [];
      window.first = new Promise((ok, no) => navigator.geolocation.getCurrentPosition((p) => ok(p.coords.latitude), no));
      window.watchId = navigator.geolocation.watchPosition((p) => seen.push(p.coords.latitude));
    </script>`);
  });
  await new Promise((done) => server.listen(0, "127.0.0.1", done));
  const url = `http://127.0.0.1:${server.address().port}/`;
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "location-changer-"));
  const context = await chromium.launchPersistentContext(profile, {
    channel: "chromium",
    viewport: { width: 780, height: 560 },
    geolocation: REAL,
    permissions: ["geolocation"],
    args: [`--disable-extensions-except=${root}`, `--load-extension=${root}`],
  });
  try {
    const worker = context.serviceWorkers()[0] || (await context.waitForEvent("serviceworker"));
    const popup = await context.newPage();
    const errors = [];
    popup.on("pageerror", (e) => errors.push(e.message));
    await popup.route("**/nominatim.openstreetmap.org/**", (r) =>
      r.fulfill({ json: [{ display_name: "Big Ben", lat: "51.5007", lon: "-0.1246" }] }));
    await popup.goto(`chrome-extension://${new URL(worker.url()).host}/popup.html`);
    const status = (text) => popup.waitForFunction((t) => document.querySelector("#status").textContent.includes(t), text);
    await status("real location");

    const page = await context.newPage();
    await page.goto(url);
    const latest = (lat) => page.waitForFunction((l) => window.seen.at(-1) === l, lat);
    assert.strictEqual(await page.evaluate("first"), REAL.latitude, "off: real location");
    await latest(REAL.latitude);

    await popup.fill("#query", "48.8584, 2.2945");
    await popup.press("#query", "Enter");
    await popup.click("#set");
    await status("48.85840, 2.29450");
    await latest(48.8584); // an open page's watch follows without a reload

    await page.reload();
    assert.strictEqual(await page.evaluate("first"), 48.8584, "on: request made at page load");
    const seen = await page.evaluate(async () => {
      const p = await new Promise((ok, no) => navigator.geolocation.getCurrentPosition(ok, no));
      const permission = await navigator.permissions.query({ name: "geolocation" });
      return { json: JSON.parse(JSON.stringify(p)), real: p instanceof GeolocationPosition, state: permission.state };
    });
    assert.strictEqual(seen.json.coords.longitude, 2.2945);
    assert.ok(seen.real);
    assert.strictEqual(seen.state, "granted");
    assert.strictEqual(await worker.evaluate(() => chrome.action.getBadgeText({})), "ON");

    const frame = await page.evaluate(() => new Promise((ok, no) => {
      const f = document.body.appendChild(document.createElement("iframe"));
      f.srcdoc = "<script>navigator.geolocation.getCurrentPosition((p) => parent.postMessage(p.coords.latitude, '*'))</script>";
      addEventListener("message", (e) => ok(e.data));
      setTimeout(() => no(new Error("frame got no location")), 5000);
    }));
    assert.strictEqual(frame, 48.8584, "embedded frames");

    const rewritten = await context.newPage();
    await rewritten.goto(`${url}rewrites`);
    await rewritten.waitForSelector("#new");
    const found = await rewritten.evaluate(() => Promise.race([
      new Promise((ok) => navigator.geolocation.getCurrentPosition((p) => ok(p.coords.latitude))),
      new Promise((ok) => setTimeout(() => ok("no answer"), 3000)),
    ]));
    assert.strictEqual(found, 48.8584, "page that rewrites itself");
    await rewritten.close();

    await popup.fill("#name", "Paris");
    await popup.click("#save button");
    await popup.waitForSelector("#saved >> text=Paris");
    await popup.fill("#query", "big ben");
    await popup.press("#query", "Enter");
    await popup.click("#results button");
    assert.match(await popup.textContent("#selected"), /Big Ben \(51\.50070/);
    if (process.env.SCREENSHOT) {
      await popup.waitForTimeout(5000);
      await popup.screenshot({ path: process.env.SCREENSHOT });
    }
    await popup.reload();
    await popup.click("#saved >> text=Remove");
    await popup.waitForSelector("text=Nothing saved yet");

    await page.evaluate("navigator.geolocation.clearWatch(watchId)");
    const count = await page.evaluate("seen.length");
    await popup.click("#clear");
    await status("real location");
    await page.waitForTimeout(500);
    assert.strictEqual(await page.evaluate("seen.length"), count, "cleared watch stays quiet");
    await page.reload();
    assert.strictEqual(await page.evaluate("first"), REAL.latitude, "off again: real location");
    assert.deepStrictEqual(errors, []);
    console.log("All checks passed");
  } finally {
    await context.close();
    server.close();
    fs.rmSync(profile, { recursive: true, force: true });
  }
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
