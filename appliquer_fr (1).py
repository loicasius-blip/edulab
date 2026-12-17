#!/usr/bin/env python3
"""EduLab-FR — fabrique la copie de travail « francisée » du moteur vidéo.

Le code d'origine (skills/edu-math-video) n'est JAMAIS modifié. Ce script :
  1. copie le skill dans <cible>/edu-math-video ;
  2. y dépose les fichiers français de edulab-fr/overlay/ (parole, prononciation) ;
  3. applique de petits correctifs (voix française, synchronisation edge-tts, sous-titres, polices…).
Chaque correctif vérifie que le texte attendu est bien présent : si le code d'origine change,
le script s'arrête avec un message clair au lieu de produire une vidéo bancale.

Usage : python3 edulab-fr/appliquer_fr.py [--cible build]
"""
import argparse, shutil, sys
from pathlib import Path

FR = Path(__file__).resolve().parent
RACINE = FR.parent
SKILL = RACINE / "skills" / "edu-math-video"

# --------------------------------------------------------------------------- fichiers ajoutés / remplacés
OVERLAY = {
    "speak.mjs": "lesson/scripts/speak.mjs",
    "pron.py": "shared/pron.py",
}
EXTRA = {"prononciations.json": "shared/prononciations.json"}

# --------------------------------------------------------------------------- correctifs (fichier, ancien, nouveau)
TTS_EDGE_OLD = '''    def _edge(self, text):
        import asyncio
        import edge_tts
        fd, tmp = tempfile.mkstemp(suffix=".mp3")
        os.close(fd)
        try:
            asyncio.run(edge_tts.Communicate(text, self.voice_name, rate=f"{round((self.speed - 1) * 100):+d}%").save(tmp))
            return open(tmp, "rb").read(), "mp3", None
        finally:
            os.remove(tmp)
'''
TTS_EDGE_NEW = '''    def _edge(self, text):
        """edge-tts avec horodatage des mots (synchronisation voix / animations)."""
        import asyncio
        import edge_tts

        async def run():
            rate = f"{round((self.speed - 1) * 100):+d}%"
            try:
                com = edge_tts.Communicate(text, self.voice_name, rate=rate, boundary="WordBoundary")
            except TypeError:  # anciennes versions d'edge-tts : pas de paramètre boundary
                com = edge_tts.Communicate(text, self.voice_name, rate=rate)
            audio, events = bytearray(), []
            async for ch in com.stream():
                if ch["type"] == "audio":
                    audio.extend(ch["data"])
                elif ch["type"] in ("WordBoundary", "SentenceBoundary"):
                    events.append(ch)
            return bytes(audio), events

        audio, events = asyncio.run(run())
        if not audio:
            raise RuntimeError("edge-tts n'a renvoyé aucun son (service indisponible ou voix inconnue ?)")
        return audio, "mp3", edge_words(events)

    def _espeak(self, text):
        """Voix de secours locale (robotique) : sert aux tests, pas aux vidéos finales."""
        fd, tmp = tempfile.mkstemp(suffix=".wav")
        os.close(fd)
        try:
            subprocess.run(["espeak-ng", "-v", self.voice_name, "-s", str(round(160 * self.speed)), "-w", tmp, text], check=True)
            data = open(tmp, "rb").read()
            return data, "wav", proportional_words(text, wav_duration(tmp))
        finally:
            os.remove(tmp)
'''

TTS_HELPERS = '''
# ---------------------------------------------------------------- EduLab-FR : horodatage des mots
def edge_words(events):
    """Événements edge-tts (WordBoundary / SentenceBoundary, unités de 100 ns) -> [{w, s, e}] en secondes.
    Un événement de phrase est découpé en mots, proportionnellement à leur longueur."""
    words = []
    for ev in events:
        s = ev["offset"] / 1e7
        e = s + ev["duration"] / 1e7
        toks = (ev.get("text") or "").split()
        if len(toks) <= 1:
            words.append({"w": (ev.get("text") or "").strip(), "s": s, "e": e})
            continue
        total = sum(len(t) + 1 for t in toks)
        t0 = s
        for t in toks:
            t1 = t0 + (e - s) * (len(t) + 1) / total
            words.append({"w": t, "s": t0, "e": t1})
            t0 = t1
    return [w for w in words if w["w"]]


def proportional_words(text, duration):
    """Horodatage approximatif (voix sans repères) : réparti selon la longueur des mots."""
    toks = text.split()
    total = sum(len(t) + 1 for t in toks) or 1
    out, t0 = [], 0.0
    for t in toks:
        t1 = t0 + duration * (len(t) + 1) / total
        out.append({"w": t, "s": t0, "e": t1})
        t0 = t1
    return out

'''

PATCHES = [
    # ---- voix : français par défaut, moteur de secours espeak
    ("shared/tts.py", 'ENGINES = ("glm", "doubao", "minimax", "edge", "say")',
                      'ENGINES = ("glm", "doubao", "minimax", "edge", "say", "espeak")'),
    ("shared/tts.py", '"edge": e.get("EDGE_VOICE", "zh-CN-XiaoxiaoNeural"),',
                      '"edge": e.get("EDGE_VOICE", "fr-FR-DeniseNeural"),\n            "espeak": e.get("ESPEAK_VOICE", "fr"),'),
    ("shared/tts.py", '        if e == "say" and not shutil.which("say"):\n',
                      '        if e == "espeak" and not shutil.which("espeak-ng"):\n'
                      '            raise SystemExit("espeak-ng est introuvable (sudo apt-get install espeak-ng)")\n'
                      '        if e == "say" and not shutil.which("say"):\n'),
    ("shared/tts.py", TTS_EDGE_OLD, TTS_EDGE_NEW),
    ("shared/tts.py", "# ---------------------------------------------------------------- engines\nclass TTS:",
                      TTS_HELPERS + "# ---------------------------------------------------------------- engines\nclass TTS:"),
    # estimation de durée (aperçu sans voix) : ~0,07 s par caractère en français (0,2 en chinois)
    ("shared/tts.py", 'duration=round(0.2 * len(re.sub(r"[，。、；：！？,.!? ]", "", c["text"])) + 0.25, 3)',
                      'duration=round(0.068 * len(re.sub(r"[，。、；：！？,.!? ]", "", c["text"])) + 0.25, 3)'),
    # ---- pont Node → Python : plus besoin de pypinyin
    ("lesson/scripts/tts.mjs", "import requests, pypinyin", "import requests"),
    # ---- sous-titres et ancres en français
    ("lesson/scripts/compile.mjs", "import { toSpeak, stripPron } from './speak.mjs';",
                                   "import { toSpeak, stripPron, captionize } from './speak.mjs';"),
    ("lesson/scripts/compile.mjs",
     "const norm = (s) => toSpeak(stripPron(s)).replace(/[\\s，。、；：！？,.!?（）()“”\"'—-]/g, '');",
     "const norm = (s) => toSpeak(stripPron(s)).toLowerCase().replace(/[^\\p{L}\\p{N}]/gu, '');"),
    ("lesson/scripts/compile.mjs", "export const CAP_MAX = 26;", "export const CAP_MAX = 42;"),
    ("lesson/scripts/compile.mjs",
     "const parts = text.match(/[^，。；：！？,;]+[，。；：！？,;]*/g) || [text];",
     "const parts = text.match(/.+?(?:[,;:.!?…]+(?=\\s|$)|$)/gs) || [text];"),
    ("lesson/scripts/compile.mjs",
     "export const captionText = (s) => stripPron(s).replace(/\\{([^{}]+)\\}/g, (_, x) => x.replace(/\\d/g, (d) => SUBS[d])).replace(/\\*\\*|==|!!/g, '').replace(/\\$([^$]*)\\$/g, '$1');",
     "export const captionText = (s) => captionize(s);"),
    ("lesson/scripts/compile.mjs", "title: '题目', short: '读题', problem: true,", "title: 'Énoncé', short: 'Énoncé', problem: true,"),
    # ---- textes visibles
    ("lesson/engine/player.js", "o.text || '证毕'", "o.text || 'CQFD'"),
    ("lesson/scripts/build.mjs", "(timeline.meta.title || '解题视频')", "(timeline.meta.title || 'Vidéo de résolution')"),
    # ---- polices : écriture manuscrite latine (accents français) devant les polices chinoises
    ("lesson/scripts/build.mjs", "'@fontsource/jetbrains-mono/400.css'",
                                 "'@fontsource/jetbrains-mono/400.css', '@fontsource/patrick-hand/400.css'"),
    ("lesson/package.json", '"@fontsource/jetbrains-mono": "5.1.0"',
                            '"@fontsource/jetbrains-mono": "5.1.0",\n    "@fontsource/patrick-hand": "5.1.0"'),
    ("lesson/engine/themes.css", '"LXGW WenKai"', '"Patrick Hand","LXGW WenKai"'),
    ("lesson/engine/themes.css", '"ZCOOL KuaiLe"', '"Patrick Hand","ZCOOL KuaiLe"'),
    ("lesson/engine/themes.js", "<b>PART <span data-part>", "<b>PARTIE <span data-part>"),
    # ---- correctif : la lueur (filtre SVG) rendait invisibles les segments parfaitement verticaux ou horizontaux
    ("lesson/engine/themes.js", '<filter id="svGlow" x="-30%" y="-30%" width="160%" height="160%">',
                                '<filter id="svGlow" filterUnits="userSpaceOnUse" x="-100" y="-100" width="1100" height="900">'),
    # ---- énoncé : les actions (« do ») de l'introduction sont conservées (points qui s'allument pendant la lecture)
    ("lesson/scripts/compile.mjs",
     "beats: intro.map((seg) => ({ say: seg.say, speak: seg.speak, pause: seg.pause, show: seg.show })),",
     "beats: intro.map((seg) => ({ say: seg.say, speak: seg.speak, pause: seg.pause, show: seg.show, do: seg.do })),"),
    # ---- figures : croix sur les points (extra: {"mark": "cross"}) et points qui s'allument (dot + role)
    ("lesson/engine/figure.js",
     "    (spec.extra || []).forEach(addPoint);\n",
     "    (spec.extra || []).forEach(addPoint);\n"
     "    const crossPts = new Set((spec.extra || []).filter((e) => e.mark === 'cross').map((e) => e.name));\n"),
    ("lesson/engine/figure.js",
     "            const q = S(o.p);\n"
     "            svg += `<circle cx=\"${q[0].toFixed(1)}\" cy=\"${q[1].toFixed(1)}\" r=\"${(5 * back(p)).toFixed(2)}\" fill=\"${o.role && roles[o.role] ? roles[o.role].c : theme.dot}\"/>`;\n",
     "            const q = S(o.p), lit = o.role && roles[o.role], col = lit ? roles[o.role].c : theme.dot;\n"
     "            if (crossPts.has(o.p)) {\n"
     "              const k = 6.5 * back(p), g = lit ? ' filter=\"url(#svGlow)\"' : '';\n"
     "              svg += `<path d=\"M${(q[0] - k).toFixed(1)},${(q[1] - k).toFixed(1)}L${(q[0] + k).toFixed(1)},${(q[1] + k).toFixed(1)}M${(q[0] - k).toFixed(1)},${(q[1] + k).toFixed(1)}L${(q[0] + k).toFixed(1)},${(q[1] - k).toFixed(1)}\" stroke=\"${col}\" stroke-width=\"${lit ? 3.6 : 2.6}\" stroke-linecap=\"round\" fill=\"none\"${g}/>`;\n"
     "            } else {\n"
     "              svg += `<circle cx=\"${q[0].toFixed(1)}\" cy=\"${q[1].toFixed(1)}\" r=\"${((lit ? 8 : 5) * back(p)).toFixed(2)}\" fill=\"${col}\"${lit ? ' filter=\"url(#svGlow)\"' : ''}/>`;\n"
     "            }\n"),
    # ---- angle droit : taille réglable (déjà dans le moteur : size) et lueur quand il est mis en valeur (role key)
    ("lesson/engine/figure.js",
     "stroke-width=\"1.6\" opacity=\"${0.75 * e}\"/>`;",
     "stroke-width=\"${o.role === 'key' ? 3 : 1.6}\" opacity=\"${(o.role === 'key' ? 1 : 0.75) * e}\"${o.role === 'key' ? ' filter=\"url(#svGlow)\"' : ''}/>`;"),
    # ---- texte sur la figure : taille réglable (ex. point d'interrogation)
    ("lesson/engine/figure.js",
     "font-size=\"${theme.labelSize * 0.8}\" fill=\"${R.c}\" opacity=\"${e}\">${esc(o.text)}</text>`;",
     "font-size=\"${o.size || theme.labelSize * 0.8}\" fill=\"${R.c}\" opacity=\"${e}\">${esc(o.text)}</text>`;"),
    # ---- deux couleurs supplémentaires pour repérer les rapports égaux (style laboratoire) : r1 corail, r2 menthe
    ("lesson/engine/themes.js",
     "key: { c: '#ffd166', w: 4.5, glow: 1 }, axis: { c: '#7d8696', w: 1.8 },",
     "key: { c: '#ffd166', w: 4.5, glow: 1 }, r1: { c: '#ff7b72', w: 4.5, glow: 1 }, r2: { c: '#5eead4', w: 4.5, glow: 1 }, axis: { c: '#7d8696', w: 1.8 },"),
    # ---- navigateur : chemin personnalisé possible (tests locaux)
    ("lesson/scripts/browser.mjs", "export async function launch() {\n",
     "export async function launch() {\n"
     "  if (process.env.PW_EXECUTABLE) return await chromium.launch({ executablePath: process.env.PW_EXECUTABLE, args: (process.env.PW_ARGS || '').split(' ').filter(Boolean) });\n"),
]


def preparer(cible: Path) -> Path:
    if not SKILL.is_dir():
        sys.exit(f"Dossier introuvable : {SKILL}. Le moteur d'origine doit rester dans skills/edu-math-video.")
    dst = cible / "edu-math-video"
    shutil.copytree(SKILL, dst, dirs_exist_ok=True, ignore=shutil.ignore_patterns("node_modules", "__pycache__"))
    for nom, dest in OVERLAY.items():
        shutil.copyfile(FR / "overlay" / nom, dst / dest)
    for nom, dest in EXTRA.items():
        shutil.copyfile(FR / nom, dst / dest)
    for fichier, ancien, nouveau in PATCHES:
        p = dst / fichier
        txt = p.read_text(encoding="utf-8")
        if ancien not in txt:
            sys.exit(f"Correctif impossible : texte attendu introuvable dans {fichier}\n  -> {ancien[:90]!r}\n"
                     "Le code d'origine a changé ; il faut mettre à jour edulab-fr/appliquer_fr.py.")
        if txt.count(ancien) > 1 and not ancien.startswith('"'):
            sys.exit(f"Correctif ambigu : texte présent plusieurs fois dans {fichier}\n  -> {ancien[:90]!r}")
        p.write_text(txt.replace(ancien, nouveau), encoding="utf-8")
    return dst


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cible", default=str(RACINE / "build"))
    a = ap.parse_args()
    d = preparer(Path(a.cible))
    print(f"Copie française prête : {d}")
