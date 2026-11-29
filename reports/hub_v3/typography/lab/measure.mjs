// UI04 typography lab: renders index.html for each font variant x scale x theme, records measurements. Fonts are local (lab/fonts), no network.
import http from "node:http"; import fs from "node:fs"; import path from "node:path"; import { fileURLToPath } from "node:url";
import { chromium } from "../../../../frontend/node_modules/playwright/index.mjs";
const HERE=path.dirname(fileURLToPath(import.meta.url)); const OUT=path.resolve(HERE,".."); const SC=path.join(OUT,"screens"); fs.mkdirSync(SC,{recursive:true});
const MIME={".html":"text/html; charset=utf-8",".css":"text/css",".woff2":"font/woff2",".js":"text/javascript"};
const srv=http.createServer((q,r)=>{const f=path.join(HERE,decodeURIComponent(q.url.split("?")[0]).replace(/^\//,"")||"index.html");
  if(!fs.existsSync(f)||fs.statSync(f).isDirectory()){r.writeHead(404);return r.end()} r.writeHead(200,{"Content-Type":MIME[path.extname(f)]||"application/octet-stream"});fs.createReadStream(f).pipe(r)}).listen(5191);
const BASE="http://127.0.0.1:5191/index.html"; const NAME={a:"Be Vietnam Pro",b:"Inter",c:"System stack"};
const out={generated_at:new Date().toISOString(),browser:null,environment:"headless Chromium on macOS; system stack resolves to the platform UI font (see platform_fonts)",variants:{},screens:[]};
const b=await chromium.launch(); out.browser=b.version();
async function load(page,url){await page.goto(url,{waitUntil:"networkidle"});await page.waitForFunction(()=>document.documentElement.dataset.ready==="1");await page.waitForTimeout(250)}
// ---- screenshots
for (const [t,scales] of [["dark",[1,1.1,1.25]],["light",[1,1.25]]]) for (const v of ["a","b","c"]) for (const scale of scales) {
  const ctx=await b.newContext({viewport:{width:1440,height:900}}); const p=await ctx.newPage(); await load(p,`${BASE}?v=${v}&scale=${scale}&t=${t}`);
  const f=`${v}_${NAME[v].replace(/ /g,"")}_${Math.round(scale*100)}_${t}.png`; await p.screenshot({path:path.join(SC,f),fullPage:true}); out.screens.push({file:"screens/"+f,variant:v,scale,theme:t,viewport:"1440x900 fullPage"}); await ctx.close(); }
for (const v of ["a","b","c"]) { const ctx=await b.newContext({viewport:{width:1024,height:768}}); const p=await ctx.newPage(); await load(p,`${BASE}?v=${v}&scale=1.25&t=dark`);
  const f=`${v}_${NAME[v].replace(/ /g,"")}_125_dark_1024w.png`; await p.screenshot({path:path.join(SC,f),fullPage:true}); out.screens.push({file:"screens/"+f,variant:v,scale:1.25,theme:"dark",viewport:"1024x768 fullPage"}); await ctx.close(); }
for (const [t,scale] of [["dark",1],["light",1],["dark",1.25]]) { const ctx=await b.newContext({viewport:{width:1900,height:1000}}); const p=await ctx.newPage(); await load(p,`${BASE}?cols=3&scale=${scale}&t=${t}`);
  const f=`compare_A-B-C_${Math.round(scale*100)}_${t}.png`; await p.screenshot({path:path.join(SC,f),fullPage:true}); out.screens.push({file:"screens/"+f,variant:"a|b|c",scale,theme:t,viewport:"1900 wide, three columns, identical strings"}); await ctx.close(); }
// ---- measurements per variant (100%, dark)
for (const v of ["a","b","c"]) {
  const ctx=await b.newContext({viewport:{width:1440,height:900}}); const p=await ctx.newPage(); const reqs=[]; p.on("response",async r=>{const u=r.url(); if(u.endsWith(".woff2")) reqs.push({file:u.split("/").pop(),bytes:(await r.body().catch(()=>Buffer.alloc(0))).length})});
  const t0=Date.now(); await load(p,`${BASE}?v=${v}&scale=1&t=dark`); const loadMs=Date.now()-t0;
  const cdp=await ctx.newCDPSession(p); await cdp.send("DOM.enable"); await cdp.send("CSS.enable"); const doc=await cdp.send("DOM.getDocument",{depth:-1});
  const plat={}; for (const [k,sel] of [["display",".display"],["body",".body"],["table_cell",".code"],["table_text","td"],["stress","#stress-"+v],["bold","strong"]]) { try{const {nodeId}=await cdp.send("DOM.querySelector",{nodeId:doc.root.nodeId,selector:`section[data-v=${v}] ${sel}`.replace("section[data-v="+v+"] #","#")}); const r=await cdp.send("CSS.getPlatformFontsForNode",{nodeId}); plat[k]=r.fonts.map(f=>`${f.familyName} (${f.isCustomFont?"bundled":"system"}) glyphs=${f.glyphCount}`)}catch(e){plat[k]="n/a"} }
  const m=await p.evaluate((v)=>{
    const FAMS={a:'"BVP",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif',b:'"INT",-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif',c:'-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,"Helvetica Neue",Arial,"Noto Sans",sans-serif'};
    const cv=document.createElement("canvas").getContext("2d"); const meas=(w,ch,size=100)=>{cv.font=`${w} ${size}px ${FAMS[v]}`;return cv.measureText(ch)};
    const g=(ch,w=400)=>{const t=meas(w,ch);return {asc:t.actualBoundingBoxAscent,desc:t.actualBoundingBoxDescent}};
    const capH=g("H").asc, xH=g("x").asc;
    const tall=["Ế","Ậ","Ỗ","Ổ","Ẫ","Ặ","Ữ","Ở","Ỡ","Ẳ","Ầ","Ẩ","Ỷ"], low=["ợ","ự","ị","ỵ","ặ","ậ","g","y","p","j","Q"];
    const inkAsc=Math.max(...tall.map(c=>g(c).asc)), inkDesc=Math.max(...low.map(c=>g(c).desc));
    const fa=meas(400,"H").fontBoundingBoxAscent, fd=meas(400,"H").fontBoundingBoxDescent;
    const tokens={display:[32,1.2,600],"page-title":[24,1.3,600],"section-title":[18,1.35,600],subsection:[16,1.4,600],body:[15,1.55,400],"body-small":[14,1.5,400],label:[13,1.4,500],caption:[12,1.4,400],metric:[28,1.1,600]};
    const clip={}; for (const [k,[s,lh,w]] of Object.entries(tokens)) { const A=meas(w,"H",s).fontBoundingBoxAscent, D=meas(w,"H",s).fontBoundingBoxDescent; const L=s*lh; const half=(L-(A+D))/2; const ia=Math.max(...tall.map(c=>meas(w,c,s).actualBoundingBoxAscent)), id=Math.max(...low.map(c=>meas(w,c,s).actualBoundingBoxDescent));
      clip[k]={fontPx:s,lineHeight:lh,ink_top_gap_px:+(half+(A-ia)).toFixed(2),ink_bottom_gap_px:+(half+(D-id)).toFixed(2),clips_if_single_line_overflow_hidden:(half+(A-ia))<0||(half+(D-id))<0}; }
    const W=(s,w,txt)=>{cv.font=`${w} ${s}px ${FAMS[v]}`;return +cv.measureText(txt).width.toFixed(1)};
    const vi="MIRA chỉ kiểm tra lưu lượng proxy HTTP/HTTPS tường minh. Lưu lượng bị chặn phản ánh thực thi chính sách.", en="MIRA inspects explicit HTTP/HTTPS proxy traffic only. Blocked traffic reflects policy enforcement.";
    const sec=document.querySelector(`section[data-v=${v}]`); const tbl=sec.querySelector("table"); const rows=[...tbl.querySelectorAll("tbody tr")]; const body=sec.querySelector(".body");
    const tn=(txt,fv)=>{const s=document.createElement("span");s.style.cssText=`position:absolute;visibility:hidden;font-size:28px;font-variant-numeric:${fv};font-weight:600;font-family:${getComputedStyle(sec).fontFamily}`;s.textContent=txt;document.body.appendChild(s);const w=s.getBoundingClientRect().width;s.remove();return +w.toFixed(2)};
    return {cap_height_em:+(capH/100).toFixed(3),x_height_em:+(xH/100).toFixed(3),x_to_cap:+(xH/capH).toFixed(3),tallest_tone_stack_ink_em:+(inkAsc/100).toFixed(3),deepest_descender_ink_em:+(inkDesc/100).toFixed(3),
      font_ascent_em:+(fa/100).toFixed(3),font_descent_em:+(fd/100).toFixed(3),min_line_height_no_clip_for_tone_marks:+((inkAsc+inkDesc)/100).toFixed(3),
      token_clipping:clip,
      width_px_15px_400:{vi_sentence:W(15,400,vi),en_sentence:W(15,400,en)},width_px_13px_500_label:W(13,500,"Phiên bản tri thức · Độ phủ bằng chứng"),
      tabular_figures:{width_1111_tnum:tn("1111","tabular-nums"),width_0000_tnum:tn("0000","tabular-nums"),width_1111_default:tn("1111","normal"),width_0000_default:tn("0000","normal"),tnum_changes_width:tn("1111","tabular-nums")!==tn("1111","normal")||tn("0000","tabular-nums")!==tn("0000","normal")},
      table:{width_px:Math.round(tbl.getBoundingClientRect().width),row_height_px:+(rows[0].getBoundingClientRect().height).toFixed(1),rows:rows.length},
      body_paragraph_lines_at_100pct:Math.round(body.getBoundingClientRect().height/parseFloat(getComputedStyle(body).lineHeight)),page_scroll_height_px:document.documentElement.scrollHeight,horizontal_overflow:document.documentElement.scrollWidth>document.documentElement.clientWidth};
  },v);
  const used=[...new Map(reqs.map(r=>[r.file,r])).values()]; out.variants[v]={name:NAME[v],fonts_ready_ms_incl_page_load:loadMs,woff2_loaded:used,woff2_total_bytes:used.reduce((a,r)=>a+r.bytes,0),platform_fonts:plat,...m}; await ctx.close(); }
// ---- scale behaviour: line counts / table widths / overflow at 100/110/125 (1440 and 1024 wide), dark
out.scale_behaviour=[]; for (const v of ["a","b","c"]) for (const [w,h] of [[1440,900],[1024,768]]) for (const scale of [1,1.1,1.25]) { const ctx=await b.newContext({viewport:{width:w,height:h}}); const p=await ctx.newPage(); await load(p,`${BASE}?v=${v}&scale=${scale}&t=dark`);
  out.scale_behaviour.push({variant:v,viewport:w,scale,...(await p.evaluate(()=>({root_px:parseFloat(getComputedStyle(document.documentElement).fontSize),page_height:document.documentElement.scrollHeight,horizontal_overflow:document.documentElement.scrollWidth>document.documentElement.clientWidth,table_width:Math.round(document.querySelector("table").getBoundingClientRect().width),table_row_height:+document.querySelector("tbody tr").getBoundingClientRect().height.toFixed(1),stress_line_height_px:+document.querySelector(".stress").getBoundingClientRect().height.toFixed(1)})))}); await ctx.close(); }
fs.writeFileSync(path.join(OUT,"measurements.json"),JSON.stringify(out,null,1)); await b.close(); srv.close(); console.log("screens",out.screens.length,"variants",Object.keys(out.variants).join(","));
