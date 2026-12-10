"""EduLab-FR — contrôle de prononciation pour le français.

Remplace shared/pron.py (version chinoise : pinyin, homophones). Même interface (to_tts, lint, strip),
mais ici il n'y a qu'un petit lexique optionnel : edulab-fr/prononciations.json  {"mot": "graphie phonétique"}.
Les maths (fractions, racines, puissances…) sont déjà converties en mots par speak.mjs avant d'arriver ici.
"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
_LEX_PATH = os.path.join(HERE, "prononciations.json")
LEXIQUE = {}
if os.path.exists(_LEX_PATH):
    with open(_LEX_PATH, encoding="utf-8") as f:
        LEXIQUE = {k: v for k, v in json.load(f).items() if not k.startswith("_")}


def strip(s):
    """Pas de balises de prononciation en français : le texte est inchangé."""
    return s


def to_tts(text, sep=" "):
    """Texte → (texte envoyé à la voix, notes [(mot, remplacement)])."""
    notes = []
    for mot in sorted(LEXIQUE, key=len, reverse=True):
        rx = re.compile(r"(?<![\w])" + re.escape(mot) + r"(?![\w])", re.IGNORECASE)
        if rx.search(text):
            text = rx.sub(LEXIQUE[mot], text)
            notes.append((mot, LEXIQUE[mot]))
    return text, notes


def lint(text):
    """Rien à signaler (pas de caractères ambigus en français)."""
    return []
