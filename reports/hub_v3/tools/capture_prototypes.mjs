// Prototype review capture (UI03). Run AFTER `npm run build` so the prototype hub (8090, serves the worktree dist) has A/B/C.
// Usage: node capture_prototypes.mjs [baseUrl=http://127.0.0.1:8090] ; output reports/hub_v3/v3/<A|B|C>/... (+ index.json). Read-only: it never clicks Approve/Deny/Revoke/Dismiss.
import { chromium } from "../../../frontend/node_modules/playwright/index.mjs";
import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url";
const HERE = path.dirname(fileURLToPath(import.meta.url)); const OUT = path.resolve(HERE, "../v3"); fs.mkdirSync(OUT, { recursive: true }); fs.writeFileSync(path.join(OUT, ".gitignore"), "*\n");
const BASE = (process.argv[2] || "http://127.0.0.1:8090").replace(/\/$/, "");
const SIZES = { "1440x900": [1440, 900], "1024x768": [1024, 768] };
const index = [], findings = [];
const api = async (p) => (await fetch(BASE + p)).json();
const acts = (await api("/api/activity?limit=200")).events; const deny = acts.find((e) => e.request_decision === "DENY" && (e.reason_codes || []).includes("DENY_SECRET_EXPOSURE_OUTBOUND")) || acts.find((e) => e.request_decision === "DENY"); const allow = acts.find((e) => e.request_decision === "ALLOW");
const cases = (await api("/api/inbox")).cases; const appr = (await api("/api/governance/approvals")).approvals; const pend = appr.find((a) => a.status === "PENDING" && !a.mandatory_prohibition); const mand = appr.find((a) => a.mandatory_prohibition);
const b = await chromium.launch();
async function shot(page, rel, meta, full = true) { const f = path.join(OUT, rel); fs.mkdirSync(path.dirname(f), { recursive: true }); await page.screenshot({ path: f, fullPage: full }); index.push({ file: "v3/" + rel, ...meta, scrollHeight: await page.evaluate(() => document.documentElement.scrollHeight), console_errors: [...(page.__errs || [])] }); }
const safe = async (label, fn) => { try { await fn(); } catch (e) { findings.push({ step: label, error: String(e.message).split("\n")[0].slice(0, 200) }); console.log("FINDING", label, String(e.message).split("\n")[0].slice(0, 100)); } };
for (const proto of ["A", "B", "C"]) for (const [size, [w, h]] of Object.entries(SIZES)) for (const lang of ["en", "vi"]) for (const scale of [1, 1.25]) {
  const ctx = await b.newContext({ viewport: { width: w, height: h } }); const page = await ctx.newPage(); page.__errs = []; page.on("pageerror", (e) => page.__errs.push(e.message.slice(0, 140))); page.on("console", (m) => { if (m.type() === "error") page.__errs.push(m.text().slice(0, 140)); });
  const q = `?proto=${proto}&lang=${lang}&scale=${scale}`; const tag = `${proto}/${size}/${lang}_${Math.round(scale * 100)}`;
  const go = async (hash, wait = 1800) => { await page.goto(`${BASE}/${q}${hash}`, { waitUntil: "networkidle" }); await page.waitForTimeout(wait); };
  const meta = (pg, state) => ({ proto, page: pg, size, locale: lang, textScale: Math.round(scale * 100) + "%", state });
  await safe(`${tag} overview`, async () => { await go("#tab=overview"); await shot(page, `${tag}/overview.png`, meta("overview", "default")); });
  await safe(`${tag} inbox`, async () => { await go("#tab=inbox"); await shot(page, `${tag}/inbox.png`, meta("inbox", "default")); });
  if (cases[0]) await safe(`${tag} inbox case`, async () => { await go(`#tab=inbox&case=${encodeURIComponent(cases[0].case_id)}`); await shot(page, `${tag}/inbox_case.png`, meta("inbox", "case open (deep link)")); });
  if (deny) await safe(`${tag} investigation deny`, async () => { await go(`#tab=investigation&event=${deny.event_id}`); await shot(page, `${tag}/investigation_deny.png`, meta("investigation", `DENY event ${deny.event_id}`)); });
  if (allow) await safe(`${tag} investigation allow`, async () => { await go(`#tab=investigation&event=${allow.event_id}`); await shot(page, `${tag}/investigation_allow.png`, meta("investigation", `ALLOW event ${allow.event_id}`)); });
  await safe(`${tag} activity`, async () => { await go(deny ? `#tab=activity&event=${deny.event_id}` : "#tab=activity"); await shot(page, `${tag}/activity_event.png`, meta("activity", "event deep link")); });
  await safe(`${tag} ai`, async () => { await go("#tab=ai"); await shot(page, `${tag}/ai_connections.png`, meta("ai", "default")); });
  if (pend) await safe(`${tag} ai approval open`, async () => { await go("#tab=ai"); await page.getByText(pend.tool_id, { exact: false }).first().click({ timeout: 5000 }); await page.waitForTimeout(800); await shot(page, `${tag}/ai_approval_pending.png`, meta("ai", `pending approval ${pend.tool_id} opened`), false); });
  if (mand) await safe(`${tag} ai mandatory`, async () => { await go("#tab=ai"); await page.getByText(mand.tool_id, { exact: false }).first().click({ timeout: 5000 }); await page.waitForTimeout(800); await shot(page, `${tag}/ai_approval_mandatory_prohibition.png`, meta("ai", `mandatory prohibition ${mand.tool_id} opened`), false); });
  if (size === "1440x900" && scale === 1) await safe(`${tag} palette`, async () => { await go("#tab=overview"); await page.keyboard.press("Control+k"); await page.waitForTimeout(600); await shot(page, `${tag}/command_palette.png`, meta("overview", "command palette"), false); });
  if (size === "1440x900" && scale === 1) await safe(`${tag} legacy`, async () => { await go("#tab=web"); await shot(page, `${tag}/legacy_web_in_shell.png`, meta("web", "legacy page inside shell"), false); });
  await ctx.close();
}
await b.close();
fs.writeFileSync(path.join(OUT, "index.json"), JSON.stringify({ generated_at: new Date().toISOString(), base: BASE, events: { deny: deny?.event_id, allow: allow?.event_id }, screenshots: index, findings }, null, 1));
console.log("screenshots", index.length, "findings", findings.length);
