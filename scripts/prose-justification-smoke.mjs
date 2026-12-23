import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';
import {chromium,webkit} from 'playwright';
import {isolate} from './design-browser-suites.mjs';
import {editionSample} from './editions.mjs';
const base=process.env.RT_BASE_URL||'http://127.0.0.1:8000';
const routes=JSON.parse(fs.readFileSync('seo-manifest.json','utf8'));
const clusters=JSON.parse(fs.readFileSync('seo-cluster-manifest.json','utf8'));
const clinical=JSON.parse(fs.readFileSync('resumenes.json','utf8'));
// Preguntas clínicas: páginas de texto, como las institucionales.
const questions=fs.existsSync('preguntas-clinicas.json')?JSON.parse(fs.readFileSync('preguntas-clinicas.json','utf8')).preguntas.map(q=>'/preguntas/'+q.slug+'/'):[];
const paths=['/','/archivo/','/mapa/',...questions,...editionSample(clinical).map(e=>e.route),'/medicina-critica/','/medicina-interna/',...Object.values(clusters).map(c=>c.path),'/medicina-interna/hematologia-oncologia/',routes['168'].path,'/resumen.html?id=168','/resumen.html?id=168&v=corto','/resumen/168.html','/metodologia/','/correcciones/','/equipo-editorial/','/privacidad.html','/privacidad/','/terminos/','/404.html','/cuenta.html','/biblioteca.html','/registro.html','/login.html','/recuperar.html'];
// Metadata lines, labels and status messages keep start alignment; every other paragraph is prose.
// Prose outside plain paragraphs (lead paragraphs, the three funding lines of the study sheet, method notes, errata, the map sentence on the home page)
// is justified with whole words by its own rule (editor decision, Dec 2026). Up to 480 px all prose is start-aligned (editor decision, 21 Dec 2026).
const BLOCKS='.ev-intro,.ev-fin span,.ev-method,.ev-community,.ev-errata li,.ev-band .ev-count';
// A probe per block keeps this contract covered on every page, whatever the data shows (a card without a funding sheet, a summary without errata).
const PROBES=['<p class="ev-intro">x</p>','<dl class="ev-study-facts"><div><dt>x</dt><dd class="ev-fin"><span><b>x</b>x</span></dd></div></dl>','<div class="ev-method"><span>x</span></div>','<div class="ev-community">x</div>','<section class="ev-errata"><ul><li>x</li></ul></section>','<section class="ev-band"><p class="ev-count">x</p></section>'];
const excluded=':where(.ev-meta,.ev-count,.ev-intro,.ev-eyebrow,.ev-kicker,.ev-trust,.ev-state,.ev-estado,.ev-strength,.ev-hint,.ev-field-error,.ev-pill,.ev-editorial-dates,.ev-turnstile-status,.ev-safe,.ev-card-meta,.ev-card-topics,.ev-byline,.ev-keyfinding-label,.ev-search-status,.ev-footer-claim,.ev-footer-title,.ev-dialog-label,.ev-dialog-note,.ev-rail-title,.ev-original,.ev-status,.ev-doc-date,.ev-empty-title,.ev-tools-hint)';
// Institutional pages (.ev-doc-text) use a wider column and, like summary pages (body.ev-reader), never split words with a hyphen (editor request, Oct 2026).
const TEXT_PAGES=new Set(['/metodologia/','/correcciones/','/equipo-editorial/','/privacidad.html','/privacidad/','/terminos/',...questions]);
const results=[];
const accountSource=fs.readFileSync('scripts/account-safe-smoke.mjs','utf8'),mockStart=accountSource.indexOf('const mock='),mockEnd=accountSource.indexOf('const map=');assert(mockStart>=0&&mockEnd>mockStart);
const accountMock=vm.runInNewContext(accountSource.slice(mockStart,mockEnd).replace('const mock=','globalThis.mock=')+';mock');
for(const engine of [chromium,webkit]){
 const browser=await engine.launch();
 try{for(const width of [390,1440])for(const theme of ['claro','oscuro']){
  const context=await browser.newContext({viewport:{width,height:width===390?844:900}});await isolate(context,base);await context.addInitScript(t=>localStorage.setItem('rt-tema',t),theme);const page=await context.newPage();
  // Redirect aliases use their canonical production URL. Serve their resources
  // from the exact local checkout, so this regression cannot contact production.
  await context.route('https://resumenestrials.com/**',async route=>{const u=new URL(route.request().url()),response=await route.fetch({url:base+u.pathname+u.search});return route.fulfill({response})});
  for(const path of paths){
   console.log('Prose check',engine.name(),width,theme,path);
   const mockRoute=route=>route.fulfill({contentType:'application/javascript',body:accountMock});if(path==='/cuenta.html')await context.route('https://esm.sh/**',mockRoute);
   const response=await page.goto(base+path,{waitUntil:'domcontentloaded'});assert.equal(response.status(),200,path);
   if(path==='/cuenta.html')await page.waitForFunction(()=>document.querySelector('#nombre')?.value==='Prueba');
   if(path==='/medicina-interna/hematologia-oncologia/')await page.waitForURL(u=>u.pathname==='/medicina-interna/');
   if(path==='/privacidad.html')await page.waitForURL(u=>u.pathname==='/privacidad/');
   if(path.startsWith('/resumen.html'))await page.waitForFunction(()=>document.querySelector('article p'));
   if(await page.locator('[data-ev-ids]').count()){
    await page.waitForFunction(()=>document.querySelector('#ev-count')?.dataset.ready);
    for(const dense of [false,true]){
     const view=page.locator('#ev-view');if((await view.getAttribute('aria-pressed')==='true')!==dense)await view.click();
     // Tarjeta (decisión del editor, 22-dic-2026): abre con el área y, en cada fila, los títulos quedan a la misma altura. Compacta: abre con el título.
     const offset=await page.locator('#ev-list>.ev-card:visible').first().evaluate((card,dense)=>{const s=getComputedStyle(card);return card.querySelector(dense?'h2':'.ev-area').getBoundingClientRect().top-card.getBoundingClientRect().top-parseFloat(s.paddingTop)-parseFloat(s.borderTopWidth)},dense);
     assert(offset>-1&&offset<(dense?1:4),`${path} first line offset ${offset}; dense=${dense}`);
     if(!dense)assert(await page.locator('#ev-list>.ev-card:visible').evaluateAll(ns=>{const rows={};for(const n of ns.slice(0,6))(rows[Math.round(n.getBoundingClientRect().top)]??=[]).push(n.querySelector('h2').getBoundingClientRect().top);return Object.values(rows).every(t=>Math.max(...t)-Math.min(...t)<1)}),path+' titles of a row are aligned');
     if(!dense)assert(await page.locator('#ev-list>.ev-card:visible').evaluateAll(ns=>{const rows={};for(const n of ns)(rows[Math.round(n.getBoundingClientRect().top)]??=[]).push(n.querySelector('.ev-card-foot').getBoundingClientRect().top);return Object.values(rows).every(t=>Math.max(...t)-Math.min(...t)<1)}),path+' buttons of a row are aligned, with or without a graph');
    }
    await page.locator('#ev-view').click();
   }
   const m=await page.evaluate(({excluded,blocks,probes})=>{
    const visible=n=>n.getClientRects().length&&n.textContent.trim();
    const small=[...new Set([...document.querySelectorAll('body *')].filter(n=>n.getClientRects().length&&!n.closest('.ev-sr,svg,iframe')&&[...n.childNodes].some(c=>c.nodeType===3&&c.textContent.trim())).filter(n=>{const f=parseFloat(getComputedStyle(n).fontSize);return f>0&&f<13&&!['SUP','SUB'].includes(n.tagName)}).map(n=>n.tagName+'.'+n.className+' '+getComputedStyle(n).fontSize))];
    const prose=[...document.querySelectorAll(`p:not(${excluded}),:where(.ev-prose,.ev-body,article.articulo) li`)].filter(visible);
    const controls=[...document.querySelectorAll('a,h1,h2,h3,.ev-meta,.ev-tag,.ev-chip,button,input,select,textarea,label,th,td,summary,nav,.ev-rail')].filter(visible);
    const probe=document.createElement('div');probe.innerHTML=probes.join('');document.body.append(probe);
    const style=n=>{const s=getComputedStyle(n);return {text:n.textContent.slice(0,60),align:s.textAlign,last:s.textAlignLast,hyphens:s.hyphens,breaks:n.querySelectorAll('.ev-prose-break').length,probe:probe.contains(n)}};
    const blockList=[...document.querySelectorAll(blocks)].filter(n=>probe.contains(n)||visible(n)).map(style);probe.remove();
    return {small,lang:document.documentElement.lang,prose:prose.map(n=>{const s=getComputedStyle(n);return {text:n.textContent.slice(0,80),align:s.textAlign,last:s.textAlignLast,hyphens:s.hyphens,doc:!!n.closest('.ev-doc-text,body.ev-reader,.ev-topic-intro'),breaks:n.querySelectorAll('.ev-prose-break').length}}),controls:controls.filter(n=>getComputedStyle(n).textAlign==='justify').map(n=>n.outerHTML.slice(0,140)),topTags:[...document.querySelectorAll('.ev-list>.ev-card')].filter(n=>!n.firstElementChild.matches('.ev-card-tags')||n.querySelectorAll('.ev-card-tags').length!==1).length,blocks:blockList,activeBreaks:[...document.querySelectorAll('.ev-prose-break')].filter(n=>getComputedStyle(n,'::after').content!=='none').length};
   },{excluded,blocks:BLOCKS,probes:PROBES});
   assert.equal(m.lang,'es-MX',path);assert.deepEqual(m.small,[],path+' minimum text size is 13 px');const prose=width<=480?'start':'justify';assert.ok(m.prose.length,path+' missing prose coverage');if(TEXT_PAGES.has(path))assert.ok(m.prose.some(p=>p.doc),path+' must use the institutional text layout');for(const p of m.prose){assert.equal(p.align,prose,path+JSON.stringify(p));assert.equal(p.hyphens,p.doc||width<=480?'manual':'auto',path+JSON.stringify(p));if(p.doc)assert.equal(p.breaks,0,'Institutional and summary text must keep whole words '+path+JSON.stringify(p));assert.equal(p.last,'start',path+JSON.stringify(p))}assert.deepEqual(m.controls,[],path);assert.equal(m.topTags,0,path);
   // Phones: start-aligned with whole words, no syllable break stays active (editor decision, 21 Dec 2026).
   if(width<=480)assert.equal(m.activeBreaks,0,path+' keeps whole words on phones');
   assert.equal(m.blocks.filter(b=>b.probe).length,PROBES.length,path+' block probes');
   for(const b of m.blocks){assert.equal(b.align,prose,path+JSON.stringify(b));assert.equal(b.last,'start',path+JSON.stringify(b));assert.equal(b.hyphens,'manual',path+JSON.stringify(b));assert.equal(b.breaks,0,'Justified blocks keep whole words '+path+JSON.stringify(b))}
   if(path==='/')assert.ok(m.blocks.some(b=>!b.probe),'/ must show its lead paragraphs');
   results.push({path,width,theme,engine:engine.name(),paragraphs:m.prose.length,status:'OK'});
   if(await page.locator('[data-ev-reader]').count()){
    await page.waitForFunction(()=>document.querySelector('[data-ev-font]')?.onclick);
    const readerId=await page.locator('[data-ev-reader]').getAttribute('data-ev-reader'),record=clinical.find(r=>String(r.id)===readerId),brief=await page.locator('[data-ev-reader]').getAttribute('data-ev-brief')==='true';
    const expected=await page.evaluate(html=>new DOMParser().parseFromString(html,'text/html').body.textContent,record[brief?'corto':'cuerpo']);
    assert.equal((await page.locator('article').textContent()).replace(/\s+/g,' ').trim(),expected.replace(/\s+/g,' ').trim(),'Visual breaks changed clinical text');
    // On phones the summary starts folded: open it as a reader would before copying and measuring it.
    const unfold=async w=>{if(w>480||brief)return;const all=page.locator('.ev-fold-all');if(/Abrir/.test(await all.textContent()))await all.click();assert.equal(await page.locator('article>p:visible').count(),await page.locator('article>p').count())};await unfold(width);
    const selection=await page.evaluate(()=>{const range=document.createRange();range.selectNodeContents(document.querySelector('article'));const selection=getSelection();selection.removeAllRanges();selection.addRange(range);const text=selection.toString();selection.removeAllRanges();return text;});
    assert.equal(selection.replace(/\s+/g,' ').trim(),expected.replace(/\s+/g,' ').trim(),'Visual breaks changed copied text');

    for(const readingWidth of [360,390,768,1440]){
     await page.setViewportSize({width:readingWidth,height:readingWidth<720?844:900});await unfold(readingWidth);
     const sizes=new Set(),steps=readingWidth<=480?[16,18,20]:[18,20,22];
     for(let step=0;step<3;step++){
      for(const focus of [false,true]){
       const button=page.locator('[data-ev-focus]');if((await button.getAttribute('aria-pressed')==='true')!==focus)await button.click();
       const reading=await page.locator('article p').first().evaluate(n=>{const s=getComputedStyle(n);return {size:parseFloat(s.fontSize),align:s.textAlign,hyphens:s.hyphens,breaks:n.querySelectorAll('.ev-prose-break').length,last:s.textAlignLast,viewport:innerWidth,scroll:document.documentElement.scrollWidth,body:document.body.scrollWidth}});

       let gap;
       if(readingWidth<720){
        // Phones (editor decision, 21 Dec 2026): start-aligned with whole words, so the space between words never grows. The widest gap
        // between two words of a line stays under one em (a normal space is about a quarter of it).
        const fit=await page.evaluate(()=>{let max=0,pairs=0;for(const paragraph of document.querySelectorAll('article p')){const words=[],walker=document.createTreeWalker(paragraph,NodeFilter.SHOW_TEXT);while(walker.nextNode()){const node=walker.currentNode;for(const match of node.data.matchAll(/\S+/g)){const range=document.createRange();range.setStart(node,match.index);range.setEnd(node,match.index+match[0].length);for(const rect of range.getClientRects())if(rect.width>0)words.push({x:rect.x,right:rect.right,y:rect.y});}}for(let i=1;i<words.length;i++){const a=words[i-1],b=words[i];if(Math.abs(a.y-b.y)<2&&b.x>=a.right){pairs++;max=Math.max(max,b.x-a.right)}}}return {max,pairs};});
        assert(fit.pairs>20,`${path} ${engine.name()} ${readingWidth}px: word gaps measured ${fit.pairs}`);
        assert(fit.max<reading.size,`${path} ${engine.name()} ${readingWidth}px font ${reading.size} focus ${focus}: ${fit.max}px gap between words`);
        gap=Math.round(fit.max);
       }
       assert.equal(reading.align,readingWidth<=480?'start':'justify');assert.equal(reading.hyphens,'manual');assert.equal(reading.breaks,0,'Summary text must keep whole words');assert.equal(reading.last,'start');assert(reading.scroll<=reading.viewport&&reading.body<=reading.viewport,JSON.stringify(reading));assert(steps.includes(reading.size));sizes.add(reading.size);
       results.push({path,width:readingWidth,theme,engine:engine.name(),focus,size:reading.size,...(gap===undefined?{}:{widestGapPx:gap}),status:'OK'});
      }
      if(!(await page.locator('[data-ev-font]').isVisible()))await page.locator('[data-ev-more]').click();await page.locator('[data-ev-font]').click();
     }
     assert.deepEqual([...sizes].sort((a,b)=>a-b),steps);
    }
    if(await page.locator('[data-ev-focus]').getAttribute('aria-pressed')==='true')await page.locator('[data-ev-focus]').click();
    await page.setViewportSize({width,height:width===390?844:900});
   }
   if(path==='/cuenta.html')await context.unroute('https://esm.sh/**',mockRoute);
  }
  await context.close();
 }}finally{await browser.close()}
}
if(process.env.RT_REPORT_PATH)fs.writeFileSync(process.env.RT_REPORT_PATH,JSON.stringify(results,null,2));console.log('Prose/card regression PASS: '+results.length+' page configurations');
