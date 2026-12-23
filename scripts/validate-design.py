from pathlib import Path
import json,re
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import aplicar_experiencia_futura as future
ROOT=Path(__file__).resolve().parents[1]
version=json.loads((ROOT/"ui/runtime-version.json").read_text(encoding="utf8"))["version"]
data=json.loads((ROOT/"resumenes.json").read_text(encoding="utf8"));manifest=json.loads((ROOT/"seo-manifest.json").read_text(encoding="utf8"));clusters=json.loads((ROOT/"seo-cluster-manifest.json").read_text(encoding="utf8"))
home=(ROOT/"_includes/index-source.html").read_text(encoding="utf8")
archive=(ROOT/"archivo/index.html").read_text(encoding="utf8")
assert archive.count('class="ev-card" data-id=')==len(data),"Prerender must include every record"
assert 'id="ev-archivo"' in archive and '<link rel="canonical" href="https://resumenestrials.com/archivo/">' in archive
assert (ROOT/"index.html").read_text(encoding="utf8")==home
# Portada = edición actual (última semana con datos); cada edición anterior tiene página propia con todos sus ensayos enlazados.
from html import unescape
from site_templates import editions,edition_route,area_of,tone,conclusion,esc,graph
by_id={str(r["id"]):r for r in data}
weeks=editions(data);assert weeks,"At least one edition"
# Desde el 16-nov-2026 (decisión del editor) la portada lleva, debajo del bloque de la edición (ensayo destacado y «En esta
# edición»), las tarjetas de todos los resúmenes, del ensayo más reciente al más antiguo según la fecha del artículo en su revista
# (`fecha`; empate: id más alto), todas en el HTML y solo las 12 primeras a la vista. Las ediciones anteriores no llevan tarjetas. El
# buscador con filtros sigue solo en /archivo/.
assert 'data-ev-ids=' not in home and 'id="ev-list"' not in home and 'id="ev-filters"' not in home and 'id="ev-count"' not in home,"The cover must not carry the archive controls"
by_article=sorted(data,key=lambda r:(str(r["fecha"]),int(r["id"])),reverse=True)
assert home.count('<h1>Evidencia sin ruido</h1>')==1 and home.count("<h1")==1 and 'data-ev-recs' in home
pages=[(monday,rows,ROOT/"ediciones"/monday/"index.html") for monday,rows in weeks[:-1]]+[(weeks[-1][0],weeks[-1][1],ROOT/"_includes/index-source.html")]
for monday,rows,path in pages:
 s=path.read_text(encoding="utf8")
 assert s.count('data-ev-edition="'+monday+'"')==1,f"{path}: edition"
 assert s.count('class="ev-signal"')==1 and s.count("<h1")==1,f"{path}: one signal line and one h1"
 for r in rows:assert 'href="'+manifest[str(r["id"])]["path"]+'"' in s,f"{path}: missing trial {r['id']}"
 assert s.count('class="ev-ed-grid"')==1 and s.count('<article class="ev-ed-lead">')==1 and s.count('class="ev-ed-toc"')==1,f"{path}: the edition block keeps its featured trial and its weekly list"
 # «En esta edición»: cada ensayo de la lista lleva su especialidad (antes solo el primero de cada grupo, en un rótulo), la
 # revista y la fecha; a la vista quedan siete y el resto va en un desplegable cuyo botón dice lo que hace cerrado y abierto
 # (la hoja de estilo lo deja al final de la lista). Decisión del editor, 17-nov-2026.
 toc=re.search(r'<aside class="ev-ed-toc".*?</aside>',s,re.S)[0]
 items=re.findall(r'<li><a class="ev-ed-item" href="[^"]+" data-ev-read="(\d+)"><span class="ev-area" data-tone="([a-z]+)">([^<]+)</span><span class="ev-ed-item-title">.*?</span><span class="ev-card-meta"><span>[^<]+</span><span>[^<]+</span></span></a></li>',toc)
 assert len(items)==toc.count('class="ev-ed-item"')==len(rows)-1 and "<h3" not in toc,f"{path}: every trial of the weekly list carries its specialty, its journal and its date, and nothing else"
 assert all(area==area_of(by_id[id]) and shade==tone(area) for id,shade,area in items),f"{path}: specialty of each trial in the weekly list"
 assert [a for _,_,a in items]==sorted((a for _,_,a in items),key=lambda a:a!="Medicina Crítica"),f"{path}: critical care first in the weekly list"
 rest_button=re.search(r'<details class="ev-ed-more"><summary class="ev-btn"><span>[^<]+</span><span>Mostrar menos</span></summary>',toc)
 assert bool(rest_button)==(len(items)>7) and toc.count("<details")==(1 if rest_button else 0) and (not rest_button or toc[:rest_button.start()].count('class="ev-ed-item"')==7),f"{path}: seven trials in view and the rest behind one button that reads what it does"
 # Sin tiempos de lectura en ninguna parte (decisión del editor, 17-nov-2026): los botones dicen qué abren y nada más.
 assert "ev-readtime" not in s and re.findall(r'>([^<]+)</a>',re.search(r'<div class="ev-actions-row">(.*?)</div></article>',s,re.S)[1]) in (["Leer el resumen"],["Leer el resumen","En breve"]),f"{path}: the featured trial offers the full and the brief summary, without reading times"
 if path.parent.parent.name=="ediciones":assert '<link rel="canonical" href="https://resumenestrials.com'+edition_route(monday)+'">' in s
 if path.name!="index-source.html":
  assert "data-ev-feed" not in s,f"{path}: a past edition has no cover cards"
  continue
 feed=re.search(r'<ul class="ev-list" data-ev-feed>(.*?)</ul>',s,re.S);assert feed and s.count("data-ev-feed>")==1,f"{path}: one card list"
 assert f'</aside></div></div><div class="ev-feed" id="biblioteca"><div class="ev-archive-head"><h2>Biblioteca de ensayos</h2><p class="ev-count">{len(by_article)} ensayos resumidos, del más reciente al más antiguo</p></div><ul class="ev-list" data-ev-feed>' in s and s.count('<div class="ev-ed-now" id="edicion"><div class="ev-archive-head"><h2>Edición actual</h2>')==1,f"{path}: the cards sit right below the edition block"
 expected=by_article
 cards=re.findall(r'<li class="ev-card" data-id="(\d+)" data-tone="[a-z]+"(?: data-ev-topics="[^"]*")?( hidden)?>',feed[1])
 assert feed[1].count('<li class="ev-card"')==len(cards) and [c[0] for c in cards]==[str(r["id"]) for r in expected],f"{path}: every card, newest journal article first"
 assert [bool(c[1]) for c in cards]==[i>=12 for i in range(len(expected))],f"{path}: only the first 12 cards are visible"
 assert s.count("data-ev-feed-more")==(1 if len(expected)>12 else 0)==s.count('</ul><a class="ev-btn ev-more" href="/archivo/" data-ev-feed-more>Ver más</a>'),f"{path}: «Ver más» only when there are more than 12 cards, right after the list"
 for r in expected:assert feed[1].count('<a class="ev-card-title" href="'+manifest[str(r["id"])]["path"]+'" data-ev-read="'+str(r["id"])+'">')==1,f"{path}: card of trial {r['id']}"
 # Pie de cada tarjeta (decisión del editor, 21-dic-2026): los cinco accesos en una fila —Completo y Breve (si el resumen lo
 # tiene) como botones; Ficha, PDF y Escuchar con icono y nombre— y ningún tiempo de lectura. Arriba, la conclusión literal. «Escuchar» sale oculto y lleva al resumen con #escuchar: el sitio lo muestra solo si ese resumen tiene audio.
 for r in expected:
  id=str(r["id"]);route=manifest[id]["path"];card=re.search(r'<li class="ev-card" data-id="'+id+r'".*?</li>',feed[1],re.S)[0]
  foot=re.search(r'<div class="ev-card-foot"><div class="ev-card-actions">(.*)</div></div></li>$',card,re.S)
  assert foot and re.findall(r'<(?:a|summary|button type="button") class="ev-(?:btn(?: ev-btn-primary)?|acc ev-acc-[a-z]+)"[^>]*>([^<]+)</(?:a|summary|button)>',foot[1])==["Completo"]+(["Breve"] if r.get("corto") else [])+["Ficha","PDF","Escuchar"],f"{path}: buttons of card {id}"
  assert f'<a class="ev-btn ev-btn-primary" href="{route}" data-ev-read="{id}"' in foot[1] and (not r.get("corto") or f'<a class="ev-btn" href="/resumen.html?id={id}&amp;v=corto" data-ev-read="{id}"' in foot[1]),f"{path}: card {id} opens the full and the brief summary"
  assert re.search(r'<a class="ev-acc ev-acc-audio" href="'+re.escape(route)+r'#escuchar" data-ev-read="'+id+r'" data-ev-card-listen="'+id+r'" aria-label="Escuchar el resumen: [^"]+" hidden>Escuchar</a>$',foot[1]),f"{path}: card {id} keeps its listen button hidden until the site knows it has audio"
  assert card.count('data-ev-facts="'+id+'" aria-expanded="false"')==1,f"{path}: card {id} opens its study sheet from the button row"
  assert unescape(re.sub(r"<[^>]+>","",re.search(r"<h2>(.*?)</h2>",card)[1]))==str(r["titulo"]),f"{path}: card {id} keeps the whole title"
  assert not conclusion(r) or f'<span class="ev-card-concl">{esc(conclusion(r))}</span>' in card,f"{path}: card {id} shows the literal conclusion"
  assert card.count('class="ev-graf"')==bool(graph(r)) and graph(r) in card,f"{path}: card {id} shows its result graph, and only if it has one"
assert sorted(d.name for d in (ROOT/"ediciones").iterdir())==[monday for monday,_ in weeks[:-1]] if len(weeks)>1 else not (ROOT/"ediciones").exists(),"Stale or missing edition pages"
# Mapa de evidencia: un punto por resumen ya en el HTML, las rutas incrustadas iguales a las del manifiesto y su módulo con la huella vigente.
import hashlib
from site_templates import map_bins,map_bin,area_of
mapa=(ROOT/"mapa/index.html").read_text(encoding="utf8")
dots=re.findall(r'<i data-id="(\d+)" data-sub="[a-z]+" data-j="\d"></i>',mapa)
assert sorted(dots,key=int)==sorted((str(r["id"]) for r in data),key=int),"Map must prerender exactly one dot per record"
assert mapa.count('<button type="button" class="ev-map-cell"')==len(re.findall(r'<td><button',mapa)) and '<td><i' not in mapa,"Every dot sits inside a cell button"
assert json.loads(re.search(r'<script type="application/json" id="ev-map-paths">(.*?)</script>',mapa,re.S)[1].replace("<\\/","</"))=={str(r["id"]):manifest[str(r["id"])]["path"] for r in data},"Map paths must match the manifest"
assert '<link rel="canonical" href="https://resumenestrials.com/mapa/">' in mapa and mapa.count("<h1")==1 and "<h1>Mapa de evidencia</h1>" in mapa
assert len(re.findall(r'<input\b[^>]*type="search"',mapa))==1 and 'id="ev-map-hl" type="text"' in mapa,"The map keeps a single search field"
module=hashlib.sha256((ROOT/"map-page.js").read_bytes().replace(b"\r\n",b"\n")).hexdigest()[:12]
assert mapa.count('<script type="module" src="/map-page.js?v='+module+'"></script>')==1,"mapa/index.html must load the current map-page.js (regenerate after editing it)"
assert not re.search(r"\.routes\(|['\"`]/?seo-manifest",(ROOT/"map-page.js").read_text(encoding="utf8")),"The map must not download seo-manifest.json"
# Franja del mapa en la portada y en cada edición: un punto por resumen, apilado por año y coloreado por área, sin cifras.
columns=[[0,0] for _ in map_bins(data)]
for r in data:columns[map_bin(r)][0]+=1;columns[map_bin(r)][1]+=area_of(r)=="Medicina Crítica"
for monday,rows,path in pages:
 s=path.read_text(encoding="utf8");band=re.search(r'<section class="ev-band"[\s\S]*?</section>',s)
 assert band and s.count('class="ev-band"')==1 and s.index('class="ev-band"')>s.index('class="ev-ed-grid"'),f"{path}: map band below the edition"
 mini=re.search(r'<a class="ev-mini" href="/mapa/" aria-label="[^"]+">(.*?)</a>',band[0])
 assert mini and [[c.count("<i"),c.count('data-sub="critica"')] for c in re.findall(r'<span>(.*?)</span>',mini[1])]==columns,f"{path}: miniature"
 assert re.findall(r'<small>([^<]+)</small>',mini[1])==map_bins(data) and '<a class="ev-btn" href="/mapa/">Explorar el mapa</a>' in band[0]
 assert not re.search(r'\d\s*(ensayos?|resúmenes)',re.sub(r'<[^>]+>',' ',band[0])),f"{path}: the band shows no counts"
# Especialidades y subtemas: el texto de templates/textos-temas.json va íntegro al final, bajo «Sobre esta sección», y no en la cabecera.
import html as html_module
texts=json.loads((ROOT/"templates/textos-temas.json").read_text(encoding="utf8"))
for scope,text in texts.items():
 s=(ROOT/scope/"index.html").read_text(encoding="utf8");block='<section class="ev-about" aria-labelledby="ev-about-h"><h2 id="ev-about-h" class="ev-eyebrow ev-ed-label">Sobre esta sección</h2><p class="ev-topic-intro">'+html_module.escape(text,quote=True)+'</p></section></main>'
 assert s.count(block)==1 and s.count('class="ev-topic-intro"')==1 and s.index(block)>s.index('id="ev-more"'),f"{scope}: section text must close the page content, unchanged"
 hero=re.search(r'<section class="ev-hero">[\s\S]*?</section>',s)[0]
 assert "ev-topic-intro" not in hero and "ev-lead" not in hero and hero.count("<p ")==1,f"{scope}: header keeps the label and the title only"
css=(ROOT/"site-runtime.css").read_text(encoding="utf8");runtime=(ROOT/"site-runtime.js").read_text(encoding="utf8")
assert len(css.encode())<=70000
assert len(runtime.encode())<=90000
assert css.count("!important")<=10
assert "SpecialtyClassification" in runtime and "inferSubspecialty" in runtime
assert "import('/ui/pdf.js?v='" in runtime and "import('/reader-advertising.js')" in runtime
assert "JSPDF_SRI" in (ROOT/"ui/pdf.js").read_text(encoding="utf8")
# PDF: la prosa se justifica en los dos formatos, A4 y Celular (decisión del editor, 3-dic-2026); ninguna llamada la apaga para Celular.
pdf_source=(ROOT/"ui/pdf.js").read_text(encoding="utf8")
assert "justify:!mobile" not in pdf_source and "!mobile&&j<it.r.ls.length-1" not in pdf_source,"El PDF Celular debe justificar la prosa igual que A4"
assert pdf_source.count("justify:true")==1 and pdf_source.count("justify:n.tagName==='P'")==1 and pdf_source.count("justify:p.tagName==='P'")==1,"Financiación y cuerpo del PDF van justificados en los dos formatos"
for p in future.candidates():
 if not p.exists():continue
 s=p.read_text(encoding="utf8")
 assert s.count("/site-runtime.css?v="+version)==1,f"{p}: CSS version"
 assert s.count("/site-runtime.js?v="+version)==1,f"{p}: JS version"
 assert not re.search(r"<style\b|Fraunces|Newsreader|IBM[ +]Plex[ +]Mono",s),f"{p}: obsolete presentation"
 assert s.count('<header class="ev-header">')==1
 assert 'name="viewport"' in s and 'charset=' in s
for r in data:
 e=manifest[str(r["id"])];p=ROOT/e["path"].strip("/")/"index.html";s=p.read_text(encoding="utf8")
 assert '<link rel="canonical" href="'+e["url"]+'">' in s
 assert '<article class="articulo">' in s and 'data-ev-pdf' in s and 'data-ev-reader="'+str(r["id"])+'"' in s
 assert 'id="resumen-breve"' not in s and 'RT-INTENT-START' not in s and 'RT-HERO-START' not in s
 assert not re.search(r'<img[^>]+images/trials/',s)
 assert '/resumen.html?id='+str(r["id"])+'&amp;v=corto' in s
 assert '/metodologia/' in s and '/equipo-editorial/' in s and '/correcciones/' in s
 images=e.get("images",[])
 assert len(images)==3 and all(u in s and (ROOT/u.replace("https://resumenestrials.com/","")).is_file() for u in images)
 for c in e.get("clusters",[]):assert c["path"] in s
for slug,c in clusters.items():
 p=ROOT/c["path"].strip("/")/"index.html";s=p.read_text(encoding="utf8")
 assert c["count"]>=2 and 'data-ev-ids=' in s
 assert 'RT-CLUSTER-SYNTHESIS-START' not in s
assert '24' not in clusters.get('sepsis-shock',{}).get('trial_ids',[])
assert '18' not in clusters.get('neurologia',{}).get('trial_ids',[])
for name in ["metodologia","correcciones","equipo-editorial"]:
 s=(ROOT/name/"index.html").read_text(encoding="utf8");assert 'rel="canonical"' in s and 'sameAs' in s
assert '/agregar-editorial-dates.js?v=1' in (ROOT/"agregar.html").read_text(encoding="utf8")
# Preguntas clínicas (preguntas-clinicas.json): cada página lleva su pregunta, la advertencia de que no es una guía,
# una ficha por ensayo del núcleo (en orden cronológico) con sus campos publicados sin reescribir, y las diferencias
# de diseño compuestas SOLO con frases que pasan las guardas: citas literales del resumen de ese ensayo y cifras
# presentes en ellas. Una frase que ya no las pasa no puede aparecer. Los ensayos del núcleo se enlazan entre sí y
# con su pregunta, los relacionados enlazan la pregunta y el hub la lista.
import site_templates as questions_source
questions_path=ROOT/"preguntas-clinicas.json"
questions=questions_source.parse_questions(json.loads(questions_path.read_text(encoding="utf8"))) if questions_path.exists() else []
records={str(r["id"]):r for r in data};hubs={"Medicina Crítica":"medicina-critica","Medicina Interna":"medicina-interna"}
trial_page=lambda i:(ROOT/manifest[str(i)]["path"].strip("/")/"index.html").read_text(encoding="utf8")
flat=lambda value:re.sub(r"\s+"," ",html_module.unescape(re.sub(r"<[^>]*>"," ",str(value or ""))).replace("\u00a0"," ")).strip()
number=re.compile(r"(?<![\w.,])\d+(?:[.,]\d+)?(?!\w)")
question_ids=set()
for q in questions:
 route="/preguntas/"+q["slug"]+"/";s=(ROOT/route.strip("/")/"index.html").read_text(encoding="utf8");core=[n["id"] for n in q["nucleo"]]
 assert f'<link rel="canonical" href="https://resumenestrials.com{route}">' in s and s.count("<h1")==1 and "<h1>"+html_module.escape(q["pregunta"],quote=True)+"</h1>" in s,route
 assert "Esta página reúne, en breve, ensayos resumidos en Resúmenes Trials relacionados con esta pregunta; no es una revisión de toda la evidencia ni una guía clínica. De cada ensayo da solo lo esencial para situarlo: el detalle está en su resumen." in s,route+": falta la advertencia"
 description=questions_source.question_description(q,records);labels=[questions_source.trial_label(records[str(n["id"])],n) for n in q["nucleo"]]
 assert '<meta name="description" content="'+html_module.escape(description,quote=True)+'">' in s and all(x in description for x in labels),route+": la descripción no nombra a todos los ensayos del núcleo"
 assert '"@type":"Article"' in s and '"@type":"BreadcrumbList"' in s and '"@type":"MedicalCondition"' in s and s.count('"@type":"ScholarlyArticle"')==len(core),route+": datos estructurados"
 assert f'<loc>https://resumenestrials.com{route}</loc><lastmod>{q["fecha_revision"]}</lastmod>' in (ROOT/"sitemap.xml").read_text(encoding="utf8"),route+": sitemap"
 order=sorted(core,key=lambda i:(str(records[str(i)].get("fecha") or ""),i));positions=[s.index(f'<h3><a href="{manifest[str(i)]["path"]}">') for i in order]
 assert positions==sorted(positions),route+": las fichas no van en orden cronológico"
 texts,dropped=questions_source.question_texts(q,records);axes={a["clave"]:a for a in q["ejes"]}
 for n in q["nucleo"]:
  i=n["id"];r=records[str(i)];path=manifest[str(i)]["path"];question_ids.add(str(i));fields=[flat(r.get(k)) for k in ("titulo","objetivo","hallazgo","corto","cuerpo","tipo_estudio")]
  assert "<h4>Qué preguntó</h4><p>"+html_module.escape(r["objetivo"],quote=True)+"</p>" in s and "<h4>Hallazgo principal</h4><p>"+r["hallazgo"]+"</p>" in s,f"{route}: ficha de {i}"
  label=questions_source.trial_label(r,n)
  for axis,entry in n["diseno"].items():
   # Lo que se publicaría de esta entrada; debe estar en la página si y solo si pasa las guardas.
   quotes=[re.sub(r"\s+"," ",c).strip() for c in ([entry["cita"]] if isinstance(entry.get("cita"),str) else entry.get("cita") or [])]
   would=(f"El resumen de {label} no informa {entry['sin_dato'].strip()}." if "sin_dato" in entry else " ".join("«"+re.sub(r"\(\s+","(",re.sub(r"\s+([.,;:)])",r"\1",c))+"»" for c in quotes) if axes[axis].get("tipo")=="literal" else entry["frase"].strip())
   inside=html_module.escape(would,quote=True) in s
   assert inside==((i,axis) in texts),f"{route}: lo de {i}·{axis} está publicado sin pasar las guardas, o falta"
   if inside:
    # Comprobación independiente de las guardas: la huella del resumen, o citas literales con las cifras de la frase dentro.
    if "sin_dato" in entry:assert entry.get("huella")==hashlib.sha256("\n".join(fields).encode("utf8")).hexdigest()[:16],f"{route}: el resumen de {i} cambió y sigue publicado «no informa» en {axis}"
    else:
     assert quotes and all(any(c in field for field in fields) for c in quotes),f"{route}: cita de {i}·{axis} ausente del resumen publicado"
     if "frase" in entry:
      known={m.replace(",",".") for c in quotes for m in number.findall(c)}
      assert would.startswith((label+" ",label+", ")) and all(m.replace(",",".") in known for m in number.findall(would[len(label):])),f"{route}: cifra de {i}·{axis} fuera de su cita"
  page=trial_page(i);assert page.count('data-ev-question="nucleo"')==1 and f'href="{route}"' in page and all(f'href="{manifest[str(j)]["path"]}"' in page for j in core if j!=i),f"{path}: enlazado del núcleo"
 for group in q.get("relacionados",[]):
  for i in group["ids"]:
   path=manifest[str(i)]["path"];question_ids.add(str(i));assert f'href="{path}"' in s,f"{route}: relacionado {i}"
   page=trial_page(i);assert 'data-ev-question="relacionado"' in page and f'href="{route}"' in page,f"{path}: enlace a la pregunta"
 assert f'href="{route}"' in (ROOT/hubs[q["area"]]/"index.html").read_text(encoding="utf8"),route+": el hub no la enlaza"
for r in data:
 if str(r["id"]) not in question_ids:assert 'data-ev-question=' not in trial_page(r["id"]),f'{r["id"]}: bloque de pregunta sin pregunta'
# Diseño de las preguntas: hoja propia (ui/preguntas.css) con la huella vigente, solo en estas páginas y en la portada; línea de
# tiempo con un punto por ensayo que lleva a su ficha; un panel por pestaña en «Cómo leerlos juntos»; y sección de la portada,
# entre la edición y el mapa, con una tarjeta por pregunta. La portada no muestra hallazgos: van en la página, junto a sus límites.
question_css='<link rel="stylesheet" href="/ui/preguntas.css?v='+hashlib.sha256((ROOT/"ui/preguntas.css").read_bytes().replace(b"\r\n",b"\n")).hexdigest()[:12]+'">'
question_home=re.search(r'<section class="ev-q ev-q-home"[\s\S]*?</section>',home)
assert bool(question_home)==bool(questions) and home.count(question_css)==(1 if questions else 0),"portada: sección de preguntas clínicas y su hoja"
if question_home:
 assert home.index("data-ev-feed-more" if len(data)>12 else "data-ev-feed>")<home.index("data-ev-recs")<home.index(question_home[0])<home.index('class="ev-band"'),"portada: tarjetas, después las preguntas clínicas y al final el mapa"
 # Una tarjeta por pregunta, de la más reciente a la más antigua (las de un mismo día, en el orden del archivo): las tres
 # primeras a la vista y las demás en un desplegable con la misma tarjeta, no como lista de enlaces (decisión del editor, 16-nov-2026).
 recent=sorted(questions,key=lambda q:q["fecha_publicacion"],reverse=True)
 more=re.search(r'<details class="ev-q-more"><summary class="ev-btn"><span>[^<]+</span><span>Mostrar menos</span></summary>(.*?)</details>',question_home[0],re.S)
 visible=question_home[0][:more.start()] if more else question_home[0];hidden=more[1] if more else ""
 card_titles=lambda block:re.findall(r'<a class="ev-q-title" href="/preguntas/([a-z0-9-]+)/">',block)
 assert card_titles(visible)==[q["slug"] for q in recent[:3]] and visible.count('<article class="ev-q-card">')==min(3,len(questions)) and "Hallazgo" not in question_home[0],"portada: una tarjeta por cada una de las tres preguntas más recientes, sin hallazgos"
 assert bool(more)==(len(questions)>3) and card_titles(hidden)==[q["slug"] for q in recent[3:]] and hidden.count('<article class="ev-q-card">')==hidden.count('class="ev-q-line')==max(0,len(questions)-3) and "<ul>" not in hidden,"portada: las demás preguntas van en el desplegable con la misma tarjeta y su línea de tiempo"
home_cards={q["slug"] for q in sorted(questions,key=lambda q:q["fecha_publicacion"],reverse=True)[:3]}
home_hidden=(re.search(r'<details class="ev-q-more">(.*?)</details>',question_home[0],re.S) or [None,""])[1] if question_home else ""
for q in questions:
 route="/preguntas/"+q["slug"]+"/";s=(ROOT/route.strip("/")/"index.html").read_text(encoding="utf8");card=q["slug"] in home_cards;title=html_module.escape(q["pregunta"],quote=True)
 assert s.count(question_css)==1 and "ev-eyebrow" not in s.split('<main',1)[1].split('</main>',1)[0],route+": hoja de preguntas, y sin rótulo sobre el título"
 assert question_home[0].count(f'<a class="ev-q-title" href="{route}">{title}</a>')==1 and home_hidden.count(f'<a class="ev-q-title" href="{route}">{title}</a>')==(0 if card else 1),route+": falta en la portada (una tarjeta: a la vista si es de las tres más recientes; si no, dentro del desplegable)"
 for n in q["nucleo"]:
  mark=f'ensayo-{n["id"]}'
  assert s.count(f'<section class="ev-q-card" id="{mark}">')==1 and s.count(f'<a class="ev-q-t" href="#{mark}">')==1,f"{route}: ficha y punto de {n['id']}"
  assert question_home[0].count(f'<a class="ev-q-t" href="{route}#{mark}">')==1 and home_hidden.count(f'<a class="ev-q-t" href="{route}#{mark}">')==(0 if card else 1),f"portada: punto de {n['id']} en la tarjeta de su pregunta (a la vista o en el desplegable)"
 assert s.count('<input type="radio" name="ev-q-eje"')==s.count('<section class="ev-q-panel">')>=1 and s.count('name="ev-q-eje" checked')==1,route+": una pestaña por panel y una sola elegida"
for p in future.candidates():
 if p.exists():
  own=p in [ROOT/"_includes/index-source.html",ROOT/"index.html"]+[ROOT/"preguntas"/q["slug"]/"index.html" for q in questions] or p.parent.parent==ROOT/"ediciones"
  assert ("/ui/preguntas.css" in p.read_text(encoding="utf8"))==own,f"{p}: la hoja de preguntas va en sus páginas, en la portada y en las ediciones, y en ninguna más"
# Fuentes: cada página precarga las que usa nada más abrirse (titulares e interfaz en todas; la de lectura solo donde hay texto
# de lectura: resúmenes, ediciones y preguntas), para que el texto no cambie de tamaño al llegar la fuente (auditoría del 17-nov-2026:
# sin ellas el texto saltaba al cargar, sobre todo en el teléfono). Todas son archivos del propio sitio.
ui_fonts=["newsreader-normal-latin","rtsans-400-latin","rtsans-600-latin"];reading_font="literata-normal-latin"
assert all((ROOT/"fonts"/(f+".woff2")).is_file() for f in ui_fonts+[reading_font]),"fonts/: falta una fuente precargada"
for p in future.candidates():
 if not p.exists():continue
 s=p.read_text(encoding="utf8");rel=p.relative_to(ROOT).as_posix()
 reading='<body class="ev-reader"' in s or '<body class="ev-edition"' in s or rel.startswith("preguntas/")
 assert re.findall(r'<link rel="preload" href="/fonts/([a-z0-9-]+)\.woff2" as="font" type="font/woff2" crossorigin>',s)==ui_fonts+([reading_font] if reading else []),f"{rel}: precarga de fuentes"
 assert s.index('rel="preload" href="/fonts/')<s.index('rel="stylesheet" href="/site-runtime.css'),f"{rel}: las fuentes se piden antes que la hoja de estilos"
generated=sorted(p.parent.name for p in (ROOT/"preguntas").glob("*/index.html")) if (ROOT/"preguntas").exists() else []
assert generated==sorted(q["slug"] for q in questions),"preguntas/: sobran o faltan páginas"
import runpy;runpy.run_path(str(ROOT/"tools/test_conclusion.py"))  # la conclusión es literal y la misma en Python y en JavaScript
print(f"DESIGN CONTRACT PASS {len(data)} trials / {len(clusters)} active collections / evidence map / {version}")

