#!/usr/bin/env python3
"""EduLab-FR — de l'exercice (.json) à la vidéo MP4 1080p avec voix et sous-titres français.

Étapes (chacune s'arrête avec un message clair en cas de problème) :
  1. vérification mathématique (sympy)            -> refuse la vidéo si un résultat est faux
  2. préparation du moteur français                -> appliquer_fr.py
  3. construction : voix française + synchronisation + planches de contrôle
  4. rendu vidéo 1920×1080, 30 images/s
  5. contrôles du MP4 et des sous-titres           -> rapport.txt
  6. livrables dans sorties/<nom>/

Usage :
  python3 edulab-fr/pipeline.py exercices/mon_exercice.json [--sortie sorties] [--voix edge]
                                [--apercu] [--tolerer] [--duree-libre]
"""
import argparse, json, os, re, shutil, subprocess, sys
from pathlib import Path

FR = Path(__file__).resolve().parent
RACINE = FR.parent
sys.path.insert(0, str(FR))
import appliquer_fr  # noqa: E402
import verifier  # noqa: E402

STYLES_TABLEAU = ("chalk", "whiteboard", "notebook")
DUREE_MIN, DUREE_MAX = 120, 240  # 2 à 4 minutes

TRADUCTIONS = [
    (r"公式请用.*?：\"?(.*)", "Formule écrite en texte brut — à écrire en LaTeX entre $…$ : {0}"),
    (r"锚点未找到：\"(.*?)\"（(.*?)）.*", "Repère « at » introuvable dans la phrase parlée : « {0} » ({1}) — le geste sera placé au hasard dans la phrase"),
    (r"缺少读题开场.*", "Il manque l'énoncé : ajoutez le champ \"intro\""),
    (r"hide 目标不存在：(.*)", "hide : aucune action n'a l'id « {0} »"),
    (r"无法识别的动作：(.*)", "Action non reconnue : {0}"),
]
LAYOUT = {
    "overflow-x": "ligne du tableau trop large (à couper en deux)",
    "overflow-y": "trop de lignes pour une page du tableau (alléger ou séparer la scène)",
    "label-overlap": "deux étiquettes de la figure se chevauchent",
    "label-outside": "une étiquette de la figure sort de l'image",
}


def trad(w):
    for rx, modele in TRADUCTIONS:
        m = re.match(rx, w, re.S)
        if m:
            return modele.format(*m.groups())
    return w


def trad_layout(r):
    t = r.get("type", "?")
    if t.startswith("label-under-"):
        base = f"une étiquette de la figure est masquée par {t[len('label-under-'):]}"
    else:
        base = LAYOUT.get(t, t)
    det = " / ".join(str(r[k]) for k in ("a", "b", "text", "id") if r.get(k))
    return f"{base}" + (f" [{det}]" if det else "")


class Rapport:
    def __init__(self):
        self.lignes, self.erreurs, self.avertissements = [], [], []

    def ecrire(self, s=""):
        print(s, flush=True)
        self.lignes.append(s)

    def err(self, s):
        self.erreurs.append(s)
        self.ecrire(f"  ✘ {s}")

    def avert(self, s):
        self.avertissements.append(s)
        self.ecrire(f"  ⚠ {s}")

    def ok(self, s):
        self.ecrire(f"  ✔ {s}")


def ffprobe(fichier):
    r = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(fichier)],
                       capture_output=True, text=True)
    return json.loads(r.stdout) if r.returncode == 0 else None


def lire_srt(chemin):
    blocs = re.split(r"\n\s*\n", Path(chemin).read_text(encoding="utf-8").strip())
    out = []
    for b in blocs:
        L = b.strip().split("\n")
        m = re.match(r"(\d+):(\d+):(\d+),(\d+) --> (\d+):(\d+):(\d+),(\d+)", L[1]) if len(L) >= 3 else None
        if not m:
            continue
        g = list(map(int, m.groups()))
        out.append((g[0] * 3600 + g[1] * 60 + g[2] + g[3] / 1000, g[4] * 3600 + g[5] * 60 + g[6] + g[7] / 1000, "\n".join(L[2:])))
    return out


def ecrire_srt(chemin, caps):
    def f(t):
        ms = round(t * 1000)
        h, ms = divmod(ms, 3600000)
        m, ms = divmod(ms, 60000)
        s, ms = divmod(ms, 1000)
        return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"
    Path(chemin).write_text("\n".join(f"{i}\n{f(a)} --> {f(b)}\n{t}\n" for i, (a, b, t) in enumerate(caps, 1)), encoding="utf-8")


def corriger_srt(chemin):
    """Les repères mot à mot d'edge-tts se chevauchent parfois de quelques centièmes de seconde :
    on raccourcit la fin d'un sous-titre pour qu'elle ne dépasse pas le début du suivant.
    Renvoie (nombre de sous-titres ajustés, plus grand chevauchement en secondes)."""
    caps = lire_srt(chemin)
    n, pire, out = 0, 0.0, []
    for k, (a, b, t) in enumerate(caps):
        if k + 1 < len(caps):
            suivant = caps[k + 1][0]
            if b > suivant + 1e-6:
                pire, n = max(pire, b - suivant), n + 1
                if suivant > a + 0.05:
                    b = suivant
        out.append((a, b, t))
    if n:
        ecrire_srt(chemin, out)
    return n, pire


def tester_voix(voix):
    """Vérifie que la voix gratuite répond AVANT de lancer un long rendu. Renvoie (ok, message)."""
    if voix != "edge":
        return True, ""
    code = (
        "import asyncio, os, edge_tts\n"
        "async def m():\n"
        "    n = 0\n"
        "    v = os.environ.get('EDULAB_EDGE_VOICE', os.environ.get('EDGE_VOICE', 'fr-FR-DeniseNeural'))\n"
        "    async for c in edge_tts.Communicate('Bonjour les élèves', v).stream():\n"
        "        if c['type'] == 'audio': n += len(c['data'])\n"
        "    return n\n"
        "print(asyncio.run(asyncio.wait_for(m(), 40)))\n")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True)
    if r.returncode == 0 and r.stdout.strip().isdigit() and int(r.stdout.strip()) > 1000:
        return True, f"voix edge-tts joignable ({int(r.stdout.strip()) // 1024} Ko de son reçus)"
    derniere = (r.stderr.strip().splitlines() or ["aucune réponse"])[-1][:200]
    return False, ("le service vocal gratuit de Microsoft (edge-tts) ne répond pas depuis cet ordinateur : " + derniere +
                   "\n      Causes possibles : pas d'accès Internet, ou Microsoft refuse ces requêtes. Relancez plus tard, "
                   "ou demandez à Claude de passer à la voix de secours.")


def controler_video(rap, video, srt, tl, duree_libre):
    rap.ecrire("\n[5] Contrôle du fichier vidéo")
    info = ffprobe(video)
    if not info:
        rap.err("le fichier vidéo est illisible (ffprobe)")
        return
    vs = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    au = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"]["duration"])
    taille = int(info["format"]["size"]) / 1e6
    if not vs:
        rap.err("pas de piste vidéo")
        return
    (rap.ok if (vs["width"], vs["height"]) == (1920, 1080) else rap.err)(f"résolution {vs['width']}×{vs['height']} (attendu 1920×1080)")
    (rap.ok if vs["codec_name"] == "h264" else rap.err)(f"codec vidéo {vs['codec_name']} (attendu h264, lisible partout)")
    (rap.ok if au else rap.err)("piste audio présente" if au else "aucune piste audio")
    rap.ok(f"durée {int(dur // 60)} min {int(dur % 60):02d} s — {taille:.1f} Mo")
    if not duree_libre and not (DUREE_MIN <= dur <= DUREE_MAX):
        rap.avert(f"durée hors de la fourchette 2–4 min ({dur:.0f} s) : ajuster le nombre de phrases")
    # sous-titres
    n_aj, pire = corriger_srt(srt)
    caps = lire_srt(srt)
    (rap.ok if caps else rap.err)(f"{len(caps)} lignes de sous-titres")
    if caps:
        mal = [c for c in caps if re.search(r"[\\$]|\{|\}", c[2])]
        (rap.err if mal else rap.ok)(f"{len(mal)} sous-titre(s) contenant du code LaTeX : « {mal[0][2][:50]} »" if mal else "aucun code LaTeX dans les sous-titres")
        if pire > 0.5:
            rap.err(f"sous-titres qui se chevauchent de {pire:.2f} s : problème de synchronisation de la voix")
        elif n_aj:
            rap.ok(f"{n_aj} sous-titre(s) ajusté(s) dans le fichier .srt (chevauchement maximal {pire:.2f} s, sans gravité)")
        else:
            rap.ok("sous-titres ordonnés, sans chevauchement")
        (rap.ok if all(c[0] < c[1] for c in caps) else rap.err)("chaque sous-titre a une durée positive")
        dehors = [c for c in caps if c[1] > dur + 0.3]
        (rap.err if dehors else rap.ok)("des sous-titres dépassent la fin de la vidéo" if dehors else "tous les sous-titres tombent dans la durée de la vidéo")
        long_ = max(len(c[2]) for c in caps)
        (rap.avert if long_ > 90 else rap.ok)(f"ligne de sous-titre la plus longue : {long_} caractères")
    # synchronisation voix / animations (d'après la ligne de temps du moteur)
    ancres = [w for w in tl.get("warnings", []) if "锚点未找到" in w]
    (rap.avert if ancres else rap.ok)(f"{len(ancres)} repère(s) de synchronisation non trouvé(s) dans la voix" if ancres else "tous les repères voix ↔ animation ont été trouvés")
    fin_audio = max((a["at"] for a in tl.get("audio", [])), default=0)
    (rap.ok if fin_audio < dur else rap.err)("la narration commence et finit dans la vidéo")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("exercice")
    ap.add_argument("--sortie", default=str(RACINE / "sorties"))
    ap.add_argument("--build", default=str(RACINE / "build"))
    ap.add_argument("--voix", default=os.environ.get("EDULAB_VOIX", "edge"), help="edge (par défaut, gratuite) ou espeak (tests)")
    ap.add_argument("--apercu", action="store_true", help="aperçu : vraie voix et vraie durée, planches de contrôle, mais pas de MP4")
    ap.add_argument("--estimation", action="store_true", help="contrôle de mise en page très rapide : sans voix (durées estimées), sans MP4")
    ap.add_argument("--tolerer", action="store_true", help="produire la vidéo malgré des avertissements de mise en page")
    ap.add_argument("--duree-libre", action="store_true", help="ne pas exiger 2 à 4 minutes (tests)")
    a = ap.parse_args()

    src = Path(a.exercice)
    nom = re.sub(r"[^\w.-]+", "_", src.stem)
    lecon = json.loads(src.read_text(encoding="utf-8"))
    meta = lecon.setdefault("meta", {})
    rap = Rapport()
    sortie = Path(a.sortie) / nom
    sortie.mkdir(parents=True, exist_ok=True)

    def fin(code):
        (sortie / "rapport.txt").write_text("\n".join(rap.lignes) + "\n", encoding="utf-8")
        if code:
            print(f"\nÉCHEC — voir {sortie / 'rapport.txt'}")
        sys.exit(code)

    rap.ecrire(f"=== EduLab-FR : {meta.get('title') or meta.get('titre') or nom} ===")

    # 1. mathématiques
    rap.ecrire("\n[1] Vérification mathématique (sympy)")
    res, ok = verifier.verifier_lecon(lecon)
    if not res:
        rap.err("aucune vérification déclarée dans l'exercice (champ \"verifications\") : refusé")
        fin(2)
    rap.ecrire(verifier.rapport(res))
    if not ok:
        rap.err("ERREUR MATHÉMATIQUE : la vidéo n'est pas produite")
        fin(2)
    rap.ok("tous les résultats sont justes et correspondent à ce qui est affiché")

    # 2. mode et style
    mode = meta.pop("mode", "tableau")
    if mode == "tableau":
        meta.setdefault("style", "whiteboard")
        if meta["style"] not in STYLES_TABLEAU:
            rap.err(f"style « {meta['style']} » incompatible avec le mode tableau ({', '.join(STYLES_TABLEAU)})")
            fin(2)
    elif mode == "animation":
        meta["style"] = "lab"
        if not lecon.get("figure"):
            rap.err("le mode animation exige une \"figure\" (géométrique ou graphique)")
            fin(2)
    else:
        rap.err(f"mode inconnu : {mode!r} (tableau ou animation)")
        fin(2)
    meta["tts"] = a.voix
    lecon.pop("verifications", None)
    rap.ecrire(f"\n[2] Mode « {mode} », style « {meta['style']} », voix « {a.voix} »")

    if not a.estimation:
        okv, msgv = tester_voix(a.voix)
        if not okv:
            rap.err(msgv)
            fin(3)
        if msgv:
            rap.ok(msgv)

    # 3. moteur français
    moteur = appliquer_fr.preparer(Path(a.build))
    lesson_dir = moteur / "lesson"
    if not (lesson_dir / "node_modules").is_dir():
        rap.ecrire("    installation des dépendances du moteur…")
        subprocess.run(["npm", "install", "--no-audit", "--no-fund", "--loglevel=error"], cwd=lesson_dir, check=True)
    travail = Path(a.build) / "travail" / nom
    if travail.exists():
        shutil.rmtree(travail)
    travail.mkdir(parents=True)
    (travail / "lesson.json").write_text(json.dumps(lecon, ensure_ascii=False, indent=1), encoding="utf-8")

    # 4. construction + rendu
    cmd = ["node", str(lesson_dir / "scripts" / "make.mjs"), str(travail / "lesson.json"), "--out", str(travail)]
    sans_video = a.apercu or a.estimation
    cmd += ["--preview"] if a.estimation else ([] if a.apercu else ["--render"])
    if a.tolerer:
        cmd.append("--force")
    env = dict(os.environ, PY=sys.executable, FFMPEG=os.environ.get("FFMPEG", shutil.which("ffmpeg") or "ffmpeg"))
    rap.ecrire("\n[3-4] Construction, voix, contrôle de mise en page" + ("" if sans_video else " et rendu vidéo (plusieurs minutes)…"))
    r = subprocess.run(cmd, env=env, capture_output=True, text=True)
    if r.returncode == 3 and not a.tolerer:
        # code 3 = avertissements : si la mise en page elle-même est correcte (rapport vide), seuls des repères
        # de synchronisation manquent : on poursuit (ils sont signalés dans le rapport) au lieu de bloquer la vidéo.
        try:
            defauts = json.loads((travail / "check" / "report.json").read_text(encoding="utf-8")).get("report", [])
        except Exception:
            defauts = None
        if defauts == []:
            r = subprocess.run(cmd + ["--force"], env=env, capture_output=True, text=True)
    sys.stderr.write("\n".join(l for l in re.sub(r"\r[^\n]*", "", r.stderr).splitlines() if not re.match(r"TTS \d+/\d+", l))[-1500:] if r.returncode else "")
    try:
        resume = json.loads(r.stdout[r.stdout.index("{"):])
    except Exception:
        resume = {}
    tl_path = travail / "timeline.json"
    tl = json.loads(tl_path.read_text(encoding="utf-8")) if tl_path.exists() else {}
    for w in resume.get("warnings", []) or tl.get("warnings", []):
        rap.avert(trad(w))
    for lay in resume.get("layout", []) or []:
        rap.avert("mise en page : " + trad_layout(lay))
    if r.returncode != 0:
        if r.returncode == 3:
            rap.err("la mise en page présente des défauts (voir ci-dessus) : corrigez-les, ou relancez avec --tolerer")
        else:
            msg = (r.stderr or r.stdout).strip().splitlines()
            rap.err("échec de la construction/du rendu : " + (msg[-1] if msg else "erreur inconnue"))
        # planches de contrôle utiles même en cas d'échec
        if (travail / "check").is_dir():
            shutil.copytree(travail / "check", sortie / "apercu", dirs_exist_ok=True)
        fin(1)

    # 5. livrables
    if (travail / "check").is_dir():
        shutil.copytree(travail / "check", sortie / "apercu", dirs_exist_ok=True)
    shutil.copyfile(src, sortie / f"{nom}.exercice.json")
    if sans_video:
        rap.ok(f"planches de contrôle dans {sortie / 'apercu'} (aucune vidéo demandée)")
        d = tl.get("duration", 0)
        rap.ok(f"durée {'estimée' if a.estimation else 'réelle'} : {int(d // 60)} min {int(d % 60):02d} s")
        if not a.duree_libre and not (DUREE_MIN <= d <= DUREE_MAX):
            rap.avert(f"durée hors de la fourchette 2–4 min ({d:.0f} s) : ajuster le nombre de phrases")
        rap.ecrire(f"    voix : {tl.get('tts', {}).get('voice')}")
        fin(0)
    video, srt = travail / "video.mp4", travail / "subtitles.srt"
    shutil.copyfile(video, sortie / f"{nom}.mp4")
    shutil.copyfile(srt, sortie / f"{nom}.srt")
    if (travail / "cover.png").exists():
        shutil.copyfile(travail / "cover.png", sortie / f"{nom}.couverture.png")
    rap.ecrire(f"    voix utilisée : {tl.get('tts', {}).get('voice')} ({tl.get('tts', {}).get('engine')})")
    controler_video(rap, sortie / f"{nom}.mp4", sortie / f"{nom}.srt", tl, a.duree_libre)

    rap.ecrire("")
    if rap.erreurs:
        rap.ecrire(f"RÉSULTAT : {len(rap.erreurs)} erreur(s), {len(rap.avertissements)} avertissement(s)")
        fin(1)
    rap.ecrire(f"RÉSULTAT : vidéo prête — {sortie / (nom + '.mp4')}  ({len(rap.avertissements)} avertissement(s))")
    fin(0)


if __name__ == "__main__":
    main()
