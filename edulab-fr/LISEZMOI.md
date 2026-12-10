# EduLab-FR — adaptation française (documentation technique)

Le moteur d'origine (`skills/edu-math-video`, projet `wy51ai/edulab`, licence Apache-2.0) n'est **pas modifié**.
À chaque exécution, `appliquer_fr.py` en fait une copie dans `build/`, y dépose les fichiers français
(`overlay/`) et applique des correctifs vérifiés (le script s'arrête si le code d'origine a changé).

| Fichier | Rôle |
|---|---|
| `overlay/speak.mjs` | maths → français parlé (fractions, racines, puissances, vecteurs, unités…) ; LaTeX → sous-titres lisibles. **Ne lit jamais de LaTeX.** |
| `overlay/pron.py`, `prononciations.json` | lexique de prononciation (mot mal prononcé → graphie phonétique) |
| `appliquer_fr.py` | copie + surcharge + correctifs (voix `fr-FR-DeniseNeural`, horodatage mot à mot d'edge-tts, sous-titres 42 caractères, polices à accents, libellés français) |
| `verifier.py` | vérification sympy : égalités, équations, systèmes, dérivées, distances, valeurs ; détecte aussi les résultats contradictoires affichés |
| `pipeline.py` | exercice `.json` → vérification → voix → rendu 1920×1080 → contrôle du MP4 et des sous-titres → `sorties/<nom>/` |
| `tests/` | tests automatiques (parole, vérificateur, correctifs voix), lancés à chaque exécution du workflow |

## Format d'un exercice
Voir `exercices/*.json`. Champs propres à EduLab-FR : `meta.mode` (`tableau` ou `animation`), `verifications` (obligatoire).
Le reste est le format `lesson.json` du moteur d'origine (`skills/edu-math-video/lesson/reference/lesson-schema.md`, en chinois).
Règles utiles : formules en `$…$` (LaTeX) dans `show`/`write`/`tip` ; dans `say` écrire en français avec notations simples
(`5x − 7 = 3x + 9`, `AC²`, `√2`, `3/4`, `45°`, `{AB}`) : la voix les lit en mots.

## Réglages
- Voix : variable `EDGE_VOICE` (menu déroulant au lancement manuel du workflow).
- Vitesse : `meta.speechRate` (ex. `-5` = 5 % plus lent).
- Mode `tableau` : styles `chalk` (craie), `whiteboard` (tableau blanc), `notebook` (cahier). Mode `animation` : style `lab`.
