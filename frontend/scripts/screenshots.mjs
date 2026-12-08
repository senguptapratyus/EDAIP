// Screenshots of key screens in both themes (reduced motion, 1440x900).
// Usage: BASE_URL=http://127.0.0.1:3100 [PAGES=name:/path,...] [SCHEMES=light,dark] node scripts/screenshots.mjs <out-dir>
import { chromium } from "@playwright/test";
const out = process.argv[2];
const base = process.env.BASE_URL ?? "http://127.0.0.1:3100";
const pages = (process.env.PAGES ?? "home:/,reviews:/reviews,design:/design-system,quality:/quality,settings:/settings").split(",").map((p) => p.split(":"));
const browser = await chromium.launch();
for (const scheme of (process.env.SCHEMES ?? "light,dark").split(",")) {
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, colorScheme: scheme, reducedMotion: "reduce" });
  const page = await ctx.newPage();
  const errors = [];
  page.on("console", (m) => m.type() === "error" && errors.push(m.text()));
  page.on("pageerror", (e) => errors.push(String(e)));
  for (const [name, path] of pages) {
    await page.goto(base + path, { waitUntil: "networkidle", timeout: 120000 });
    // Wait until skeletons are gone (data arrived), then let one-off animations settle.
    await page.waitForFunction(() => !document.querySelector('[aria-busy="true"]'), null, { timeout: 20000 }).catch(() => {});
    await page.waitForTimeout(700);
    await page.screenshot({ path: `${out}/${scheme}-${name}.png`, fullPage: name === "design" });
    // On the design-system page, also capture each section on its own (readable at full size).
    if (path === "/design-system") {
      for (const id of await page.$$eval("main section[id]", (els) => els.map((e) => e.id))) {
        await page.locator(`#${id}`).screenshot({ path: `${out}/${scheme}-ds-${id}.png` });
      }
    }
  }
  console.log(scheme, "console errors:", errors.length ? errors.slice(0, 6) : "none");
  await ctx.close();
}
await browser.close();
