"""Der Zürcher Lauf (scripts/weekly/zh_weekly.py) lässt Bern und Basel den Vortritt und verliert bei einem Ausfall keinen Band.

    python3 -m unittest discover -s tests -v
"""
import csv
import importlib.util
import json
import sys
import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

WEEKLY = Path(__file__).resolve().parents[1] / "scripts" / "weekly"


def load():
    spec = importlib.util.spec_from_file_location("zh_weekly", WEEKLY / "zh_weekly.py")
    zh = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(zh)
    return zh


class Vorrang(unittest.TestCase):
    def test_wartet_auf_bern_basel_und_jeden_lesedurchgang(self):
        self.assertEqual(set(load().OTHERS.split("|")), {"run_qwen.py", "be_weekly.py", "bs_weekly.py", "bs_nachlese.py"})


class Lauf(unittest.TestCase):
    def start(self, process):
        """main() mit --years 1877-1899 in einem leeren Ordner; gibt die gelesenen Bände und den Stand zurück."""
        zh, done = load(), []
        with tempfile.TemporaryDirectory() as t:
            zh.HERE, zh.STATE, zh.LOG = Path(t), Path(t) / "state.json", Path(t) / "weekly.log"
            with (WEEKLY / "queue.csv").open(encoding="utf-8") as fh:
                rows = list(csv.DictReader(fh))
            with (zh.HERE / "queue.csv").open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, list(rows[0])); w.writeheader(); w.writerows(rows)

            def fake(q, st):
                done.append(q["year"])
                process(zh)
                st[q["year"]] = {"status": "gelesen"}
            with mock.patch.object(zh, "process", fake), mock.patch.object(zh, "busy", lambda: False), \
                    mock.patch.object(zh, "load_env", lambda: None), mock.patch.object(zh.subprocess, "run"), \
                    mock.patch.object(sys, "argv", ["zh_weekly.py", "--years", "1877-1899"]), mock.patch("builtins.print"):
                zh.main()
            return done, json.loads(zh.STATE.read_text()) if zh.STATE.exists() else {}

    def test_ein_band_je_lauf_aeltester_zuerst(self):
        self.assertEqual(self.start(lambda zh: None)[0], ["1877"])

    def test_ausfall_des_dienstes_laesst_den_band_offen(self):
        def down(zh):
            zh.check("Lesung", 300, 400)
        self.assertEqual(self.start(down), (["1877"], {}))

        def http(zh):
            raise urllib.error.HTTPError("u", 504, "Gateway Timeout", None, None)
        self.assertEqual(self.start(http), (["1877"], {}))

    def test_anderer_fehler_wird_vermerkt(self):
        def bad(zh):
            raise KeyError("items")
        self.assertEqual(self.start(bad)[1], {"1877": {"status": "fehler: KeyError"}})


if __name__ == "__main__":
    unittest.main()
