"""Die Kontrollseite speichert Treffer in anderen Bänden als Verweis ohne Text (scripts/korrektur_daten.py).

Nichts darf dabei verloren gehen: Stufe, Band, ID, Belege und der Text müssen sich wieder herstellen lassen, auch wenn
der andere Band nach 81_baende.py geändert wurde.

    python3 -m unittest discover -s tests -v
"""
import ast
import gzip
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import korrektur_daten as kd  # noqa: E402

TEXTE = {"1916-einwohner-033-001": "Abegg, Hans, Schlosser", "1916-einwohner-1033-120": "x" * 300,
         "1914-einwohner-040-002": "neue Lesung"}
TREFFER = [  # (entry_id, Stufe, Band, ID, Text, Belege), nicht nach ID geordnet
    ("1915-einwohner-1020-007", "sicher", "1916", "1916-einwohner-1033-120", "x" * 160, "vorname;strasse"),
    ("1915-einwohner-033-001", "wahrscheinlich", "1916", "1916-einwohner-033-001", "Abegg, Hans, Schlosser", "vorname"),
    ("1915-einwohner-033-001", "sicher", "1914", "1914-einwohner-040-002", "alte Lesung", "vorname"),
    ("1915-einwohner-033-001", "möglich", "1914", "1914-einwohner-039-900", "gibt es nicht mehr", "strasse"),
    ("1915-berufe-700-001", "sicher", "1916", "1916-einwohner-033-001", "Abegg, Hans, Schlosser", "vorname"),
]


def _js() -> str:
    """Die Funktionen der Seite, die die Treffer lesen (codeOf … hits)."""
    s = (ROOT / "scripts" / "90_seite.py").read_text(encoding="utf-8")
    return s[s.index("const codeOf"):s.index("function otherText")]


class Treffer(unittest.TestCase):
    def setUp(self):
        self.parts = json.loads(json.dumps(kd.pack_hits(TREFFER, TEXTE.get)))

    def test_id_hin_und_zurueck(self):
        for e in ("1915-einwohner-033-001", "1940-berufe-1307-119"):
            self.assertEqual(kd.join_id(*kd.split_id(e)), e)
        for e in ("1915-einwohner-33-001", "1915-einwohner-0033-001", "1915-einwohner-033-1000", "1915-einwohner-033-001#2"):
            with self.assertRaises(ValueError, msg=e):
                kd.split_id(e)

    def test_kein_treffer_geht_verloren(self):
        got = sorted(h for k, d in self.parts.items() for h in kd.unpack_hits(k, d))
        self.assertEqual(got, sorted((e, t, ov, o, ev) for e, t, ov, o, _x, ev in TREFFER))

    def test_text_nur_wo_er_abweicht(self):
        self.assertEqual(self.parts["1915-einwohner"]["x"],
                         {"1914-einwohner-040-002": "alte Lesung", "1914-einwohner-039-900": "gibt es nicht mehr"})
        self.assertEqual(self.parts["1915-berufe"]["x"], {})

    def test_treffer_ausserhalb_der_einwohner_faellt_auf(self):
        with self.assertRaises(ValueError):
            kd.pack_hits([("1915-einwohner-033-001", "sicher", "1916", "1916-berufe-700-001", "", "")], TEXTE.get)

    @unittest.skipUnless(shutil.which("node"), "node fehlt")
    def test_browser_liest_dasselbe(self):
        js = _js() + """
          const d = JSON.parse(require('fs').readFileSync(0)), e = {};
          let f = { b: d.b, l: d.l };
          for (const ov in f.b) { undelta(f.b[ov][0]); undelta(f.b[ov][1]); }
          f.vols = Object.keys(f.b).sort().reverse();
          for (const id of ['1915-einwohner-033-001', '1915-einwohner-1020-007', '1915-einwohner-034-001']) e[id] = hits(f, id);
          console.log(JSON.stringify(e));"""
        out = subprocess.run(["node", "-e", js], input=json.dumps(self.parts["1915-einwohner"]), text=True,
                             capture_output=True, check=True).stdout
        self.assertEqual(json.loads(out), {
            "1915-einwohner-033-001": [["wahrscheinlich", "1916", "1916-einwohner-033-001", "vorname"],
                                       ["sicher", "1914", "1914-einwohner-040-002", "vorname"],
                                       ["möglich", "1914", "1914-einwohner-039-900", "strasse"]],
            "1915-einwohner-1020-007": [["sicher", "1916", "1916-einwohner-1033-120", "vorname;strasse"]],
            "1915-einwohner-034-001": []})


class Dateien(unittest.TestCase):
    def test_textdatei_nach_seite(self):
        d = kd.text_files([("1915-einwohner-019-001", "a"), ("1915-einwohner-020-001", "b"), ("1915-einwohner-039-002", "c")])
        self.assertEqual(d, {0: {19001: "a"}, 1: {20001: "b", 39002: "c"}})

    def test_gleiche_daten_gleiche_bytes(self):
        with tempfile.TemporaryDirectory() as t:
            a, b = Path(t) / "a.json.gz", Path(t) / "x" / "b.json.gz"
            kd.write_gz(a, ["ü"]), kd.write_gz(b, ["ü"])
            self.assertEqual(a.read_bytes(), b.read_bytes())
            self.assertEqual(json.loads(gzip.decompress(a.read_bytes())), ["ü"])

    def test_zeile_traegt_keine_treffer(self):
        """Der Text der Treffer darf nicht in die Zeilen zurückkehren: er wächst mit dem Quadrat der Bände."""
        tree = ast.parse((ROOT / "scripts" / "90_seite.py").read_text(encoding="utf-8"))
        werte = [n.value.value for n in ast.walk(tree) if isinstance(n, ast.Assign) and isinstance(n.value, ast.Constant)
                 and ast.unparse(n.targets[0]) == "r['other_volume']"]
        self.assertEqual(werte, [""])


if __name__ == "__main__":
    unittest.main()
