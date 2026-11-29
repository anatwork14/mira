// Extension baseline: loads the REAL built extension (extension/dist) into headless Chromium (channel "chromium", new headless) and
// screenshots popup.html / options.html under real chrome.* APIs. Native Messaging host is NOT installed => honest "Disconnected" state.
import { chromium } from "../../../frontend/node_modules/playwright/index.mjs";
import fs from "node:fs"; import path from "node:path"; import os from "node:os"; import { fileURLToPath } from "node:url";
const HERE=path.dirname(fileURLToPath(import.meta.url)); const OUT=path.resolve(HERE,"../baseline/extension"); const EXT=path.resolve(HERE,"../../../extension");
fs.mkdirSync(OUT,{recursive:true}); const prof=fs.mkdtempSync(path.join(os.tmpdir(),"mira-ext-"));
const out={generated_at:new Date().toISOString(),shots:[],notes:[]};
let ctx;
try {
  ctx = await chromium.launchPersistentContext(prof,{channel:"chromium",headless:true,args:[`--disable-extensions-except=${EXT}`,`--load-extension=${EXT}`],viewport:{width:1280,height:800}});
  let sw = ctx.serviceWorkers()[0] || await ctx.waitForEvent("serviceworker",{timeout:15000});
  const id = new URL(sw.url()).host; out.notes.push("extension id (ephemeral): "+id); out.notes.push("service worker started: "+sw.url().split("/").slice(3).join("/"));
  const shot = async (name,url,vp,meta,fn)=>{ const p=await ctx.newPage(); await p.setViewportSize(vp); await p.goto(url); await p.waitForTimeout(1500); if(fn) await fn(p); const f=path.join(OUT,name); await p.screenshot({path:f,fullPage:true}); out.shots.push({file:"baseline/extension/"+name,url:url.replace(id,"<ext-id>"),viewport:vp,...meta,bodyText:(await p.evaluate(()=>document.body.innerText)).slice(0,400)}); await p.close(); };
  await shot("popup_real_extension.png",`chrome-extension://${id}/popup.html`,{width:380,height:420},{state:"popup under real chrome APIs, no native host (active tab = about:blank/new tab)"});
  const web = await ctx.newPage(); await web.goto("http://127.0.0.1:8088/",{waitUntil:"domcontentloaded"}); // gives the popup a real http origin tab to assess
  await shot("popup_with_http_origin_tab.png",`chrome-extension://${id}/popup.html`,{width:380,height:420},{state:"popup opened as a tab while an http://127.0.0.1:8088 tab exists (popup queries active tab = itself)"});
  await shot("options_real_extension.png",`chrome-extension://${id}/options.html`,{width:1280,height:800},{state:"options page default"});
  await shot("options_1024.png",`chrome-extension://${id}/options.html`,{width:1024,height:768},{state:"options page 1024x768"});
  await shot("options_select_open_profile_change.png",`chrome-extension://${id}/options.html`,{width:1280,height:800},{state:"after choosing 'Browser Guard' in the select"},async p=>{ await p.selectOption("#profile","browser_guard"); await p.waitForTimeout(500); const st=await p.evaluate(()=>({persisted: !!document.querySelector("script"), value: document.querySelector("#profile").value})); out.notes.push("options page has <script>: "+st.persisted+" (select value after change: "+st.value+")"); });
  await shot("popup_narrow_320.png",`chrome-extension://${id}/popup.html`,{width:320,height:500},{state:"popup at 320px"});
  await web.close();
} catch(e){ out.notes.push("ERROR: "+String(e.message).split("\n")[0]); console.log("ERR",String(e.message).split("\n")[0]); }
finally { if(ctx) await ctx.close(); fs.rmSync(prof,{recursive:true,force:true}); }
fs.writeFileSync(path.resolve(HERE,"../extension_index.json"),JSON.stringify(out,null,1)); console.log(out.shots.length,"shots;",out.notes.join(" | "));
