"""Lesungen von qwen3.8 (data/qwen/<Jahr>/entries.csv) → Eintragsdateien im Schema von adressbuecher-aarau.

    python scripts/convert.py

Schreibt je Band data/csv/04_entries_<Band>.csv (Einwohner) und 04_berufe_<Band>.csv (Berufsregister), 03_sections.csv
(welche Seiten in welchen Teil gehen). Die geprüften Normdaten (10_authority_links.csv) schreibt 83_geprueft.py.

Übernommen werden nur das Einwohnerverzeichnis und das Berufsregister der Stadt; Inserate (Seiten mit
weniger als zehn Einträgen), Vorspann, Behörden, Häuserverzeichnisse und Querverweise nicht.
"""

from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

from nachbarbaende import NACHBARN, REGELN, neighbour_fix, rubric_fix, word_fix

ROOT = Path(__file__).resolve().parents[1]
QWEN = ROOT / "data" / "qwen"
CSV = ROOT / "data" / "csv"

FIELDS = [
    "entry_id", "volume", "page", "section", "line_from", "line_to", "entry_type", "citizen_flag",
    "dash_prefix", "surname", "surname_inherited", "alliance_name", "maiden_name", "forename", "title",
    "civil_status", "relation", "occupation_raw", "origin_raw", "origin_canton", "address_seq",
    "address_role", "street_raw", "building_no", "phone_flag", "heading", "parse_method",
    "parse_confidence", "residual", "text", "municipality", "qa_flags", "district",
]
METHOD = "qwen3.8-27b, Bild 2x"
# Mit Gemini gelesen, weil die qwen-Lesung unter 80 % blieb (scripts/gemini/): Text und Felder von Gemini, Zeichen vor dem Namen von qwen
GEMINI = ROOT / "data" / "gemini"
METHOD_GEMINI = "gemini-3.8-flash; Zeichen: qwen3.8-27b"

# ── Aufbau der Bände ─────────────────────────────────────────────────────
# Seite = Seite im PDF bzw. Bildnummer der Lesung. Geprüft an den ersten und letzten Einträgen.
# 1875 und 1885 nennen die Stadt und neun Ausgemeinden (Aussersihl, Enge, Fluntern, Hirslanden,
# Hottingen, Oberstrass, Riesbach, Unterstrass, Wiedikon); alle sind seit 1893 Teil der
# Gemeinde Zürich. 1900 und 1914 nennen die Kreise I–V. Der Stand 1914 ist also überall Zürich.
MUNICIPALITY = "Zürich"
# Wer ausserhalb der Stadt wohnt, steht mit dem Ort statt des Kreises da («… Seestrasse 12, Zollikon»).
OUTSIDE = {"Zollikon", "Kilchberg", "Küsnacht", "Rüschlikon", "Adliswil", "Höngg", "Altstetten",
           "Albisrieden", "Oerlikon", "Schwamendingen", "Seebach", "Affoltern", "Witikon", "Wallisellen",
           "Dübendorf", "Schlieren", "Zumikon", "Thalwil", "Dietikon", "Urdorf", "Oberengstringen",
           "Unterengstringen", "Weiningen", "Regensdorf", "Opfikon", "Wallisellen"}
# 1859: «… Weinhandlung. In Albisrieden.»; Lesefehler des Modells auf den Ort von 1914
PLACE_ALIAS = {"Oberurdorf": "Urdorf", "Ulstetten": "Altstetten", "Bollikon": "Zollikon", "Weinigen": "Weiningen"}
# Gebiet innerhalb der Stadt (Spalte district): 1859 Grosse/Kleine Stadt (g/k an der Hausnummer), 1867 die Ausgemeinde im Text, 1875/1885 die
# alte Gemeinde hinter der Hausnummer («Rankstrasse 77 R.»), 1900 Kreis I–V, 1914–1922 Kreis 1–8 vor der Strasse.
OLD = {"Z": "Zürich", "Zürich": "Zürich", "A": "Aussersihl", "Aussersihl": "Aussersihl", "E": "Enge", "Enge": "Enge",
       "F": "Fluntern", "Fl": "Fluntern", "Fluntern": "Fluntern", "Hi": "Hirslanden", "Hl": "Hirslanden",
       "Hirs": "Hirslanden", "Hirslanden": "Hirslanden", "Ho": "Hottingen", "Hottingen": "Hottingen",
       "O": "Oberstrass", "Oberstr": "Oberstrass", "Oberstrass": "Oberstrass", "R": "Riesbach", "Riesb": "Riesbach",
       "Riesbach": "Riesbach", "U": "Unterstrass", "Unterstr": "Unterstrass", "Unterstrass": "Unterstrass",
       "W": "Wiedikon", "Wiedikon": "Wiedikon", "Hli": "Hirslanden"}
# 1877–1880 steht zum Teil das Stockwerk (römisch) zwischen Hausnummer und Gemeinde: «Trittlig. 26 III Z.»
FLOOR = r"(?:I{1,3}|IV|VI?)"
# Ab 1887 steht «J.» für das Industriequartier (Teil der Gemeinde Aussersihl), laut Abkürzungsliste der Bände 1887–1890
OLD_J = {**OLD, "J": "Industriequartier"}
OLD_J_FROM = "1887"
# Ab 1890 «Wd.» = Wiedikon und «Wp.» = Wipkingen (neu unter den Ausgemeinden), laut Abkürzungsliste 1890 (S. 38)
OLD_W = {**OLD_J, "Wd": "Wiedikon", "Wp": "Wipkingen"}
OLD_W_FROM = "1890"
# Ab 1892 «Wo.» = Wollishofen (Titel 1892: «einschliesslich der bisherigen Ausgemeinden»), z. B. «Mutschelle 315 Wo.»
OLD_WO = {**OLD_W, "Wo": "Wollishofen"}
OLD_WO_FROM = "1892"


def old_map(volume: str) -> dict:
    """Abkürzungen der alten Gemeinden, wie sie der Band kennt."""
    return (OLD_WO if volume >= OLD_WO_FROM else OLD_W if volume >= OLD_W_FROM else OLD_J if volume >= OLD_J_FROM
            else OLD)


OLD_VOLS = ("1875", "1877", "1878", "1879", "1880", "1881", "1882", "1883", "1884", "1885", "1886", "1887", "1888", "1889", "1890", "1891", "1892", "1893", "1894")
# 1894 ist im Druck gemischt: neu aufgenommene Einträge mit «Z» und dem Kreis I–V hinter der Hausnummer («Röslistr. 68 ZIV»,
# auch mit Stockwerk: «7 I ZV»), die übrigen noch mit der alten Gemeinde («Seestr. 54 E.», «Münsterg. 9 Z.»).
Z_KREIS_VOLS = ("1894",)
Z_KREIS = rf"(?:{FLOOR}\s*)?Z\s?(I{{1,3}}|IV|V)(?![a-zIV])"
KREIS = {"1895": r"I{1,3}|IV|V", "1896": r"I{1,3}|IV|V", "1897": r"I{1,3}|IV|V", "1898": r"I{1,3}|IV|V", "1899": r"I{1,3}|IV|V", "1900": r"I{1,3}|IV|V", "1901": r"I{1,3}|IV|V", "1902": r"I{1,3}|IV|V", "1903": r"I{1,3}|IV|V", "1904": r"I{1,3}|IV|V", "1905": r"I{1,3}|IV|V", "1906": r"I{1,3}|IV|V", "1907": r"I{1,3}|IV|V", "1908": r"I{1,3}|IV|V", "1909": r"I{1,3}|IV|V", "1910": r"I{1,3}|IV|V", "1911": r"I{1,3}|IV|V", "1912": r"I{1,3}|IV|V", "1913": r"I{1,3}|IV|V", "1914": r"[1-8]", "1915": r"[1-8]", "1916": r"[1-8]", "1917": r"[1-8]", "1918": r"[1-8]", "1919": r"[1-8]", "1920": r"[1-8]", "1921": r"[1-8]", "1922": r"[1-8]", "1923": r"[1-8]", "1924": r"[1-8]", "1925": r"[1-8]", "1926": r"[1-8]", "1927": r"[1-8]", "1928": r"[1-8]", "1929": r"[1-8]", "1930": r"[1-8]", "1931": r"[1-8]", "1932": r"[1-8]",
         "1934": r"1[01]|[1-9]", "1935": r"1[01]|[1-9]", "1936": r"1[01]|[1-9]", "1937": r"1[01]|[1-9]", "1938": r"1[01]|[1-9]", "1940": r"1[01]|[1-9]",
         "1945": r"1[01]|[1-9]"}  # Kreise 1–8 bis 1933; mit der Eingemeindung 1934 Kreise 1–11
# Kreis vor der Strasse, je nach Band (für clean_street): bis 1930 wie bisher, ab 1935 auch 9–11
KREIS_LEAD_OLD = r"[1-8]|I{1,3}|IV|V"
KREIS_LEAD_1934 = r"1[01]|[1-9]"
# 1867: die Ausgemeinde steht als Wort im Text («… 235 Enge», «In Riesbach»), mit Fraktur-Lesefehlern
# (ſ → f, ß: «Oberstraf», «Auferfchl.», «Außerfihl»).
OLD_1867 = [(re.compile(p), n) for p, n in (
    (r"\bAu[sßf]{0,2}e?r[sßf]*c?h?i?h?l\b|\bAu[sßf]+er[sßfz]+ih?l\b", "Aussersihl"), (r"\bEnge\b", "Enge"),
    (r"\bFluntern\b", "Fluntern"), (r"\bHirslanden\b", "Hirslanden"), (r"\bHottingen\b", "Hottingen"),
    (r"\bOberstra[sßf]{1,2}e?\b", "Oberstrass"), (r"\bRiesb(?:ach|\.)", "Riesbach"),
    (r"\bUnterstra[sßf]{1,2}e?\b", "Unterstrass"), (r"\bWiedikon\b", "Wiedikon"))]
IN_PLACE = re.compile(r"\bIn ([A-ZÄÖÜ][a-zäöüß]+)\b")
SECTIONS = {
    "1859": [("einwohner", 77, 263), ("berufe", 265, 394)],  # Fraktur; davor das Häuserverzeichnis
    "1867": [("einwohner", 61, 151), ("berufe", 152, 222)],  # Fraktur (Hintermeister, 2. Aufl.)
    "1875": [("einwohner", 9, 222), ("berufe", 225, 272)],
    # 1877 (Wochenlauf, Grenzen am Bild 06.12.2026): S. 7 = Spaltenseite 1 («Aarburg»), S. 243 endet mit «Zyniker»; S. 244–246
    # Hinweise der Redaktion; Berufe ab S. 247 («Advokaten») bis S. 301 («Wollenwaaren»), S. 302 Titel des Geschäfts-Anzeigers.
    # Nicht gelesen: S. 247 (ohne Schlusszeile) und S. 298–301 (vom Wochenlauf als Einwohner eingeordnet).
    "1877": [("einwohner", 7, 243), ("berufe", 247, 301)],
    # 1878 (Wochenlauf, Grenzen am Bild 06.12.2026): S. 13 Abkürzungen; S. 14 = Spaltenseite 1 («Aarburg»), S. 254 = 241 endet mit
    # «Zyniker»; S. 255 Avis, bis S. 275 Inserate und «Zur Notiz»; Berufe S. 276 = 245 («Advocaten») bis S. 337 = 306
    # («Zuckerwaaren en gros»), S. 338 Inserat.
    "1878": [("einwohner", 14, 254), ("berufe", 276, 337)],
    # 1879 (Wochenlauf, Grenzen am Bild 06.12.2026): S. 13 = Spaltenseite 1 («Abderhalden»), S. 255 = 243 endet mit «Zyniker»;
    # S. 256 Avis, S. 258 «Zur Notiz»; Berufe S. 259 = 247 («Advocaten») bis S. 328 = 316 («Zuckerwaaren en gros»), S. 329 Titel III. Abth.
    "1879": [("einwohner", 13, 255), ("berufe", 259, 328)],
    # 1881 nicht übernommen (Stichprobe 13/20, data/review/weekly_1881.csv); Grenzen am Bild 07.12.2026: Einwohner S. 15–281, Berufe S. 285–354.
    # 1882: S. 15 = 1 («Aal») bis S. 302 = 288 («Zyniker»), S. 303 Avis; Berufe S. 307 = 293 («Advocaten») bis S. 380 = 366
    # («Zündholz-Fabrikation»), S. 381 Strassenverzeichnis.
    # 1880 (Wochenlauf, Grenzen am Bild 06.12.2026): Einwohner S. 17–299 (Spaltenseite 1–257); alle 18 Seiten ein farbiges
    # Inseratblatt, das nicht dazugehört (S. 33/34, 51/52, 69/70, 87–90, …, 233/234; S. 88 ist eine zweite Aufnahme von S. 86);
    # Berufe S. 303–370 (Spaltenseite 261–330), Spaltenseiten 318–319 fehlen im Digitalisat. Lesefehler mit den Nachbarbänden
    # abgefangen (scripts/nachbarbaende.py): Stichprobe 15/20 ohne, 18/20 frisch gezogen mit (weekly_1880b.csv).
    "1880": [("einwohner", a, b) for a, b in ((17, 32), (35, 50), (53, 68), (71, 86), (91, 106), (109, 124), (127, 142),
                                              (145, 160), (163, 178), (181, 196), (199, 214), (217, 232), (235, 299))]
            + [("berufe", 303, 370)],
    # 1881 (Wochenlauf, Grenzen am Bild 07.12.2026): Einwohner S. 15–281 (Spaltenseite 1–267), S. 282–284 ungelesen; Berufe
    # S. 285–354 (271–340), S. 355 Waaren-Verzeichnis. Erste Stichprobe 13/20; Lesefehler mit 1879/1880/1882 abgefangen
    # (scripts/nachbarbaende.py, REGELN).
    "1881": [("einwohner", 15, 281), ("berufe", 285, 354)],
    "1882": [("einwohner", 15, 302), ("berufe", 307, 380)],
    # 1883: S. 15 = 1 («Aal») bis S. 314 = 312 («Zyniker»); S. 315 leer, S. 316 «Zur gefl. Beachtung», S. 317 Titel II. Abth.,
    # S. 318 leer; Berufe S. 319 = 317 («Advocaten») bis S. 395 = 393 («Zündholzfabrikation»). Der Wochenlauf hatte Einwohner bis 322.
    "1883": [("einwohner", 15, 314), ("berufe", 319, 395)],
    # 1884 (Wochenlauf, Grenzen am Bild 07.12.2026): S. 15 = 13 («Aal») bis S. 320 = 318 («Zwipf»); S. 320 vom Wochenlauf nicht
    # gelesen; S. 321 Avis, S. 322 «Zur gefl. Beachtung», S. 323/324 Titel II. Abth. und leer; Berufe S. 325 = 323 («Advocaten») bis
    # S. 403 = 401 («Zündholz-Fabrikation u. -Handel»).
    "1884": [("einwohner", 15, 320), ("berufe", 325, 403)],
    "1885": [("einwohner", 15, 320), ("berufe", 335, 415)],
    # 1886 (Wochenlauf, Grenzen am Bild 08.12.2026): S. 19 = 13 («Aal») bis S. 348 = 342 («Zysweiler»); S. 349 Avis, S. 350 «Zur gefl.
    # Beachtung»; Berufe S. 363 = 347 («Advokaten») bis S. 446 = 430 («Zündholz-Fabrikation u. -Handel»), S. 447 Geschäfts-Anzeiger.
    "1886": [("einwohner", 19, 348), ("berufe", 363, 446)],
    # 1887: S. 19 = 13 («Aachmann») bis S. 390 = 384 («Zysweiler»), S. 391 ff. Strassenverzeichnis; Berufe S. 405 = 389
    # («Abzahlungsgeschäfte») bis S. 496 = 480 («Zündholzfabrikation u. -Handel»), S. 497 Geschäfts-Anzeiger.
    "1887": [("einwohner", 19, 390), ("berufe", 405, 496)],
    # 1888: S. 15 = 13 («Aal») bis S. 349 = 347 («Zysweiler», darunter Avis); S. 350 = 348 «Zur gefl. Beachtung»; die Spaltenseiten
    # 349–352 (Anfang der II. Abth.) fehlen im Digitalisat; Berufe S. 351 = 353 («Architekten», «Aerzte») bis S. 420 = 422
    # («Zuckerfabrikation u. -Handel»). Der Wochenlauf hatte Einwohner bis S. 352 und Berufe ab S. 353.
    "1888": [("einwohner", 15, 349), ("berufe", 351, 420)],
    # 1889: S. 17 = 13 («Aal») bis S. 371 = 367 («Zysweiler»); S. 372 = 368 Avis; Berufe S. 385 = 371 («Abzahlungsgeschäfte»)
    # bis S. 455 = 443 («Zündhölzer»). Die Spaltenseiten 399–400 (Berufe «Kaffee» bis «Konditoreien») fehlen im Digitalisat.
    "1889": [("einwohner", 17, 371), ("berufe", 385, 455)],
    # 1890: S. 42 = 13 («Aal») bis S. 412 = 383 («Zysweiler»); S. 413 = 384 Avis; Berufe S. 426 = 387 («Abzahlungsgeschäfte»)
    # bis S. 499 = 460 («Zuckerfabrikation u. -Handel»); ab S. 500 Verzeichniss der Telephon-Abonnenten. Keine Lücke im Digitalisat.
    "1890": [("einwohner", 42, 412), ("berufe", 426, 499)],
    # 1891: S. 23 = 13 («Aagesen») bis S. 366 = 356 («Zysweiler», darunter Avis); S. 367–378 Strassenverzeichnis;
    # Berufe S. 379 = 371 («Abzahlungsgeschäfte») bis S. 457 = 449 («Zuckerfabrikation u. -Handel»). Keine Lücke im Digitalisat.
    "1891": [("einwohner", 23, 366), ("berufe", 379, 457)],
    # 1892: S. 59 = 13 («Aal») bis S. 437 = 391 («Zysweiler»); S. 438 Avis; Berufe S. 451 = 403 («Abzahlungsgeschäfte»)
    # bis S. 534 = 486 («Zuckerfabrikation u. -Handel»); ab S. 535 Verzeichniss der Telephon-Abonnenten. Keine Lücke im Digitalisat.
    "1892": [("einwohner", 59, 437), ("berufe", 451, 534)],
    # 1893: S. 25 = 3 («Aal») bis S. 424 = 402 («Zysweiler», darunter Avis); S. 425–435 Telephon-Abonnenten und öffentliche
    # Sprechstationen (vom Wochenlauf den Einwohnern zugeordnet); Berufe S. 439 = 405 («Abzahlungsgeschäfte») bis S. 527 = 493
    # («Zuckerfabrikation u. -Handel»). Keine Lücke im Digitalisat.
    "1893": [("einwohner", 25, 424), ("berufe", 439, 527)],
    # 1894: S. 27 = 1 («Aal») bis S. 493 = 467 («Zwyssig»); S. 494 Avis, S. 495–500 Inserate; Berufe S. 501 = 471
    # («Abzahlungsgeschäfte») bis S. 594 = 564 («Zuckerfabrikation u. -Handel»); ab S. 595 Strassenverzeichnis.
    # Erste Stichprobe 15/20 (10.12.2026), mit word_fix 71/80 (15.12.2026, data/review/weekly_1894_2.csv).
    "1894": [("einwohner", 27, 493), ("berufe", 501, 594)],
    # 1895: S. 31 = 1 («Abart») bis S. 563 = 533 («Zwysig»); S. 564 Avis, S. 565–568 Inserate, S. 569–582 Telephon-Abonnenten
    # und Behörden (vom Wochenlauf bis S. 570 den Einwohnern zugeordnet); Berufe S. 585 = 537 («Abzahlungsgeschäfte») bis
    # S. 684 = 636 («Zugjalousienfabrikation»). Kreis I–V vor der Strasse wie 1900.
    "1895": [("einwohner", 31, 563), ("berufe", 585, 684)],
    # 1896: S. 32 = 1 («Aas») bis S. 614 = 583 («Zyma»); S. 615 Avis, S. 616–619 Inserate, S. 620–637 Telephon-Abonnenten
    # und Sprechstationen (vom Wochenlauf den Einwohnern zugeordnet, bis S. 647); Berufe S. 640 = 3 («Abzahlungsgeschäfte»)
    # bis S. 751 = 114 («Zugjalousienfabrikation»). Kreis I–V vor der Strasse wie 1895.
    "1896": [("einwohner", 32, 614), ("berufe", 640, 751)],
    # 1897: S. 34 = 1 («Abarbanell») bis S. 655 («Zyma»); S. 656–663 Inserate und Titel der II. Abteilung; Berufe S. 664
    # («Abzahlungsgeschäfte») bis S. 780 = 119 («Zugjalousienfabrikation»). Die Bereiche des Wochenlaufs stimmen.
    "1897": [("einwohner", 34, 655), ("berufe", 664, 780)],
    # 1898: S. 30 («Abarbanell») bis S. 649 («Zweifel» … Avis der Redaktion); S. 650–655 Inserate und Titel (S. 650–652 vom
    # Wochenlauf den Einwohnern zugeordnet und gelesen, hier ausgelassen); Berufe S. 656 («Abzahlungsgeschäfte») bis S. 779 = 126
    # («Zugjalousienfabrikation»). Nicht gelesen: S. 769–779 (Wirtschaften «Kasino Aussersihl» bis Schluss; der Wochenlauf
    # hielt die Namenlisten für Einwohner) und S. 660 (Aerzte, ohne Lesung).
    "1898": [("einwohner", 30, 649), ("berufe", 656, 779)],
    # 1899: S. 33 = 1 («Abarbanell») bis S. 671 = 639 («Zylberscher»); S. 672 Avis, S. 673–678 Inserate und Titel der
    # II. Abteilung; Berufe S. 679 = 3 («Abzahlungsgeschäfte») bis S. 807 = 131 («Zugjalousienfabrikation»). Die Bereiche
    # des Wochenlaufs stimmen.
    "1899": [("einwohner", 33, 671), ("berufe", 679, 807)],
    "1900": [("einwohner", 33, 534)],  # ohne Berufsregister
    # S. 30–32: Inserate; S. 570 endet mit dem «Avis» der Redaktion; S. 571–576: Inserate und Titel der II. Abteilung
    # (Berufsregister beginnt mit Spaltenseite 3); S. 689: unten Inserate (Orell Füssli), ab S. 690 Inserate, Häuser
    "1901": [("einwohner", 33, 570), ("berufe", 577, 689)],
    # S. 528 endet mit dem «Avis»; S. 529–536 Inserate und Titel der II. Abteilung (Berufe beginnen mit Spaltenseite 3);
    # S. 653 unten Inserat (Orell Füssli), ab S. 654 Inserate
    "1902": [("einwohner", 33, 528), ("berufe", 537, 653)],
    # S. 457 (Spaltenseite 425) endet mit «Trey»; ab S. 458 das Häuserverzeichnis. Kein Berufsregister im Band.
    "1903": [("einwohner", 33, 457)],
    # S. 469 unten Inserat (Orell Füssli), S. 470 «Avis», S. 478 Inserat; Berufe ab S. 479 (Spaltenseite 3);
    # S. 605 = Spaltenseite 129 (Zugjalousienfabrikation), ab S. 606 Inserate
    "1904": [("einwohner", 33, 469), ("berufe", 479, 605)],
    # S. 37 = Spaltenseite 1; S. 526 (490) endet mit «Zwipf», darunter Inserat; S. 527 Inserat;
    # Berufe ab S. 535 (Spaltenseite 3), S. 680 = Spaltenseite 148 (Zuckerwarenfabrik), ab S. 681 Inserate
    # 1905, 1906, 1908: Grenzen am Bild geprüft 03.12.2026; 1908 folgt nach S. 698 (Spaltenseite 152) Inserate und das Häuserverzeichnis
    "1905": [("einwohner", 35, 493), ("berufe", 503, 636)],
    "1906": [("einwohner", 35, 492), ("berufe", 501, 640)],
    "1907": [("einwohner", 37, 526), ("berufe", 535, 680)],
    "1908": [("einwohner", 37, 540), ("berufe", 549, 698)],
    # S. 37 = Spaltenseite 1; S. 562 (526) endet mit «Zylberscher-Bähler», darunter Inserat; Berufe ab S. 573
    # (Spaltenseite 3), S. 726 = Spaltenseite 156 (Zuschneide-Schulen), darunter Inserat
    "1909": [("einwohner", 37, 562), ("berufe", 573, 726)],
    # S. 37 = Spaltenseite 1; S. 602 (566) endet mit «Zyman-Ostrowiecki», darunter Inserat; Berufe ab S. 613
    # (Spaltenseite 3), S. 773 = Spaltenseite 163 (Zuschneide-Schulen), darunter Inserat
    "1910": [("einwohner", 37, 602), ("berufe", 613, 773)],
    "1911": [("einwohner", 37, 625), ("berufe", 637, 808)],
    "1912": [("einwohner", 33, 638), ("berufe", 649, 828)],
    "1913": [("einwohner", 33, 640), ("berufe", 649, 832)],
    "1914": [("einwohner", 33, 652), ("berufe", 661, 854)],
    "1915": [("einwohner", 33, 674), ("berufe", 687, 908)],
    "1916": [("einwohner", 33, 659), ("berufe", 669, 862)],
    "1917": [("einwohner", 25, 664), ("berufe", 673, 882)],
    "1918": [("einwohner", 31, 700), ("berufe", 709, 922)],
    "1919": [("einwohner", 33, 700), ("berufe", 709, 926)],
    # nach dem Zeitfenster von «Vernetzte Schweiz»; Grenzen aus den Kolumnentiteln, von Hand geprüft
    "1920": [("einwohner", 31, 716), ("berufe", 717, 953)],
    # 1921 (Wochenlauf Strom A): S. 27 «Abart» bis S. 714 = 688 («Zysset-Maier»); S. 715–722 Inserate und Titel; Berufe
    # S. 723 = 3 («Abfälle») bis S. 956 = 236 («Zwiebeln und Knoblauch»). Die Bereiche des Wochenlaufs stimmen.
    # Erste Stichprobe 15/20 (12.12.2026), mit word_fix 71/80 (15.12.2026, data/review/weekly_1921_2.csv).
    "1921": [("einwohner", 27, 714), ("berufe", 723, 956)],
    "1922": [("einwohner", 23, 726), ("berufe", 727, 956)],
    # 1923: S. 33 «Abächerli» bis S. 864 = 832 («Zysset»); S. 865–872 Inserate und Titel; Berufe S. 873 = 3 («Abfälle»)
    # bis S. 1084 = 214 («Zwiebeln und Knoblauch»). Die Bereiche des Wochenlaufs stimmen.
    "1923": [("einwohner", 33, 864), ("berufe", 873, 1084)],
    # 1924: S. 29 = 1 «Abächerli» bis S. 867 = 839 («Zysset»; darunter Inserat); S. 868–876 Inserate und Titel; Berufe
    # S. 877 = 3 («Abfälle») bis S. 1081 = 207 («Zwiebeln u. Knoblauch»). Die Bereiche des Wochenlaufs stimmen.
    "1924": [("einwohner", 29, 867), ("berufe", 877, 1081)],
    "1925": [("einwohner", 33, 910), ("berufe", 911, 1132)],
    # 1926: S. 33 = 1 «Abbadati» bis S. 908 = 876 («Zysset»; darunter Inserat); S. 909–916 Inserate und Titel; Berufe
    # S. 917 = 3 («Abfälle») bis S. 1134 = 220 («Zwiebeln und Knoblauch»); S. 1135–1138 Inserate, ab S. 1139 das Häuserverzeichnis.
    # Nicht gelesen: S. 1123–1134 (Wirtschaften ab «Concordia» bis Schluss; der Wochenlauf endete bei S. 1122).
    "1926": [("einwohner", 33, 908), ("berufe", 917, 1134)],
    # 1927: S. 33 = 1 «Abbadati» bis S. 930 = 898 («Zysset»); S. 931–938 Inserate und Titel; Berufe S. 939 = 3
    # («Abkopierbureaux») bis S. 1158 = 222 («Zwiebeln u. Knoblauch»). Nicht gelesen: S. 939 und S. 1146–1158 (Wirtschaften
    # ab «Central» bis Schluss; der Wochenlauf las nur S. 940–1145).
    "1927": [("einwohner", 33, 930), ("berufe", 939, 1158)],
    # 1928: S. 35 = 1 «Abbadati» bis S. 953 = 919 («Zysset»; darunter Inserat); S. 954–962 Inserate und Titel; Berufe S. 963 = 3
    # («Abfälle») bis S. 1184 = 224 («Zwiebeln u. Knoblauch»); S. 1185–1188 Inserate, ab S. 1189 das Häuserverzeichnis.
    # Nicht gelesen: S. 963 (der Wochenlauf las S. 964–1184).
    "1928": [("einwohner", 35, 953), ("berufe", 963, 1184)],
    # 1929: S. 33 = 1 «Abbadati» bis S. 1004 = 974 («Zysset»; darunter Inserat), die Spaltenseiten 517–518 («Liquidator A.-G.» bis
    # «Löhle») fehlen im Digitalisat zwischen S. 548 und 549; S. 1005–1014 Inserate und Titel; Berufe S. 1015 = 3 («Abfälle») bis
    # S. 1243 = 231 («Zwiebeln u. Knoblauch»); S. 1244–1248 Inserate und Titel, ab S. 1249 das Häuserverzeichnis.
    # Nicht gelesen: S. 1015 und S. 1231–1243 (Wirtschaften ab «Casino Tiefenbrunnen»; der Wochenlauf las S. 1016–1230).
    "1929": [("einwohner", 33, 1004), ("berufe", 1015, 1243)],
    "1930": [("einwohner", 42, 1072), ("berufe", 1073, 1303)],  # S. 1304–1306: Inserate und Titel, ab S. 1307 das Häuserverzeichnis
    # 1931: S. 43 = 1 «Abbadati» bis S. 1116 = 1074 («Zysset»); S. 1117–1126 Inserate und Titel; Berufe S. 1127 = 3 («Abfälle») bis
    # S. 1330 = 238 («Zwiebeln u. Knoblauch»); die Spaltenseiten 97–128 («Holzhandlungen en gros» bis «Luftheizungen») fehlen im
    # Digitalisat zwischen S. 1220 und 1221. S. 1331–1336 Inserate und Titel, ab S. 1337 das Häuserverzeichnis.
    # Nicht gelesen: S. 1316–1330 (Wirtschaften bis Schluss; der Wochenlauf las S. 1127–1315).
    "1931": [("einwohner", 43, 1116), ("berufe", 1127, 1330)],
    # 1932: S. 37 = 1 («Abag») bis S. 1166 = 1130 («Zysset», darunter Inserat); S. 1167–1176 Inserate und Titel; Berufe S. 1177 = 3
    # («Abfälle») bis S. 1421 = 247 («Zwiebeln u. Knoblauch»); S. 1422–1424 Inserate, ab S. 1425 das Häuserverzeichnis.
    # Nicht gelesen: S. 1408–1421 (Wirtschaften ab «Freihof» bis Schluss; der Wochenlauf las S. 1177–1407).
    "1932": [("einwohner", 37, 1166), ("berufe", 1177, 1421)],
    # 1933 nicht übernommen (17.12.2026): Stichprobe 15/20 (data/review/weekly_1933.csv). Am Bild geprüft: S. 33 = 1 («Abbadati») bis
    # S. 1202 = 1170 («Zysset»); Berufe S. 1213 = 3 («Abdichtungen») bis S. 1456 = 246 («Zwiebeln u. Knoblauch»), keine Lücke.
    # Nicht gelesen: S. 1443–1456 (Wirtschaften ab «neue Halde» bis Schluss; der Wochenlauf las S. 1213–1442). Kreis 1–8 wie 1932.
    # "1933": [("einwohner", 33, 1202), ("berufe", 1213, 1456)],
    # 1934 nicht übernommen (18.12.2026): Stichprobe 14/20 (data/review/weekly_1934.csv). Am Bild geprüft: S. 37 = 1 («Abati») bis
    # S. 1156 = 1120 («Zysset»), keine Lücke; Berufe S. 1165 = 3 («Abdichtungen») bis S. 1401 = 239 («Zuschneideschule»).
    # Nicht gelesen: S. 1387–1401 (Wirtschaften ab «Einkehr» bis Schluss; der Wochenlauf las S. 1165–1386). Kreis 1–11 (eingekreist).
    # "1934": [("einwohner", 37, 1156), ("berufe", 1165, 1401)],
    "1935": [("einwohner", 35, 1190), ("berufe", 1191, 1439)],  # S. 34: Inserat «La Suisse»; ab S. 1440 Inserate, Titel, Häuserverzeichnis
    # 1936 (19.12.2026, Strom A): S. 33 = 1 («Abal A.-G.») bis S. 1182 = 1150 («Zysset»); S. 1183–1188 Inserate und Titel; Berufe
    # S. 1189 = 3 («Abfälle») bis S. 1432 = 246 («Zuschneideschule»); S. 1433 Inserat. Kreis 1–11 (eingekreist).
    # Nicht gelesen: S. 1416–1432 (Wirtschaften ab «Bodega zur Treu» bis Schluss; der Wochenlauf las S. 1189–1415).
    "1936": [("einwohner", 33, 1182), ("berufe", 1189, 1432)],
    # 1937 (19.12.2026, Strom A): S. 29 = 1 («Abati») bis S. 1210 = 1182 («Zysset»); S. 1211–1216 Inserate und Titel; Berufe
    # S. 1217 = 3 («Abfälle») bis S. 1455 = 240 («Zuschneideschule»); S. 1456 Titel der III. Abteilung. Kreis 1–11 (eingekreist).
    # Nicht gelesen: S. 1439–1455 (Wirtschaften ab «Cafe Bristol» bis Schluss; der Wochenlauf las S. 1217–1438).
    "1937": [("einwohner", 29, 1210), ("berufe", 1217, 1455)],
    # 1938 nicht übernommen (20.12.2026): Stichprobe 14/20 (data/review/weekly_1938.csv). Am Bild geprüft: S. 29 = 1 («Abati») bis
    # S. 1242 = 1214 («Zysset»); S. 1243–1248 Inserate und Titel; Berufe S. 1249 = 3 («Abfälle») bis S. 1486 = 240
    # («Zuschneideschule»). Nicht gelesen: S. 1470–1486 (Wirtschaften nach «Schupp, Marie» bis Schluss; der Wochenlauf las
    # S. 1249–1469). Kreis 1–11 (eingekreist).
    # "1938": [("einwohner", 29, 1242), ("berufe", 1249, 1486)],
    # S. 28: Inserat «La Suisse», S. 29: Erläuterungen; S. 1314–1318: Inserate und Titel des Branchenregisters;
    # ab S. 1535 das Häuserverzeichnis (III. Abteilung)
    "1940": [("einwohner", 30, 1313), ("berufe", 1319, 1532)],
    # S. 26: Inserat «La Suisse», S. 27: Erläuterungen, S. 28: Statistik (älteste Stadtbürger); S. 1396–1398: Inserate
    # und Erläuterungen zum Branchenregister; S. 1624: Inserate, ab S. 1625 das Strassenverzeichnis
    "1945": [("einwohner", 29, 1395), ("berufe", 1399, 1623)],
}
# Ab 1923 (1924 am Bild geprüft: «Abbadati, Giacomo (Rozzi)»; bis 12.12.2026 stand hier 1925) steht der Allianzname (Frauenname) in Klammern nach dem Vornamen: «Huber, Rudolf (Glanzmann), …»,
# nicht mehr am Familiennamen («Hirt-Guyer»). Das Modell legte ihn mal in origin, mal in den Vornamen, mal
# als Familiennamen ab; er wird darum aus der gedruckten Zeile genommen. «(gesch. Peter)» bleibt Zivilstand.
ALLIANCE_PAREN_FROM = 1923
ALLIANCE_PAREN = re.compile(r"^[\s—–*☎§-]*(?:[^,(]+,\s*)?[^,(]*?\(([A-ZÄÖÜ][\wäöüéèçàô'’-]+(?:[- ][A-ZÄÖÜ][\wäöüéèçàô'’-]+)?)\)")

# Zürich hat erst seit 1880 ein Telefonnetz; 1875 steht vor «Siehe Inserat» eine Hand, die das Modell
# als ☎ liest.
PHONE_FROM = 1880
# Berufsregister 1901–1917: zwei Zeichen vor dem Namen. Die Zickzacklinie ist das Telefon wie im Einwohnerteil; der Stern mit v
# ist der Gewerbe-Verband (Fusszeile «Die mit *v Bezeichneten sind Mitglieder des Gewerbe-Verband Zürich»). Am Bild geprüft
# 03.12.2026 in allen Bänden 1901–1917 mit Berufsregister. Das Modell schreibt die Zickzacklinie als ☎ oder §, allein auch als ⁑ oder ‡,
# den Stern mit v als *. Ein Stern ohne v steht für andere Berufsverbände (Anwälte, Coiffeure) und ist davon nicht zu trennen.
# Vom 27.11. bis 3.12.2026 galt hier auch die Zickzacklinie als Gewerbe-Verband; das war falsch.
GEWERBE_BERUFE = (1901, 1917)
LINE_BREAK = re.compile(r"(?<=[a-zäöüß])(?:-\s*(?=[a-zäöü]{2})|\s+(?=(?:strasse|str|gasse|g)\b))")
SIGNS = re.compile(r'^[^A-Za-zÄÖÜÉäöü0-9„"«(]*')


def signs(text: str) -> tuple[bool, bool]:
    """(Telefon, Verband) aus den Zeichen vor dem Namen im Berufsregister 1901–1917."""
    z = re.sub(r"[\s—–-]", "", SIGNS.match(text).group(0))
    return bool(re.search("[☎§]", z)) or z in ("⁑", "‡"), "*" in z


PHONE_NO = re.compile(r"\bTel(?:eph(?:on)?)?\.?\s*(?:-?\s*Nr\.?)?\s*\d")

# Ab 1930 steht der Kreis als eingekreiste Ziffer vor der Strasse («③ Badenerstrasse 437»). Das Modell schrieb
# sie mal als Ziffer, mal als ③, und in rund jedem neunten Eintrag als ☎. Darum: ①–⑧ zählen als Ziffer; Abonnent
# ist nur, wer ☎ (oder §) am Zeilenanfang oder «Tel.» hat; ein ☎ vor der Strasse ist ein verlesener Kreis.
# Dessen Ziffer ist verloren; der Kreis kommt dann aus der Strasse, wenn sie im selben Band in einem Kreis liegt.
CIRCLED_FROM = 1930
CIRCLED = str.maketrans({c: str(i) for i, c in enumerate("①②③④⑤⑥⑦⑧⑨⑩⑪", 1)})  # ⑩ → «10», ⑪ → «11»
PHONE_LEAD = re.compile(r"^\s*(?:[—–-]\s*)?[☎§]|\bTel\.")
STREET_KREIS_MIN, STREET_KREIS_SHARE = 3, 0.9  # so oft im Band mit Kreis belegt, so einheitlich

MIN_ENTRIES = 10  # weniger Einträge auf einer Seite: Inserat oder Zwischenseite
# Fusszeile des Berufsregisters («Die mit ‡ Bezeichneten sind Mitglieder des „Gewerbe-Verband Zürich“»); was auf
# derselben Seite darunter steht, ist ein Inserat (1901, S. 689: Verlagsanzeigen von Orell Füssli).
FOOTER = re.compile(r"^Die mit .{0,4}Bezeichneten")
NOT_ENTRY = re.compile(r"siehe auch|voir aussi|^\(?(?:Siehe|Voir)\b|Abkürzungen|Abréviations|"
                       r"alphabetischen Reihenfolge|Telephonzeichen|La lettre R\.", re.I)
FIRM = re.compile(r"&|\bCie\b|\bC°|\bGebr(?:\.|üder)|\bfrères\b|A\.-?G\.|\bAG\b|S\. ?A\.|Aktiengesellschaft|"
                  r"Société|Genossenschaft|Verein\b|Gesellschaft|Fabri(?:k|que)\b|Kasse\b|Caisse\b|Banque\b|"
                  r"Bank\b|Werke?\b|Erben\b|hoirie\b", re.I)
WIDOW = re.compile(r"\bWwe\.?|\bWitwe\b|\bWittwe\b|\bveuve\b", re.I)
DASH = re.compile(r"^\s*[—–-]")
LEAD = re.compile(r"^[\s*†§☎„\"'«»(]+")
# «Bankrat, siehe III. Teil.», «Bechtold, siehe Bächtold.»: Verweis ohne eigene Adresse.
SEE = re.compile(r"\bsiehe\b", re.I)
SAME = re.compile(r"^(?:m\. ?a\.?|même adresse|dito|ditto|do\.?|id\.?|ebenda|ebd\.?)$", re.I)


# «Maria, Wwe., Part., V Hochstrasse 26.»: das Modell zog «Part.» und kurze Berufe («Wirtin») in den Stand
STATUS_OCC = re.compile(r"(?:^|[\s,]+)(Part\b\.?|Privat\b\.?|(?<=, )(?:(?:a\.|alt) )?(?!Vorgängerin)[A-ZÄÖÜ][a-zäöü]{3,}in)$")


def split_status(civil: str, occupation: str) -> tuple[str, str]:
    """(Stand, Beruf); nur, wenn der Beruf leer ist. «geb. Kappeler, Witwe, Part.» → («geb. Kappeler, Witwe», «Part.»)."""
    m = None if occupation.strip() else STATUS_OCC.search(civil.strip())
    return (civil.strip()[:m.start()].rstrip(" ,"), m.group(1)) if m else (civil, occupation)


def too_long(surname: str, street: str, dash: bool = False, text: str = "") -> bool:
    """Mehr als vier Wörter sind eine Firma oder Anstalt («Schweiz. Medicinal- u. Sanitätsgeschäft Hausmann A.-G.»), wenn eine Strasse
    dasteht; sonst ein Satz, kein Eintrag. Bis 3.12.2026 fielen alle weg, je Band 300–900. Bei «— Hermann G. (Sattler)» unter einer Firma
    ist der lange Name der geerbte und falsch: er zählt nur, wenn sein Ende in der Zeile steht («— & Tobler vorm. M. Wiedersheim»)."""
    n = len(surname.split())
    if n > 4 and dash and " ".join(surname.split()[-2:]) not in text:
        return True
    return n > 14 or n > 4 and not street.strip()


def section_of(volume: str, page: int) -> str:
    for name, a, b in SECTIONS[volume]:
        if a <= page <= b:
            return name
    return ""


# «— -Meunier, C. A.» (Allianzname gedruckt hinter «— -»); «— -Hue de Grais, Harald»; «— -Haag. Gust.»
DASH_ALLIANCE = re.compile(r"[—–]\s*-\s*(?=(?P<rest>.*))(?P<name>[A-ZÄÖÜ][\w'’]*"
                           r"(?:-[A-ZÄÖÜ][\w'’]*| (?:de|von|v\.|van|di|du|la|le) [A-ZÄÖÜ][\w'’]*)?)")
FIRM_TAIL = re.compile(r"(\s*&\s*(?:Cie\.?|Co\.?|[A-ZÄÖÜ][\w'’-]*))(?=[\s,.])")
# Zeilentrennstrich im Beruf («Schilder-malerei»); nicht vor «und»/«gros» und nicht nach Adjektiven («chemisch-technisch»)
OCC_HYPHEN = re.compile(r"(?<=[a-zäöüß])(?<!isch)-\s*(?=[a-zäöü]{2})(?!und\b|u\.|oder\b|bis\b|gros\b|détail\b)")
AMP_PART = re.compile(r"&\s*(?:Cie|Co|Comp|[A-ZÄÖÜ][\w'’-]*)\.?")
FIRM_HEAD = re.compile(r"([A-ZÄÖÜ][a-zäöüéè]+(?:-[A-ZÄÖÜ][a-zäöüéè]+)?), \S")


def own_surname(r: dict) -> str:
    """Familienname; ein vom Vorgänger geerbter Name, der zum Text nicht passt, wird ersetzt."""
    sn = LEAD.sub("", r["surname"]).strip()
    text = LEAD.sub("", r["text"])
    if r["dash_prefix"] == "1" and not DASH.match(text) and sn and sn not in text:
        first = re.split(r"[,(]", text)[0].strip(" .")
        # «☎ Jakob (Lüscher), …»: Fortsetzungszeile, deren Strich im Telefonzeichen unterging (häufig 1945). Das
        # erste Wort ist dann der Vorname, den das Modell auch so gelesen hat; der geerbte Name bleibt.
        if first and r.get("forename", "").strip().startswith(first):
            return sn
        return first
    # «— Emil, Hilfsarbeiter» unter «Hauser, E. (vorm. Mellwig)»: das Modell trägt den Firmenkopf «Hauser, E.» als
    # Familiennamen durch die Fortsetzungszeilen (1945, S. 494: 55 Zeilen). Der Name ist das Wort vor dem Komma.
    m = FIRM_HEAD.match(sn) if r["dash_prefix"] == "1" else None
    return m.group(1) if m else sn


def clean_street(street: str, number: str, kreis: bool = True, kreis_rx: str = KREIS_LEAD_OLD) -> tuple[str, str]:
    """Strasse ohne Telefonzeichen, ohne Kreis und ohne doppelte Hausnummer; «Bärenplatz 29» → («Bärenplatz», «29»),
    «4 Lagerstrasse 24» (1914, Kreis 4) → («Lagerstrasse», «24»). Kreise gibt es erst seit 1893; 1875 ist
    «3 Scheunen» (Enge) ein Ortsname."""
    if kreis:
        street = re.sub(rf"^(?:{kreis_rx})\s+(?=[A-ZÄÖÜa-zäöü])", "", street.strip())
    for _ in range(2):  # «… R T 180»: erst die Telefonnummer, dann das R.
        street = re.sub(r"\s*(?:\bH\.|☎.*|\bT\s?\d+.*|\bR\.?\s*$|\bR?\s?T\.?\s*$)", "", street).strip(" ,.")
    # Trennung am Zeilenende: «Limmat-strasse», «Klosbach strasse»
    street = LINE_BREAK.sub("", street)
    number = number.strip(" ,.")
    if number:
        street = re.sub(rf"[\s,]+{re.escape(number)}\s*$", "", street)
    else:
        m = re.match(r"^(.*\D)[\s,]+(\d+\s?[a-z]?)$", street)
        if m:
            street, number = m.group(1).strip(" ,"), m.group(2).replace(" ", "")
    return street, number


def kreis_from_text(volume: str, text: str, street: str) -> tuple[str, str]:
    """1900/1914: («Kreis», «Hausnummer») aus «… 4 Lagerstrasse 24.» im gedruckten Text; leer, wenn nicht zu finden."""
    if volume not in KREIS or not street:
        return "", ""
    text = LINE_BREAK.sub("", text)                    # wie in clean_street: «1 Kut-telgasse 19»
    head = rf"(?:^|[\s,.;])({KREIS[volume]})\s+{re.escape(street[:5])}"
    m = re.search(head + r"[^,;\d]*\s(\d+(?:\s?[a-z](?![\w.]))?)", text)  # mit Hausnummer («12 a», nicht «1 u.»)
    if m:
        return m.group(1), m.group(2).replace(" ", "")
    m = re.search(head, text)
    return (m.group(1), "") if m else ("", "")


def old_number(no: str, old: dict = OLD, z_kreis: bool = False) -> str:
    """Hausnummer bis 1894 ohne Stockwerk und Gemeinde dahinter: «433 II A» → «433», «26 III» → «26», «68a» bleibt;
    1894 auch ohne den Kreis: «18 ZIII» → «18», «7 I ZV» → «7»."""
    no = no.strip()
    if z_kreis:
        m = re.fullmatch(rf"(.*?\d\s?[a-z]?)\s*{Z_KREIS}\.?", no)
        if m:
            return m.group(1)
    m = re.fullmatch(rf"(.*?\d\s?[a-z]?)(?:\s+{FLOOR}\.?)?(?:\s+([A-ZÄÖÜ][a-zäöü]{{0,3}})\.?)?", no)
    if not m or (m.group(2) and m.group(2) not in old) or m.group(1) == no:
        return no
    return m.group(1)


def district(volume: str, r: dict, number: str, kreis: str) -> str:
    """Gebiet in der Stadt, wie gedruckt (siehe OLD, KREIS); leer, wenn nichts dasteht."""
    d = r.get("district", "").strip(" .")
    if volume == "1859":
        gk = re.sub(r"[^gk]", "", number) or re.sub(r"[^gk]", "", d if d in ("g", "k") else "")
        return {"g": "Grosse Stadt", "k": "Kleine Stadt"}.get(gk, "")
    if volume == "1867":
        for rx, name in OLD_1867:
            if rx.search(r["text"]) or rx.search(d):
                return name
        return ""
    if volume in OLD_VOLS:
        if volume in Z_KREIS_VOLS:  # 1894: «ZIII», «Z III.», «I ZV» → Kreis
            m = re.fullmatch(Z_KREIS, d)
            if m:
                return f"Kreis {m.group(1)}"
            i = r["text"].rfind(number) if number else -1
            m = re.match(rf"[\s.]*{Z_KREIS}", r["text"][i + len(number):]) if i >= 0 else None
            if m:
                return f"Kreis {m.group(1)}"
        d = re.sub(rf"^{FLOOR}\s+", "", d).strip(" .")
        old = old_map(volume)
        if d in old:
            return old[d]
        text, no = r["text"], number
        i = text.rfind(no) if no else -1
        m = re.match(rf"[\s.]*(?:{FLOOR}\s+)?([A-ZÄÖÜ][a-zäöü]{{0,11}})\.?", text[i + len(no):]) if i >= 0 else None
        return old.get(m.group(1), "") if m else ""
    if volume in KREIS:
        k = kreis or (d if re.fullmatch(KREIS[volume], d) else "")
        return f"Kreis {k}" if k else ""
    return ""


def municipality(r: dict) -> str:
    """Gemeinde 1914: Zürich, ausser der Eintrag nennt einen Ort, der 1914 eine eigene Gemeinde war."""
    places = [r.get("district", "").strip(" .").removeprefix("In ")] + IN_PLACE.findall(r.get("text", ""))
    for place in places:
        place = PLACE_ALIAS.get(place, place)
        if place in OUTSIDE:
            return place
    return MUNICIPALITY


def convert(volume: str) -> tuple[list[dict], Counter]:
    gemini = (GEMINI / volume / "entries.csv").exists()
    rows = list(csv.DictReader(open((GEMINI if gemini else QWEN) / volume / "entries.csv", encoding="utf-8")))
    filled: set[str] = set()  # einzelne Seiten, deren qwen-Lesung ohne Schlusszeile endete
    if (GEMINI / "luecken" / f"{volume}.csv").exists():
        extra = list(csv.DictReader(open(GEMINI / "luecken" / f"{volume}.csv", encoding="utf-8")))
        filled = {r["page"] for r in extra}
        if filled & {r["page"] for r in rows}:
            raise SystemExit(f"{volume}: Seiten doppelt, in data/qwen und data/gemini/luecken")
        rows = sorted(rows + extra, key=lambda r: int(r["page"]))  # stabil: die Reihenfolge innerhalb der Seite bleibt
    pages = Counter(int(r["page"]) for r in rows)
    footer: dict[int, int] = {}
    for r in rows:
        if FOOTER.search(r["text"]):
            footer.setdefault(int(r["page"]), int(r["seq"]))
    out, stats = [], Counter()
    last = ("", "")  # Adresse des vorigen Eintrags, für «m. a.» (même adresse)
    prev_surname = ""
    circled = int(volume) >= CIRCLED_FROM
    for r in rows:
        if circled:
            r = {**r, "text": r["text"].translate(CIRCLED), "district": r["district"].translate(CIRCLED)}
        page, seq = int(r["page"]), int(r["seq"])
        sec = section_of(volume, page)
        if not sec:
            stats["ausserhalb der Verzeichnisse"] += 1
            continue
        if pages[page] < MIN_ENTRIES:
            stats["Inserat- oder Zwischenseite"] += 1
            continue
        if page in footer and seq > footer[page]:
            stats["Inserat unter der Fusszeile"] += 1
            continue
        if NOT_ENTRY.search(r["text"]):
            stats["Querverweis oder Vorbemerkung"] += 1
            continue
        if SEE.search(r["text"]) and not r["street"].strip():
            stats["Querverweis oder Vorbemerkung"] += 1
            continue
        surname = own_surname(r)
        alliance, forename, origin, civil = r["alliance_name"], r["forename"], r["origin"], r["civil_status"]
        m = ALLIANCE_PAREN.match(r["text"]) if int(volume) >= ALLIANCE_PAREN_FROM else None
        if m:
            alliance = m.group(1)
            forename = re.sub(rf"\s*\({re.escape(alliance)}\)", "", forename)
            origin = "" if origin.strip("() ") == alliance else origin
            civil = "" if civil.strip("() ") == alliance else civil
            if r["dash_prefix"] == "1" and surname == alliance and prev_surname:
                surname = prev_surname  # das Modell nahm den Allianznamen als Familiennamen
                stats["Allianzname statt Familienname korrigiert"] += 1
            stats["Allianzname aus Klammer"] += 1
        if not m and r["dash_prefix"] == "1":
            # «— -Meunier» unter «Meier-Merhart»: das Modell trägt den Allianznamen des Haupteintrags weiter
            # (1905: 740 von 7062 Zeilen). Gedruckt ist der eigene; er gilt, wenn das Gelesene nicht dort steht.
            dm = DASH_ALLIANCE.match(LEAD.sub("", r["text"]))
            if dm and not (alliance and dm.group("rest").startswith(alliance)):
                alliance = dm.group("name")
                stats["Allianzname aus der Zeile"] += 1
        if forename.lstrip().startswith("&") and surname and "&" not in surname and len(surname.split()) <= 2:
            # «— & Schermuly, Tapetenhaus» unter «Kordeuter»: Firma, kein Vorname; «— & Cie., M.»: Firma, Vorname M.
            tm = AMP_PART.search(LEAD.sub("", r["text"]))
            if tm:
                surname = f"{surname} {tm.group(0).strip()}"
                forename = forename.strip()[len(tm.group(0).strip()):] if forename.strip().startswith(tm.group(0).strip()) \
                    else re.sub(r"^&[^,]*,?", "", forename.strip())
                forename = forename.lstrip(" .,")
                stats["Firma aus dem Vornamen"] += 1
        elif surname and "&" not in surname and len(surname.split()) <= 2:
            # «Birkenbeil & Wintsch, III Zeughausstr. 13.»: das Modell kürzte die Firma auf den ersten Namen
            fm = FIRM_TAIL.match(LEAD.sub("", r["text"])[len(surname):]) \
                if LEAD.sub("", r["text"]).startswith(surname) else None
            if fm:
                surname += fm.group(1)
                stats["Firma ergänzt"] += 1
        prev_surname = surname or prev_surname
        if not surname or too_long(surname, r["street"], r["dash_prefix"] == "1", r["text"]):
            stats["ohne Familienname"] += 1
            continue
        building_no = r["building_no"]
        if volume in OLD_VOLS:  # «26 III», «26 III Z»: Stockwerk und alte Gemeinde gehören nicht zur Hausnummer (bis 1893)
            building_no = old_number(building_no, old_map(volume), volume in Z_KREIS_VOLS)
        street, number = clean_street(r["street"], building_no, kreis=int(volume) >= 1893 and volume not in OLD_VOLS,
                                      kreis_rx=KREIS_LEAD_1934 if int(volume) >= 1934 else KREIS_LEAD_OLD)
        kreis, printed_no = kreis_from_text(volume, r["text"], street)
        if kreis and number == kreis and printed_no and printed_no != kreis:
            number = printed_no  # das Modell setzte den Kreis als Hausnummer («4 Zeughausstr. 29» → 4)
            stats["Hausnummer statt Kreis korrigiert"] += 1
        if SAME.match(street):
            street, number = last
            stats["Adresse vom vorigen Eintrag"] += 1
        last = (street, number)
        flags = [f for f in r["qa_flags"].split(";") if f]
        if circled:
            phone = bool(PHONE_LEAD.search(r["text"]))
            if street and re.search(r"(?<=.)☎\s*" + re.escape(street[:5]), r["text"]):
                flags.append("kreis_als_telefon")
                stats["Kreis als ☎ gelesen"] += 1
        else:
            phone = int(volume[:4]) >= PHONE_FROM and bool(r["phone"].strip() or "☎" in r["text"] or r["text"].lstrip().startswith("§"))
            if sec == "berufe" and GEWERBE_BERUFE[0] <= int(volume) <= GEWERBE_BERUFE[1]:
                zigzag, member = signs(r["text"])
                if member:
                    flags.append("gewerbeverband")
                    stats["Gewerbe-Verband"] += 1
                phone = zigzag or bool(PHONE_NO.search(r["text"]))
        civil, occupation = split_status(civil, r["occupation"])
        stats["Beruf aus dem Stand"] += occupation != r["occupation"]
        firm = len(surname.split()) > 4 or \
            bool(FIRM.search(f"{surname} {r['forename']} {r['text'][:60]}")) and not WIDOW.search(r["text"])
        out.append({
            "entry_id": f"{volume}-{sec}-{page:03d}-{seq:03d}", "volume": volume, "page": page,
            "section": sec, "line_from": seq, "line_to": seq,
            "entry_type": "firma" if firm else "person", "citizen_flag": "",
            "dash_prefix": r["dash_prefix"], "surname": surname,
            "surname_inherited": "1" if r["dash_prefix"] == "1" and DASH.match(r["text"]) else "",
            "alliance_name": alliance, "maiden_name": "", "forename": forename.strip(" .,"),
            "title": r["title"], "civil_status": civil, "relation": "",
            "occupation_raw": OCC_HYPHEN.sub("", occupation), "origin_raw": origin, "origin_canton": "",
            "address_seq": "1", "address_role": "", "street_raw": street, "building_no": number,
            "phone_flag": "1" if phone else "", "heading": r["heading"],
            "parse_method": METHOD_GEMINI if gemini or r["page"] in filled else METHOD,
            "parse_confidence": "medium" if {"street_rare", "hyphen", "unreadable", "surname_split"} & set(flags)
            else "high",
            "residual": "", "text": r["text"], "municipality": municipality(r), "qa_flags": ";".join(flags),
            "district": district(volume, r, number, kreis) if municipality(r) == MUNICIPALITY else "",
        })
        stats[sec] += 1
    if circled:
        street_kreis(out, stats)
    return out, stats


def street_kreis(out: list[dict], stats: Counter) -> None:
    """Kreis aus der Strasse, wo er unlesbar war: nur, wenn die Strasse im Band einheitlich in einem Kreis liegt."""
    seen: dict[str, Counter] = {}
    for r in out:
        if r["district"] and r["street_raw"]:
            seen.setdefault(r["street_raw"], Counter())[r["district"]] += 1
    for r in out:
        if r["district"] or not r["street_raw"] or r["municipality"] != MUNICIPALITY:
            continue
        c = seen.get(r["street_raw"])
        if not c:
            continue
        top, k = c.most_common(1)[0]
        if k >= STREET_KREIS_MIN and k / sum(c.values()) >= STREET_KREIS_SHARE:
            r["district"] = top
            r["qa_flags"] = ";".join(f for f in (r["qa_flags"], "kreis_aus_strasse") if f)
            stats["Kreis aus der Strasse"] += 1


def main() -> None:
    entries, berufe, sections = [], [], []
    for volume in SECTIONS:
        rows, stats = convert(volume)
        entries += [r for r in rows if r["section"] == "einwohner"]
        berufe += [r for r in rows if r["section"] == "berufe"]
        sections += [{"volume": volume, "section": n, "page_from": a, "page_to": b} for n, a, b in SECTIONS[volume]]
        print(volume, dict(sorted(stats.items())))
    # Lesefehler mit den Nachbarbänden abfangen (scripts/nachbarbaende.py), nur für die Bände in NACHBARN
    for volume, near in NACHBARN.items():
        own_b = [r for r in berufe if r["volume"] == volume]
        own = [r for r in entries if r["volume"] == volume] + own_b
        near_rows = [r for r in entries + berufe if r["volume"] in near]
        rules = REGELN[volume]
        stats = neighbour_fix(own, near_rows, rules)
        if "woerter" in rules:
            stats += word_fix(own, near_rows)
        if "rubrik" in rules:
            stats["nb_rubrik"] = rubric_fix(own_b)
        print(volume, "Nachbarbände", near, dict(sorted(stats.items())))
    CSV.mkdir(parents=True, exist_ok=True)
    # je Band eine Datei: zusammen wären es über 100 MB, die Grenze von GitHub; 80–82 lesen alle 04_*.csv
    for old in (*CSV.glob("04_entries*.csv"), *CSV.glob("04_berufe*.csv")):
        old.unlink()
    files = [(f"04_entries_{v}.csv", [r for r in entries if r["volume"] == v], FIELDS) for v in SECTIONS]
    files += [(f"04_berufe_{v}.csv", [r for r in berufe if r["volume"] == v], FIELDS) for v in SECTIONS
              if any(n == "berufe" for n, *_ in SECTIONS[v])]
    for name, rows, fields in (*files,
                               ("03_sections.csv", sections, ["volume", "section", "page_from", "page_to"])):
        with open(CSV / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=fields)
            w.writeheader()
            w.writerows(rows)


if __name__ == "__main__":
    main()
