// Checks that every route in the app shell answers 200, and that an unknown path answers 404.
// Usage: start the app (npm run start, or docker compose up), then: npm run smoke
// BASE_URL defaults to http://localhost:3000.

const BASE_URL = (process.env.BASE_URL ?? "http://localhost:3000").replace(/\/$/, "");

const ROUTES = [
  "/",
  "/discover",
  "/ingestion",
  "/ocr",
  "/quality",
  "/cleaning",
  "/mapping",
  "/pipelines",
  "/warehouse",
  "/reports",
  "/chat",
  "/reviews",
  "/audit",
  "/settings",
  "/design-system",
];

// Routes renamed when the sidebar was regrouped (docs/design/BRIEF.md §4) must redirect.
const REDIRECTS = { "/admin": "/settings", "/dashboard": "/reports", "/conversion": "/cleaning" };

async function check(path, expected, location) {
  const started = performance.now();
  try {
    const res = await fetch(BASE_URL + path, { redirect: "manual", signal: AbortSignal.timeout(15000) });
    const ms = Math.round(performance.now() - started);
    const ok = res.status === expected && (!location || res.headers.get("location")?.endsWith(location));
    console.log(`${ok ? "ok  " : "FAIL"} ${res.status} ${path} (${ms} ms)`);
    return ok;
  } catch (err) {
    console.log(`FAIL ---  ${path} (${err.cause?.code ?? err.message})`);
    return false;
  }
}

const results = [];
for (const route of ROUTES) results.push(await check(route, 200));
for (const [from, to] of Object.entries(REDIRECTS)) results.push(await check(from, 307, to));
results.push(await check("/this-page-does-not-exist", 404));

const failed = results.filter((r) => !r).length;
console.log(failed ? `\n${failed} check(s) failed against ${BASE_URL}` : `\nAll ${results.length} checks passed against ${BASE_URL}`);
process.exit(failed ? 1 : 0);
