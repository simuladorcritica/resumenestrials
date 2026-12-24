import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import vm from 'node:vm';

const source = fs.readFileSync(new URL('../specialty-classification.js', import.meta.url), 'utf8');
const context = vm.createContext({});
vm.runInContext(source, context);
const { classify, SPECIALTIES, REVIEW } = context.SpecialtyClassification;
const item = (titulo, temas = [], area = 'Medicina Interna') => ({
  titulo, temas, objetivo: titulo, cuerpo: titulo,
  especialidad_principal: area, especialidad_secundaria: ''
});

test('regresiones clínicas señaladas', () => {
  assert.equal(classify(item('PRAGUE-26: trombólisis por catéter en el tromboembolismo pulmonar', ['Anticoagulación'])).specialty, 'Neumología');
  assert.equal(classify(item('ASPIRED: monitorización electrocardiográfica ambulatoria inmediata en el síncope')).specialty, 'Cardiología');
  assert.equal(classify(item('PREMIUM: prasugrel tras angioplastia primaria por STEMI', ['Antiagregación plaquetaria'])).specialty, 'Cardiología');
  assert.equal(classify(item('A-CLOSE: clopidogrel tras stent farmacoactivo', ['Antiagregación plaquetaria'])).specialty, 'Cardiología');
});

test('el ictus que se previene no convierte en Neurología un ensayo de fibrilación auricular', () => {
  const artesia = item('ARTESIA: apixabán para la prevención del ictus en la fibrilación auricular subclínica', ['Fibrilación auricular', 'Ictus', 'Anticoagulación oral']);
  artesia.objetivo = 'Determinar si el apixabán reduce el ictus o la embolia sistémica en pacientes con fibrilación auricular subclínica y factores de riesgo de ictus.';
  assert.equal(classify(artesia).specialty, 'Cardiología');
  assert.equal(classify(item('SINGLE-AF: anticoagulación en la fibrilación auricular con riesgo intermedio de ictus', ['Fibrilación auricular', 'Ictus'])).specialty, 'Cardiología');
  // Si la enfermedad de los pacientes es el ictus, sigue siendo Neurología.
  assert.equal(classify(item('OCEANIC-STROKE: asundexián para la prevención secundaria del ictus', ['Ictus isquémico'])).specialty, 'Neurología');
  assert.equal(classify(item('Trombectomía en el ictus de 6 a 16 horas')).specialty, 'Neurología');
});

test('un mecanismo aislado no determina Hematología', () => {
  for (const word of ['anticoagulación', 'antiagregación', 'sangrado', 'trombosis', 'fibrinólisis']) {
    assert.equal(classify(item(`Ensayo sin enfermedad definida: ${word}`)).specialty, REVIEW);
  }
});

test('controles de especialidad y contexto crítico', () => {
  assert.equal(classify(item('Tratamiento de la leucemia mieloide aguda')).specialty, 'Hematología');
  assert.equal(classify(item('Tratamiento de la enfermedad renal crónica')).specialty, 'Nefrología');
  assert.equal(classify(item('Angioplastia primaria en STEMI')).specialty, 'Cardiología');
  assert.equal(classify(item('Broncodilatador en EPOC')).specialty, 'Neumología');
  assert.equal(classify(item('Ventilación mecánica en shock séptico', [], 'Medicina Crítica')).specialty, '');
});

test('acepta Oftalmología como especialidad secundaria canónica sin desplazar la primaria', () => {
  const record = {
    ...item('TenCRAOS: tenecteplasa en la oclusión aguda de la arteria central de la retina', ['Trombólisis', 'Ictus'], 'Neurología'),
    especialidad_secundaria: 'Oftalmología'
  };
  assert.ok(SPECIALTIES.includes('Oftalmología'));
  assert.equal(classify(record).specialty, 'Neurología');
});

test('reconoce la estenosis aórtica y cirugía valvular como contexto de Cardiología', () => {
  const record = item(
    'RECOVERY: cirugía temprana frente a tratamiento conservador en la estenosis aórtica asintomática a 10 años',
    ['Cardiología', 'Estenosis aórtica', 'Cirugía valvular']
  );
  assert.equal(classify(record).specialty, 'Cardiología');
});

test('reconoce la hemodiálisis y enfermedad renal terminal como contexto de Nefrología', () => {
  const record = item(
    'PISCES: aceite de pescado y eventos cardiovasculares en pacientes en hemodiálisis',
    ['Hemodiálisis', 'Enfermedad renal terminal', 'Ácidos grasos omega-3']
  );
  assert.equal(classify(record).specialty, 'Nefrología');
});

test('la taxonomía nunca contiene Medicina Interna General', () => {
  assert.ok(!SPECIALTIES.includes('Medicina Interna General'));
  assert.notEqual(classify(item('Pregunta clínica ambigua')).specialty, 'Medicina Interna General');
});

test('todos los resúmenes vigentes tienen área canónica y clasificación resoluble', () => {
  const data = JSON.parse(fs.readFileSync(new URL('../resumenes.json', import.meta.url), 'utf8'));
  const unresolved = data.map((record) => ({ record, result: classify(record) }))
    .filter(({ result }) => result.specialty === REVIEW)
    .map(({ record, result }) => `${record.id} ${record.titulo}: ${result.reason}`);
  assert.deepEqual(unresolved, [], `Especialidades sin resolver:\n${unresolved.join('\n')}`);
});
