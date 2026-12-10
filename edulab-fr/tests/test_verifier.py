import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from verifier import verifier_lecon


def run(verifs, texte=""):
    return verifier_lecon({"scenes": [{"beats": [{"say": texte}]}], "verifications": verifs})


class Verifier(unittest.TestCase):
    def ok(self, v, texte=""):
        res, tout = run([v], texte)
        self.assertTrue(tout, res)

    def ko(self, v, texte=""):
        res, tout = run([v], texte)
        self.assertFalse(tout, res)

    def test_equation_juste_et_fausse(self):
        self.ok({"type": "equation", "eq": "5*x-7=3*x+9", "solutions": ["8"]})
        self.ko({"type": "equation", "eq": "5*x-7=3*x+9", "solutions": ["7"]})

    def test_equation_deux_solutions_et_sans_solution(self):
        self.ok({"type": "equation", "eq": "x^2-5*x+6=0", "solutions": ["2", "3"]})
        self.ko({"type": "equation", "eq": "x^2-5*x+6=0", "solutions": ["2"]})
        self.ok({"type": "equation", "eq": "x^2+1=0", "solutions": []})

    def test_valeur_exacte(self):
        self.ok({"type": "valeur", "expr": "sqrt(3^2+4^2)", "vaut": "5"})
        self.ok({"type": "valeur", "expr": "sqrt(8)", "vaut": "2*sqrt(2)"})
        self.ko({"type": "valeur", "expr": "sqrt(8)", "vaut": "3"})

    def test_fraction_et_virgule(self):
        self.ok({"type": "valeur", "expr": "5/2", "vaut": "2,5"})

    def test_egal_et_derivee(self):
        self.ok({"type": "egal", "a": "(x+1)^2", "b": "x^2+2*x+1"})
        self.ko({"type": "egal", "a": "(x+1)^2", "b": "x^2+1"})
        self.ok({"type": "derivee", "f": "x^2-2*x", "vaut": "2*x-2"})

    def test_systeme(self):
        self.ok({"type": "systeme", "eqs": ["x+y=5", "x-y=1"], "vars": ["x", "y"], "solution": {"x": "3", "y": "2"}})
        self.ko({"type": "systeme", "eqs": ["x+y=5", "x-y=1"], "vars": ["x", "y"], "solution": {"x": "2", "y": "3"}})

    def test_distance_et_numerique(self):
        self.ok({"type": "distance", "A": [0, 3], "B": [4, 0], "vaut": "5"})
        self.ok({"type": "numerique", "expr": "22/7", "vaut": "3.1428", "tol": 0.001})
        self.ko({"type": "numerique", "expr": "22/7", "vaut": "3.2", "tol": 0.001})

    def test_affiche_doit_apparaitre(self):
        self.ok({"type": "equation", "eq": "2*x=8", "solutions": ["4"], "affiche": "x = 4"}, "donc $x=4$")
        self.ko({"type": "equation", "eq": "2*x=8", "solutions": ["4"], "affiche": "x = 4"}, "donc $x=5$")

    def test_contradiction_detectee_meme_si_le_bon_resultat_apparait_ailleurs(self):
        v = {"type": "equation", "eq": "2*x=16", "solutions": ["8"], "affiche": "x=8"}
        res, tout = run([v], "Tester avec $x=8$ ... donc !!$x=9$!!")
        self.assertFalse(tout, res)
        res, tout = run([v], "Tester avec $x=8$ ... donc !!$x=8$!!")
        self.assertTrue(tout, res)

    def test_contradiction_sur_valeur_nommee(self):
        v = {"type": "valeur", "expr": "sqrt(25)", "vaut": "5", "nom": "AC", "affiche": "AC=5"}
        self.assertTrue(run([v], "$AC=5$ cm")[1])
        self.assertFalse(run([v], "$AC=5$ cm puis $AC=6$ cm")[1])

    def test_pas_de_faux_positif_sur_2x_egal(self):
        v = {"type": "equation", "eq": "2*x=16", "solutions": ["8"]}
        self.assertTrue(run([v], "$2x=16$ puis $x=8$ et $4x=3$")[1])

    def test_entree_dangereuse_ou_invalide(self):
        self.ko({"type": "valeur", "expr": "__import__('os')", "vaut": "1"})
        self.ko({"type": "inconnu"})

    def test_sans_verification_refuse(self):
        _, tout = verifier_lecon({"scenes": []})
        self.assertFalse(tout)


if __name__ == "__main__":
    unittest.main()
