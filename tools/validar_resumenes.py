#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Revisión editorial automática de resumenes.json — Resumenes Trials.

Comprueba, entrada por entrada, que cada resumen respete el formato de la casa
(plantillas prompt_ECA_largo_v11 y prompt_ECA_mediano_bot_v3) y que no haya
errores que rompan la página o las descargas de PDF.

Uso:
    python3 validar_resumenes.py [ruta_al_json]        # por defecto: resumenes.json
    python3 validar_resumenes.py --json out.json       # además vuelca informe JSON

Código de salida: 0 si no hay ERRORES; 1 si hay al menos un ERROR.
Las ADVERTENCIAS nunca cambian el código de salida (son para tu criterio).
"""

import sys, os, re, json, unicodedata, argparse, hashlib, html
from datetime import date

# ----------------------------------------------------------------------------
# Canon del esquema y de las secciones (derivado del archivo en vivo + plantillas)
# ----------------------------------------------------------------------------
CAMPOS = [
    "id", "titulo", "autor", "revista", "anio", "fecha", "registro", "doi",
    "financiacion", "original", "especialidad_principal",
    "especialidad_secundaria", "temas", "tipo_estudio",
    "objetivo", "hallazgo", "cuerpo", "corto",
]

# Campos opcionales al final de cada entrada, en este orden (fechas AAAA-MM-DD, hora del
# centro de México):
# - fecha_publicacion_resumen: día en que el resumen se publicó en la web.
# - fecha_revision: día de la última corrección publicada de su contenido.
# Alimentan datePublished/dateModified, «Última revisión», sitemap y feed.
CAMPOS_OPCIONALES_FINALES = ["fecha_publicacion_resumen", "fecha_revision"]

SECCIONES_CUERPO = [
    "Referencia y registro",
    "Pregunta de investigación",
    "Diseño metodológico",
    "Población estudiada",
    "Desenlaces",
    "Resultados",
    "Cálculos derivados del artículo",   # opcional: se omite si no aporta
    "Evaluación crítica del riesgo de sesgo",
    "Conclusión",
]
CUERPO_OPCIONAL = {"Cálculos derivados del artículo"}
# Alias editorial explícito: conserva el contenido visible de resúmenes que nombran
# el mismo bloque clínico con la aclaración metodológica “(PICO)”, sin relajar el
# orden ni aceptar encabezados arbitrarios.
SECCIONES_CUERPO_ALIAS = {
    "pregunta de investigación (pico)": "pregunta de investigación",
}

SECCIONES_CORTO = [
    "Objetivo", "Población e intervención", "Diseño", "Resultados",
    "Seguridad", "Conclusión", "Aplicación clínica",
]

AREAS = {"Medicina Crítica", "Medicina Interna"}
SUBESPECIALIDADES = {
    "Cardiología", "Cirugía", "Endocrinología", "Enfermedades Infecciosas",
    "Gastroenterología", "Geriatría", "Hematología", "Infectología",
    "Medicina de Urgencias", "Medicina Física y Rehabilitación", "Nefrología",
    "Neumología", "Neurología", "Oncología", "Oftalmología", "Psiquiatría", "Reumatología", "VIH",
}
ESPECIALIDADES = AREAS | SUBESPECIALIDADES | {""}
TAGS_PERMITIDAS = {"h2", "p", "strong", "em"}

# Factor de impacto de referencia (JCR Clarivate). Se comprueba consistencia
# por revista y se avisa si aparece un valor distinto para la misma revista.
IF_REFERENCIA = {
    "NEJM": "84.5",
    "Intensive Care Med": "22.0",  # JIF 2025 (JCR 2026); antes 21.2 (JIF 2024)
    "Critical Care": "11.4",
    "Lancet Respir Med": "34.7",  # JIF 2025 (JCR 2026); antes 32.8 (JIF 2024)
}

EMOJI = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F0FF"
    "\U0001F900-\U0001F9FF\U00002B00-\U00002BFF\U0000FE00-\U0000FE0F]",
    flags=re.UNICODE,
)

SIGNIFICACION_RE = re.compile(r"\bsignificación\b", re.I)
SIGNIFICACION_SIN_TILDE_RE = re.compile(r"\bsignificacion\b", re.I)
CONTEXTO_ESTADISTICO_RE = re.compile(
    r"\bestad[ií]stic\w*\b|"
    r"\bvalor\s+p\b|"
    r"\bp\s*(?:=|<|>|≤|≥)\s*\d|"
    r"\b(?:ic|intervalo\s+de\s+confianza)\s*(?:del\s*)?95\s*%|"
    r"\b(?:hip[oó]tesis|alfa|alpha)\b",
    re.I,
)
NOREPINEFRINA_RE = re.compile(r"\bnorepinefrina\b", re.I)
EQUIVALENCIA_CATECOLAMINAS_INCORRECTA_RE = re.compile(
    r"\b(?:norepinefrina|noradrenalina)\b\s*"
    r"(?:\(\s*|=\s*|[,;:]?\s*(?:es\s+decir,?|tambi[eé]n\s+llamada?|es)\s+)"
    r"(?:adrenalina|epinefrina)\b|"
    r"\b(?:adrenalina|epinefrina)\b\s*"
    r"(?:\(\s*|=\s*|[,;:]?\s*(?:es\s+decir,?|tambi[eé]n\s+llamada?|es)\s+)"
    r"(?:norepinefrina|noradrenalina)\b",
    re.I,
)
REFERENCIA_SUPLEMENTARIA_VALIDA_RE = re.compile(
    r"\b(?:material|archivo|documento|tabla|figura|ap[eé]ndice|anexo)s?\s+"
    r"suplementari[oa]s?\s+"
    r"(?:n[.º°]\s*)?s?\d+[a-z]?"
    r"(?:\s*(?:,|y|e|a|[-–])\s*s?\d+[a-z]?)*\b",
    re.I,
)
REFERENCIA_DOCUMENTAL_RE = re.compile(
    r"\b(?:tabla|figura|ap[eé]ndice|suplement\w*|anexo)s?\s*"
    r"(?:s?\d+[a-z]?|_{2,}|x{2,})\b",
    re.I,
)

# ----------------------------------------------------------------------------
# Utilidades
# ----------------------------------------------------------------------------
def strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def h2_titulos(html: str):
    return [
        re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", x)).strip()
        for x in re.findall(r"<h2[^>]*>(.*?)</h2>", html or "", flags=re.I | re.S)
    ]

def norm(s: str) -> str:
    return unicodedata.normalize("NFC", (s or "").strip()).lower()

def norm_seccion(s: str) -> str:
    n = norm(s)
    return SECCIONES_CUERPO_ALIAS.get(n, n)

def run_comun_mas_largo(a: str, b: str):
    """Fragmento contiguo (a nivel de palabra) más largo compartido: la frase ancla."""
    A, B = a.split(), b.split()
    if not A or not B:
        return 0, ""
    best, bi = 0, 0
    prev = [0] * (len(B) + 1)
    for i in range(1, len(A) + 1):
        cur = [0] * (len(B) + 1)
        ai = A[i - 1].lower()
        for j in range(1, len(B) + 1):
            if ai == B[j - 1].lower():
                cur[j] = prev[j - 1] + 1
                if cur[j] > best:
                    best, bi = cur[j], i
        prev = cur
    return best, " ".join(A[bi - best:bi])

def es_lista_ordenada_valida(got, canon, opcionales):
    """Conserva todas las secciones obligatorias en orden.

    Las secciones opcionales pueden aparecer antes o después de la evaluación
    crítica: ambas variantes históricas son válidas y no cambian el contenido.
    """
    opcionales_norm = {norm_seccion(sec) for sec in opcionales}
    got_obligatorias = [norm_seccion(sec) for sec in got if norm_seccion(sec) not in opcionales_norm]
    canon_obligatorias = [norm_seccion(sec) for sec in canon if norm_seccion(sec) not in opcionales_norm]
    return got_obligatorias == canon_obligatorias

def _se_superponen(a, b):
    return a[0] < b[1] and b[0] < a[1]

def _uso_estadistico_de_significacion(texto, coincidencia):
    """Exige evidencia estadística cerca del término, no una lista de IDs."""
    inicio = max(0, coincidencia.start() - 120)
    fin = min(len(texto), coincidencia.end() + 120)
    return bool(CONTEXTO_ESTADISTICO_RE.search(texto[inicio:fin]))

def validar_estilo_lexico(campos_texto, H, idn):
    """Separa variantes válidas, usos ambiguos y errores inequívocos."""
    blob = strip_html(" ".join(str(v or "") for v in campos_texto.values()))
    low = blob.lower()

    if SIGNIFICACION_SIN_TILDE_RE.search(blob):
        H.error(idn, '"significacion" debe escribirse con tilde: "significación"')

    usos_significacion = list(SIGNIFICACION_RE.finditer(blob))
    if usos_significacion:
        ambiguos = [m for m in usos_significacion if not _uso_estadistico_de_significacion(blob, m)]
        if ambiguos:
            H.error(idn, 'uso ambiguo de "significación" sin contexto estadístico verificable')
        else:
            H.aviso(
                idn,
                '"significación" es una variante estadística válida; revisar solo si se desea uniformidad terminológica',
            )

    if EQUIVALENCIA_CATECOLAMINAS_INCORRECTA_RE.search(blob):
        H.error(idn, 'equipara incorrectamente norepinefrina/noradrenalina con adrenalina/epinefrina')
    elif NOREPINEFRINA_RE.search(blob):
        H.aviso(
            idn,
            '"norepinefrina" es una denominación médica válida; revisar solo si se desea uniformidad con "noradrenalina"',
        )

    if "citescore" in low:
        H.error(idn, 'menciona "CiteScore" (usar solo JIF de Clarivate/JCR)')
    if EMOJI.search(blob):
        H.error(idn, "contiene emoji o icono")
    for c, s in campos_texto.items():
        if re.search(r"\s—\s", str(s or "")):
            H.aviso(idn, f'guion largo usado como conector en "{c}"')
            break

    referencias_validas = [m.span() for m in REFERENCIA_SUPLEMENTARIA_VALIDA_RE.finditer(blob)]
    referencias_ambiguas = [
        m for m in REFERENCIA_DOCUMENTAL_RE.finditer(blob)
        if not any(_se_superponen(m.span(), span) for span in referencias_validas)
    ]
    for marcador in ("consultar aparte", "como ya se dijo"):
        if marcador in low:
            H.error(idn, f'texto de plantilla publicado: "{marcador}"')
    for marcador in ("[ID]", "TODO", "XXX", "PENDIENTE"):
        if re.search(r"(?<![\w\[])" + re.escape(marcador) + r"(?![\w\]])", blob) if marcador != "[ID]" else marcador in blob:
            H.error(idn, f'texto de plantilla publicado: "{marcador}"')
    if referencias_ambiguas:
        H.error(
            idn,
            f'referencia documental incorrecta o ambigua: "{referencias_ambiguas[0].group(0)}"',
        )

# ----------------------------------------------------------------------------
# Validación de una entrada
# ----------------------------------------------------------------------------
class Hallazgos:
    def __init__(self):
        self.errores = []
        self.avisos = []
    def error(self, idn, msg): self.errores.append((idn, msg))
    def aviso(self, idn, msg): self.avisos.append((idn, msg))

def cifras(s):
    """Cifras del texto visible; quita el espacio de millares."""
    t = re.sub(r"(?<=\d)[ \u202f\u00a0](?=\d{3}\b)", "", html.unescape(re.sub(r"<[^>]+>", " ", s or "")))
    return {float(x.replace(",", ".")): x for x in re.findall(r"(?<![\w.])\d+(?:[.,]\d+)?(?![\w]|[.,]\d)", t)}


ULTIMO_SIN_CONSTANCIA = 452  # los publicados antes de exigir la constancia (2026-12-23)
CONSTANCIAS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "revisiones_publicacion.json")


def huella(e):
    """La misma huella que control_publicacion.py: todo menos el id y la fecha en que se publicó el resumen."""
    limpio = {k: v for k, v in e.items() if k not in ("id", "fecha_publicacion_resumen")}
    return hashlib.sha256(json.dumps(limpio, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def validar_constancia(e, H, idn, constancias):
    """Un resumen nuevo solo entra con la constancia de su segunda revisión, hecha sobre este mismo texto."""
    if not isinstance(idn, int) or idn <= ULTIMO_SIN_CONSTANCIA:
        return
    c = constancias.get(str(idn))
    if not c:
        H.error(idn, "falta la constancia de la segunda revisión (tools/revisiones_publicacion.json)")
    elif not e.get("fecha_revision") and c.get("huella") != huella(e):
        H.error(idn, "el texto no es el que pasó la segunda revisión")


def validar_contenido(e, H, idn):
    """Lo que la forma no ve: cifras del breve o del hallazgo ausentes del cuerpo, secciones vacías, datos que faltan."""
    del_cuerpo = cifras(e.get("cuerpo"))
    for campo in ("hallazgo", "corto"):
        sueltas = [t for v, t in cifras(e.get(campo)).items() if v not in del_cuerpo]
        if sueltas:
            H.error(idn, f"{campo}: cifras que no están en el cuerpo: {sorted(sueltas)}")
    for campo in ("cuerpo", "corto"):
        for titulo, texto in re.findall(r"<h2>(.*?)</h2>(.*?)(?=<h2>|$)", e.get(campo) or "", re.S):
            if len(strip_html(texto).split()) < 6:
                H.error(idn, f"{campo}: la sección «{strip_html(titulo)}» está vacía")
    for campo in ("financiacion", "tipo_estudio", "temas", "registro"):
        if not e.get(campo):
            H.error(idn, f"falta el dato de «{campo}»")
    if str(e.get("fecha") or "") > date.today().isoformat():
        H.error(idn, f"fecha del artículo en el futuro: {e.get('fecha')}")


def validar_entrada(e, H, if_vistos):
    idn = e.get("id", "?")

    # --- Esquema: campos exactos y en orden ---
    claves = list(e.keys())
    finales = claves[len(CAMPOS):]
    if finales == [c for c in CAMPOS_OPCIONALES_FINALES if c in finales]:
        claves = claves[:len(CAMPOS)]
    elif claves[:len(CAMPOS)] == CAMPOS and sorted(finales) == sorted(set(finales) & set(CAMPOS_OPCIONALES_FINALES)):
        H.error(idn, f"orden de campos finales incorrecto: {finales} (debe ser {CAMPOS_OPCIONALES_FINALES})")
        claves = claves[:len(CAMPOS)]
    if claves != CAMPOS:
        faltan = [c for c in CAMPOS if c not in claves]
        sobran = [c for c in claves if c not in CAMPOS]
        if faltan: H.error(idn, f"faltan campos: {faltan}")
        if sobran: H.error(idn, f"campos no esperados: {sobran}")
        if not faltan and not sobran:
            H.error(idn, f"orden de campos incorrecto: {claves}")

    fechas_editoriales = {}
    for campo in CAMPOS_OPCIONALES_FINALES:
        if campo not in e:
            continue
        fp = e.get(campo)
        if not isinstance(fp, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fp):
            H.error(idn, f"'{campo}' debe ser AAAA-MM-DD: {fp!r}")
            continue
        try:
            fd = date.fromisoformat(fp)
        except ValueError:
            H.error(idn, f"'{campo}' no es una fecha válida: {fp!r}")
            continue
        if fd > date.today():
            H.error(idn, f"'{campo}' está en el futuro: {fp}")
        fechas_editoriales[campo] = fd
    if ("fecha_publicacion_resumen" in fechas_editoriales and "fecha_revision" in fechas_editoriales
            and fechas_editoriales["fecha_revision"] < fechas_editoriales["fecha_publicacion_resumen"]):
        H.error(idn, "'fecha_revision' es anterior a 'fecha_publicacion_resumen'")

    # --- Tipos y coherencia de fechas ---
    if not isinstance(e.get("anio"), int):
        if str(e.get("anio", "")).isdigit():
            H.error(idn, f"'anio' está almacenado como texto: {e.get('anio')!r}")
        else:
            H.error(idn, f"'anio' no es entero: {e.get('anio')!r}")
    f = e.get("fecha", "")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", f or ""):
        if re.search(r"\b(?:19|20)\d{2}\b", str(f or "")):
            H.error(idn, f"'fecha' no está en formato AAAA-MM-DD (usa la fecha electrónica): {f!r}")
        else:
            H.error(idn, f"'fecha' no contiene un año reconocible: {f!r}")
    else:
        try:
            y, m, dd = map(int, f.split("-"))
            date(y, m, dd)
            if isinstance(e.get("anio"), int) and e["anio"] != y:
                H.error(idn, f"'anio' ({e['anio']}) no coincide con el año de 'fecha' ({y})")
        except ValueError:
            H.error(idn, f"'fecha' no es una fecha válida: {f!r}")

    # --- Campos obligatorios no vacíos ---
    for c in ("titulo", "autor", "revista", "doi", "original", "objetivo",
              "hallazgo", "cuerpo", "corto", "especialidad_principal"):
        if not str(e.get(c, "")).strip():
            H.error(idn, f"campo obligatorio vacío: '{c}'")
    if not str(e.get("registro", "")).strip():
        H.aviso(idn, "'registro' vacío (¿ensayo sin NCT?)")

    # --- Especialidad ---
    if e.get("especialidad_principal") not in ESPECIALIDADES - {""}:
        H.error(idn, f"especialidad_principal fuera de catálogo: {e.get('especialidad_principal')!r}")
    if e.get("especialidad_secundaria") not in ESPECIALIDADES:
        H.error(idn, f"especialidad_secundaria fuera de catálogo: {e.get('especialidad_secundaria')!r}")

    # --- DOI ---
    doi = str(e.get("doi", ""))
    if doi and (" " in doi or not doi.lower().startswith("10.")):
        H.aviso(idn, f"'doi' con forma inusual: {doi!r}")

    # --- Revista: abreviatura canónica (NEJM, nunca el nombre largo) ---
    if re.search(r"new england journal", str(e.get("revista", "")), re.I):
        H.error(idn, f"'revista' debe ser la abreviatura 'NEJM', no {e.get('revista')!r}")

    # --- Título: "ACRÓNIMO: traducción fiel del título oficial" ---
    # Sin acrónimo reportado por el artículo, el título es solo la traducción
    # fiel del título oficial (no se inventa acrónimo).
    tit = str(e.get("titulo", ""))
    m = re.match(r"^([^:]+):\s+(.+)$", tit)
    if not m:
        if not tit[:1].isupper():
            H.aviso(idn, f"'titulo' sin acrónimo debe empezar en mayúscula: {tit!r}")
    else:
        desc = m.group(2)
        primera = desc.lstrip()[:1]
        if primera and primera.isupper():
            H.aviso(idn, f"descripción del título empieza en mayúscula: “…: {desc[:40]}…”")

    # --- Secciones del cuerpo (títulos exactos y en orden; sección 8 opcional) ---
    ct = h2_titulos(e.get("cuerpo", ""))
    if not es_lista_ordenada_valida(ct, SECCIONES_CUERPO, CUERPO_OPCIONAL):
        # detalle: ¿algún título mal escrito?
        malos = [t for t in ct if all(norm_seccion(t) != norm_seccion(s) for s in SECCIONES_CUERPO)]
        if malos:
            H.error(idn, f"cuerpo: títulos de sección no canónicos: {malos}")
        else:
            H.error(idn, f"cuerpo: secciones incompletas o desordenadas: {ct}")

    # --- Secciones del corto (7 exactas, en orden) ---
    st = h2_titulos(e.get("corto", ""))
    if [norm(x) for x in st] != [norm(x) for x in SECCIONES_CORTO]:
        H.error(idn, f"corto: secciones deben ser {SECCIONES_CORTO}, hay {st}")

    validar_contenido(e, H, idn)

    # --- Longitud del corto (250–300 objetivo, tope 400) ---
    palabras = len(strip_html(e.get("corto", "")).split())
    if palabras > 400:
        H.error(idn, f"corto excede el tope de 400 palabras ({palabras})")
    elif palabras < 250:
        H.error(idn, f"corto por debajo de 250 palabras ({palabras})")

    # --- Frase ancla: fragmento contiguo compartido corto <-> cuerpo ---
    n_ancla, frag = run_comun_mas_largo(
        strip_html(e.get("corto", "")), strip_html(e.get("cuerpo", "")))
    if n_ancla < 8:
        H.error(idn, f"frase ancla ausente o no idéntica (fragmento común de solo {n_ancla} palabras)")

    # --- Reglas de estilo y léxico sobre el texto visible ---
    campos_texto = {c: e.get(c, "") for c in ("objetivo", "hallazgo", "cuerpo", "corto")}
    validar_estilo_lexico(campos_texto, H, idn)

    # --- HTML: etiquetas permitidas y '<' sin escapar (rompe render/PDF) ---
    for c in ("cuerpo", "corto"):
        s = e.get(c, "")
        # Etiquetas HTML reales (empiezan con letra) fuera del set preferido -> aviso
        for tag in re.findall(r"</?([A-Za-z]\w*)", s):
            if tag.lower() not in TAGS_PERMITIDAS:
                H.aviso(idn, f'{c}: etiqueta HTML no permitida: <{tag}>')
        if re.search(r"<(?:h2|p|strong|em)\s+[^>]+>", s, flags=re.I):
            H.error(idn, f"{c}: las etiquetas clínicas no deben contener atributos")
        # '<' seguido de algo que no es letra, '/' ni '!' -> signo matemático sin escapar.
        # Nota: los navegadores modernos y jsPDF lo toleran (se ve bien y el PDF conserva
        # el texto), pero es HTML inválido y rompe cualquier extracción por regex
        # (newsletter, RSS, SEO). Conviene escribir &lt; o "menor de".
        for mm in re.finditer(r"<(?![/!A-Za-z])", s):
            ctx = re.sub(r"\s+", " ", s[max(0, mm.start() - 18):mm.start() + 12])
            H.aviso(idn, f'{c}: "<" sin escapar (HTML inválido; usa &lt; o "menor de"): …{ctx}…')

    original = str(e.get("original", ""))
    if original and not re.fullmatch(r"https://[^\s]+", original):
        H.error(idn, "'original' no es una URL HTTPS absoluta (el botón 'Ver artículo original' no funcionaría)")

    # --- Factor de impacto: consistencia por revista ---
    for v in re.findall(r"factor de impacto de ([\d.]+)", e.get("cuerpo", "")):
        rev = e.get("revista", "")
        if_vistos.setdefault(rev, set()).add(v)
        ref = IF_REFERENCIA.get(rev)
        if ref and v != ref:
            H.aviso(idn, f'factor de impacto {v} para {rev} distinto del de referencia ({ref})')
        if "journal citation reports" not in e.get("cuerpo", "").lower():
            H.aviso(idn, "menciona factor de impacto sin citar el Journal Citation Reports de Clarivate")

# ----------------------------------------------------------------------------
# Validación del conjunto
# ----------------------------------------------------------------------------
def validar(data):
    H = Hallazgos()
    if not isinstance(data, list):
        H.error("-", "el archivo raíz no es una lista JSON")
        return H, {}
    ids = [e.get("id") for e in data]
    if len(ids) != len(set(ids)):
        vistos, dup = set(), set()
        for i in ids:
            (dup if i in vistos else vistos).add(i)
        H.error("-", f"IDs duplicados: {sorted(dup)}")
    enteros = [i for i in ids if isinstance(i, int)]
    if enteros:
        faltan = sorted(set(range(1, max(enteros) + 1)) - set(enteros))
        if faltan:
            H.aviso("-", f"huecos en la secuencia de IDs: {faltan}")
    constancias = {}
    if os.path.exists(CONSTANCIAS):
        with open(CONSTANCIAS, encoding="utf-8") as f:
            constancias = json.load(f)
    if_vistos = {}
    for e in sorted(data, key=lambda x: x.get("id", 0)):
        validar_entrada(e, H, if_vistos)
        validar_constancia(e, H, e.get("id"), constancias)
    for rev, vs in if_vistos.items():
        if len(vs) > 1:
            # Es metadato bibliográfico protegido: se señala para revisión, pero no
            # debe bloquear la publicación ni inducir una reescritura automática.
            H.aviso("-", f"factor de impacto inconsistente para {rev}: {sorted(vs)}")
    return H, if_vistos

# ----------------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Revisión editorial de resumenes.json")
    ap.add_argument("ruta", nargs="?", default="resumenes.json")
    ap.add_argument("--json", dest="salida_json", default=None,
                    help="ruta para volcar el informe en JSON")
    args = ap.parse_args()

    if not os.path.exists(args.ruta):
        print(f"No existe el archivo: {args.ruta}", file=sys.stderr)
        sys.exit(2)
    try:
        data = json.load(open(args.ruta, encoding="utf-8"))
    except json.JSONDecodeError as ex:
        print(f"ERROR: JSON malformado ({ex})", file=sys.stderr)
        sys.exit(1)

    H, _ = validar(data)

    print("=" * 64)
    print(f"  Revisión editorial — {args.ruta}")
    print(f"  Entradas: {len(data)}  |  Errores: {len(H.errores)}  |  Avisos: {len(H.avisos)}")
    print("=" * 64)
    if H.errores:
        print("\nERRORES (rompen el formato o la página/PDF — hay que corregir):")
        for idn, m in H.errores:
            print(f"  [id {idn}] {m}")
    if H.avisos:
        print("\nAVISOS (a tu criterio):")
        for idn, m in H.avisos:
            print(f"  [id {idn}] {m}")
    if not H.errores and not H.avisos:
        print("\nTodo en orden. Ningún problema detectado.")

    if args.salida_json:
        informe = {
            "archivo": args.ruta,
            "entradas": len(data),
            "errores": [{"id": i, "mensaje": m} for i, m in H.errores],
            "avisos": [{"id": i, "mensaje": m} for i, m in H.avisos],
        }
        json.dump(informe, open(args.salida_json, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=2)

    sys.exit(1 if H.errores else 0)

if __name__ == "__main__":
    main()
