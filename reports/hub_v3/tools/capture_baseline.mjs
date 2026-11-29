// Hub V3 baseline capture (Phase 1, read-only on product code). Real backend on 127.0.0.1:8088 (Docker lab serving this worktree's build).
// Playwright headless Chromium. Writes PNGs + index.json to reports/hub_v3/baseline/. Failures are recorded as findings, never hidden.
import { chromium } from "../../../frontend/node_modules/playwright/index.mjs";
import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url";
const HERE = path.dirname(fileURLToPath(import.meta.url)); const OUT = path.resolve(HERE, "../baseline"); const BASE = "http://127.0.0.1:8088/";
const TABS = ["overview","activity","investigation","traces","logs","trust","graph","lab","admin","platform","appearance"];
const THEMES = ["midnight","arctic","obsidian","deep-ocean","nordic","aurora","paper","high-contrast"];
const SIZES = { "1440x900":[1440,900], "1280x800":[1280,800], "1024x768":[1024,768], "390x844":[390,844] };
const index = [], findings = []; let browser;
const only = process.argv[2] || "all";
function prefs(o){ return JSON.stringify({version:1,theme:o.theme||"midnight",accent:"default",density:"comfortable",textScale:1,sidebarCollapsed:!!o.collapsed,reducedMotion:false,chartPatterns:false,colorVisionPalette:false,locale:o.locale||"en"}); }
async function newPage(o={}){
  const [w,h] = SIZES[o.size||"1440x900"];
  const ctx = await browser.newContext({ viewport:{width:w,height:h}, colorScheme: o.sysDark===false?"light":"dark" });
  await ctx.addInitScript(p => { try{ localStorage.setItem("mira.hub.appearance.v1", p);}catch(e){} }, prefs(o));
  const page = await ctx.newPage(); page.__errs = [];
  page.on("pageerror", e => page.__errs.push("pageerror: "+e.message.slice(0,160)));
  page.on("console", m => { if (m.type()==="error") page.__errs.push("console: "+m.text().slice(0,160)); });
  return {ctx,page};
}
async function open(page, tab, o={}){
  const t0=Date.now(); await page.goto(BASE+"#tab="+tab, {waitUntil:"networkidle"}).catch(()=>{});
  if (o.rootPx) await page.evaluate(px => { document.documentElement.style.fontSize = px; }, o.rootPx);
  await page.waitForTimeout(tab==="graph"?3500:1600); return Date.now()-t0;
}
async function shot(page, rel, meta, full=true){
  const f = path.join(OUT, rel); fs.mkdirSync(path.dirname(f), {recursive:true});
  await page.screenshot({path:f, fullPage:full});
  const sh = await page.evaluate(() => document.documentElement.scrollHeight);
  const sw = await page.evaluate(() => document.documentElement.scrollWidth);
  index.push({file:"baseline/"+rel, ...meta, fullPage:full, scrollHeight:sh, scrollWidth:sw, viewport:page.viewportSize(), console_errors:[...page.__errs]});
}
const safe = async (label, fn) => { try { await fn(); } catch(e) { findings.push({step:label, error:String(e.message).split("\n")[0].slice(0,200)}); console.log("FINDING", label, String(e.message).split("\n")[0].slice(0,120)); } };

async function groupDefault(){
  for (const size of Object.keys(SIZES)) { const {ctx,page}=await newPage({size});
    for (const tab of TABS) await safe(`default ${size} ${tab}`, async()=>{ const ms=await open(page,tab); await shot(page,`pages/${size}/${tab}.png`,{group:"pages",page:tab,size,locale:"en",theme:"midnight",textScale:"100%",state:"default",load_ms:ms}); });
    await ctx.close(); }
}
async function groupVi(){
  const {ctx,page}=await newPage({locale:"vi"});
  for (const tab of TABS) await safe(`vi ${tab}`, async()=>{ await open(page,tab); await shot(page,`locale_vi/${tab}.png`,{group:"locale",page:tab,size:"1440x900",locale:"vi",theme:"midnight",textScale:"100%",state:"default"}); });
  await ctx.close();
}
async function groupThemes(){
  for (const theme of THEMES) { const {ctx,page}=await newPage({theme});
    for (const tab of TABS) await safe(`theme ${theme} ${tab}`, async()=>{ await open(page,tab); await shot(page,`themes/${theme}/${tab}.png`,{group:"themes",page:tab,size:"1440x900",locale:"en",theme,textScale:"100%",state:"default"},false); });
    await ctx.close(); }
  const {ctx,page}=await newPage({theme:"system",sysDark:false});
  for (const tab of ["overview","investigation"]) await safe(`system-light ${tab}`, async()=>{ await open(page,tab); await shot(page,`themes/system_light/${tab}.png`,{group:"themes",page:tab,size:"1440x900",locale:"en",theme:"system(light OS)",textScale:"100%",state:"default"},false); });
  await ctx.close();
}
async function groupScale(){
  for (const [size,tabs] of [["1440x900",TABS],["1024x768",["overview","activity","investigation","lab","appearance"]]]) {
    const {ctx,page}=await newPage({size}); 
    for (const tab of tabs) await safe(`scale125 ${size} ${tab}`, async()=>{ await open(page,tab,{rootPx:"20px"}); await shot(page,`textscale_125/${size}/${tab}.png`,{group:"textscale",page:tab,size,locale:"en",theme:"midnight",textScale:"125% (forced root font-size 20px; app clamps prefs at 120%)",state:"default"}); });
    await ctx.close(); }
  const {ctx,page}=await newPage({}); await safe("scale120 pref overview", async()=>{ await page.goto(BASE+"#tab=appearance",{waitUntil:"networkidle"}); await page.waitForTimeout(800);
    await page.evaluate(()=>localStorage.setItem("mira.hub.appearance.v1", JSON.stringify({version:1,theme:"midnight",accent:"default",density:"comfortable",textScale:1.25,sidebarCollapsed:false,reducedMotion:false,chartPatterns:false,colorVisionPalette:false,locale:"en"})));
    await page.reload({waitUntil:"networkidle"}); await page.waitForTimeout(1200);
    const fs_ = await page.evaluate(()=>getComputedStyle(document.documentElement).fontSize); findings.push({step:"textScale pref 1.25 requested", result:"root font-size becomes "+fs_+" (validateAppearancePrefs clamps to max 1.2 = 19px; 125% not reachable through settings)"});
    await shot(page,"textscale_125/pref_1.25_clamped_appearance.png",{group:"textscale",page:"appearance",size:"1440x900",locale:"en",theme:"midnight",textScale:"pref 1.25 -> clamped "+fs_,state:"default"}); });
  await ctx.close();
}
async function groupPresets(){
  const {ctx,page}=await newPage({});
  for (const pr of ["personal","developer","admin","research"]) await safe(`preset ${pr}`, async()=>{ await open(page,"overview"); await page.getByLabel("Workspace preset").selectOption(pr); await page.waitForTimeout(1500);
    const nav = await page.locator("nav[aria-label='Primary navigation'] button").allTextContents(); await shot(page,`presets/overview_${pr}.png`,{group:"presets",page:"overview",size:"1440x900",locale:"en",theme:"midnight",state:"preset="+pr,nav_items:nav.map(s=>s.trim())}); });
  await ctx.close();
}
async function groupStates(){
  // loading: delay every API call
  { const {ctx,page}=await newPage({}); await ctx.route("**/api/**", async r=>{ await new Promise(s=>setTimeout(s,5000)); r.continue(); });
    for (const tab of TABS) await safe(`loading ${tab}`, async()=>{ await page.goto(BASE+"#tab="+tab,{waitUntil:"commit"}); await page.waitForTimeout(700); await shot(page,`states/loading/${tab}.png`,{group:"states",page:tab,size:"1440x900",locale:"en",theme:"midnight",state:"loading (API delayed 5 s)"},false); });
    await ctx.close(); }
  // error: API unreachable
  { const {ctx,page}=await newPage({}); await ctx.route("**/api/**", r=>r.abort());
    for (const tab of TABS) await safe(`error ${tab}`, async()=>{ await page.goto(BASE+"#tab="+tab,{waitUntil:"domcontentloaded"}); await page.waitForTimeout(2200); await shot(page,`states/error_api_down/${tab}.png`,{group:"states",page:tab,size:"1440x900",locale:"en",theme:"midnight",state:"error (all /api aborted)"}); });
    await ctx.close(); }
  // api returns HTTP 500
  { const {ctx,page}=await newPage({}); await ctx.route("**/api/**", r=>r.fulfill({status:500,contentType:"application/json",body:'{"detail":"simulated"}'}));
    for (const tab of ["overview","activity","investigation","trust"]) await safe(`http500 ${tab}`, async()=>{ await page.goto(BASE+"#tab="+tab,{waitUntil:"domcontentloaded"}); await page.waitForTimeout(2200); await shot(page,`states/error_http500/${tab}.png`,{group:"states",page:tab,size:"1440x900",locale:"en",theme:"midnight",state:"error (all /api HTTP 500)"}); });
    await ctx.close(); }
  // empty (no results)
  { const {ctx,page}=await newPage({});
    await safe("empty activity filter", async()=>{ await open(page,"activity"); await page.getByLabel("Filter activity").fill("zzz-no-such-host"); await page.waitForTimeout(800); await shot(page,"states/empty/activity_no_match.png",{group:"states",page:"activity",size:"1440x900",locale:"en",theme:"midnight",state:"empty (filter, no match)"},false); });
    await safe("empty logs search", async()=>{ await open(page,"logs"); await page.getByLabel("Search logs").fill("zzz-no-such"); await page.waitForTimeout(800); await shot(page,"states/empty/logs_no_match.png",{group:"states",page:"logs",size:"1440x900",locale:"en",theme:"midnight",state:"empty (search, no match)"},false); });
    await safe("empty trust search", async()=>{ await open(page,"trust"); await page.getByLabel("Search software catalog").fill("zzz-no-such"); await page.waitForTimeout(800); await shot(page,"states/empty/trust_no_match.png",{group:"states",page:"trust",size:"1440x900",locale:"en",theme:"midnight",state:"empty (search, no match)"},false); });
    await safe("empty graph search", async()=>{ await open(page,"graph"); await page.getByLabel("Search knowledge graph").fill("zzz-no-such"); await page.getByRole("button",{name:"Search",exact:true}).click(); await page.waitForTimeout(2500); await shot(page,"states/empty/graph_no_match.png",{group:"states",page:"graph",size:"1440x900",locale:"en",theme:"midnight",state:"empty (search, no match)"},false); });
    await ctx.close(); }
}
async function groupInteractions(){
  const {ctx,page}=await newPage({});
  const S=(rel,page_,state,full=false)=>shot(page,`interactions/${rel}.png`,{group:"interactions",page:page_,size:"1440x900",locale:"en",theme:"midnight",state},full);
  await safe("palette", async()=>{ await open(page,"overview"); await page.keyboard.press("Control+k"); await page.waitForTimeout(500); await S("command_palette","overview","command palette open"); await page.keyboard.press("Escape"); });
  await safe("overview customize", async()=>{ await open(page,"overview"); await page.getByRole("button",{name:"Customize Layout"}).click(); await page.waitForTimeout(700); await S("overview_customize_layout","overview","customize layout open",true); });
  await safe("overview diagnostics", async()=>{ await open(page,"overview"); await page.getByRole("button",{name:/Technical Diagnostics/}).first().click(); await page.waitForTimeout(900); await S("overview_diagnostics_expanded","overview","diagnostics expanded",true); });
  await safe("overview -> investigation button", async()=>{ await open(page,"overview"); await page.getByRole("button",{name:"Open Investigation"}).click(); await page.waitForTimeout(1500); await S("overview_open_investigation_result","investigation","after 'Open Investigation'",true); });
  await safe("overview -> security inbox", async()=>{ await open(page,"overview"); await page.getByRole("button",{name:/Security Inbox/}).click(); await page.waitForTimeout(1500); await S("overview_security_inbox_result","lab","after 'Security Inbox (n)'",true); });
  await safe("activity row -> investigation", async()=>{ await open(page,"activity"); await page.locator("main table tbody tr").first().click(); await page.waitForTimeout(1800); await S("activity_row_click_result","investigation","after clicking first activity row",true); });
  await safe("investigation select event 1,2", async()=>{ await open(page,"investigation"); const b=page.locator("main button").filter({hasText:"ms"}); await b.nth(1).click(); await page.waitForTimeout(1200); await S("investigation_event_allow","investigation","event selected (2nd)",true); await b.nth(0).click(); await page.waitForTimeout(1200); await S("investigation_event_deny","investigation","event selected (1st, blocked host)",true); });
  await safe("investigation collapse panels", async()=>{ await page.getByRole("button",{name:"Collapse events panel"}).click(); await page.waitForTimeout(500); await S("investigation_events_collapsed","investigation","events panel collapsed"); });
  await safe("trust row", async()=>{ await open(page,"trust"); await page.locator("main table tbody tr").first().click({timeout:3000}); await page.waitForTimeout(1000); await S("trust_row_click","trust","first catalog row clicked",true); });
  await safe("traces select", async()=>{ await open(page,"traces"); await page.locator("main button").filter({hasText:"path="}).first().click(); await page.waitForTimeout(1200); await S("traces_event_selected","traces","trace event selected",true); });
  await safe("logs", async()=>{ await open(page,"logs"); await page.getByLabel("Search logs").fill("DENY"); await page.waitForTimeout(1000); await S("logs_search_deny","logs","search DENY",true); });
  await safe("graph search+click", async()=>{ await open(page,"graph"); await page.getByLabel("Search knowledge graph").fill("demo-cli"); await page.getByRole("button",{name:"Search",exact:true}).click(); await page.waitForTimeout(3000); await S("graph_search_demo_cli","graph","search 'demo-cli'",true); const c=page.locator("main div[class*=cytoscape]").first(); const bb=await c.boundingBox(); if(bb){ await page.mouse.click(bb.x+bb.width/2, bb.y+bb.height/2); await page.waitForTimeout(1200); await S("graph_center_click","graph","canvas centre clicked",true);} });
  await safe("lab retrieval", async()=>{ await open(page,"lab"); await page.getByLabel("Retrieval query").fill("demo-cli vulnerable version"); await page.getByRole("button",{name:"Run Retrieval"}).click(); await page.waitForTimeout(4500); await S("lab_retrieval_result","lab","retrieval run",true); });
  await safe("lab trust+synthetic", async()=>{ await page.getByRole("button",{name:"Compute Trust"}).click(); await page.waitForTimeout(2500); await S("lab_compute_trust","lab","compute trust",true); await page.getByRole("button",{name:"Evaluate Synthetic"}).click(); await page.waitForTimeout(2500); await S("lab_evaluate_synthetic","lab","evaluate synthetic",true); });
  await safe("lab acknowledge", async()=>{ const b=page.getByRole("button",{name:"Acknowledge"}).first(); await b.click(); await page.waitForTimeout(1200); await S("lab_acknowledge_clicked","lab","Acknowledge clicked on first inbox item (real call)",true); });
  await safe("admin token gate", async()=>{ await open(page,"admin"); await S("admin_default_token_gate","admin","default (no admin token)",true); await page.getByLabel("Admin token").fill("invalid-token-for-baseline"); await page.waitForTimeout(1800); await S("admin_invalid_token","admin","invalid token typed",true); });
  await safe("platform filters", async()=>{ await open(page,"platform"); await page.getByRole("button",{name:"mcp",exact:true}).click(); await page.waitForTimeout(800); await S("platform_filter_mcp","platform","event feed filter=mcp",true); });
  await safe("platform profile select", async()=>{ const sel=page.getByLabel("Runtime profile"); const opts=await sel.locator("option").allTextContents(); findings.push({step:"platform runtime profile options", options:opts}); });
  await safe("appearance accent+density", async()=>{ await open(page,"appearance"); await page.getByRole("button",{name:"Blue",exact:true}).click(); await page.waitForTimeout(600); await S("appearance_accent_blue","appearance","accent=blue",true); });
  await ctx.close();
  { const {ctx:c2,page:p2}=await newPage({collapsed:true}); await safe("collapsed sidebar", async()=>{ await open(p2,"overview"); await shot(p2,"interactions/sidebar_collapsed.png",{group:"interactions",page:"overview",size:"1440x900",locale:"en",theme:"midnight",state:"sidebar collapsed (pref)"},false); }); await c2.close(); }
  { const {ctx:c3,page:p3}=await newPage({size:"390x844"}); await safe("mobile nav", async()=>{ await open(p3,"overview"); await p3.getByLabel("Toggle navigation menu").click(); await p3.waitForTimeout(600); await shot(p3,"interactions/mobile_nav_open_390.png",{group:"interactions",page:"overview",size:"390x844",locale:"en",theme:"midnight",state:"mobile nav open"},false); }); await c3.close(); }
}
browser = await chromium.launch();
async function groupFix(){ const {ctx,page}=await newPage({});
  const S=(rel,page_,state,full=false)=>shot(page,`interactions/${rel}.png`,{group:"interactions",page:page_,size:"1440x900",locale:"en",theme:"midnight",state},full);
  await safe("overview diagnostics", async()=>{ await open(page,"overview"); await page.getByRole("button",{name:/Technical Diagnostics/}).first().click(); await page.waitForTimeout(900); await S("overview_diagnostics_expanded","overview","diagnostics expanded",true); });
  await safe("graph search+click", async()=>{ await open(page,"graph"); await page.getByLabel("Search knowledge graph").fill("demo-cli"); await page.getByRole("button",{name:"Search",exact:true}).click(); await page.waitForTimeout(3000); await S("graph_search_demo_cli","graph","search demo-cli",true); const c=page.locator("main div[class*=cytoscape]").first(); const bb=await c.boundingBox(); if(bb){ await page.mouse.click(bb.x+bb.width/2, bb.y+bb.height/2); await page.waitForTimeout(1200); await S("graph_center_click","graph","canvas centre clicked",true);} });
  await ctx.close(); }
async function groupFix2(){ const {ctx,page}=await newPage({});
  const S=(rel,page_,state,full=false)=>shot(page,`interactions/${rel}.png`,{group:"interactions",page:page_,size:"1440x900",locale:"en",theme:"midnight",state},full);
  await safe("graph python", async()=>{ await open(page,"graph"); await page.getByLabel("Search knowledge graph").fill("python"); await page.getByRole("button",{name:"Search",exact:true}).click(); await page.waitForTimeout(3500); await S("graph_search_python","graph","search python (populated graph)",true);
    const c=page.locator("main div[class*=cytoscape]").first(); const bb=await c.boundingBox({timeout:5000}); if(bb){ await page.mouse.click(bb.x+bb.width/2, bb.y+bb.height/2); await page.waitForTimeout(1500); await S("graph_center_click","graph","canvas centre clicked",true);} });
  await ctx.close();
  // text scale via real preference (no init script so the stored pref survives reload)
  const c2=await browser.newContext({viewport:{width:1440,height:900}}); const p2=await c2.newPage(); p2.__errs=[];
  await safe("scale pref real", async()=>{ await p2.goto(BASE+"#tab=appearance",{waitUntil:"networkidle"}); for (const sc of [1.1,1.2,1.25]) { await p2.evaluate(v=>localStorage.setItem("mira.hub.appearance.v1", JSON.stringify({version:1,theme:"midnight",accent:"default",density:"comfortable",textScale:v,sidebarCollapsed:false,reducedMotion:false,chartPatterns:false,colorVisionPalette:false,locale:"en"})), sc); await p2.reload({waitUntil:"networkidle"}); await p2.waitForTimeout(1200);
      const fs_=await p2.evaluate(()=>getComputedStyle(document.documentElement).fontSize); findings.push({step:"textScale pref "+sc, result:"root font-size = "+fs_+(sc>1.2?" (clamped: validateAppearancePrefs max 1.2)":"")});
      await shot(p2,`textscale_125/pref_${sc}_overview.png`,{group:"textscale",page:"appearance",size:"1440x900",locale:"en",theme:"midnight",textScale:"pref "+sc+" -> root "+fs_,state:"default"},false); } });
  await c2.close(); }
const G = {fix2:groupFix2, fix:groupFix, default:groupDefault, vi:groupVi, themes:groupThemes, scale:groupScale, presets:groupPresets, states:groupStates, interactions:groupInteractions};
for (const [k,fn] of Object.entries(G)) { if (only!=="all" && only!==k) continue; console.log("== group",k); await fn(); }
await browser.close();
const prev = fs.existsSync(path.join(OUT,"..","index_partial.json")) ? JSON.parse(fs.readFileSync(path.join(OUT,"..","index_partial.json"),"utf8")) : {screenshots:[],findings:[]};
const merged = { generated_at:new Date().toISOString(), base_url:BASE, backend:"Docker lab (mira-proxy/dashboard/llm/embedding/target) serving worktree build; real telemetry incl. fresh qualify_live traffic", screenshots:[...prev.screenshots.filter(s=>!index.find(i=>i.file===s.file)),...index], findings:[...prev.findings,...findings] };
fs.writeFileSync(path.join(OUT,"..","index_partial.json"), JSON.stringify(merged,null,1));
console.log("screenshots this run:",index.length,"total:",merged.screenshots.length,"findings:",findings.length);
