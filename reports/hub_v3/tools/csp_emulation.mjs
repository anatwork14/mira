// Emulates the Tauri webview contract: bundled dist served with the EXACT CSP from tauri.conf.json, window.__TAURI_INTERNALS__ stub.
import http from "node:http"; import fs from "node:fs"; import path from "node:path";
import { chromium } from "../../../frontend/node_modules/playwright/index.mjs";
import { fileURLToPath } from "node:url";
const HERE=path.dirname(fileURLToPath(import.meta.url));
const DIST=path.resolve(HERE,"../../../mira/dashboard/static/dist"); const OUT=path.resolve(HERE,"../native_csp")+"/";
const CSP="default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self' ipc: http://ipc.localhost; frame-ancestors 'none';";
const MIME={".html":"text/html",".js":"text/javascript",".css":"text/css"};
const srv=http.createServer((q,r)=>{ let f=path.join(DIST,q.url.split("?")[0]==="/"?"index.html":q.url.split("?")[0]); if(!fs.existsSync(f)) f=path.join(DIST,"index.html");
  r.writeHead(200,{"Content-Type":MIME[path.extname(f)]||"application/octet-stream","Content-Security-Policy":CSP}); fs.createReadStream(f).pipe(r); }).listen(5190);
const b=await chromium.launch(); const ctx=await b.newContext({viewport:{width:1360,height:880}});
await ctx.addInitScript(()=>{ window.__TAURI_INTERNALS__={ invoke: async (cmd,args)=>{ if(cmd==="mira_desktop_info") return {product:"stub",core_url:"http://127.0.0.1:8088"}; throw new Error("stub: IPC daemon not available ("+cmd+")"); } }; });
const p=await ctx.newPage(); const viol=[], failed=[], hits=[];
p.on("console",m=>{ const t=m.text(); if(/Content Security Policy|Refused to connect/i.test(t)) viol.push(t.slice(0,230)); });
p.on("requestfailed",r=>failed.push(r.url().replace(/\?.*/,"")+" :: "+(r.failure()?.errorText||"")));
p.on("request",r=>{ if(r.url().startsWith("http://127.0.0.1:8088/api")) hits.push(r.url()); });
for (const tab of ["overview","activity","investigation"]) { await p.goto("http://localhost:5190/#tab="+tab); await p.waitForTimeout(2500); await p.screenshot({path:OUT+`csp_emulation_${tab}.png`}); }
console.log("page origin:", new URL(p.url()).origin, "| CSP violations:", viol.length); console.log([...new Set(viol)].slice(0,3).join("\n"));
console.log("requests that reached the network layer to core:", hits.length, "| failed:", failed.length); console.log([...new Set(failed)].slice(0,4).join("\n"));
console.log("visible error banner text:", (await p.locator("main").innerText()).replace(/\s+/g," ").slice(0,160));
await b.close(); srv.close();
