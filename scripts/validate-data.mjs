import fs from 'node:fs';
import { auditArticleData, isValidIsoDate } from './article-inventory.mjs';

const file = 'resumenes.json';
const data = JSON.parse(fs.readFileSync(file, 'utf8'));
const audit = auditArticleData(data);
const errors = [...audit.errors];
const invalidYears = audit.records.filter((record) => {
  const year = Number(record?.anio);
  return !Number.isInteger(year) || year < 1900 || year > 2100;
}).map((record) => record.id);
if (invalidYears.length) errors.push(`años inválidos: ${invalidYears.join(',')}`);
for (const record of audit.records) {
  for (const field of ['fecha_publicacion_resumen', 'fecha_revision', 'actualizado']) {
    if (record?.[field] && !isValidIsoDate(record[field])) {
      errors.push(`ID ${record.id}: ${field} debe usar YYYY-MM-DD`);
    }
  }
}

// Derived data the reader and lists load instead of the full archive: one file per trial
// and the light index must exist and match resumenes.json (the routine must commit datos/).
const { buildIndex, conclusion, buildGraphs, loadResults, citedNumbers } = await import('./build-data-index.mjs');
const graphs = buildGraphs(audit.records);
if (!fs.existsSync('datos/graficos.json') || fs.readFileSync('datos/graficos.json', 'utf8') !== JSON.stringify(graphs, null, 1) + '\n') errors.push('datos/graficos.json desactualizado (ejecuta node scripts/build-site-runtime.mjs)');
// resultados.json: la forma se exige; una cita que ya no está en el resumen solo retira el gráfico y se avisa.
for (const r of loadResults()) {
  const zero = r.tipo === 'razon' ? 1 : 0;
  if (!['razon', 'diferencia'].includes(r.tipo) || !r.desenlace || !r.medida || r.sentido?.length !== 2 || !r.filas?.length || (r.filas.length > 1 && r.filas.some((f) => !f.grupo))) errors.push(`resultados.json: ficha ${r.id} incompleta`);
  for (const f of r.filas || []) if (!(+f.inferior <= +f.valor && +f.valor <= +f.superior) || (zero && +f.inferior <= 0) || citedNumbers(f.cita, true).length < 3) errors.push(`resultados.json: ficha ${r.id}: cifras o cita no válidas`);
  // Decisión del editor, 22-dic-2026: cada cifra lleva la frase literal del PDF del artículo de donde sale, con su página.
  // El cotejo con el PDF lo hace la rutina (el PDF no está en el repositorio); aquí se exige la prueba y que sus cifras coincidan.
  for (const [proof, numbers] of [[r.desenlace_pdf, []], ...(r.filas || []).map((f) => [f.pdf, [f.valor, f.inferior, f.superior]]), ...(r.margen ? [[r.margen.pdf, [r.margen.valor]]] : [])]) {
    const quote = String(proof?.texto || '').replace(/[‐-―−]/g, '-').replace(/·/g, '.');
    if (!/\.pdf$/i.test(proof?.archivo || '') || !(proof.pagina > 0) || !quote || numbers.some((n) => !new RegExp(`(?<![\\d.])${n.startsWith('-') ? '' : '(?<!(?<!\\d)-)'}${n.replace('.', '\\.')}(?![\\d]|\\.\\d)`).test(quote))) errors.push(`resultados.json: ficha ${r.id}: falta la frase del PDF (archivo, página y texto) o sus cifras no coinciden`);
  }
  if (!graphs[r.id]) console.warn(`AVISO resultados.json: la cita del ensayo ${r.id} ya no está en su resumen; su gráfico no se muestra`);
}
const missingTrialFiles = [], staleTrialFiles = [];
for (const record of audit.records) {
  const path = `datos/ensayos/${record.id}.json`;
  if (!fs.existsSync(path)) { missingTrialFiles.push(record.id); continue; }
  try {
    const stored = JSON.parse(fs.readFileSync(path, 'utf8'));
    const { ruta, _concl, _graf, ...rest } = stored;
    if (JSON.stringify(rest) !== JSON.stringify(record) || _concl !== conclusion(record) || _graf !== graphs[record.id] || !String(ruta || '').startsWith('/trials/')) staleTrialFiles.push(record.id);
  } catch { staleTrialFiles.push(record.id); }
}
if (missingTrialFiles.length) errors.push(`faltan datos/ensayos/<id>.json (ejecuta generar_seo.py y versiona datos/): ${missingTrialFiles.join(',')}`);
if (staleTrialFiles.length) errors.push(`datos/ensayos desactualizados respecto de resumenes.json: ${staleTrialFiles.join(',')}`);
if (!fs.existsSync('datos/indice.json')) errors.push('falta datos/indice.json (ejecuta node scripts/build-site-runtime.mjs y versiona datos/)');
else if (fs.readFileSync('datos/indice.json', 'utf8') !== JSON.stringify(buildIndex(audit.records)) + '\n') errors.push('datos/indice.json desactualizado respecto de resumenes.json (ejecuta node scripts/build-site-runtime.mjs)');

// Financiación breve de las tarjetas (financiacion-breve.json, que escribe tools/financiacion_breve.py): cada ficha vigente
// son tres renglones cortos de texto llano; el índice la lleva en `_fin` en lugar del texto completo y, si el resumen cambia
// o todavía no tiene ficha, la tarjeta vuelve al texto completo. Un resumen sin ficha no es un error: es lo previsto.
const { fundingDigest, loadBriefs } = await import('./build-data-index.mjs');
const briefs = loadBriefs(), recordById = new Map(audit.records.map((record) => [String(record.id), record]));
let currentBriefs = 0;
for (const [id, brief] of Object.entries(briefs)) {
  const record = recordById.get(id);
  if (!record) { errors.push(`financiacion-breve.json: la ficha ${id} no corresponde a ningún resumen`); continue; }
  if (!brief || Object.keys(brief).sort().join() !== 'conflictos,de,pago,papel') { errors.push(`financiacion-breve.json: la ficha ${id} lleva exactamente de, pago, papel y conflictos`); continue; }
  if (brief.de !== fundingDigest(record.financiacion)) continue;
  currentBriefs += 1;
  for (const key of ['pago', 'papel', 'conflictos']) {
    const text = brief[key];
    if (typeof text !== 'string' || !text.trim() || text !== text.trim() || text.length > 230 || !text.endsWith('.') || /[<>\n]/.test(text)) {
      errors.push(`financiacion-breve.json: ficha ${id}, ${key}: un renglón de texto llano de 230 caracteres como mucho, terminado en punto`);
    }
  }
}
{
  const sample = audit.records.find((record) => briefs[String(record.id)]?.de === fundingDigest(record.financiacion));
  if (sample) {
    const corrected = sample.financiacion + ' (corregido)';
    const [kept] = buildIndex([sample]), [fallback] = buildIndex([{ ...sample, financiacion: corrected }]);
    const brief = briefs[String(sample.id)];
    if ('financiacion' in kept || JSON.stringify(kept._fin) !== JSON.stringify([brief.pago, brief.papel, brief.conflictos])) errors.push('el índice ligero no lleva la financiación breve en tres renglones');
    if ('_fin' in fallback || fallback.financiacion !== corrected) errors.push('una ficha breve desfasada debe dejar paso al texto completo de financiación');
  }
  if (audit.records.some((record) => '_min' in record)) errors.push('los resúmenes no llevan tiempos de lectura');
}

const warnings = [];
if (audit.emptyValues) warnings.push(`${audit.emptyValues} valores vacíos presentes (incluye campos opcionales)`);
if (audit.nonIsoBibliographicDates.length) {
  warnings.push(`${audit.nonIsoBibliographicDates.length} fechas bibliográficas legibles conservadas en formato editorial no ISO`);
}
if (audit.nonUrlOriginals.length) {
  warnings.push(`${audit.nonUrlOriginals.length} referencias originales son texto bibliográfico, no URL HTTPS`);
}

console.log(`Validación: ${audit.records.length} resúmenes, ${errors.length} errores, ${warnings.length} advertencias.`);
console.log(`Financiación breve: ${currentBriefs} de ${audit.records.length} resúmenes con ficha vigente.`);
console.log(`Inventario: IDs duplicados=${audit.duplicateIds.length}, DOI duplicados=${audit.duplicateDois.length}, originales duplicados=${audit.duplicateOriginals.length}, títulos duplicados=${audit.duplicateTitles.length}, slugs duplicados=${audit.duplicateSlugs.length}.`);
for (const warning of warnings) console.warn('WARN', warning);
for (const error of errors) console.error('ERROR', error);
if (errors.length) process.exitCode = 1;
