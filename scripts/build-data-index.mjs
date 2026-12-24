// Índice ligero para listas, búsqueda, filtros y recomendaciones.
// Contiene cada registro sin `cuerpo` ni `corto` (el ~90 % del peso), más:
//   _sub  subespecialidad inferida (specialty-classification.js, que usa el cuerpo)
//   _fin  la financiación en tres renglones para la ficha de las tarjetas (quién pagó, papel de la
//         empresa, conflictos de interés), de financiacion-breve.json. Cuando la hay, el registro
//         no lleva `financiacion`: el texto completo está en la página del resumen.
//   _concl la conclusión de la versión breve, literal (lo que más se ve en la tarjeta)
//   _graf el gráfico del resultado principal (resultados.json), ya dibujado; solo en los ensayos que lo tienen.
//         También sale en datos/graficos.json, de donde lo toma site_templates.py.
// El texto completo de cada ensayo vive en datos/ensayos/<id>.json.
import fs from 'node:fs';
import vm from 'node:vm';
import crypto from 'node:crypto';
import { fileURLToPath } from 'node:url';

const ROOT = fileURLToPath(new URL('..', import.meta.url));
const ENTITIES = { amp: '&', lt: '<', gt: '>', quot: '"', apos: "'", nbsp: ' ' };

export function plain(html) {
  return String(html ?? '').replace(/<[^>]*>/g, '').replace(/&(#x[0-9a-f]+|#\d+|[a-z]+);/gi, (m, e) => {
    if (e[0] === '#') return String.fromCodePoint(e[1].toLowerCase() === 'x' ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10));
    return ENTITIES[e.toLowerCase()] ?? m;
  });
}

// Huella del texto de financiación para el que se escribió cada ficha breve (la misma de tools/financiacion_breve.py).
export function fundingDigest(text) {
  return crypto.createHash('sha256').update(String(text ?? ''), 'utf8').digest('hex').slice(0, 12);
}

export function loadBriefs() {
  const file = ROOT + 'financiacion-breve.json';
  return fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')).fichas || {} : {};
}

export function loadClassifier() {
  const context = { globalThis: {} };
  context.globalThis = context;
  vm.runInNewContext(fs.readFileSync(new URL('../specialty-classification.js', import.meta.url), 'utf8'), context);
  return context.SpecialtyClassification;
}

const CONCLUSION_LEAD = /^(?:Dicho en pocas palabras,|En pocas palabras,|En resumen,|En una frase,|Lo esencial:|La idea para recordar:|Recuerde esto:|Así,)\s*/;
// Frase de cierre de la versión breve, literal. Misma regla que conclusion() de site_templates.py (tools/test_conclusion.py).
export function conclusion(record) {
  const body = /<h2[^>]*>\s*Conclusi[oó]n[^<]*<\/h2>\s*<p[^>]*>([\s\S]*?)<\/p>/.exec(String(record.corto ?? ''))?.[1] ?? '';
  const parts = /^([\s\S]*?)<strong>([\s\S]*?)<\/strong>([\s\S]*)$/.exec(body);
  if (!parts) return '';
  const [before, bold, after] = parts.slice(1).map(plain);
  const lead = before.split(/(?<=\.)\s+/).at(-1).replace(CONCLUSION_LEAD, '');
  const tail = bold.trimEnd().endsWith('.') ? '' : /^[\s\S]*?(?:\.(?=\s|$)|$)/.exec(after)[0];
  const text = (lead + bold + tail).replace(/\s+/g, ' ').trim();
  return text.slice(0, 1).toUpperCase() + text.slice(1);
}

// Gráfico del resultado principal (resultados.json, decisión del editor, 21-dic-2026). Cada fila lleva la cita literal del
// resumen de donde salen sus tres cifras. Si el resumen cambia y la cita ya no está, el gráfico deja de salir: nunca
// enseña una cifra que el texto no dice.
export function loadResults() {
  const file = ROOT + 'resultados.json';
  return fs.existsSync(file) ? JSON.parse(fs.readFileSync(file, 'utf8')) : [];
}
const escape = (text) => String(text).replace(/[&<>'"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[c]));
const signed = (text) => String(text).replace(/^-/, '−');
// Con enteros = true también lee cifras sin decimales («−3 puntos; −10 a 3»), sin contar los porcentajes como «IC 95%».
export const citedNumbers = (quote, enteros = false) => (String(quote).match(enteros ? /(?:menos |[-−])?\d+(?:\.\d+)?(?![\d.]*\s?%)/g : /(?:menos |[-−])?\d+\.\d+/g) || []).map((n) => n.replace(/^(?:menos |−)/, '-'));
const cites = (quote, test) => [false, true].some((enteros) => test(citedNumbers(quote, enteros)));
export function resultIsCurrent(result, record) {
  const text = plain(record?.hallazgo) + '\n' + plain(record?.cuerpo);
  return !!record && result.filas.every((row) => text.includes(row.cita)
    && cites(row.cita, (n) => n.length >= 3 && n[0] === row.valor && n.at(-2) === row.inferior && n.at(-1) === row.superior))
    && (!result.margen || (text.includes(result.margen.cita) && cites(result.margen.cita, (n) => n.includes(result.margen.valor))))
    && (!result.nota || text.includes(result.nota));
}
// 1, 2 y 5 en cada década, de 0.0001 a 50000.
const STEPS = Array.from({ length: 9 }, (_, i) => [1, 2, 5].map((n) => Number(`${n}e${i - 4}`))).flat();
function axis(result) {
  const all = result.filas.flatMap((r) => [+r.inferior, +r.superior]).concat(result.margen ? +result.margen.valor : []);
  const ratio = result.tipo === 'razon', zero = ratio ? 1 : 0, low = Math.min(...all, zero), high = Math.max(...all, zero);
  if (ratio) {
    const from = STEPS.filter((s) => s < 1 && s <= low).at(-1), to = STEPS.find((s) => s > 1 && s >= high);
    const all = STEPS.filter((s) => s >= from && s <= to);
    // Con un intervalo muy amplio se rotulan solo las décadas, para que los números no se pisen.
    return { zero, ticks: all.length > 6 ? all.filter((s) => s === from || s === to || Number.isInteger(Math.round(Math.log10(s) * 1e6) / 1e6)) : all, at: (v) => (Math.log(v) - Math.log(from)) / (Math.log(to) - Math.log(from)) };
  }
  const step = STEPS.find((s) => (high - low) / s <= 4), from = Math.min(Math.floor(low / step), -1), to = Math.max(Math.ceil(high / step), 1);
  return { zero, ticks: Array.from({ length: to - from + 1 }, (_, i) => +((from + i) * step).toFixed(4)), at: (v) => (v / step - from) / (to - from) };
}
export function graph(result) {
  const { zero, ticks, at } = axis(result), x = (v) => (4 + 92 * at(v)).toFixed(1) + '%', rows = result.filas, named = rows.length > 1;
  const top = result.margen ? 18 : 0, pitch = named ? 40 : 26, bottom = top + rows.length * pitch;
  const line = (x1, y1, x2, y2, extra = '') => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}"${extra}/>`;
  const label = (row) => `${named ? row.grupo + ': ' : ''}${result.medida} ${signed(row.valor)} (${result.intervalo || 'IC 95%'}, ${signed(row.inferior)}\u00a0a\u00a0${signed(row.superior)})`;
  let art = line(x(zero), top, x(zero), bottom, ' class="ev-ref"');
  if (result.margen) art += line(x(+result.margen.valor), top, x(+result.margen.valor), bottom, ' class="ev-ref"') + `<text x="${x(+result.margen.valor)}" y="12" text-anchor="middle">Margen ${signed(result.margen.valor)}</text>`;
  rows.forEach((row, i) => {
    const y = top + i * pitch + (named ? 28 : 13), a = x(+row.inferior), b = x(+row.superior);
    if (named) art += `<text x="0" y="${y - 13}">${escape(row.grupo)}</text>`;
    art += line(a, y, b, y) + line(a, y - 5, a, y + 5) + line(b, y - 5, b, y + 5) + `<circle cx="${x(+row.valor)}" cy="${y}" r="5.5"/>`;
  });
  if (/NaN|undefined/.test(art)) throw Error(`resultados.json: el ensayo ${result.id} tiene cifras fuera de la escala del gráfico`);
  art += ticks.map((t) => `<text x="${x(t)}" y="${bottom + 16}" text-anchor="middle">${signed(t)}</text>`).join('');
  return `<div class="ev-graf"><b>${escape(result.desenlace)}</b><svg width="100%" height="${bottom + 20}" role="img" aria-label="${escape(result.desenlace + '. ' + rows.map(label).join('; ') + '. Sin efecto: ' + zero + '.')}">${art}</svg>`
    + `<div class="ev-graf-side"><span>${escape(result.sentido[0])}</span><span>${escape(result.sentido[1])}</span></div>`
    + rows.map((row) => `<div>${escape(label(row))}</div>`).join('') + (result.nota ? `<div>${escape(result.nota)}</div>` : '') + '</div>';
}
export function buildGraphs(records, results = loadResults()) {
  const byId = new Map(records.map((r) => [String(r.id), r]));
  return Object.fromEntries(results.filter((r) => resultIsCurrent(r, byId.get(String(r.id)))).map((r) => [String(r.id), graph(r)]));
}

export function buildIndex(records, classifier = loadClassifier(), briefs = loadBriefs(), graphs = buildGraphs(records)) {
  return records.map((record) => {
    const { cuerpo, corto, ...fields } = record;
    const drawing = graphs[String(record.id)], rest = { ...fields, _concl: conclusion(record), ...(drawing ? { _graf: drawing } : {}) };
    const result = classifier.classify(record);
    const sub = result?.specialty === classifier.REVIEW ? '' : result?.specialty || '';
    // La ficha breve solo vale para el texto con el que se escribió: si el resumen cambió, o todavía no tiene la suya,
    // la tarjeta muestra la financiación completa, como antes.
    const brief = briefs[String(record.id)];
    if (brief && brief.de === fundingDigest(record.financiacion)) {
      const { financiacion, ...short } = rest;
      return { ...short, _sub: sub, _fin: [brief.pago, brief.papel, brief.conflictos] };
    }
    return { ...rest, _sub: sub };
  });
}

export function writeIndex() {
  const records = JSON.parse(fs.readFileSync(ROOT + 'resumenes.json', 'utf8'));
  const index = buildIndex(records);
  fs.mkdirSync(ROOT + 'datos', { recursive: true });
  const target = ROOT + 'datos/indice.json';
  const text = JSON.stringify(index) + '\n';
  if (!fs.existsSync(target) || fs.readFileSync(target, 'utf8') !== text) fs.writeFileSync(target, text);
  fs.writeFileSync(ROOT + 'datos/graficos.json', JSON.stringify(buildGraphs(records), null, 1) + '\n');
  return { count: index.length, bytes: Buffer.byteLength(text) };
}

if (process.argv[1] && fileURLToPath(import.meta.url) === fs.realpathSync(process.argv[1])) {
  const { count, bytes } = writeIndex();
  console.log(`Índice ligero: ${count} resúmenes · ${bytes} bytes`);
}
