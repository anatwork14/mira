// Native build (existing pilot build, read-only) first-run baseline: its own core sidecar serves the Hub on a free port with an EMPTY data dir
// (HOME overridden to a scratch dir). Captured via Playwright at the Tauri window size 1360x880 (NOT an OS window capture: Screen Recording not granted).
import { chromium } from "../../../frontend/node_modules/playwright/index.mjs";
import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url";
const HERE=path.dirname(fileURLToPath(import.meta.url)); const OUT=path.resolve(HERE,"../baseline/native_firstrun"); fs.mkdirSync(OUT,{recursive:true});
const BASE=process.argv[2]; const TABS=["overview","activity","investigation","traces","logs","trust","graph","lab","admin","platform","appearance"];
const b=await chromium.launch(); const ctx=await b.newContext({viewport:{width:1360,height:880}}); const p=await ctx.newPage(); const errs=[];
p.on("pageerror",e=>errs.push(e.message.slice(0,140))); p.on("console",m=>{if(m.type()==="error")errs.push("console: "+m.text().slice(0,140))});
const idx=[]; for(const t of TABS){ await p.goto(BASE+"#tab="+t,{waitUntil:"networkidle"}).catch(()=>{}); await p.waitForTimeout(t==="graph"?3500:1600);
  await p.screenshot({path:path.join(OUT,t+".png"),fullPage:true}); idx.push({file:"baseline/native_firstrun/"+t+".png",page:t,viewport:{width:1360,height:880},state:"native build first-run (empty data dir)",scrollHeight:await p.evaluate(()=>document.documentElement.scrollHeight)}); }
fs.writeFileSync(path.resolve(HERE,"../native_firstrun_index.json"),JSON.stringify({generated_at:new Date().toISOString(),note:"Existing native pilot build core sidecar (read-only), isolated HOME; Playwright webview-equivalent capture, not an OS window capture",screenshots:idx,console_errors:errs},null,1));
await b.close(); console.log(idx.length,"shots; errors:",errs.length);
