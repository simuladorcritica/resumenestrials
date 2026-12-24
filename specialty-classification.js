(function (root) {
  'use strict';

  const AREAS = Object.freeze(['Medicina Crítica', 'Medicina Interna']);
  const SPECIALTIES = Object.freeze([
    'Cardiolog\u00eda', 'Cirug\u00eda', 'Endocrinolog\u00eda', 'Enfermedades Infecciosas',
    'Gastroenterolog\u00eda', 'Geriatr\u00eda', 'Hematolog\u00eda', 'Infectolog\u00eda',
    'Medicina de Urgencias', 'Medicina F\u00edsica y Rehabilitaci\u00f3n', 'Nefrolog\u00eda',
    'Neumolog\u00eda', 'Neurolog\u00eda', 'Oncolog\u00eda', 'Oftalmolog\u00eda', 'Psiquiatr\u00eda', 'Reumatolog\u00eda', 'VIH'
  ]);
  const REVIEW = 'REVISAR_ESPECIALIDAD';

  const normalize = (value) => String(value || '')
    .toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim();

  // El ictus que se previene es el desenlace, no la enfermedad de los pacientes:
  // «prevención del ictus en la fibrilación auricular» es Cardiología.
  const STROKE_AS_OUTCOME = /\b(?:prevencion|prevenir|previene|riesgo(?:\s+(?:bajo|intermedio|moderado|alto|elevado))?|reducir|reduce|reduccion)\s+(?:del?\s+|el\s+|la\s+|los\s+)*(?:ictus|accidente cerebrovascular)\b/g;
  const withoutOutcomes = (text) => text.replace(STROKE_AS_OUTCOME, ' ');

  const match = (text, patterns) => patterns.some((pattern) => pattern.test(text));
  const CANONICAL_SPECIALTY = Object.freeze({
    'Enfermedades Infecciosas': 'Infectolog\u00eda',
    VIH: 'Infectolog\u00eda'
  });

  // Disease and clinical setting rules intentionally precede drug/mechanism terms.
  // A rule needs a recognizable disease/context phrase; isolated terms such as
  // "anticoagulación", "sangrado" or "plaquetas" never select Hematología.
  const RULES = Object.freeze([
    ['Neumolog\u00eda', [
      /\b(?:embolia|tromboembolismo) pulmonar\b/, /\bhipertension pulmonar\b/,
      /\bepoc\b/, /\basma\b/, /\benfermedad (?:pulmonar|intersticial)\b/,
      /\bneumonia (?:adquirida|nosocomial|comunitaria)\b/
    ]],
    ['Neurolog\u00eda', [
      /\b(?:ictus|accidente cerebrovascular|hemorragia intracerebral)\b/,
      /\b(?:oclusion|estenosis) carotidea\b/, /\bneuro(?:log|critic)/,
      /\b(?:epilepsia|esclerosis multiple)\b/
    ]],
    ['Medicina de Urgencias', [
      /\b(?:servicio|departamento) de urgencias\b/, /\bpacientes de urgencias\b/
    ]],
    ['Cardiolog\u00eda', [
      /\b(?:stemi|nstemi|sindrome coronario agudo)\b/, /\binfarto (?:agudo )?(?:de miocardio|miocardico)\b/,
      /\b(?:intervencion coronaria percutanea|angioplastia|revascularizacion coronaria|stent)\b/,
      /\b(?:fibrilacion auricular|arritmia|monitorizacion electrocardiografica|sincope)\b/,
      /\benfermedad tromboembolica venosa\b/,
      /\binsuficiencia cardia?ca\b/, /\b(?:valvulopatia|tavi|ablacion cardiaca)\b/,
      /\b(?:estenosis aortica|cirugia valvular|reemplazo valvular aortico|implante valvular aortico)\b/,
      /\b(?:enfermedad cardiovascular aterosclerotica|prevencion cardiovascular|alto riesgo cardiovascular|lipidos|dislipidemia|colesterol ldl|hipertension arterial|presion arterial)\b/,
      /\bshock cardiogenico\b/
    ]],
    ['Nefrolog\u00eda', [
      /\b(?:enfermedad|lesion) renal (?:cronica|aguda)\b/, /\benfermedad renal terminal\b/,
      /\b(?:nefro|(?:hemo)?dialisis|glomerul|albuminuria)\w*\b/,
      /\bterapia de reemplazo renal\b/
    ]],
    ['Endocrinolog\u00eda', [
      /\bdiabetes (?:mellitus |tipo )?[12]\b/, /\b(?:tiroid|suprarrenal|osteoporosis|obesidad)\w*\b/,
      /\bdiabetes y metabolismo\b/
    ]],
    ['Gastroenterolog\u00eda', [
      /\b(?:cirrosis|hepatitis|pancreatitis|enfermedad inflamatoria intestinal|hemorragia gastrointestinal)\b/,
      /\b(?:hepat|gastro|pancrea)\w*\b/
    ]],
    ['Infectolog\u00eda', [
      /\b(?:vih|tuberculosis|covid-?19|bacteriemia)\b/,
      /\b(?:infeccion|antibiotico|antimicrobiano|vacuna)\w*\b/
    ]],
    ['Psiquiatr\u00eda', [
      /\b(?:depresion (?:mayor|resistente)|trastorno (?:depresivo|bipolar)|esquizofrenia)\b/
    ]],
    ['Reumatolog\u00eda', [
      /\b(?:artritis reumatoide|lupus|vasculitis|espondilitis|espondiloartritis)\b/
    ]],
    ['Hematolog\u00eda', [
      /\b(?:leucemia|linfoma|mieloma|hemofilia|trombocitopenia|purpura trombotica)\b/,
      /\b(?:anemia|hemoglobinopatia|sindrome mielodisplasico|enfermedad de von willebrand)\b/,
      /\b(?:neoplasia hematologica|trastorno primario de (?:la )?coagulacion)\b/
    ]]
  ]);

  function classify(record) {
    const primary = record?.especialidad_principal;
    const secondary = record?.especialidad_secundaria || '';
    if ((!AREAS.includes(primary) && !SPECIALTIES.includes(primary))
      || (secondary && !AREAS.includes(secondary) && !SPECIALTIES.includes(secondary))) {
      return { specialty: REVIEW, confidence: 'none', reason: 'Etiqueta fuera de la taxonomía canónica' };
    }

    // Un ensayo cuyo contexto principal es Medicina Crítica ya está resuelto
    // clínicamente por área; no se fuerza una subespecialidad por palabras clave.
    if (primary === 'Medicina Crítica') {
      return { specialty: '', confidence: 'not-applicable', reason: 'Contexto principal de Medicina Crítica' };
    }

    if (SPECIALTIES.includes(primary)) {
      return { specialty: CANONICAL_SPECIALTY[primary] || primary, confidence: 'high', reason: 'Especialidad principal explícita y canónica' };
    }

    if (secondary && SPECIALTIES.includes(secondary)) {
      return { specialty: CANONICAL_SPECIALTY[secondary] || secondary, confidence: 'high', reason: 'Subespecialidad clínica explícita y canónica' };
    }

    if (/\b(?:servicio|departamento) de urgencias\b/.test(normalize(record?.objetivo))) {
      return { specialty: 'Medicina de Urgencias', confidence: 'medium', reason: 'Ámbito asistencial explícito: servicio de urgencias' };
    }

    const fields = [
      [withoutOutcomes(normalize(record?.titulo)), 8],
      [normalize(Array.isArray(record?.temas) ? record.temas.join(' ') : ''), 5],
      [withoutOutcomes(normalize(record?.objetivo)), 3],
      [normalize(record?.cuerpo), 1]
    ];
    const scores = RULES.map(([specialty, patterns], order) => ({
      specialty, order,
      score: fields.reduce((total, [text, weight]) => total + (match(text, patterns) ? weight : 0), 0)
    })).filter((result) => result.score > 0)
      .sort((a, b) => b.score - a.score || a.order - b.order);
    if (scores.length && (scores[0].score >= 8 || (scores[0].score >= 5 && scores[0].score - (scores[1]?.score || 0) >= 3))) {
      return {
        specialty: scores[0].specialty,
        confidence: scores[0].score >= 11 ? 'high' : 'medium',
        reason: `Enfermedad y contexto clínico ponderados: ${scores[0].specialty}`
      };
    }
    return { specialty: REVIEW, confidence: 'low', reason: 'No existe evidencia contextual suficiente' };
  }

  root.SpecialtyClassification = Object.freeze({ AREAS, SPECIALTIES, REVIEW, classify, normalize });
})(typeof globalThis !== 'undefined' ? globalThis : window);
