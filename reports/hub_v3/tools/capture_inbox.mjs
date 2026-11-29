import { chromium } from "../../../frontend/node_modules/playwright/index.mjs";
const b = await chromium.launch(); const p = await (await b.newContext({ viewport: { width: 1440, height: 900 } })).newPage(); p.setDefaultTimeout(20000);
try { await p.goto("http://127.0.0.1:8088/?lang=en#tab=inbox", { waitUntil: "load", timeout: 20000 }); await p.waitForTimeout(2500);
  await p.screenshot({ path: "reports/hub_v3/competition_cut/2_security_inbox.png" }); console.log("ok", (await p.locator("table").first().innerText().catch(()=>"no table")).slice(0,400)); } catch (e) { console.log("skip", e.message.slice(0,80)); }
await b.close();
