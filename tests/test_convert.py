"""Strasse, Hausnummer und Familienname (scripts/convert.py)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from collections import Counter  # noqa: E402

from convert import (CIRCLED, FOOTER, KREIS_LEAD_1934, MUNICIPALITY, PHONE_LEAD, SAME, clean_street, district, old_number,  # noqa: E402
                     kreis_from_text, municipality, own_surname, section_of, street_kreis)


class Street(unittest.TestCase):
    def test_number_moves_to_its_field(self):
        self.assertEqual(clean_street("Bärenplatz 29", ""), ("Bärenplatz", "29"))
        self.assertEqual(clean_street("r. Neuve, 5", ""), ("r. Neuve", "5"))
        self.assertEqual(clean_street("Kramgasse 62", "62"), ("Kramgasse", "62"))

    def test_district_number_is_dropped(self):
        self.assertEqual(clean_street("4 Lagerstrasse 24", ""), ("Lagerstrasse", "24"))
        self.assertEqual(clean_street("III Konradstrasse", "25"), ("Konradstrasse", "25"))
        self.assertEqual(clean_street("1. Augustweg", "3"), ("1. Augustweg", "3"))
        self.assertEqual(clean_street("3 Scheunen", "57", kreis=False), ("3 Scheunen", "57"))

    def test_phone_marks_are_dropped(self):
        self.assertEqual(clean_street("pl. de la Gare. R T 180", ""), ("pl. de la Gare", ""))


class District(unittest.TestCase):
    def test_kreis_and_number_from_text(self):
        self.assertEqual(kreis_from_text("1914", "Wenzler, Karl, Maurer, 6 Habsburgstrasse 26.", "Habsburgstrasse"), ("6", "26"))
        self.assertEqual(kreis_from_text("1914", "Globus, 1 Bahnhofbrücke 1 u. 1 Löwenplatz 41.", "Bahnhofbrücke"), ("1", "1"))
        self.assertEqual(kreis_from_text("1900", "— Emil, Metzger, III Freischützgasse 1.", "Freischützgasse"), ("III", "1"))
        self.assertEqual(kreis_from_text("1885", "— Rud., Rennweg 50 Z.", "Rennweg"), ("", ""))

    def test_district_per_volume(self):
        self.assertEqual(district("1914", {"district": "", "text": ""}, "26", "6"), "Kreis 6")
        self.assertEqual(district("1900", {"district": "III", "text": ""}, "1", ""), "Kreis III")
        self.assertEqual(district("1885", {"district": "R.", "text": ""}, "77", ""), "Riesbach")
        self.assertEqual([old_number(x) for x in ("433 II A", "26 III", "16 II Z.", "68a", "12 Hi", "5 b II R.")], ["433", "26", "16", "68a", "12", "5 b"])
        # 1877: Stockwerk zwischen Hausnummer und Gemeinde
        self.assertEqual(district("1877", {"district": "III Z.", "text": ""}, "26", ""), "Zürich")
        self.assertEqual(district("1877", {"district": "", "text": "— Hs. Casp., Trittlig. 26 III Z."}, "26", ""), "Zürich")
        self.assertEqual(district("1875", {"district": "", "text": "Beuret, Schlosser, Wildbachstrasse 27 Riesbach."}, "27", ""), "Riesbach")
        self.assertEqual(district("1859", {"district": "", "text": ""}, "339 g", ""), "Grosse Stadt")


class Municipality(unittest.TestCase):
    def test_outside_the_city(self):
        self.assertEqual(municipality({"district": "Zollikon"}), "Zollikon")
        self.assertEqual(municipality({"district": "Aussersihl."}), "Zürich")
        self.assertEqual(municipality({"district": "4"}), "Zürich")
        self.assertEqual(municipality({"district": "", "text": "Wybler, Kaspar, Viehhandel. In Albisrieden."}), "Albisrieden")
        self.assertEqual(municipality({"district": "In Riesbach", "text": "Haasis, Jakob. In Riesbach, 62"}), "Zürich")
        self.assertEqual(municipality({"district": "", "text": "Meier, J. In Ulstetten."}), "Altstetten")


class SameAddress(unittest.TestCase):
    def test_marks(self):
        for s in ("m. a", "m. a.", "m.a.", "dito"):
            self.assertTrue(SAME.match(s), s)
        self.assertFalse(SAME.match("Maupas"))


class Surname(unittest.TestCase):
    def test_wrong_inheritance_is_replaced(self):
        self.assertEqual(own_surname({"surname": "Hegner", "dash_prefix": "1", "text": "Grüter, Alfred."}), "Grüter")
        self.assertEqual(own_surname({"surname": "Roth", "dash_prefix": "1", "text": "— Rud., Sohn"}), "Roth")
        self.assertEqual(own_surname({"surname": "☎ Adler", "dash_prefix": "0", "text": "☎ Adler, Gasthaus"}), "Adler")


class Sections(unittest.TestCase):
    def test_outside(self):
        self.assertEqual(section_of(next(iter(__import__("convert").SECTIONS)), 1), "")


if __name__ == "__main__":
    unittest.main()


class Circled1930(unittest.TestCase):
    def test_circled_digit_is_the_kreis(self):
        text = "— Karl G. (Neukomm), Glasermeister, ③ Badenerstrasse 437.".translate(CIRCLED)
        self.assertEqual(kreis_from_text("1930", text, "Badenerstrasse"), ("3", "437"))

    def test_phone_only_at_line_start(self):
        self.assertTrue(PHONE_LEAD.search("☎— Jakob J. (Maspero), Malermeister, ☎ Fliederstr. 11."))
        self.assertTrue(PHONE_LEAD.search("☎Acar A.-G., Handel in Werkzeugen, 2 Bleicherweg 5."))
        self.assertTrue(PHONE_LEAD.search("Gross, E., 4 Hohlstrasse 123. Tel. S 3405."))
        self.assertFalse(PHONE_LEAD.search("— Luise (Krieg), Wwe., ☎ Badenerstr. 362."))

    def test_kreis_from_street_only_when_unambiguous(self):
        row = lambda st, d: {"street_raw": st, "district": d, "municipality": MUNICIPALITY, "qa_flags": ""}  # noqa: E731
        out = [row("Näfgasse", "Kreis 8")] * 3 + [row("Seestrasse", "Kreis 2")] * 3 + [row("Seestrasse", "Kreis 8")] * 3
        lost = [row("Näfgasse", ""), row("Seestrasse", "")]
        street_kreis(out + lost, Counter())
        self.assertEqual([r["district"] for r in lost], ["Kreis 8", ""])
        self.assertEqual(lost[0]["qa_flags"], "kreis_aus_strasse")


class Kreise1935(unittest.TestCase):
    """Mit der Eingemeindung 1934 hat Zürich die Kreise 1–11; ⑩ und ⑪ sind zweistellig."""

    def test_two_digit_circled_kreis(self):
        self.assertEqual("⑩ Limmattalstr. 12".translate(CIRCLED), "10 Limmattalstr. 12")
        text = "Meier, Hans (Keller), Mechaniker, ⑪ Schaffhauserstr. 410.".translate(CIRCLED)
        self.assertEqual(kreis_from_text("1935", text, "Schaffhauserstr."), ("11", "410"))
        self.assertEqual(kreis_from_text("1935", "Graf, Emil, Gärtner, 1 Rennweg 4.", "Rennweg"), ("1", "4"))

    def test_kreis_9_to_11_only_from_1935(self):
        self.assertEqual(district("1935", {"district": "10", "text": ""}, "5", ""), "Kreis 10")
        self.assertEqual(district("1930", {"district": "10", "text": ""}, "5", ""), "")
        self.assertEqual(clean_street("11 Wehntalerstr.", "", kreis_rx=KREIS_LEAD_1934), ("Wehntalerstr", ""))
        self.assertEqual(clean_street("11 Wehntalerstr.", ""), ("11 Wehntalerstr", ""))

    def test_sections(self):
        self.assertEqual(section_of("1935", 34), "")
        self.assertEqual(section_of("1935", 35), "einwohner")
        self.assertEqual(section_of("1935", 1191), "berufe")
        self.assertEqual(section_of("1935", 1445), "")


class Band1940(unittest.TestCase):
    """1940 wie 1935: Kreise 1–11 als eingekreiste Ziffer; zwischen den Teilen liegen Inserate und ein Titelblatt."""

    def test_kreis(self):
        text = "Abati, Alois A. (Horisberger), Maurer, ⑨ Altstetterstr. 223.".translate(CIRCLED)
        self.assertEqual(kreis_from_text("1940", text, "Altstetterstr."), ("9", "223"))
        self.assertEqual(district("1940", {"district": "11", "text": ""}, "4", ""), "Kreis 11")
        self.assertEqual(district("1940", {"district": "12", "text": ""}, "4", ""), "")

    def test_sections(self):
        self.assertEqual(section_of("1940", 28), "")  # Inserat «La Suisse»
        self.assertEqual(section_of("1940", 29), "")  # Erläuterungen zur Benützung
        self.assertEqual(section_of("1940", 30), "einwohner")
        self.assertEqual(section_of("1940", 1313), "einwohner")
        self.assertEqual(section_of("1940", 1314), "")  # Inserate, Titel «Branchen-Register»
        self.assertEqual(section_of("1940", 1318), "")
        self.assertEqual(section_of("1940", 1319), "berufe")
        self.assertEqual(section_of("1940", 1532), "berufe")
        self.assertEqual(section_of("1940", 1535), "")  # III. Abteilung: Häuserverzeichnis


class Band1945(unittest.TestCase):
    """1945 wie 1940; neu geht der Strich der Fortsetzungszeile oft im Telefonzeichen unter («☎ Jakob (…)»)."""

    def test_sections(self):
        self.assertEqual(section_of("1945", 28), "")  # Statistik: die ältesten Stadtbürger
        self.assertEqual(section_of("1945", 29), "einwohner")
        self.assertEqual(section_of("1945", 1395), "einwohner")
        self.assertEqual(section_of("1945", 1396), "")  # Inserate, Erläuterungen zum Branchenregister
        self.assertEqual(section_of("1945", 1399), "berufe")
        self.assertEqual(section_of("1945", 1623), "berufe")
        self.assertEqual(section_of("1945", 1624), "")  # Inserate, dann das Strassenverzeichnis

    def test_continuation_without_dash_keeps_inherited_surname(self):
        r = {"dash_prefix": "1", "surname": "Wild", "forename": "Jakob",
             "text": "☎ Jakob (Lüscher), Automobilhändler, 8 Florastr. 15."}
        self.assertEqual(own_surname(r), "Wild")
        r = {"dash_prefix": "1", "surname": "Brunner", "forename": "Fritz E.", "text": "☎ Fritz E., Kaufmann, 3 Im Wyl 4."}
        self.assertEqual(own_surname(r), "Brunner")

    def test_new_headword_still_replaces_wrongly_inherited_surname(self):
        r = {"dash_prefix": "1", "surname": "Stenz", "forename": "Emma", "text": "☎Stengelin, Emma, Part., 10 Limmattalstr. 71."}
        self.assertEqual(own_surname(r), "Stengelin")

    def test_firmenkopf_als_familienname(self):
        # S. 494: «Hauser, E. (vorm. Mellwig)» steht als Familienname in den Fortsetzungszeilen
        r = {"surname": "Hauser, E.", "dash_prefix": "1", "forename": "Emil", "text": "— Emil, Hilfsarbeiter, 4 Schreinerstr. 43."}
        self.assertEqual(own_surname(r), "Hauser")
        r = {"surname": "Hauser, Albert & Cie.", "dash_prefix": "1", "forename": "Fritz", "text": "— Fritz, Maler, 3 Aemtlerstr. 1."}
        self.assertEqual(own_surname(r), "Hauser")
        # der Haupteintrag selbst und Namen ohne Komma bleiben
        self.assertEqual(own_surname({"surname": "Hauser, E.", "dash_prefix": "0", "text": "Hauser, E. (vorm. Mellwig)"}), "Hauser, E.")
        self.assertEqual(own_surname({"surname": "A. & Cie.", "dash_prefix": "1", "forename": "Max", "text": "— Max, Kaufmann"}), "A. & Cie.")

class Band1901(unittest.TestCase):
    """1901 wie 1900 (Kreis I–V vor der Strasse), dazu das Berufsregister (II. Abteilung) mit Inseraten dazwischen."""

    def test_kreis(self):
        self.assertEqual(kreis_from_text("1901", "Abbt, Lucie, Spetterin, III Motorenstrasse 1.", "Motorenstrasse"),
                         ("III", "1"))
        self.assertEqual(district("1901", {"district": "V", "text": ""}, "8", ""), "Kreis V")
        self.assertEqual(district("1901", {"district": "6", "text": ""}, "8", ""), "")

    def test_sections(self):
        self.assertEqual(section_of("1901", 32), "")  # Inserat
        self.assertEqual(section_of("1901", 33), "einwohner")
        self.assertEqual(section_of("1901", 570), "einwohner")  # Zwipff, dann das «Avis» der Redaktion
        self.assertEqual(section_of("1901", 575), "")  # Titel «II. Abteilung»
        self.assertEqual(section_of("1901", 576), "")  # Inserat
        self.assertEqual(section_of("1901", 577), "berufe")
        self.assertEqual(section_of("1901", 689), "berufe")
        self.assertEqual(section_of("1901", 690), "")  # Inserate, dann das Häuserverzeichnis

    def test_footer(self):
        self.assertTrue(FOOTER.search("Die mit * Bezeichneten sind Mitglieder des „Gewerbe-Verband Zürich“"))
        self.assertFalse(FOOTER.search("Neue Bearbeitung nach J. D. Wyss. Von Professor Dr. F. Reuleaux."))


class Regeln2026_11(unittest.TestCase):
    """Regeln vom 27.11. und 3.12.2026: Allianzname aus «— -Name», Firmen mit «&», Zeilentrennstrich, Telefon und Gewerbe-Verband."""

    def test_alliance_from_printed_line(self):
        from convert import DASH_ALLIANCE
        m = DASH_ALLIANCE.match("— -Meunier, C. A., Kaufmann")
        self.assertEqual(m.group("name"), "Meunier")
        self.assertEqual(DASH_ALLIANCE.match("— -Hue de Grais, Harald").group("name"), "Hue de Grais")
        self.assertEqual(DASH_ALLIANCE.match("— -Haag. Gust. Ad.").group("name"), "Haag")
        self.assertIsNone(DASH_ALLIANCE.match("— Emil, Schreiner"))

    def test_firm_parts(self):
        from convert import AMP_PART, FIRM_TAIL
        self.assertEqual(FIRM_TAIL.match(" & Wintsch, III Zeughausstr. 13.").group(1), " & Wintsch")
        self.assertEqual(FIRM_TAIL.match(" & Cie., I Bahnhofstr.").group(1), " & Cie.")
        self.assertIsNone(FIRM_TAIL.match(", Jak., Schreiner"))
        self.assertEqual(AMP_PART.search("— & Schermuly, Tapetenhaus").group(0), "& Schermuly")

    def test_line_break_hyphen_in_occupation(self):
        from convert import OCC_HYPHEN
        self.assertEqual(OCC_HYPHEN.sub("", "Schilder-malerei"), "Schildermalerei")
        for keep in ("Spinnerei-und Weberei-Requisiten", "gros u. mi-gros", "chemisch-technischer Produkte"):
            self.assertEqual(OCC_HYPHEN.sub("", keep), keep)

    def test_zickzack_ist_telefon_stern_ist_verband(self):
        """Am Seitenbild: 1906 S. 526 (Seilaz hat beide Zeichen), 1905 S. 606, 1907 S. 566, 1901 S. 648."""
        from convert import signs
        for text, want in (("☎Biedermann & Strauss, II Dianastrasse 9.", (True, False)), ("§Lüssi, Friedr., III Zweierstr. 132.", (True, False)),
                           ("*Salm, Joh., I Schoffelg. 4.", (False, True)), ("§*Seilaz, Léon, I Börsenstr. 25.", (True, True)),
                           ("⁑Vogel, Th.", (True, False)), ("‡Privatklinik Dr. H. Häberlin", (True, False)), ("☎— -Müller, H.", (True, False)),
                           ("*‡Frick, J., V Zürichbergstr.", (False, True)), ("Hefti, Georg, I ob. Mühleg. 21.", (False, False))):
            self.assertEqual(signs(text), want, text)

    def test_beruf_aus_dem_stand(self):
        """Am Seitenbild: 1912 S. 99, 322, 369."""
        from convert import split_status
        for civil, occ, want in (("geb. Kappeler, Witwe, Part.", "", ("geb. Kappeler, Witwe", "Part.")), ("Part.", "", ("", "Part.")),
                                 ("Wwe. Part.", "", ("Wwe.", "Part.")), ("geb. Mammani, Wirtin", "", ("geb. Mammani", "Wirtin")),
                                 ("geb. Frei, a. Wirtin", "", ("geb. Frei", "a. Wirtin")), ("Wwe., Part.", "Näherin", ("Wwe., Part.", "Näherin")),
                                 ("Wwe., geb. Martin", "", ("Wwe., geb. Martin", "")), ("geb. Parth", "", ("geb. Parth", "")), ("geb. Huber, Wwe.", "", ("geb. Huber, Wwe.", ""))):
            self.assertEqual(split_status(civil, occ), want, civil)

    def test_lange_firmennamen_bleiben(self):
        from convert import too_long
        self.assertFalse(too_long("Schweiz. Medicinal- u. Sanitätsgeschäft Hausmann A.-G.", "Bahnhofstrasse"))
        self.assertTrue(too_long("Alle Artikel stets auf Lager zu", ""))
        self.assertFalse(too_long("Huber", ""))
        # 1945 und 1905: geerbter Firmenname gegen gedruckten
        self.assertTrue(too_long("A. & Co., Nachf. W. Hirt", "Moussonstr", True, "— Hermann G. (Sattler), Heiz.-Monteur, 7 Moussonstr. 6."))
        self.assertFalse(too_long("Einsiedler & Tobler vorm. M. Wiedersheim", "Storchengasse", True, "☎— & Tobler vorm. M. Wiedersheim, Leinenwaaren, I Storchengasse 2."))

    def test_trennstrich_in_der_strasse(self):
        from convert import clean_street
        for read, printed in (("Limmat-strasse", "Limmatstrasse"), ("Klosbach strasse", "Klosbachstrasse"), ("Bach-tobelstr", "Bachtobelstr"),
                              ("alte Beckenhofstrasse", "alte Beckenhofstrasse"), ("ob. Zäune", "ob. Zäune"), ("Escher-Wyss-Platz", "Escher-Wyss-Platz")):
            self.assertEqual(clean_street(read, "3")[0], printed)
        from convert import kreis_from_text
        self.assertEqual(kreis_from_text("1916", "H. Specker's Wwe. A.-G., 1 Kut-telgasse 19.", "Kuttelgasse"), ("1", "19"))

    def test_gewerbe_verband_only_in_berufe_1901_1917(self):
        from convert import GEWERBE_BERUFE, PHONE_NO
        self.assertEqual(GEWERBE_BERUFE, (1901, 1917))
        self.assertTrue(PHONE_NO.search("I Kirchgasse 27. Telephon-Nr. 3583."))
        self.assertTrue(PHONE_NO.search("Tel. 5881"))
        self.assertIsNone(PHONE_NO.search("Telephonistin, II Freigutstrasse 26."))
