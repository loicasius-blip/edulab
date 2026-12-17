#!/usr/bin/env python3
"""EduLab-FR — vérification mathématique des exercices (sympy).

Un exercice (fichier .json) contient une liste "verifications". Chacune est recalculée ici de façon
indépendante ; si UNE SEULE est fausse, la vidéo n'est pas produite.

Types disponibles (écriture sympy : * pour multiplier, ^ pour les puissances, sqrt(), pi) :

  {"type": "egal",      "a": "2*(x+3)", "b": "2*x+6"}                       identité : a et b sont égaux
  {"type": "valeur",    "expr": "sqrt(3^2+4^2)", "vaut": "5"}              valeur exacte
  {"type": "numerique", "expr": "22/7", "vaut": "3.1428", "tol": 0.001}    valeur approchée
  {"type": "equation",  "eq": "5*x-7=3*x+9", "var": "x", "solutions": ["8"]}
  {"type": "systeme",   "eqs": ["x+y=5", "x-y=1"], "vars": ["x","y"], "solution": {"x": "3", "y": "2"}}
  {"type": "derivee",   "f": "x^2-2*x", "var": "x", "vaut": "2*x-2"}
  {"type": "distance",  "A": [0,3], "B": [4,0], "vaut": "5"}               distance (2D ou 3D)

Chaque vérification peut avoir :
  "label"   : une phrase pour le rapport
  "nom"     : (valeur / numerique / distance / derivee) le nom de la grandeur, ex. "AC" : toute affirmation
              « AC=<nombre> » de la leçon qui contredit la valeur vérifiée fait refuser la vidéo.
              Pour les équations et systèmes, le nom est la variable (x, y…) automatiquement.
  "affiche" : un texte qui DOIT apparaître dans la leçon (tableau, voix ou sous-titres), par exemple "x=8".
              Cela garantit que le résultat vérifié est bien celui qui est montré aux élèves.

Usage : python3 verifier.py exercice.json        (code de sortie 0 = tout est juste)
"""
import json, re, sys

import sympy as sp
from sympy.parsing.sympy_parser import (convert_xor, implicit_multiplication_application, parse_expr,
                                        standard_transformations)

TRANSF = standard_transformations + (implicit_multiplication_application, convert_xor)


def lire(s, locales=None):
    """Texte → expression sympy. Refuse les entrées qui ressemblent à du code."""
    s = str(s).strip().replace("−", "-").replace("×", "*").replace("÷", "/").replace("²", "^2").replace("³", "^3").replace(",", ".")
    if re.search(r"__|import|lambda|exec|eval|open\(", s):
        raise ValueError(f"expression refusée : {s!r}")
    return parse_expr(s, local_dict=locales or {}, transformations=TRANSF)


def egaux(a, b):
    d = sp.simplify(a - b)
    if d == 0:
        return True
    try:  # dernier recours : comparaison numérique
        return abs(complex(sp.N(d))) < 1e-9
    except (TypeError, ValueError):
        return False


def ensemble_egal(trouves, attendus):
    if len(trouves) != len(attendus):
        return False
    restants = list(attendus)
    for t in trouves:
        for k, a in enumerate(restants):
            if egaux(t, a):
                restants.pop(k)
                break
        else:
            return False
    return True


def verifier_une(v):
    """Renvoie (ok, détail)."""
    t = v.get("type")
    if t == "egal":
        a, b = lire(v["a"]), lire(v["b"])
        return egaux(a, b), f"{v['a']}  =?  {v['b']}"
    if t == "valeur":
        e, w = lire(v["expr"]), lire(v["vaut"])
        return egaux(e, w), f"{v['expr']} = {sp.simplify(e)}  (annoncé : {v['vaut']})"
    if t == "numerique":
        e, w = float(sp.N(lire(v["expr"]))), float(sp.N(lire(v["vaut"])))
        tol = float(v.get("tol", 1e-6))
        return abs(e - w) <= tol, f"{v['expr']} ≈ {e:.6g}  (annoncé : {v['vaut']}, tolérance {tol})"
    if t == "equation":
        var = sp.Symbol(v.get("var", "x"), real=True)
        loc = {var.name: var}
        g, d = v["eq"].split("=", 1) if v["eq"].count("=") == 1 else (_ for _ in ()).throw(ValueError("une équation contient un seul signe ="))
        sol = sp.solveset(sp.Eq(lire(g, loc), lire(d, loc)), var, domain=sp.S.Reals)
        attendus = [lire(x) for x in v.get("solutions", [])]
        if not isinstance(sol, sp.FiniteSet):
            ok = (not attendus and sol == sp.S.EmptySet)
            return ok, f"{v['eq']} → ensemble de solutions {sol}"
        return ensemble_egal(list(sol), attendus), f"{v['eq']} → solutions {sorted(map(str, sol))}  (annoncé : {v.get('solutions')})"
    if t == "systeme":
        vs = [sp.Symbol(n, real=True) for n in v["vars"]]
        loc = {x.name: x for x in vs}
        eqs = []
        for e in v["eqs"]:
            g, d = e.split("=", 1)
            eqs.append(sp.Eq(lire(g, loc), lire(d, loc)))
        sol = sp.solve(eqs, vs, dict=True)
        att = {sp.Symbol(k, real=True): lire(x) for k, x in v["solution"].items()}
        ok = len(sol) == 1 and all(k in sol[0] and egaux(sol[0][k], x) for k, x in att.items()) and len(sol[0]) == len(att)
        return ok, f"système {v['eqs']} → {sol}  (annoncé : {v['solution']})"
    if t == "derivee":
        var = sp.Symbol(v.get("var", "x"))
        f = lire(v["f"], {var.name: var})
        d = sp.diff(f, var)
        return egaux(d, lire(v["vaut"], {var.name: var})), f"({v['f']})' = {d}  (annoncé : {v['vaut']})"
    if t == "distance":
        A, B = v["A"], v["B"]
        d = sp.sqrt(sum((lire(a) - lire(b)) ** 2 for a, b in zip(A, B)))
        return egaux(d, lire(v["vaut"])), f"distance {A}{B} = {sp.simplify(d)}  (annoncé : {v['vaut']})"
    raise ValueError(f"type de vérification inconnu : {t!r}")


def _chaines(x):
    if isinstance(x, str):
        yield x
    elif isinstance(x, dict):
        for k, v in x.items():
            if k != "verifications":
                yield from _chaines(v)
    elif isinstance(x, list):
        for v in x:
            yield from _chaines(v)


def _norm(s):
    s = re.sub(r"\\(?:left|right|!|,|;|:| )", "", s)
    s = s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac").replace("−", "-")
    return re.sub(r"[\s$]", "", s)



def _nombre(txt):
    """'2{,}5' / '2,5' / '2.5' / '-4' -> Fraction sympy (None si illisible)."""
    try:
        return sp.nsimplify(txt.replace("{,}", ".").replace(",", "."), rational=True)
    except Exception:
        return None


def _valeurs_annoncees(v):
    """Pour une vérification : {nom: [valeurs vérifiées]}."""
    t = v.get("type")
    out = {}
    try:
        if t == "equation":
            var = sp.Symbol(v.get("var", "x"), real=True)
            g, d = v["eq"].split("=", 1)
            sol = sp.solveset(sp.Eq(lire(g, {var.name: var}), lire(d, {var.name: var})), var, domain=sp.S.Reals)
            if isinstance(sol, sp.FiniteSet):
                out[var.name] = list(sol)
        elif t == "systeme":
            for k, x in v["solution"].items():
                out[k] = [lire(x)]
        elif v.get("nom") and t in ("valeur", "numerique", "distance", "derivee"):
            out[v["nom"]] = [lire(v["vaut"])]
    except Exception:
        pass
    return out


def contradictions(lecon, texte):
    """Cherche dans la leçon des affirmations « nom=nombre » qui contredisent les valeurs vérifiées."""
    permis = {}
    for v in lecon.get("verifications") or []:
        for nom, vals in _valeurs_annoncees(v).items():
            permis.setdefault(nom, []).extend(vals)
    trouvees = []
    for nom, vals in permis.items():
        rx = re.compile(r"(?<![\w\\.])" + re.escape(nom) + r"=(-?\d+(?:(?:\{,\}|[.,])\d+)?)"
                        r"(?: ?(?:cm|mm|dm|km|kg|mg|ml|cl|min|[mgLhs°%]))?(?![\w^/\\]|\{,\}\d|[.,]\d)")
        for m in rx.finditer(texte):
            n = _nombre(m.group(1))
            if n is None or not any(egaux(n, a) for a in vals):
                trouvees.append((nom, m.group(0), sorted({str(sp.simplify(a)) for a in vals})))
    return trouvees


def _norm_lisible(s):
    """Comme _norm mais en gardant les espaces entre les mots (pour repérer « nom=nombre unité »)."""
    s = re.sub(r"\\(?:left|right|!|,|;|:)", "", s).replace("\\ ", " ")
    s = s.replace("\\dfrac", "\\frac").replace("−", "-").replace("$", "")
    s = re.sub(r"\s*=\s*", "=", s)
    return re.sub(r"\s+", " ", s)


def verifier_lecon(lecon):
    """Renvoie (liste de (ok, label, détail), tout_ok)."""
    verifs = lecon.get("verifications") or []
    texte = _norm("\n".join(_chaines(lecon)))
    res = []
    for k, v in enumerate(verifs, 1):
        label = v.get("label") or f"vérification {k}"
        try:
            ok, detail = verifier_une(v)
        except Exception as ex:  # expression mal écrite, etc.
            ok, detail = False, f"impossible de vérifier : {ex}"
        if ok and v.get("affiche") and _norm(v["affiche"]) not in texte:
            ok, detail = False, f"{detail}\n      mais « {v['affiche']} » n'apparaît nulle part dans la leçon (le résultat montré n'est pas celui vérifié)"
        res.append((ok, label, detail))
    lisible = _norm_lisible("\n".join(_chaines(lecon)))
    for nom, trouve, permis in contradictions(lecon, lisible):
        res.append((False, f"contradiction : « {trouve} » est écrit dans la leçon",
                    f"mais la valeur vérifiée de {nom} est {' ou '.join(permis)}"))
    return res, bool(res) and all(r[0] for r in res)


def rapport(res):
    lignes = []
    for ok, label, detail in res:
        lignes.append(f"  {'✔' if ok else '✘'} {label} : {detail}")
    return "\n".join(lignes)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    lecon = json.load(open(sys.argv[1], encoding="utf-8"))
    res, ok = verifier_lecon(lecon)
    if not res:
        print("Aucune vérification déclarée dans l'exercice (champ \"verifications\") : refusé.")
        sys.exit(1)
    print(rapport(res))
    print("\nRésultat : " + ("TOUT EST JUSTE" if ok else "ERREUR MATHÉMATIQUE — la vidéo ne sera pas produite"))
    sys.exit(0 if ok else 1)
