"""Regeln für einzelne Wörter (scripts/nachbarbaende.py, word_fix), nur für 1894 und 1921."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from nachbarbaende import REGELN, word_fix  # noqa: E402


def row(**kw):
    r = dict.fromkeys(("surname", "forename", "alliance_name", "occupation_raw", "street_raw", "heading", "qa_flags", "text"), "")
    return {**r, "section": "einwohner", **kw}


def many(n=60, **kw):
    return [row(**kw) for _ in range(n)]


class Woerter(unittest.TestCase):
    def test_strasse_und_beruf(self):
        near = many(street_raw="Steinhalde", occupation_raw="Asphalteur")
        r = row(street_raw="Steinalde", occupation_raw="Asphaltteur")
        word_fix([r], near)
        self.assertEqual((r["street_raw"], r["occupation_raw"]), ("Steinhalde", "Asphalteur"))
        self.assertIn("nb_wort:Steinalde", r["qa_flags"])

    def test_beruf_bleibt(self):
        """Beugung, Schreibvariante, anderes Wort und Bruchstück bleiben."""
        near = many(occupation_raw="Optische Inspektor Bierführer Advokat")
        for w in ("Optisch", "Inspector", "Bierfahrer", "A dvokat"):
            r = row(occupation_raw=w)
            word_fix([r], near)
            self.assertEqual(r["occupation_raw"], w)

    def test_familienname_nur_nach_alphabet(self):
        near = [x for n in ("Eppinger", "Eppler", "Erb", "Keller", "Kellmann", "Kemp") for x in many(surname=n)]
        rows = [row(surname=n) for n in ("Eppinger", "Eppier", "Erb", "Keller", "Kellner", "Kemp")]
        word_fix(rows, near)
        self.assertEqual([r["surname"] for r in rows], ["Eppinger", "Eppler", "Erb", "Keller", "Kellner", "Kemp"])

    def test_vorname_als_allianzname(self):
        near = many(forename="Ludwig", surname="Braun")
        r = row(surname="Braun", alliance_name="Ludwig", text="— Ludwig, Gärtnermeister, 4 Militärstrasse 94.")
        a = row(surname="Braun", alliance_name="Ludwig", text="— -Ludwig, Gärtnermeister, 4 Militärstrasse 94.")
        word_fix([r, a], near)
        self.assertEqual((r["forename"], r["alliance_name"]), ("Ludwig", ""))
        self.assertEqual((a["forename"], a["alliance_name"]), ("", "Ludwig"))

    def test_akzent(self):
        near = many(surname="Kälin")
        rows = [row(surname="Kálin"), row(surname="Hájek")]
        word_fix(rows, near)
        self.assertEqual([r["surname"] for r in rows], ["Kälin", "Hájek"])

    def test_nur_zwei_baende(self):
        self.assertEqual({v for v, r in REGELN.items() if "woerter" in r}, {"1894", "1921"})


if __name__ == "__main__":
    unittest.main()
