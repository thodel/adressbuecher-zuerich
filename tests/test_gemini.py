"""Gemini-Text mit den Zeichen der qwen-Lesung verbinden (scripts/gemini/verbinden.py).

    python3 -m unittest discover -s tests
"""
import importlib.util
import unittest
from collections import Counter
from pathlib import Path

spec = importlib.util.spec_from_file_location("verbinden", Path(__file__).resolve().parents[1] / "scripts" / "gemini" / "verbinden.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)

SEITE = """Huber-Meier, Anna, geb. Frei, Wwe., Part., III Lagerstr. 55. ¦ f=Huber ¦ a=Meier ¦ v=Anna ¦ s=geb. Frei, Wwe. ¦ b=Part. ¦ k=III ¦ st=Lagerstr. ¦ n=55.
— Ernst, Commis, III Schreinergasse 64. ¦ f=Huber ¦ v=Ernst ¦ b=Commis ¦ k=III ¦ st=Schreinergasse ¦ n=64
# Schulartikel
Vorbrodt, Paul, I Kirchg. 21 (en gros). ¦ f=Vorbrodt ¦ v=Paul ¦ b=(en gros) ¦ k=I ¦ st=Kirchg. ¦ n=21
## 3"""


class Verbinden(unittest.TestCase):
    def test_felder_und_rubrik(self):
        a, b, c = V.parse(SEITE)
        self.assertEqual((a["surname"], a["alliance_name"], a["civil_status"], a["street"]), ("Huber", "Meier", "geb. Frei, Wwe.", "Lagerstr."))
        self.assertEqual((b["heading"], c["heading"]), ("", "Schulartikel"))

    def test_zeichen_kommen_von_qwen(self):
        """Gemini liess die Zeichen weg; qwen verlas dafür die Strasse."""
        q = ["☎Huber-Meier, Anna, geb. Frei, Wwe., Part., III Lagerstr. 55.", "— Ernst, Commis, III Schreinerstrasse 64.", "§*Vorbrodt, Paul, I Kirchg. 21 (en gros)."]
        es, head = V.page(SEITE, q, "Schuhmacher", True, Counter())
        self.assertEqual([(e["phone"], e["text"][:8]) for e in es], [("1", "☎Huber-M"), ("", "— Ernst,"), ("1", "☎*Vorbro")])
        self.assertIn("Schreinergasse 64", es[1]["text"])
        self.assertEqual(([e["heading"] for e in es], head), (["Schuhmacher", "Schuhmacher", "Schulartikel"], "Schulartikel"))
        self.assertEqual([e["dash_prefix"] for e in es], [False, True, False])

    def test_ohne_qwen_gilt_gemini(self):
        es, _ = V.page(SEITE.replace("Huber-Meier", "☎Huber-Meier", 1), [], "", False, Counter())
        self.assertEqual([e["phone"] for e in es], ["1", "", ""])

    def test_zeichen_im_berufsregister(self):
        """☎ von beiden; der Stern von qwen oder aus «☎*»; ein einzelner Stern von Gemini ist zweideutig (1912 S. 822: Telefon)."""
        def zeichen(g, q, berufe=True):
            names = ["Abel, Ed., I Rennweg 1.", "Hug, Max, III Zollstr. 2.", "Rau, Gust., V Seestr. 3."]
            t = "\n".join(f"{z}{n} ¦ f=X" for z, n in zip(g, names)) + "\n## 3"
            return [V.sign(e["text"]) for e in V.page(t, [z + n for z, n in zip(q, names)], "", berufe, Counter())[0]]
        self.assertEqual(zeichen(["☎", "☎*", ""], ["", "", ""]), ["☎", "☎*", ""])        # S. 763: qwen blind
        self.assertEqual(zeichen(["*", "", ""], ["☎", "☎", ""]), ["☎", "☎", ""])        # S. 822
        self.assertEqual(zeichen(["", "*", "☎"], ["", "☎*", "☎"]), ["", "☎*", "☎"])
        self.assertEqual(zeichen(["*", "*", ""], ["", "", ""]), ["☎", "☎", ""])          # S. 712: nur Sterne, qwen blind
        self.assertEqual(zeichen(["☎", "☎", ""], ["☎", "", ""], False), ["☎", "", ""])  # Einwohnerteil: qwen gilt …
        self.assertEqual(zeichen(["☎", "", ""], ["", "", ""], False), ["☎", "", ""])     # … ausser es war blind

    def test_ausgelassene_zeile_verschiebt_die_zeichen_nicht(self):
        g = ["Abt, Jos., I Rennweg 1.", "Bär, Karl, I Rennweg 2.", "Cotti, Anna, I Rennweg 3."]
        self.assertEqual(V.pairs(g, ["Abt, Jos., I Rennweg 1.", "☎Cotti, Anna, I Rennweg 3."]), {0: 0, 2: 1})

    def test_gedruckte_telefonnummer(self):
        import importlib
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        rx = importlib.import_module("80_telefon").PRINTED_NO
        for text, want in (("III Weststrasse 84. Telephon 227.", "227"), ("I Rennweg 38. Telephon-Nr. 6741", "6741"), ("V Kreuzstr. 82. Teleph. 4851.", "4851"),
                           ("7 Freiestr. 88. Tel. 23.940 (2-4).", None), ("1 Marktg. 2; Tel. 41 211", None),
                           ("Telephonistin, II Freigutstrasse 26.", None), ("Telegraphenbauer, I Glockeng. 13.", None)):
            m = rx.search(text)
            self.assertEqual(m and m.group(1), want, text)

    def test_anweisung_folgt_dem_druck(self):
        """1914 arabische Kreise, ab 1925 der Allianzname in Klammern, ab 1934 elf Kreise."""
        import sys
        sp = importlib.util.spec_from_file_location("stapel", Path(__file__).resolve().parents[1] / "scripts" / "gemini" / "stapel.py")
        s, argv = importlib.util.module_from_spec(sp), sys.argv
        sys.argv = ["stapel.py"]
        try:
            sp.loader.exec_module(s)
        finally:
            sys.argv = argv
        self.assertIn("k=III", s.prompt("1912"))
        self.assertNotIn("k=III", s.prompt("1914"))
        self.assertIn("«Huber-Meier»", s.prompt("1922"))
        self.assertNotIn("«Huber-Meier»", s.prompt("1925"))
        self.assertIn("1 bis 8", s.prompt("1930"))
        self.assertIn("1 bis 11", s.prompt("1935"))


if __name__ == "__main__":
    unittest.main()
