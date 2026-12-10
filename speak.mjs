// EduLab-FR — conversion « notation mathématique → français parlé » et « LaTeX → sous-titre lisible ».
// Remplace skills/edu-math-video/lesson/scripts/speak.mjs (version chinoise d'origine).
//
// Règle d'or : le code LaTeX n'est JAMAIS lu à voix haute. Tout passe par ce module :
//   toSpeak(say)       texte envoyé à la synthèse vocale (edge-tts)
//   captionize(say)    texte affiché en sous-titre
//   latexToPlain(tex)  LaTeX → texte Unicode lisible (x², √2, a/b…)
//   latexToFrench(tex) LaTeX → mots français ("x au carré", "racine carrée de 2"…)

const SUB = { '₀': '0', '₁': '1', '₂': '2', '₃': '3', '₄': '4', '₅': '5', '₆': '6', '₇': '7', '₈': '8', '₉': '9' };
const SUPD = { '⁰': '0', '¹': '1', '²': '2', '³': '3', '⁴': '4', '⁵': '5', '⁶': '6', '⁷': '7', '⁸': '8', '⁹': '9', '⁻': '-' };
const TO_SUP = { 0: '⁰', 1: '¹', 2: '²', 3: '³', 4: '⁴', 5: '⁵', 6: '⁶', 7: '⁷', 8: '⁸', 9: '⁹', '-': '⁻', n: 'ⁿ' };
const TO_SUB = { 0: '₀', 1: '₁', 2: '₂', 3: '₃', 4: '₄', 5: '₅', 6: '₆', 7: '₇', 8: '₈', 9: '₉' };

// Balises de prononciation héritées (inutiles en français) : on les laisse passer telles quelles.
export const stripPron = (s) => String(s);

/* ------------------------------------------------------------------ LaTeX : analyse */
const ARGC = {
  frac: 2, dfrac: 2, tfrac: 2, binom: 2,
  sqrt: 1, vec: 1, overrightarrow: 1, widehat: 1, hat: 1, overline: 1, bar: 1, text: 1, mathrm: 1, mathbb: 1, mathbf: 1, operatorname: 1,
  textbf: 1, mathcal: 1, boldsymbol: 1,
};

function parse(src) {
  let i = 0;
  const seq = (stop) => {
    const out = [];
    while (i < src.length && src[i] !== stop) {
      const c = src[i];
      if (c === '{') { i++; out.push({ t: 'grp', a: seq('}') }); i++; }
      else if (c === '^') { i++; out.push({ t: 'sup', a: [atom()] }); }
      else if (c === '_') { i++; out.push({ t: 'sub', a: [atom()] }); }
      else if (c === '\\') {
        i++;
        let n = '';
        if (/[a-zA-Z]/.test(src[i] || '')) { while (/[a-zA-Z]/.test(src[i] || '')) n += src[i++]; } else { n = src[i++] || ''; }
        const node = { t: 'cmd', n, args: [] };
        if (n === 'sqrt' && src[i] === '[') { i++; node.opt = seq(']'); i++; }
        for (let k = 0; k < (ARGC[n] || 0); k++) {
          while (src[i] === ' ') i++;
          node.args.push([atom()]);
        }
        out.push(node);
      } else { out.push({ t: 'txt', v: c }); i++; }
    }
    return out;
  };
  const atom = () => {
    while (src[i] === ' ') i++;
    if (src[i] === '{') { i++; const a = seq('}'); i++; return { t: 'grp', a }; }
    if (src[i] === '\\') { const s = i; const part = parseOne(); return part || { t: 'txt', v: src.slice(s, i) }; }
    return { t: 'txt', v: src[i++] || '' };
  };
  const parseOne = () => {
    // une commande isolée comme argument (ex. ^\circ)
    i++;
    let n = '';
    if (/[a-zA-Z]/.test(src[i] || '')) { while (/[a-zA-Z]/.test(src[i] || '')) n += src[i++]; } else { n = src[i++] || ''; }
    return { t: 'cmd', n, args: [] };
  };
  return seq(null);
}

const GREEK = {
  alpha: 'α', beta: 'β', gamma: 'γ', delta: 'δ', epsilon: 'ε', varepsilon: 'ε', theta: 'θ', lambda: 'λ', mu: 'μ', pi: 'π', rho: 'ρ', sigma: 'σ',
  phi: 'φ', varphi: 'φ', omega: 'ω', Delta: 'Δ', Omega: 'Ω', Sigma: 'Σ',
};
const SYMB = {
  times: '×', cdot: '·', div: '÷', pm: '±', mp: '∓', leq: '≤', le: '≤', geq: '≥', ge: '≥', neq: '≠', ne: '≠', approx: '≈', infty: '∞',
  in: '∈', notin: '∉', subset: '⊂', cap: '∩', cup: '∪', perp: '⊥', parallel: '∥', angle: '∠', circ: '°', degree: '°', triangle: '△',
  Rightarrow: '⇒', Leftrightarrow: '⇔', to: '→', rightarrow: '→', implies: '⇒', iff: '⇔', ldots: '…', dots: '…', cdots: '…',
  therefore: '∴', because: '∵', emptyset: '∅', forall: '∀', exists: '∃', sim: '~', equiv: '≡', prime: '′',
  lt: '<', gt: '>', '%': '%', '&': '&', '{': '{', '}': '}', '|': '‖', ',': ' ', ';': ' ', '!': '', ':': ' ', ' ': ' ', '\\': ' ',
};
const SKIP = new Set(['left', 'right', 'displaystyle', 'textstyle', 'limits', 'quad', 'qquad', 'big', 'Big']);

const sup = (s) => (/^-?[0-9n]+$/.test(s) ? [...s].map((c) => TO_SUP[c]).join('') : null);
const sub = (s) => (/^[0-9]+$/.test(s) ? [...s].map((c) => TO_SUB[c]).join('') : null);

function render(nodes, mode) {
  const sp = mode === 'fr';
  let out = '';
  for (const nd of nodes) out += one(nd, mode);
  return out;
}
const simple = (s) => /^[\p{L}\d.,]+$/u.test(s.trim());

function one(nd, mode) {
  const sp = mode === 'fr';
  switch (nd.t) {
    case 'txt': return nd.v;
    case 'grp': return render(nd.a, mode);
    case 'sup': {
      const x = render(nd.a, mode).trim();
      if (x === '°') return sp ? ' degrés ' : '°';
      if (x === '′') return sp ? ' prime ' : '′';
      if (sp) {
        if (x === '2') return ' au carré ';
        if (x === '3') return ' au cube ';
        return ` puissance ${x.replace(/^-/, 'moins ').replace(/^−/, 'moins ')} `;
      }
      return sup(x) ?? `^(${x})`;
    }
    case 'sub': {
      const x = render(nd.a, mode).trim();
      if (sp) return ` indice ${x} `;
      return sub(x) ?? `_${x}`;
    }
    case 'cmd': {
      const n = nd.n;
      const a = (k) => render(nd.args[k] || [], mode);
      if (SKIP.has(n)) return '';
      if (['frac', 'dfrac', 'tfrac'].includes(n)) {
        const p = a(0).trim(), q = a(1).trim();
        if (sp) {
          if (p === '1' && q === '2') return ' un demi ';
          if (p === '1' && q === '3') return ' un tiers ';
          if (p === '1' && q === '4') return ' un quart ';
          if (p === '3' && q === '4') return ' trois quarts ';
          return ` ${p} sur ${q} `;
        }
        return `${simple(p) ? p : `(${p})`}/${simple(q) ? q : `(${q})`}`;
      }
      if (n === 'binom') return sp ? ` ${a(0)} parmi ${a(1)} ` : `C(${a(0)},${a(1)})`;
      if (n === 'sqrt') {
        const x = a(0).trim();
        const idx = nd.opt ? render(nd.opt, mode).trim() : '';
        if (sp) return idx === '3' ? ` racine cubique de ${x} ` : ` racine carrée de ${x} `;
        return (idx === '3' ? '∛' : '√') + (simple(x) ? x : `(${x})`);
      }
      if (['vec', 'overrightarrow'].includes(n)) {
        const x = a(0).trim();
        return sp ? ` vecteur ${[...x].join(' ')} ` : `→${x}`;
      }
      if (n === 'widehat') { const x = a(0).trim(); return sp ? ` angle ${[...x].join(' ')} ` : `∠${x}`; }
      if (['hat', 'bar', 'overline'].includes(n)) return a(0);
      if (['text', 'mathrm', 'textbf', 'operatorname', 'mathbf', 'boldsymbol', 'mathcal'].includes(n)) return a(0);
      if (n === 'mathbb') {
        const x = a(0).trim();
        const M = sp ? { R: 'réels', N: 'entiers naturels', Z: 'entiers relatifs', Q: 'rationnels' } : { R: 'ℝ', N: 'ℕ', Z: 'ℤ', Q: 'ℚ' };
        return M[x] || x;
      }
      if (GREEK[n]) return sp ? ` ${{ α: 'alpha', β: 'bêta', γ: 'gamma', δ: 'delta', ε: 'epsilon', θ: 'thêta', λ: 'lambda', μ: 'mu', π: 'pi', ρ: 'rho', σ: 'sigma', φ: 'phi', ω: 'oméga', Δ: 'delta', Ω: 'oméga', Σ: 'somme' }[GREEK[n]]} ` : GREEK[n];
      if (['cos', 'sin', 'tan', 'ln', 'log', 'exp', 'min', 'max', 'lim'].includes(n)) {
        return sp ? ` ${{ cos: 'cosinus', sin: 'sinus', tan: 'tangente', ln: 'logarithme népérien', log: 'logarithme', exp: 'exponentielle', min: 'minimum', max: 'maximum', lim: 'limite' }[n]} ` : n;
      }
      if (n in SYMB) return SYMB[n];
      return ''; // commande inconnue : ignorée plutôt que lue
    }
    default: return '';
  }
}

/** LaTeX → texte Unicode pour les sous-titres. */
export function latexToPlain(tex) {
  return render(parse(String(tex)), 'plain').replace(/\s+/g, ' ').trim();
}
/** LaTeX → mots français pour la voix (les opérateurs + − = … sont traités ensuite par toSpeak). */
export function latexToFrench(tex) {
  return render(parse(String(tex)), 'fr').replace(/\s+/g, ' ').trim();
}

/* ------------------------------------------------------------------ texte courant → voix */
const spell = (s) => {
  const t = String(s).replace(/[₀-₉]/g, (c) => SUB[c]).replace(/['’]/g, '′');
  return ' ' + [...t].map((c) => (c === '′' ? 'prime' : c)).join(' ') + ' ';
};

const UNITS = {
  km: 'kilomètre', hm: 'hectomètre', dam: 'décamètre', m: 'mètre', dm: 'décimètre', cm: 'centimètre', mm: 'millimètre',
  kg: 'kilogramme', g: 'gramme', mg: 'milligramme', t: 'tonne', L: 'litre', l: 'litre', dL: 'décilitre', dl: 'décilitre', cL: 'centilitre', cl: 'centilitre', mL: 'millilitre', ml: 'millilitre',
  h: 'heure', min: 'minute', s: 'seconde',
};
const SINGLE = new Set(['m', 'g', 'L', 'l', 't', 'h', 's']); // une lettre : exige une espace après le nombre (3m = trois fois m)
const UNIT_RE = '(?:km|hm|dam|dm|cm|mm|m|kg|mg|g|t|L|l|dL|dl|cL|cl|mL|ml|h|min|s)';
const NUM = '\\d+(?:[ \\u00a0\\u202f]\\d{3})*(?:[.,]\\d+)?';

function unitWords(u, plural, power) {
  let w = UNITS[u] + (plural ? 's' : '');
  if (power === 2) w += plural ? ' carrés' : ' carré';
  if (power === 3) w += plural ? ' cubes' : ' cube';
  return w;
}
const isPlural = (numStr) => Math.abs(parseFloat(numStr.replace(/[ \u00a0\u202f]/g, '').replace(',', '.'))) >= 2;

function convertUnits(s) {
  // km/h, m/s, g/cm³ …
  const re = new RegExp(`(${NUM})(\\s?)(${UNIT_RE})(²|³|\\^2|\\^3)?(?:/(${UNIT_RE})(²|³|\\^2|\\^3)?)?(?![\\p{L}\\p{N}])`, 'gu');
  return s.replace(re, (m, num, space, u1, p1, u2, p2) => {
    if (!space && SINGLE.has(u1)) return m; // « 3m » : produit algébrique, pas des mètres
    const pw = (p) => (p === '²' || p === '^2' ? 2 : p === '³' || p === '^3' ? 3 : 1);
    let out = `${num} ${unitWords(u1, isPlural(num), pw(p1))}`;
    if (u2) out += ` par ${unitWords(u2, false, pw(p2))}`;
    return out;
  });
}

const FRAC_WORD = { 2: ['demi', 'demis'], 3: ['tiers', 'tiers'], 4: ['quart', 'quarts'] };
const ORD = { 1: 'premier', 2: 'deuxième', 3: 'troisième', 4: 'quatrième', 5: 'cinquième', 6: 'sixième', 7: 'septième', 8: 'huitième', 9: 'neuvième', 10: 'dixième' };

const SYM = [
  ['⇔', ' équivaut à '], ['⇒', ' donc '], ['∥', ' est parallèle à '], ['⊥', ' est perpendiculaire à '], ['∴', ' donc '], ['∵', ' car '],
  ['△', ' triangle '], ['∠', ' angle '], ['≠', ' est différent de '], ['≤', ' est inférieur ou égal à '], ['≥', ' est supérieur ou égal à '],
  ['≈', ' environ égal à '], ['∉', " n'appartient pas à "], ['∈', ' appartient à '], ['⊂', ' est inclus dans '], ['∩', ' inter '], ['∪', ' union '],
  ['∅', " l'ensemble vide "], ['∞', " l'infini "], ['ℝ', ' réels '], ['ℕ', ' entiers naturels '], ['ℤ', ' entiers relatifs '], ['ℚ', ' rationnels '],
  ['±', ' plus ou moins '], ['×', ' fois '], ['÷', ' divisé par '], ['·', ' fois '], ['⋅', ' fois '], ['→', ' , donc '],
  ['π', ' pi '], ['θ', ' thêta '], ['α', ' alpha '], ['β', ' bêta '], ['γ', ' gamma '], ['φ', ' phi '], ['ω', ' oméga '], ['λ', ' lambda '], ['μ', ' mu '], ['Δ', ' delta '],
  ['%', ' pour cent '], ['—', ' , '], ['…', ' , '], ['≡', ' est congru à '],
];

/** Texte de `say` (français, avec notations mathématiques simples) → texte à prononcer. */
export function toSpeak(say) {
  let s = String(say);
  // 1. LaTeX éventuel : converti en mots (jamais lu tel quel)
  s = s.replace(/\$([^$]*)\$/g, (_, t) => ` ${latexToFrench(t)} `);
  // 2. {AB} : lettres épelées
  s = s.replace(/\{([^{}]+)\}/g, (_, x) => spell(x));
  s = s.replace(/\*\*|==|!!/g, '');
  // 3. espaces insécables → espaces
  s = s.replace(/[\u00a0\u202f]/g, ' ');
  // 4. nombres : « 1 000 » → 1000, « 3.5 » → 3,5
  while (/(\d) (\d{3})(?!\d)/.test(s)) s = s.replace(/(\d) (\d{3})(?!\d)/g, '$1$2');
  s = s.replace(/(\d)\.(\d)/g, '$1,$2');
  // 5. unités et monnaie
  s = s.replace(/°\s?C\b/g, ' degrés Celsius ');
  s = convertUnits(s);
  s = s.replace(new RegExp(`(${NUM})\\s?€`, 'gu'), (m, n) => `${n} euro${isPlural(n) ? 's' : ''}`);
  // 6. ordinaux
  s = s.replace(/\b1er\b/g, 'premier').replace(/\b1re\b/g, 'première');
  s = s.replace(/\b(\d{1,2})(?:e|ème|eme)\b/g, (m, n) => ORD[+n] || m);
  // 7. fonctions : f(x), f'(x), cos(x)…
  s = s.replace(/\b(cos|sin|tan|ln|exp)\(([^()]+)\)/g, (m, f, x) => ` ${{ cos: 'cosinus', sin: 'sinus', tan: 'tangente', ln: 'logarithme népérien', exp: 'exponentielle' }[f]} de ${x} `);
  s = s.replace(/(?<![\p{L}\d])([fghkpqruvFGHKPQRUV])(['′]?)\(([^()]{1,14})\)/gu, (m, f, pr, x) => ` ${f}${pr ? ' prime' : ''} de ${x} `);
  // 8. vecteurs et normes
  s = s.replace(/\bvec\(([^()]+)\)/g, (m, x) => ` vecteur ${/^[A-Z0-9₀-₉′']+$/.test(x) ? [...x].join(' ') : x} `);
  s = s.replace(/‖([^‖]+)‖/g, ' norme de $1 ');
  // 9. groupes de majuscules épelés (A, AB, ABC, PGCD, A1) — mots entiers uniquement
  s = s.replace(/(?<![\p{L}\d])[A-Z][A-Z0-9₀-₉′]*(?![\p{L}\d]|['’][\p{L}])/gu, (m) => spell(m));
  // 10. fractions numériques 3/4, lettres a/b
  s = s.replace(/(?<![\d/])(\d+)\/(\d+)(?![\d/])/g, (m, n, d) => {
    const w = FRAC_WORD[d];
    return w ? ` ${n} ${n === '1' ? w[0] : w[1]} ` : ` ${n} sur ${d} `;
  });
  s = s.replace(/([\p{L}\d)])\s?\/\s?([\p{L}\d(])/gu, '$1 sur $2');
  // 11. puissances ² ³ ⁿ ^n
  s = s.replace(/[⁰¹²³⁴⁵⁶⁷⁸⁹⁻]+/g, (m) => {
    const d = [...m].map((c) => SUPD[c]).join('');
    return d === '2' ? ' au carré ' : d === '3' ? ' au cube ' : ` puissance ${d.replace('-', 'moins ')} `;
  });
  s = s.replace(/\^\{?(-?[\p{L}\d]+)\}?/gu, (m, e) => (e === '2' ? ' au carré ' : e === '3' ? ' au cube ' : ` puissance ${e.replace(/^-/, 'moins ')} `));
  // 12. racines
  s = s.replace(/√\s?\(([^()]+)\)/g, ' racine carrée de $1 ');
  s = s.replace(/√\s?/g, ' racine carrée de ');
  // 13. symboles
  for (const [a, b] of SYM) s = s.split(a).join(b);
  s = s.replace(/ \/\/ /g, ' est parallèle à ');
  // 14. opérateurs : moins (unaire/binaire), plus, égale, fois
  s = s.replace(/[−–]/g, ' moins ');
  s = s.replace(/(?<=[\p{L}\d)])\s?-(?=[\d(])/gu, ' moins ');          // x-2, 5-3
  s = s.replace(/(^|[\s(=,;:])-(?=[\d\p{L}(])/gu, '$1 moins ');          // -3, (-x
  s = s.replace(/\s-\s/g, ' moins ');
  s = s.replace(/\+/g, ' plus ').replace(/\*/g, ' fois ');
  s = s.replace(/<=/g, ' est inférieur ou égal à ').replace(/>=/g, ' est supérieur ou égal à ');
  s = s.replace(/=/g, ' égale ').replace(/</g, ' inférieur à ').replace(/>/g, ' supérieur à ');
  s = s.replace(/°/g, ' degrés ');
  s = s.replace(/′/g, ' prime ');
  // 15. coefficient collé à une variable : 2x → 2 x (jamais « 3e » = 3ᵉ, jamais une unité déjà traitée)
  s = s.replace(/(?<![\p{L}\d])(\d+(?:,\d+)?)([a-df-z])(?![\p{L}])/gu, '$1 $2');
  // 16. nettoyage
  s = s.replace(/\s+/g, ' ').replace(/ ([,.;:!?)])/g, '$1').replace(/\( /g, '(').trim();
  return s;
}

/** Texte de `say` → sous-titre propre (LaTeX converti, marqueurs retirés, {BC1} → BC₁). */
export function captionize(s) {
  let t = stripPron(s).replace(/\$([^$]*)\$/g, (_, x) => latexToPlain(x));
  t = t.replace(/\{([^{}]+)\}/g, (_, x) => x.replace(/\d/g, (d) => TO_SUB[d]));
  return t.replace(/\*\*|==|!!/g, '');
}
