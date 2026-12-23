(() => {
const E=window.EV={};
const root=document.documentElement;
E.version=new URL(document.currentScript?.src||location.href).searchParams.get('v')||'nova-v1';
E.esc=s=>String(s??'').replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
E.norm=s=>String(s??'').normalize('NFD').replace(/[̀-ͯ]/g,'').toLowerCase();
E.plain=s=>{const d=document.createElement('div');d.innerHTML=String(s??'');return d.textContent};
E.safe=s=>{const d=document.createElement('div');d.innerHTML=String(s??'');for(const n of [...d.querySelectorAll('*')]){if(!['H2','P','STRONG','EM','SUB','SUP'].includes(n.tagName))n.replaceWith(document.createTextNode(n.textContent));else for(const a of [...n.attributes])n.removeAttribute(a.name)}return d.innerHTML};
E.reduced=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
// Optional visual breaks preserve textContent, selection and the source clinical HTML.
E.prose=scope=>{
 for(const paragraph of scope.querySelectorAll('p,:where(.ev-prose,.ev-body,article.articulo) li,.ev-justify')){
  // Institutional pages (.ev-doc-text) and summary pages (body.ev-reader) keep whole words: no syllable breaks.
  if(paragraph.matches('.ev-hero .ev-lead,.ev-intro,.ev-count')||paragraph.closest('.ev-doc-text,body.ev-reader,.ev-topic-intro'))continue;
  if(paragraph.dataset.evProseReady||getComputedStyle(paragraph).textAlign!=='justify')continue;
  const walker=document.createTreeWalker(paragraph,NodeFilter.SHOW_TEXT),nodes=[];
  while(walker.nextNode())if(!walker.currentNode.parentElement.closest('a,button,label,input,select,textarea,h1,h2,h3,th,td,summary'))nodes.push(walker.currentNode);
  for(const node of nodes){
   const fragment=document.createDocumentFragment();let cursor=0,changed=false;
   for(const match of node.data.matchAll(/[\p{L}\p{N}._:/-]{6,}/gu)){
    // Trailing punctuation is not part of a technical token ("consultar." stays a word).
    const raw=match[0],word=raw.replace(/[._:/-]+$/,''),tail=raw.slice(word.length);if(word.length<6)continue;
    const technical=/[\d._:/-]/.test(word)||(/^[A-Z]{10,}$/.test(word)),points=new Set();
    if(technical){for(let i=3;i<word.length-2;i+=3)points.add(i);}
    else if(!/^[A-Z]+$/.test(word))for(const syllable of word.matchAll(/[aeiouáéíóúü]([bcdfghjklmnñpqrstvwxyz]+)(?=[aeiouáéíóúü])/gi)){
     const consonants=syllable[1],onset=/(?:[bcdfgpt]r|[bcfgpt]l|ch|ll|rr|dr|tl)$/i.test(consonants)?2:1,point=syllable.index+1+consonants.length-onset;
     if(point>=2&&word.length-point>=2)points.add(point);
    }
    fragment.append(node.data.slice(cursor,match.index));let from=0;
    for(const point of [...points].sort((a,b)=>a-b)){
     fragment.append(word.slice(from,point));const mark=document.createElement(technical?'wbr':'span');
     if(!technical){mark.className='ev-prose-break';mark.setAttribute('aria-hidden','true');}
     fragment.append(mark);from=point;changed=true;
    }
    fragment.append(word.slice(from)+tail);cursor=match.index+raw.length;
   }
   if(changed){fragment.append(node.data.slice(cursor));node.replaceWith(fragment);}
  }
  paragraph.dataset.evProseReady='true';
 }
};

let records,routes,library;const recordCache=new Map();
// Requests in flight are cancelled when the page is left: WebKit otherwise reports the
// interrupted fetch as an uncaught "access control checks" error (same rule as trial-data.js).
let nav=new AbortController();for(const ev of ['beforeunload','pagehide'])addEventListener(ev,()=>nav.abort());addEventListener('pageshow',e=>{if(e.persisted)nav=new AbortController()});
const get=url=>window.evNavigatingAway||nav.signal.aborted?Promise.reject(new DOMException('La navegación finalizó','AbortError')):fetch(url,{signal:nav.signal});
// A failed load must not stay cached: the next action retries (mobile networks drop requests).
E.data=()=>records??=import('/trial-data.js?v=20261003-laboratorio-v1').then(m=>m.loadTrials()).catch(e=>{records=undefined;throw e});
// Full archive (with cuerpo/corto) only as a fallback for a missing trial file.
E.full=()=>import('/trial-data.js?v=20261003-laboratorio-v1').then(m=>m.loadFullTrials());
E.routes=()=>routes??=get('/seo-manifest.json').then(r=>{if(!r.ok)throw Error('No se pudo cargar el índice');return r.json()}).catch(e=>{routes=undefined;throw e});
// One small file per trial (~20 KB) so reading, PDF and controls never wait for the full archive.
// If that file is missing or fails, the full archive is the fallback (unknown ids resolve to null).
E.record=id=>{id=String(id??'').trim();if(!/^\d+$/.test(id))return Promise.resolve(null);if(!recordCache.has(id))recordCache.set(id,get('/datos/ensayos/'+id+'.json').then(r=>{if(!r.ok)throw Error('HTTP '+r.status);return r.json()}).then(r=>r&&typeof r==='object'&&!Array.isArray(r)&&String(r.id)===id?r:null).catch(e=>{recordCache.delete(id);if(e?.name==='AbortError')throw e;return E.full().then(all=>all.find(x=>String(x.id)===id)||null).catch(()=>{throw e})}));return recordCache.get(id)};
// Transparencia editorial del lector dinámico: archivo pequeño y opcional. Si falta o no es JSON,
// el lector se muestra igual, sin aviso ni fe de erratas (solo se propaga la cancelación por navegación).
let editorialAudit;E.audit=()=>editorialAudit??=get('/auditoria-editorial.json').then(r=>r.ok?r.json():null).catch(e=>{if(e?.name==='AbortError'){editorialAudit=undefined;throw e}return null});
E.library=()=>library??=import('/library-store.js?v=20261003-laboratorio-v1');
E.inferSubspecialty=r=>{if(r&&typeof r._sub==='string')return r._sub;const result=globalThis.SpecialtyClassification?.classify(r);return result?.specialty===globalThis.SpecialtyClassification?.REVIEW?'':result?.specialty||''};
E.ready=f=>document.readyState==='loading'?document.addEventListener('DOMContentLoaded',f,{once:true}):f();
const dialogOpeners=new WeakMap();
E.open=id=>{const d=document.getElementById(id);if(d&&!d.open){if(!dialogOpeners.has(d))d.addEventListener('close',()=>{const opener=dialogOpeners.get(d);if(!d.open&&opener?.isConnected&&opener.getClientRects().length)opener.focus()});const active=document.activeElement;dialogOpeners.set(d,active&&!['BODY','HTML'].includes(active.tagName)&&active.getClientRects().length?active:null);d.showModal()}return d};
E.status=(node,text)=>{if(node)node.textContent=text};
E.searchable=r=>E.norm([r.titulo,r.autor,r.revista,r.anio,r.doi,r.registro,r.especialidad_principal,r.especialidad_secundaria,...(r.temas||[])].join(' '));
const INTERNAL=['Cardiología','Cirugía','Endocrinología','Enfermedades Infecciosas','Gastroenterología','Geriatría','Hematología','Infectología','Medicina de Urgencias','Medicina Física y Rehabilitación','Nefrología','Neumología','Neurología','Oncología','Oftalmología','Psiquiatría','Reumatología','VIH'],MAIN=['Medicina Crítica','Medicina Interna'];
E.MAIN=MAIN;
E.areas=r=>{const a=[r.especialidad_principal,r.especialidad_secundaria,E.inferSubspecialty(r)].filter(Boolean);if(INTERNAL.includes(r.especialidad_principal))a.push('Medicina Interna');return [...new Set(a)]};
E.area=r=>{const p=E.plain(r.especialidad_principal).trim(),s=E.plain(r.especialidad_secundaria).trim();return MAIN.includes(p)?p:INTERNAL.includes(p)?'Medicina Interna':MAIN.includes(s)?s:p||'Evidencia clínica'};
E.tone=area=>({'Medicina Crítica':'critica','Medicina Interna':'interna'}[area]||'neutral');
// Separador entre datos de una misma línea: el punto ocre de la línea de señal (.ev-sep dibuja el punto sobre el «·»).
E.sep='\u00a0<span class="ev-sep">·</span> ';
const ICONS={pdf:'<path d="M12 3.5v11"/><path d="m7.5 10 4.5 4.5 4.5-4.5"/><path d="M4.5 16.5v3h15v-3"/>',clock:'<circle cx="12" cy="12" r="8.5"/><path d="M12 7.5V12l3 2"/>',left:'<path d="M19 12H5M11 6l-6 6 6 6"/>',right:'<path d="M5 12h14M13 6l6 6-6 6"/>',list:'<path d="M9 6h11M9 12h11M9 18h11"/><circle cx="4.5" cy="6" r="1"/><circle cx="4.5" cy="12" r="1"/><circle cx="4.5" cy="18" r="1"/>',read:'<path d="M3 5.5c3.5-1 6.5-.5 9 1.5 2.5-2 5.5-2.5 9-1.5v13c-3.5-1-6.5-.5-9 1.5-2.5-2-5.5-2.5-9-1.5z"/><path d="M12 7v13"/>',more:'<circle cx="5" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="19" cy="12" r="1.6"/>',bookmark:'<path d="M6.5 3.5h11v17l-5.5-4-5.5 4z"/>',share:'<circle cx="18" cy="5.5" r="2.5"/><circle cx="6" cy="12" r="2.5"/><circle cx="18" cy="18.5" r="2.5"/><path d="m8.2 10.8 7.6-4M8.2 13.2l7.6 4"/>',text:'<path d="M4 18 9 6l5 12M5.7 14h6.6"/><path d="M15 18l3-7 3 7M15.8 16h4.4"/>',external:'<path d="M14 4h6v6M20 4l-9 9"/><path d="M18 14v6H4V6h6"/>',spark:'<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6"/>',close:'<path d="M6 6l12 12M18 6 6 18"/>'};
E.icon=name=>'<svg class="ev-svg" viewBox="0 0 24 24" aria-hidden="true" focusable="false">'+ICONS[name]+'</svg>';
E.humanDate=value=>{const m=String(value||'').match(/^(\d{4})-(\d{2})-(\d{2})$/),months=['enero','febrero','marzo','abril','mayo','junio','julio','agosto','septiembre','octubre','noviembre','diciembre'];return m&&months[Number(m[2])-1]?Number(m[3])+' de '+months[Number(m[2])-1]+' de '+m[1]:String(value||'')};
const LONG_FACTS=['tipo_estudio','temas','financiacion'],FIN=['Quién pagó','Papel de la empresa','Conflictos de interés'];
// Ficha de un estudio. En las tarjetas (registros del índice ligero) la financiación va en tres renglones breves (`_fin`,
// de financiacion-breve.json); en la página del resumen, y si un resumen aún no tiene los suyos, el texto completo.
E.facts=r=>'<dl class="ev-study-facts">'+[['revista','Revista'],['anio','Año'],['fecha','Fecha'],['tipo_estudio','Tipo de estudio'],['especialidad_principal','Especialidad'],['especialidad_secundaria','Especialidad secundaria'],['temas','Temas'],['registro','Registro'],['doi','DOI'],['financiacion','Financiación']].filter(([k])=>k==='financiacion'&&r._fin||r[k]!==''&&r[k]!=null&&(!Array.isArray(r[k])||r[k].length)).map(([k,label])=>'<div'+(LONG_FACTS.includes(k)?' class="ev-fact-long"':'')+'><dt>'+label+'</dt><dd data-ev-field="'+k+'"'+(k==='financiacion'&&r._fin?' class="ev-fin">'+r._fin.map((t,i)=>'<span><b>'+FIN[i]+'</b>'+E.esc(t)+'</span>').join(''):'>'+(Array.isArray(r[k])?r[k].map(E.esc).join(E.sep):E.esc(r[k])))+'</dd></div>').join('')+'</dl>';
E.card=(r,path)=>{const area=E.area(r),tone=E.tone(area),t=E.esc(r.titulo),p=E.esc(path),topics=(r.temas||[]).join(' · '),colon=r.titulo.indexOf(':'),k=r._concl&&colon>0&&colon<=44&&r.titulo.slice(colon+1).trim()?colon:0;return '<li class="ev-card" data-id="'+r.id+'" data-tone="'+tone+'"'+(topics?' data-ev-topics="'+E.esc(topics)+'"':'')+'><div class="ev-card-tags"><span class="ev-area" data-tone="'+tone+'">'+E.esc(area)+'</span></div><p class="ev-card-meta"><span>'+E.esc(r.revista)+'</span><span>'+E.esc(E.humanDate(r.fecha))+'</span></p><a class="ev-card-title" href="'+p+'" data-ev-read="'+r.id+'"><h2>'+(k?E.esc(r.titulo.slice(0,k))+'<span class="ev-card-colon">: </span><span class="ev-card-rest">'+E.esc(r.titulo.slice(k+1).trim())+'</span>':t)+'</h2>'+(r._concl?'<span class="ev-card-concl">'+E.esc(r._concl)+'</span>':'')+'</a>'+(r._graf||'')+'<div class="ev-card-foot"><div class="ev-card-actions"><a class="ev-btn ev-btn-primary" href="'+p+'" data-ev-read="'+r.id+'" aria-label="Leer el resumen completo: '+t+'">Completo</a><a class="ev-btn" href="/resumen.html?id='+r.id+'&amp;v=corto" data-ev-read="'+r.id+'" aria-label="Leer el resumen breve: '+t+'">Breve</a><button type="button" class="ev-acc ev-acc-ficha" data-ev-facts="'+r.id+'" aria-expanded="false" aria-label="Ficha del estudio: '+t+'">Ficha</button><details class="ev-pdf-menu"><summary class="ev-acc ev-acc-pdf" aria-label="Descargar PDF de '+t+'">PDF</summary><div class="ev-pdf-pop"><button type="button" data-ev-card-pdf="'+r.id+'" data-ev-version="completo" aria-label="Descargar resumen completo PDF de '+t+'">PDF completo</button><button type="button" data-ev-card-pdf="'+r.id+'" data-ev-version="breve" aria-label="Descargar resumen breve PDF de '+t+'">PDF breve</button></div></details><a class="ev-acc ev-acc-audio" href="'+p+'#escuchar" data-ev-read="'+r.id+'" data-ev-card-listen="'+r.id+'" aria-label="Escuchar el resumen: '+t+'" hidden>Escuchar</a></div></div></li>'};
// «Escuchar» de las tarjetas: sale oculto y se muestra solo en los resúmenes que tienen audio. La lista (unos 2 KB) la
// publica el generador de audio; se pide una vez por página y solo si hay tarjetas. Sin lista o sin red, no hay botón.
E.listen=(root=document)=>{const links=root.querySelectorAll('[data-ev-card-listen][hidden]');if(!links.length)return;(E._audio??=fetch('https://audio.resumenestrials.com/lista.json',{keepalive:true}).then(r=>r.ok?r.json():0).then(d=>new Set((d?.ids||[]).map(String))).catch(()=>new Set)).then(ids=>{for(const a of links)a.hidden=!ids.has(a.dataset.evCardListen)})};
E.ready(()=>E.listen());
// Fichas de las tarjetas prerenderizadas: se rellenan al abrirlas con el índice ligero, que la
// portada ya usa para buscar y filtrar. Así el HTML inicial no carga ~9,000 elementos ocultos.
// Menú único en la portada: marca la sección que cruza el tercio superior de la pantalla y, al llegar al final, la última.
E.ready(()=>{const links=[...document.querySelectorAll('.ev-header-nav a[href^="#"]')],parts=links.map(a=>document.getElementById(a.hash.slice(1)));if(!links.length||!parts.every(Boolean))return;
 let now=-1;const mark=()=>{const end=innerHeight+scrollY>=document.documentElement.scrollHeight-2,at=end?parts.length-1:Math.max(0,parts.filter(n=>n.getBoundingClientRect().top<=innerHeight/3).length-1);
  if(at===now)return;now=at;links.forEach((a,i)=>i===at?a.setAttribute('aria-current','location'):a.removeAttribute('aria-current'))};
 addEventListener('scroll',mark,{passive:true});addEventListener('resize',mark);mark()
});
// Los desplegables de lista («En esta edición», preguntas) llevan su botón al final cuando están abiertos; al cerrarlos,
// el botón vuelve arriba y la página se queda donde está el botón, no en lo que había debajo.
document.addEventListener('toggle',e=>{const d=e.target;if(d instanceof HTMLDetailsElement&&!d.open&&d.matches('.ev-ed-more,.ev-q-more'))d.scrollIntoView({block:'nearest'})},true);
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-ev-facts]');if(!b)return;const foot=b.closest('.ev-card-foot'),box=foot.querySelector('.ev-card-facts'),open=b.getAttribute('aria-expanded')!=='true';b.setAttribute('aria-expanded',String(open));if(box){box.hidden=!open;return}
 E.data().then(rows=>{const r=rows.find(x=>String(x.id)===b.dataset.evFacts);if(r&&!foot.querySelector('.ev-card-facts'))foot.insertAdjacentHTML('beforeend','<div class="ev-card-facts"'+(b.getAttribute('aria-expanded')==='true'?'':' hidden')+'>'+E.facts(r)+'</div>')}).catch(()=>b.setAttribute('aria-expanded','false'))});
// Portada y ediciones: todas las tarjetas van en el HTML y solo las 12 primeras a la vista. «Ver más» (sin JavaScript,
// un enlace al archivo) muestra otras 12. Lo ya desplegado se recuerda en la pestaña y se repone al volver de un
// resumen, al retroceder o al recargar, antes de que reading-context.js recupere la posición de lectura.
E.ready(()=>{const list=document.querySelector('[data-ev-feed]'),more=document.querySelector('[data-ev-feed-more]');if(!list||!more)return;
 const key='rt-feed:'+location.pathname,page=12,nav=performance.getEntriesByType('navigation')[0]?.type;let extra=0,from='';
 const show=n=>{const rest=[...list.querySelectorAll(':scope>.ev-card[hidden]')];for(const c of rest.slice(0,n))c.hidden=false;more.hidden=rest.length<=n;return rest[0]};
 try{from=new URL(document.referrer).pathname}catch{}
 if(nav==='back_forward'||nav==='reload'||/^\/(trials\/|resumen\.html$)/.test(from)){try{extra=Math.max(0,Number(sessionStorage.getItem(key))||0)}catch{}if(extra)show(extra)}
 const save=()=>{try{sessionStorage.setItem(key,String(extra))}catch{}};save();
 more.addEventListener('click',e=>{e.preventDefault();const first=show(page);extra+=page;save();first?.querySelector('a')?.focus({preventScroll:true})});
});
E.device=()=>root.dataset.evDevice||(innerWidth<720?'movil':innerWidth<1100?'tableta':'escritorio');
E.defaultFormat=()=>E.device()==='movil'?'mobile':'a4';
E.pdf=async(r,brief=false,format=E.defaultFormat())=>{const m=await import('/ui/pdf.js?v='+E.version);return m.generatePDF(r,{brief,format})};
E.ready(()=>{
 const header=document.querySelector('.ev-header');
 E.prose(document);
 // Device and pointer type adapt defaults (PDF format, hints) without changing content.
 let resizeTimer;const detect=()=>{const w=innerWidth;root.dataset.evDevice=w<720?'movil':w<1100?'tableta':'escritorio';root.dataset.evPointer=matchMedia('(pointer:coarse)').matches?'tactil':'raton'};detect();addEventListener('resize',()=>{clearTimeout(resizeTimer);resizeTimer=setTimeout(detect,150)},{passive:true});
 // Theme
 const syncTheme=()=>{const light=root.dataset.evTheme==='claro';document.querySelectorAll('button[data-ev-theme]').forEach(b=>b.setAttribute('aria-label',light?'Cambiar a tema oscuro':'Cambiar a tema claro'))};syncTheme();
 document.querySelectorAll('button[data-ev-theme]').forEach(b=>b.onclick=()=>{const t=root.dataset.evTheme==='claro'?'oscuro':'claro';root.dataset.evTheme=t;try{localStorage.setItem('rt-tema',t)}catch{}syncTheme()});
 // Menus and dialogs
 const menuButtons=[...document.querySelectorAll('[data-ev-menu]')],menu=document.getElementById('ev-menu');
 menuButtons.forEach(b=>b.onclick=()=>{E.open('ev-menu');menuButtons.forEach(x=>x.setAttribute('aria-expanded','true'))});
 // Escape fires 'cancel' synchronously; 'close' is queued. Reset the state on both.
 for(const type of ['cancel','close'])menu?.addEventListener(type,()=>menuButtons.forEach(x=>x.setAttribute('aria-expanded','false')));
 document.querySelectorAll('[data-ev-close]').forEach(b=>b.onclick=()=>b.closest('dialog').close());
 document.querySelectorAll('dialog').forEach(d=>d.addEventListener('click',e=>{if(e.target===d){const r=d.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)d.close()}}));
 document.querySelectorAll('[data-ev-specialties]').forEach(b=>b.onclick=()=>E.open('ev-specialties'));
 const here=location.pathname.replace(/index\.html$/,'');
 // Navegador de ediciones: en pantallas estrechas la fila se desplaza; deja a la vista la edición mostrada.
 const tick=document.querySelector('.ev-ednav-now'),track=tick?.closest('.ev-ednav-track');if(track)track.scrollBy(tick.getBoundingClientRect().left-track.getBoundingClientRect().left-(track.clientWidth-tick.offsetWidth)/2,0);
 document.querySelectorAll('.ev-header-nav a,.ev-menu-list a,.ev-mobile-nav a').forEach(a=>{if(a.pathname===here&&!a.hash)a.setAttribute('aria-current','page')});
 // Al bajar, la fila de la marca sale de la pantalla y el logotipo pasa al menú, que queda fijo.
 const masthead=header?.querySelector('.ev-header-top');if(masthead&&'IntersectionObserver' in window)new IntersectionObserver(es=>header.classList.toggle('ev-stuck',es.at(-1).intersectionRatio<.05),{threshold:[0,.05]}).observe(masthead);
 // Single search: filters the page list, or shows instant results elsewhere.
 const form=document.querySelector('[data-ev-search-form]'),box=document.getElementById('ev-q'),panel=document.getElementById('ev-search-panel'),results=document.getElementById('ev-search-results'),status=document.getElementById('ev-search-status'),all=document.getElementById('ev-search-all'),clear=form?.querySelector('[data-ev-search-clear]'),mode=document.body.dataset.evSearchMode||'quick';
 let timer,epoch=0;
 const showPanel=on=>{if(!panel)return;panel.hidden=!on;form.classList.toggle('ev-search-open',on)};
 const highlight=(s,q)=>{const n=E.norm(s),i=n.indexOf(q);return i<0?E.esc(s):E.esc(s.slice(0,i))+'<mark>'+E.esc(s.slice(i,i+q.length))+'</mark>'+E.esc(s.slice(i+q.length))};
 async function search(){
  const id=++epoch,raw=box.value.trim(),q=E.norm(raw);
  if(!q){results.innerHTML='';status.textContent='';showPanel(false);return}
  showPanel(true);status.textContent='Buscando…';all.href='/archivo/?q='+encodeURIComponent(raw)+'#ev-archivo';
  try{const[rows,map]=await Promise.all([E.data(),E.routes()]);if(id!==epoch)return;const matches=rows.filter(r=>E.searchable(r).includes(q));
   results.innerHTML=matches.slice(0,8).map(r=>{const area=E.area(r);return '<li><a href="'+E.esc(map[String(r.id)].path)+'" data-ev-read="'+r.id+'"><span class="ev-result-dot" data-tone="'+E.tone(area)+'" aria-hidden="true"></span><span class="ev-result-text"><b>'+highlight(r.titulo,q)+'</b><small>'+[r.revista,r.anio,r.doi,r.registro].filter(Boolean).map(x=>highlight(x,q)).join(E.sep)+'</small></span></a></li>'}).join('');
   status.innerHTML=matches.length?matches.length+(matches.length===1?' resultado':' resultados')+(matches.length>8?E.sep+'mostrando 8':''):'Sin resultados. Prueba «sepsis», el nombre corto del estudio o el año.';all.hidden=!matches.length;
  }catch{if(id===epoch)status.textContent='No pudimos cargar el buscador. Puedes explorar el archivo.'}
 }
 if(box){
  const setPlaceholder=()=>{if(!box.dataset.evOwnLabel)box.placeholder=root.dataset.evDevice==='movil'?'Ensayo, fármaco o tema':'Busca un ensayo, un fármaco o una enfermedad'};setPlaceholder();addEventListener('resize',setPlaceholder,{passive:true});
  const syncClear=()=>{if(clear)clear.hidden=!box.value};syncClear();
  box.addEventListener('input',()=>{syncClear();if(mode==='quick'){clearTimeout(timer);timer=setTimeout(search,90)}});
  box.addEventListener('ev-sync',syncClear);
  box.addEventListener('focus',()=>{if(mode==='quick'&&box.value.trim())search()});
  clear?.addEventListener('click',()=>{box.value='';syncClear();box.dispatchEvent(new Event('input',{bubbles:true}));box.focus()});
  form.addEventListener('submit',e=>{e.preventDefault();if(mode==='list'){if(root.dataset.evPointer==='tactil')box.blur();document.getElementById('ev-archivo')?.scrollIntoView({behavior:E.reduced()?'auto':'smooth',block:'start'});return}const raw=box.value.trim();location.href=raw?'/archivo/?q='+encodeURIComponent(raw)+'#ev-archivo':'/archivo/'});
  box.addEventListener('keydown',e=>{if(mode!=='quick')return;if(e.key==='ArrowDown'&&results.querySelector('a')){e.preventDefault();results.querySelector('a').focus()}});
  results?.addEventListener('keydown',e=>{const links=[...results.querySelectorAll('a')],i=links.indexOf(document.activeElement);if(['ArrowDown','ArrowUp','Home','End'].includes(e.key)){e.preventDefault();if(e.key==='ArrowUp'&&i===0){box.focus();return}const next=e.key==='Home'?0:e.key==='End'?links.length-1:(i+(e.key==='ArrowDown'?1:-1)+links.length)%links.length;links[next]?.focus()}});
  // Safari no da el foco a un enlace al pulsarlo: sin esto, la lista se cerraba antes de soltar el botón y el ensayo no se abría.
  panel?.addEventListener('mousedown',e=>e.preventDefault());
  document.addEventListener('pointerdown',e=>{if(panel&&!panel.hidden&&!form.contains(e.target))showPanel(false)});
  form.addEventListener('focusout',()=>setTimeout(()=>{if(!form.contains(document.activeElement))showPanel(false)},0));
  // Sin desplazar la página: en un resumen el buscador aparece bajo el menú donde esté el lector (.ev-header-find en site.css).
  const focusSearch=()=>{box.focus({preventScroll:true});box.select()};document.querySelector('[data-ev-find]')?.addEventListener('click',focusSearch);
  document.addEventListener('keydown',e=>{const active=document.activeElement,editing=!!active?.getClientRects().length&&(/INPUT|TEXTAREA|SELECT/.test(active.tagName)||active.isContentEditable);if((e.key==='/'&&!editing)||((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k')){if(document.querySelector('dialog[open]'))return;e.preventDefault();focusSearch()}});
 }
 // Escape closes the innermost layer first; reading mode is the last layer.
 document.addEventListener('keydown',e=>{if(e.key!=='Escape')return;const dialogs=document.querySelectorAll('dialog[open]'),panelOpen=panel&&!panel.hidden,more=document.querySelector('.ev-toolbar.ev-more-open'),pdfMenu=document.querySelector('details.ev-pdf-menu[open]');
  if(dialogs.length)return;
  if(panelOpen){e.preventDefault();showPanel(false);box.focus();return}
  if(more){e.preventDefault();more.querySelector('[data-ev-more]')?.click();return}
  if(pdfMenu){e.preventDefault();pdfMenu.open=false;pdfMenu.querySelector('summary').focus();return}
  if(document.activeElement===box&&box.value){return}
  if(root.dataset.evReadingMode==='on'){e.preventDefault();document.querySelector('[data-ev-focus]')?.click()}
 });
 // Card PDF menu
 document.addEventListener('click',async e=>{
  for(const d of document.querySelectorAll('details.ev-pdf-menu[open]'))if(!d.contains(e.target))d.open=false;
  const b=e.target.closest('[data-ev-card-pdf]');if(!b)return;b.disabled=true;const label=b.textContent;b.textContent='Preparando…';
  try{const r=await E.record(b.dataset.evCardPdf);if(!r)throw Error('Resumen no disponible');await E.pdf(r,b.dataset.evVersion==='breve');b.textContent=label;b.closest('details')?.removeAttribute('open')}catch{b.textContent='No se pudo descargar'}finally{b.disabled=false;setTimeout(()=>{b.textContent=label},2500)}
 });
 // Back to top and header elevation
 const top=document.querySelector('[data-ev-top]');let ticking=false;
 const onScroll=()=>{ticking=false;const y=scrollY;header?.toggleAttribute('data-ev-scrolled',y>8);if(top)top.hidden=y<innerHeight*2};
 addEventListener('scroll',()=>{if(!ticking){ticking=true;requestAnimationFrame(onScroll)}},{passive:true});onScroll();
 top?.addEventListener('click',()=>{scrollTo({top:0,behavior:E.reduced()?'auto':'smooth'});document.getElementById('ev-main')?.focus({preventScroll:true})});
});
// Videos en los resúmenes: el reproductor de YouTube (modo de privacidad mejorada) solo se carga al pulsar.
document.addEventListener('click',e=>{const b=e.target.closest?.('[data-ev-video]');if(!b)return;const id=b.dataset.evVideo||'';if(!/^[A-Za-z0-9_-]{11}$/.test(id))return;const f=document.createElement('iframe');f.src='https://www.youtube-nocookie.com/embed/'+id+'?autoplay=1';f.title=b.dataset.evVideoTitle||'Video';f.allow='accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture; web-share';f.referrerPolicy='strict-origin-when-cross-origin';f.allowFullscreen=true;b.replaceWith(f);f.focus?.()});
})();
