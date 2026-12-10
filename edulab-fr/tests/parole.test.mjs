import test from 'node:test';
import assert from 'node:assert/strict';
import { toSpeak, captionize, latexToPlain, latexToFrench } from '../overlay/speak.mjs';

const eq = (a, b) => assert.equal(toSpeak(a), b);

test('équations simples', () => {
  eq('5x − 7 = 3x + 9', '5 x moins 7 égale 3 x plus 9');
  eq('y=x²−2x+3', 'y égale x au carré moins 2 x plus 3');
  eq('x = -4', 'x égale moins 4');
  eq('2(x-3)', '2(x moins 3)');
});
test('fractions', () => {
  eq('3/4', '3 quarts');
  eq('1/2', '1 demi');
  eq('5/7', '5 sur 7');
  eq('a/b', 'a sur b');
});
test('racines et puissances', () => {
  eq('√2', 'racine carrée de 2');
  eq('5√3', '5 racine carrée de 3');
  eq('√(x+1)', 'racine carrée de x plus 1');
  eq('x^2', 'x au carré');
  eq('x^3', 'x au cube');
  eq('x^n', 'x puissance n');
  eq('10^-3', '10 puissance moins 3');
  eq('x³', 'x au cube');
});
test('points et lettres épelées sans casser les mots français', () => {
  eq('Donc le triangle ABC est rectangle en B', 'Donc le triangle A B C est rectangle en B');
  eq('On calcule {AB}', 'On calcule A B');
  eq('le point A', 'le point A');
  eq('Le PGCD de 12 et 18', 'Le P G C D de 12 et 18');
  eq('BC₁', 'B C 1');
});
test('élisions et exposants', () => {
  eq("C'est le point A", "C'est le point A");
  eq("L'aire de ABC", "L'aire de A B C");
  eq("D'abord, AC² = AB² + BC²", "D'abord, A C au carré égale A B au carré plus B C au carré");
  eq("S'il existe", "S'il existe");
});
test('unités', () => {
  eq('AB = 6 cm', 'A B égale 6 centimètres');
  eq('l\'aire est 12 cm²', "l'aire est 12 centimètres carrés");
  eq('1 cm', '1 centimètre');
  eq('50 km/h', '50 kilomètres par heure');
  eq('3 m', '3 mètres');
  eq('3m + 2', '3 m plus 2');      // algèbre : pas des mètres
  eq('20 %', '20 pour cent');
  eq('45°', '45 degrés');
  eq('25 °C', '25 degrés Celsius');
  eq('12 €', '12 euros');
});
test('nombres', () => {
  eq('3.5', '3,5');
  eq('1 000', '1000');
  eq('2e étape', 'deuxième étape');
  eq('1er', 'premier');
});
test('fonctions, vecteurs, symboles', () => {
  eq('f(x) = 2x', 'f de x égale 2 x');
  eq('f\'(x)', 'f prime de x');
  eq('cos(x)', 'cosinus de x');
  eq('vec(AB)', 'vecteur A B');
  eq('(AB) ⊥ (CD)', '(A B) est perpendiculaire à (C D)');
  eq('AB ∥ CD', 'A B est parallèle à C D');
  eq('x ≤ 3', 'x est inférieur ou égal à 3');
  eq('x ∈ ℝ', 'x appartient à réels');
  eq('a × b', 'a fois b');
  eq('π', 'pi');
});
test('le LaTeX n’est jamais lu', () => {
  const t = toSpeak('On a $\\frac{3}{4}$ puis $x^2+1$ et $\\sqrt{2}$');
  assert.equal(t, 'On a trois quarts puis x au carré plus 1 et racine carrée de 2');
  assert.ok(!/[\\${}]/.test(toSpeak('$\\vec{AB}\\cdot\\vec{AC}=0$')));
  assert.equal(toSpeak('$\\vec{AB}\\cdot\\vec{AC}=0$'), 'vecteur A B fois vecteur A C égale 0');
  assert.equal(toSpeak('$\\dfrac{x+1}{2}$'), 'x plus 1 sur 2');
  assert.equal(toSpeak('$x_1$'), 'x indice 1');
  assert.equal(toSpeak('$\\widehat{ABC}=30^\\circ$'), 'angle A B C égale 30 degrés');
  assert.equal(toSpeak('$\\theta$'), 'thêta');
});
test('latexToPlain (sous-titres)', () => {
  assert.equal(latexToPlain('\\frac{3}{4}'), '3/4');
  assert.equal(latexToPlain('\\frac{x+1}{x-1}'), '(x+1)/(x-1)');
  assert.equal(latexToPlain('x^2+y^2=z^2'), 'x²+y²=z²');
  assert.equal(latexToPlain('\\sqrt{2}'), '√2');
  assert.equal(latexToPlain('\\sqrt{x+1}'), '√(x+1)');
  assert.equal(latexToPlain('\\vec{AB}'), '→AB');
  assert.equal(latexToPlain('30^\\circ'), '30°');
  assert.equal(latexToPlain('\\times \\leq \\pi'), '× ≤ π');
  assert.equal(latexToPlain('A_1'), 'A₁');
  assert.equal(latexToPlain('\\text{cm}^2'), 'cm²');
});
test('captionize', () => {
  assert.equal(captionize('Donc $x=\\frac{1}{2}$ et {BC1}'), 'Donc x=1/2 et BC₁');
  assert.ok(!/[\\$]/.test(captionize('$\\sqrt{3}\\times 2$')));
});
test('latexToFrench direct', () => {
  assert.equal(latexToFrench('\\frac{2\\sqrt{22}}{11}'), '2 racine carrée de 22 sur 11');
});
