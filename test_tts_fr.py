import importlib.util, os, sys, tempfile, unittest
from pathlib import Path
FR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(FR))
import appliquer_fr


class TtsFr(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        dst = appliquer_fr.preparer(Path(cls.tmp))
        sys.path.insert(0, str(dst / "shared"))
        spec = importlib.util.spec_from_file_location("tts_fr", dst / "shared" / "tts.py")
        cls.tts = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.tts)

    def test_voix_par_defaut_francaise(self):
        t = self.tts.TTS(self.tmp, "edge", ff="ffmpeg")
        self.assertEqual(t.voice_name, "fr-FR-DeniseNeural")

    def test_voix_modifiable(self):
        os.environ["EDGE_VOICE"] = "fr-FR-HenriNeural"
        try:
            self.assertEqual(self.tts.TTS(self.tmp, "edge", ff="ffmpeg").voice_name, "fr-FR-HenriNeural")
        finally:
            del os.environ["EDGE_VOICE"]

    def test_mots_edge(self):
        ev = [{"type": "WordBoundary", "offset": 5_000_000, "duration": 3_000_000, "text": "Bonjour"},
              {"type": "WordBoundary", "offset": 9_000_000, "duration": 4_000_000, "text": "tout"}]
        w = self.tts.edge_words(ev)
        self.assertEqual([x["w"] for x in w], ["Bonjour", "tout"])
        self.assertAlmostEqual(w[0]["s"], 0.5)
        self.assertAlmostEqual(w[0]["e"], 0.8)

    def test_phrase_decoupee_en_mots(self):
        ev = [{"type": "SentenceBoundary", "offset": 0, "duration": 20_000_000, "text": "un deux trois"}]
        w = self.tts.edge_words(ev)
        self.assertEqual(len(w), 3)
        self.assertAlmostEqual(w[-1]["e"], 2.0)
        self.assertTrue(all(a["e"] <= b["s"] + 1e-9 for a, b in zip(w, w[1:])))

    def test_estimation_sans_voix_plausible(self):
        # 100 caractères ≈ 7 s (et non 20 s comme avec la constante chinoise)
        self.assertEqual(self.tts.proportional_words("a b", 2.0)[-1]["e"], 2.0)

    def test_pron_fr_neutre(self):
        sys.path.insert(0, str(Path(self.tmp) / "edu-math-video" / "shared"))
        import pron
        self.assertEqual(pron.to_tts("Bonjour")[0], "Bonjour")
        self.assertEqual(pron.lint("Bonjour"), [])


if __name__ == "__main__":
    unittest.main()
