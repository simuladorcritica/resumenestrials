from __future__ import annotations

from pathlib import Path
from datetime import date
import html
import json
import re
import shutil
import unicodedata

ROOT = Path(__file__).resolve().parent
BASE_URL = "https://resumenestrials.com"
DATA_PATH = ROOT / "resumenes.json"
MANIFEST_PATH = ROOT / "seo-manifest.json"
SITEMAP_PATH = ROOT / "sitemap.xml"
FEED_PATH = ROOT / "feed.xml"
LLMS_PATH = ROOT / "llms.txt"
TRIALS_DIR = ROOT / "trials"

CATEGORY_PATHS = {
    "Medicina Crítica": "medicina-critica",
    "Medicina Interna": "medicina-interna",
}

# Las altas recientes pueden registrar una especialidad clínica como etiqueta
# principal. Todas ellas siguen perteneciendo al hub amplio de Medicina Interna;
# el inventario no debe quedar huérfano por depender de solo dos literales.
INTERNAL_SPECIALTIES = {
    "Cardiología",
    "Cirugía",
    "Endocrinología",
    "Enfermedades Infecciosas",
    "Gastroenterología",
    "Geriatría",
    "Hematología",
    "Infectología",
    "Medicina de Urgencias",
    "Medicina Física y Rehabilitación",
    "Nefrología",
    "Neumología",
    "Neurología",
    "Oncología",
    "Psiquiatría",
    "Reumatología",
    "VIH",
}

STOPWORDS = {
    "a", "al", "ante", "bajo", "con", "contra", "de", "del", "desde", "durante",
    "e", "el", "en", "entre", "frente", "hacia", "hasta", "la", "las", "los", "o",
    "para", "por", "que", "se", "sin", "sobre", "un", "una", "y",
}


def texto_plano(valor: object) -> str:
    texto = html.unescape(re.sub(r"<[^>]+>", " ", str(valor or "")))
    return re.sub(r"\s+", " ", texto).strip()


def recortar(valor: object, limite: int = 158) -> str:
    texto = texto_plano(valor)
    if len(texto) <= limite:
        return texto
    corte = texto[: limite + 1]
    espacio = corte.rfind(" ")
    if espacio > 100:
        corte = corte[:espacio]
    return corte.rstrip(" ,.;:") + "…"


def slugify(valor: object, limite: int = 92) -> str:
    base = unicodedata.normalize("NFKD", texto_plano(valor))
    base = "".join(c for c in base if not unicodedata.combining(c)).lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")
    if len(base) <= limite:
        return base
    base = base[: limite + 1]
    if "-" in base:
        base = base.rsplit("-", 1)[0]
    return base.strip("-")


def id_texto(valor: object) -> str:
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor if valor is not None else "").strip()


SLUGS_CONGELADOS_PATH = ROOT / "seo-slugs.json"
_SLUGS_CONGELADOS: dict | None = None


def slugs_congelados() -> dict:
    """URLs públicas ya publicadas: no cambian aunque se corrija el título."""
    global _SLUGS_CONGELADOS
    if _SLUGS_CONGELADOS is None:
        try:
            datos = json.loads(SLUGS_CONGELADOS_PATH.read_text(encoding="utf-8"))
        except FileNotFoundError:
            datos = {}
        _SLUGS_CONGELADOS = {
            str(k): (str(v.get("doi") or "").strip().lower(), slugify(v.get("slug"), 110))
            for k, v in datos.items()
            if isinstance(v, dict) and slugify(v.get("slug"), 110)
        }
    return _SLUGS_CONGELADOS


def slug_congelado(item: dict) -> str:
    """Solo aplica si el ID y el DOI coinciden con el artículo ya publicado."""
    entrada = slugs_congelados().get(id_texto(item.get("id")))
    if not entrada:
        return ""
    doi, slug = entrada
    return slug if doi and doi == str(item.get("doi") or "").strip().lower() else ""


def slug_para_item(item: dict) -> str:
    manual = slugify(item.get("slug"), 110)
    if manual:
        return manual
    trial_id = id_texto(item.get("id"))
    congelado = slug_congelado(item)
    if congelado:
        return congelado
    titulo = texto_plano(item.get("titulo"))
    if not titulo:
        return f"trial-{trial_id or 'sin-id'}"

    # Mantiene el acrónimo al principio y conserva términos clínicos útiles.
    if ":" in titulo:
        acronimo, resto = titulo.split(":", 1)
        acr = slugify(acronimo, 28)
        tokens = [t for t in re.split(r"\s+", slugify(resto, 160).replace("-", " ")) if t]
        importantes = [t for t in tokens if t not in STOPWORDS]
        cola = "-".join(importantes[:9]) or slugify(resto, 72)
        base = "-".join(x for x in [acr, cola] if x)
    else:
        base = slugify(titulo, 88)

    base = slugify(base, 96) or f"trial-{trial_id or 'sin-id'}"
    return base


def url_trial(item: dict) -> str:
    return f"{BASE_URL}/trials/{slug_para_item(item)}/"


def url_http(valor: object) -> str:
    value = str(valor or "").strip()
    return value if re.match(r"^https?://", value, re.I) else ""


def ruta_trial(item: dict) -> str:
    return f"/trials/{slug_para_item(item)}/"


def categorias(item: dict) -> list[str]:
    principal = texto_plano(item.get("especialidad_principal"))
    secundaria = texto_plano(item.get("especialidad_secundaria"))
    valores: list[str] = []

    if principal in CATEGORY_PATHS:
        valores.append(principal)
    elif principal in INTERNAL_SPECIALTIES:
        valores.append("Medicina Interna")

    # Una segunda área explícita conserva la navegación cruzada existente.
    if secundaria in CATEGORY_PATHS and secundaria not in valores:
        valores.append(secundaria)
    elif not valores and secundaria in INTERNAL_SPECIALTIES:
        valores.append("Medicina Interna")

    return valores


def fecha_humana(iso: object) -> str:
    valor = str(iso or "").strip()
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", valor)
    if not m:
        return valor
    y, mo, d = m.groups()
    meses = ["", "enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
    return f"{int(d)} de {meses[int(mo)]} de {y}"


def badge(esp: str) -> str:
    clase = "critica" if esp == "Medicina Crítica" else "interna"
    return f'<span class="badge {clase}">{html.escape(esp)}</span>'


def related(item: dict, todos: list[dict], limite: int = 4) -> list[dict]:
    esp = set(categorias(item))
    temas = set(item.get("temas") or [])

    def score(other: dict) -> int:
        if id_texto(other.get("id")) == id_texto(item.get("id")):
            return -1
        other_esp = set(categorias(other))
        other_temas = set(other.get("temas") or [])
        return 2 * len(temas & other_temas) + len(esp & other_esp)

    candidatos = [(score(o), str(o.get("fecha") or ""), o) for o in todos]
    candidatos = [x for x in candidatos if x[0] > 0]
    candidatos.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [x[2] for x in candidatos[:limite]]


def estudio_original(item: dict, original_url: str) -> dict:
    """Describe el artículo científico resumido como ScholarlyArticle (solo datos ya presentes en la ficha)."""
    doi = texto_plano(item.get("doi")).strip()
    if not doi and not original_url:
        return {}
    estudio: dict = {"@type": "ScholarlyArticle"}
    if original_url:
        estudio["url"] = original_url
    if re.fullmatch(r"10\.\d{4,9}/\S+", doi):
        estudio["identifier"] = {"@type": "PropertyValue", "propertyID": "DOI", "value": doi}
        estudio["sameAs"] = f"https://doi.org/{doi}"
    autor = texto_plano(item.get("autor")).strip()
    if autor:
        estudio["author"] = {"@type": "Person", "name": autor}
    revista = texto_plano(item.get("revista")).strip()
    if revista:
        estudio["isPartOf"] = {"@type": "Periodical", "name": revista}
    fecha = str(item.get("fecha") or "").strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha):
        estudio["datePublished"] = fecha
    return estudio


def jsonld_article(item: dict) -> str:
    canonical = url_trial(item)
    descripcion = recortar(item.get("objetivo") or item.get("hallazgo") or "Resumen crítico en español de un ensayo clínico aleatorizado.")
    cats = categorias(item)
    temas = list(item.get("temas") or [])
    about = [{"@type": "Thing", "name": n} for n in [*cats, *temas] if n]
    article = {
        "@type": "Article",
        "headline": texto_plano(item.get("titulo")),
        "description": descripcion,
        "inLanguage": "es-MX",
        "mainEntityOfPage": canonical,
        "url": canonical,
        "publisher": {
            "@type": "Organization",
            "name": "Resúmenes Trials",
            "url": f"{BASE_URL}/",
            "logo": {"@type": "ImageObject", "url": f"{BASE_URL}/logo.png"},
        },
        "author": {"@type": "Organization", "name": "Resúmenes Trials", "url": f"{BASE_URL}/"},
        "image": f"{BASE_URL}/logo.png",
    }
    if about:
        article["about"] = about
    if temas:
        article["keywords"] = temas
    original_url = url_http(item.get("original"))
    estudio = estudio_original(item, original_url)
    if estudio:
        article["isBasedOn"] = estudio
    if original_url:
        article["citation"] = original_url
    elif item.get("original"):
        article["citation"] = texto_plano(item.get("original"))

    crumbs = [
        {"@type": "ListItem", "position": 1, "name": "Inicio", "item": f"{BASE_URL}/"},
    ]
    if cats:
        cat = cats[0]
        crumbs.append({
            "@type": "ListItem",
            "position": 2,
            "name": cat,
            "item": f"{BASE_URL}/{CATEGORY_PATHS[cat]}/",
        })
    crumbs.append({
        "@type": "ListItem",
        "position": len(crumbs) + 1,
        "name": texto_plano(item.get("titulo")),
        "item": canonical,
    })
    graph = {
        "@context": "https://schema.org",
        "@graph": [article, {"@type": "BreadcrumbList", "itemListElement": crumbs}],
    }
    return json.dumps(graph, ensure_ascii=False, separators=(",", ":"))


def pagina_trial(item: dict, todos: list[dict]) -> str:
    from site_templates import document, reading
    titulo=texto_plano(item.get("titulo")) or "Resumen clínico"
    canonical=url_trial(item)
    social_image=f"{BASE_URL}/images/trials/{slug_para_item(item)}-16x9.jpg"
    descripcion=recortar(item.get("objetivo") or item.get("hallazgo") or "Resumen crítico en español de un ensayo clínico aleatorizado.")
    manifest={id_texto(r["id"]):{"path":ruta_trial(r)} for r in todos}
    metadata=f'''<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{html.escape(titulo)} | Resúmenes Trials</title>
<meta name="description" content="{html.escape(descripcion)}">
<meta name="robots" content="index,follow,max-image-preview:large,max-snippet:-1">
<link rel="canonical" href="{html.escape(canonical)}">
<link rel="alternate" type="application/atom+xml" title="Resúmenes Trials" href="{BASE_URL}/feed.xml">

<meta property="og:type" content="article">
<meta property="og:site_name" content="Resúmenes Trials">
<meta property="og:locale" content="es_MX">
<meta property="og:title" content="{html.escape(titulo)}">
<meta property="og:description" content="{html.escape(descripcion)}">
<meta property="og:url" content="{html.escape(canonical)}">
<meta property="og:image" content="{social_image}">
<meta property="og:image:alt" content="Ilustración editorial de {html.escape(titulo)}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{html.escape(titulo)}">
<meta name="twitter:description" content="{html.escape(descripcion)}">
<meta name="twitter:image" content="{social_image}">
<script type="application/ld+json">{jsonld_article(item)}</script>
<link rel="icon" type="image/png" href="/favicon.png">
<link rel="apple-touch-icon" href="/favicon.png">




</head>''' 
    return document(metadata,reading(item,manifest),ruta_trial(item),"reader")


def pagina_categoria(nombre: str, items: list[dict]) -> str:
    from site_templates import document, archive
    path=CATEGORY_PATHS[nombre]
    canonical=f"{BASE_URL}/{path}/"
    desc=f"Ensayos clínicos aleatorizados y evidencia relevante de {nombre}, resumidos críticamente en español para médicos y profesionales de la salud."
    schema = {
        "@context": "https://schema.org",
        "@type": "CollectionPage",
        "name": f"{nombre} | Resúmenes Trials",
        "description": desc,
        "url": canonical,
        "inLanguage": "es-MX",
        "mainEntity": {
            "@type": "ItemList",
            "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": texto_plano(x.get("titulo")), "url": url_trial(x)}
                for i, x in enumerate(sorted(items, key=lambda x: str(x.get("fecha") or ""), reverse=True))
            ],
        },
    }
    manifest={id_texto(r["id"]):{"path":ruta_trial(r)} for r in items}
    metadata=f'''<head><meta charset="UTF-8"><meta name="viewport" content="width=device-width,initial-scale=1.0">
<title>{html.escape(nombre)}: ensayos clínicos | Resúmenes Trials</title>
<meta name="description" content="{html.escape(desc)}"><meta name="robots" content="index,follow,max-image-preview:large">
<link rel="canonical" href="{canonical}"><meta property="og:type" content="website"><meta property="og:title" content="{html.escape(nombre)} · Resúmenes Trials"><meta property="og:description" content="{html.escape(desc)}"><meta property="og:url" content="{canonical}"><meta property="og:image" content="{BASE_URL}/logo.png">
<link rel="alternate" type="application/atom+xml" title="Resúmenes Trials" href="{BASE_URL}/feed.xml">
<script type="application/ld+json">{json.dumps(schema, ensure_ascii=False, separators=(",", ":"))}</script>
<link rel="icon" href="/favicon.png"></head>'''
    return document(metadata,archive(items,manifest,nombre,path),"/"+path+"/","archive")


def generar_sitemap(items: list[dict], categorias_contenido: dict[str, list[dict]]) -> None:
    urls = [f"{BASE_URL}/", f"{BASE_URL}/privacidad/", f"{BASE_URL}/terminos/"]
    urls.extend(f"{BASE_URL}/{CATEGORY_PATHS[n]}/" for n, xs in categorias_contenido.items() if xs)
    urls.extend(url_trial(item) for item in items)
    lineas = ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for url in urls:
        lineas.extend(["  <url>", f"    <loc>{html.escape(url)}</loc>", "  </url>"])
    lineas.append("</urlset>")
    SITEMAP_PATH.write_text("\n".join(lineas) + "\n", encoding="utf-8")


def generar_llms(items: list[dict]) -> None:
    """Índice en texto plano para buscadores con IA (formato llms.txt).

    Solo enumera páginas y metadatos bibliográficos; no copia texto clínico,
    para que ningún asistente cite un fragmento recortado fuera de contexto.
    """
    lines = [
        "# Resúmenes Trials",
        "",
        "> Resúmenes críticos en español de ensayos clínicos aleatorizados de Medicina Crítica y Medicina Interna, "
        "publicados por la Editorial EMEICRÍTICA. Cada resumen enlaza el artículo original y su DOI.",
        "",
        "Material educativo para profesionales de la salud. La referencia final es siempre el artículo publicado; "
        "al citar un dato, enlaza la página del resumen y el artículo original.",
        "",
        "## Páginas institucionales",
        "",
        f"- [Metodología]({BASE_URL}/metodologia/): cómo se seleccionan, estructuran y evalúan los estudios.",
        f"- [Editorial EMEICRÍTICA]({BASE_URL}/equipo-editorial/): quién firma, controles de verificación y correcciones.",
        f"- [Correcciones]({BASE_URL}/correcciones/): política de correcciones, estado de la auditoría editorial y correcciones publicadas.",
        f"- [Medicina Crítica]({BASE_URL}/medicina-critica/): índice de resúmenes de Medicina Crítica.",
        f"- [Medicina Interna]({BASE_URL}/medicina-interna/): índice de resúmenes de Medicina Interna.",
        f"- [Archivo]({BASE_URL}/archivo/): todos los resúmenes, con buscador y filtros.",
        f"- [Mapa de evidencia]({BASE_URL}/mapa/): todos los resúmenes por año del artículo y por tema, subespecialidad o revista.",
        "",
        "## Ediciones semanales",
        "",
        f"- [Edición actual]({BASE_URL}/): resúmenes publicados en la semana más reciente.",
    ]
    # Una edición por semana de publicación; la actual es la portada y las anteriores tienen página propia.
    from site_templates import editions, edition_range, edition_route
    for lunes, _ in reversed(editions(items)[:-1]):
        lines.append(f"- [Edición {edition_range(lunes, True)}]({BASE_URL}{edition_route(lunes)})")
    # Preguntas clínicas: cada página reúne los ensayos ya resumidos sobre una misma pregunta.
    from site_templates import load_questions, question_route
    preguntas = load_questions()
    if preguntas:
        lines += ["", "## Preguntas clínicas", ""]
        lines += [f"- [{q['pregunta']}]({BASE_URL}{question_route(q)}): ensayos resumidos sobre esta pregunta, con su resultado primario y sus diferencias de diseño." for q in preguntas]
    lines += ["", "## Resúmenes de ensayos", ""]
    def clave(item: dict) -> tuple:
        try:
            return (0, -int(str(item.get("id"))))
        except ValueError:
            return (1, id_texto(item.get("id")))
    for item in sorted(items, key=clave):
        titulo = texto_plano(item.get("titulo")).replace("[", "(").replace("]", ")")
        fuente = ", ".join(x for x in (texto_plano(item.get("revista")), texto_plano(item.get("anio"))) if x)
        lines.append(f"- [{titulo}]({url_trial(item)})" + (f": {fuente}." if fuente else ""))
    LLMS_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def fecha_editorial(item: dict) -> str:
    """Return only an explicit site publication/update date, never the study date."""
    for key in ("fecha_revision", "actualizado", "fecha_publicacion_resumen"):
        value = str(item.get(key) or "").strip()
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            try:
                date.fromisoformat(value)
            except ValueError:
                continue
            return value
    return ""


def generar_feed(items: list[dict]) -> None:
    dated = [(fecha_editorial(item), item) for item in items]
    dated = [(date, item) for date, item in dated if date]
    # Orden estable por fecha (empates en el orden de resumenes.json), igual que scripts/validate-feed.mjs.
    dated.sort(key=lambda pair: pair[0], reverse=True)
    updated = dated[0][0] if dated else "1970-01-01"
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<feed xmlns="http://www.w3.org/2005/Atom">',
        '  <title>Resúmenes Trials</title>',
        f'  <id>{BASE_URL}/</id>',
        f'  <link href="{BASE_URL}/"/>',
        f'  <link rel="self" type="application/atom+xml" href="{BASE_URL}/feed.xml"/>',
        f'  <updated>{updated}T00:00:00Z</updated>',
        '  <subtitle>Resúmenes críticos en español de ensayos clínicos.</subtitle>',
    ]
    for date, item in dated[:50]:
        canonical = url_trial(item)
        title = texto_plano(item.get("titulo"))
        description = recortar(item.get("objetivo") or item.get("hallazgo") or "Resumen crítico en español.", 300)
        lines.extend([
            '  <entry>',
            f'    <title>{html.escape(title)}</title>',
            f'    <id>{html.escape(canonical)}</id>',
            f'    <link href="{html.escape(canonical)}"/>',
            f'    <updated>{date}T00:00:00Z</updated>',
            f'    <summary>{html.escape(description)}</summary>',
            '  </entry>',
        ])
    lines.append('</feed>')
    FEED_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


DATOS_ENSAYOS_DIR = ROOT / "datos" / "ensayos"


def generar_datos_por_ensayo(items: list[dict]) -> None:
    """Un JSON pequeño por ensayo para que el lector no descargue el archivo completo.

    El lector y el PDF solo necesitan el registro que se está leyendo; en celular
    esperar resumenes.json completo dejaba los controles inactivos.
    """
    DATOS_ENSAYOS_DIR.mkdir(parents=True, exist_ok=True)
    esperados = set()
    from site_templates import conclusion, graph
    for item in items:
        trial_id = id_texto(item.get("id"))
        nombre = f"{trial_id}.json"
        esperados.add(nombre)
        registro = dict(item)
        registro["ruta"] = ruta_trial(item)
        registro["_concl"] = conclusion(item)
        if graph(item):
            registro["_graf"] = graph(item)
        contenido = json.dumps(registro, ensure_ascii=False, separators=(",", ":")) + "\n"
        destino = DATOS_ENSAYOS_DIR / nombre
        if not destino.exists() or destino.read_text(encoding="utf-8") != contenido:
            destino.write_text(contenido, encoding="utf-8")
    for viejo in DATOS_ENSAYOS_DIR.glob("*.json"):
        if viejo.name not in esperados:
            viejo.unlink()


def validar(items: object) -> list[dict]:
    if not isinstance(items, list):
        raise ValueError("resumenes.json debe contener una lista")
    ids = []
    dois = []
    slugs = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("Cada resumen debe ser un objeto")
        if "id" not in item or not item.get("titulo"):
            raise ValueError("Cada resumen debe tener id y titulo")
        ids.append(id_texto(item["id"]))
        doi = re.sub(r"^https?://(?:dx\.)?doi\.org/", "", texto_plano(item.get("doi")), flags=re.I).lower()
        if doi:
            dois.append(doi)
        slugs.append(slug_para_item(item))
    if len(ids) != len(set(ids)):
        raise ValueError("Hay IDs duplicados en resumenes.json")
    if len(dois) != len(set(dois)):
        raise ValueError("Hay DOI duplicados en resumenes.json")
    if len(slugs) != len(set(slugs)):
        raise ValueError("Hay slugs SEO duplicados; usa el campo 'slug' para resolverlos")
    return items


def main() -> None:
    with DATA_PATH.open("r", encoding="utf-8") as f:
        items = validar(json.load(f))

    TRIALS_DIR.mkdir(parents=True, exist_ok=True)

    expected_slugs = {slug_para_item(item) for item in items}
    stale = sorted(
        child.name
        for child in TRIALS_DIR.iterdir()
        if child.is_dir() and child.name not in expected_slugs
    )
    if stale:
        raise RuntimeError(
            "Hay directorios de trials obsoletos que requieren revisión manual; "
            "no se eliminaron: " + ", ".join(stale)
        )

    manifest = {}
    categorias_contenido = {nombre: [] for nombre in CATEGORY_PATHS}
    from site_templates import related_trials, related_linked
    evidencia_relacionada = related_trials(items, related_linked())

    for item in items:
        slug = slug_para_item(item)
        out = TRIALS_DIR / slug
        out.mkdir(parents=True, exist_ok=True)
        (out / "index.html").write_text(pagina_trial(item, items), encoding="utf-8")
        manifest[id_texto(item["id"])] = {
            "slug": slug,
            "path": ruta_trial(item),
            "url": url_trial(item),
            "title": texto_plano(item.get("titulo")),
            "relacionados": evidencia_relacionada.get(id_texto(item["id"]), []),
        }
        for cat in categorias(item):
            categorias_contenido[cat].append(item)

    for nombre, path in CATEGORY_PATHS.items():
        out = ROOT / path
        out.mkdir(exist_ok=True)
        (out / "index.html").write_text(pagina_categoria(nombre, categorias_contenido[nombre]), encoding="utf-8")

    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    generar_datos_por_ensayo(items)
    generar_sitemap(items, categorias_contenido)
    generar_feed(items)
    generar_llms(items)
    print(f"SEO generado: {len(items)} trials, {sum(bool(v) for v in categorias_contenido.values())} categorías, sitemap.xml, feed.xml y llms.txt.")


if __name__ == "__main__":
    main()
