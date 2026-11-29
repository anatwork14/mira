// Fast-track minimal qualification: smoke navigation + exactly the requested screenshots. 20 s per page, skip+log on failure.
import { chromium } from "../../../frontend/node_modules/playwright/index.mjs";
import path from "node:path"; import { fileURLToPath } from "node:url";
const OUT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../competition_cut"); const LAB = "http://127.0.0.1:8088", PROTO = "http://127.0.0.1:8090";
const b = await chromium.launch(); const log = [];
const api = async (base, p) => (await fetch(base + p)).json();
const acts = (await api(LAB, "/api/activity?limit=200")).events; const deny = acts.find((e) => e.request_decision === "DENY" && (e.reason_codes || []).includes("DENY_SECRET_EXPOSURE_OUTBOUND")) || acts.find((e) => e.request_decision === "DENY");
async function page(base, hash, file, { lang = "en", crop, label }) {
  const ctx = await b.newContext({ viewport: { width: 1440, height: 900 } }); const p = await ctx.newPage(); p.setDefaultTimeout(20000); const errs = []; p.on("pageerror", (e) => errs.push(e.message.slice(0, 100))); p.on("console", (m) => { if (m.type() === "error") errs.push(m.text().slice(0, 100)); });
  try { await p.goto(`${base}/?lang=${lang}${hash}`, { waitUntil: "load", timeout: 20000 }); await p.waitForTimeout(2200);
    const txt = (await p.locator("body").innerText()).replace(/\s+/g, " "); const title = await p.locator("h1").first().innerText().catch(() => "?");
    if (file) await p.screenshot({ path: path.join(OUT, file), fullPage: false, ...(crop ? { clip: crop } : {}) });
    log.push({ label, ok: true, h1: title, chars: txt.length, errors: errs.length, e0: errs[0] || "", file });
  } catch (e) { log.push({ label, ok: false, error: String(e.message).split("\n")[0].slice(0, 90), file }); }
  await ctx.close();
}
// smoke: every page on the real lab (default UI, no ?proto)
for (const t of ["overview", "activity", "inbox", "ai", "web", "policies", "knowledge", "runtime", "settings", "diagnostics"]) await page(LAB, `#tab=${t}`, null, { label: "smoke " + t });
await page(LAB, deny ? `#tab=investigation&event=${deny.event_id}` : "#tab=investigation", null, { label: "smoke investigation(deny event)" });
// the 5 screenshots (+1 VI glyph). Lab = real proxy traffic; AI Connections from the prototype hub because the lab keeps approvals in memory (none can exist there).
await page(LAB, "#tab=overview", "1_overview.png", { label: "shot overview" });
await page(LAB, "#tab=inbox", "2_security_inbox.png", { label: "shot inbox" });
await page(LAB, deny ? `#tab=investigation&event=${deny.event_id}` : "#tab=investigation", "3_investigation.png", { label: "shot investigation" });
await page(PROTO, "#tab=ai", "4_ai_connections_proto_hub_with_approvals.png", { label: "shot ai (8090 file-backed governance)" });
await page(LAB, "#tab=knowledge", "5_knowledge_graph_inherited.png", { label: "shot knowledge (inherited page)" });
await page(LAB, deny ? `#tab=investigation&event=${deny.event_id}` : "#tab=investigation", "6_vi_glyphs_investigation.png", { lang: "vi", crop: { x: 240, y: 40, width: 1000, height: 520 }, label: "shot VI glyphs" });
await b.close(); for (const l of log) console.log(l.ok ? "OK  " : "FAIL", l.label, l.ok ? `| h1="${l.h1}" errors=${l.errors} ${l.e0}` : "| " + l.error);
