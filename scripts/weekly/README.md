# Wochenlauf: die fehlenden Zürcher Bände

Ab 16.11.2026 liest ein Wochenlauf die Adressbücher, die in diesem Repo noch fehlen, und
bringt sie hierher und, bis 1913, nach [Vernetzte Schweiz](https://thodel.github.io/vernetzte-schweiz/).

| Strom | Bände | Beginn | je Woche |
|---|---|---|---|
| A | 1901–1913, dann 1915–1944 (ohne 1920, 1922, 1925; 1930, 1935, 1940, 1945 laufen in `run_zh2.sh`) | sofort | 10 |
| B | 1899 bis 1877 (absteigend; 1885 liegt vor) | 15.12.2026 | 10 |

Zusammen 59 Bände (`queue.csv`): Strom A in etwa vier Wochen, Strom B in drei. Quelle ist die
Zentralbibliothek Zürich (Zurich Open Platform, CC0); `zop_liste.csv` ist ihre Liste mit
PDF und Handle, `make_queue.py` löst die Handles in die IIIF-Manifeste auf.

**Seit 18.11.2026: Vorrang 1900–1920.** Auf Tobias' Wunsch liest tei zuerst nur die Bände 1901–1913
und 1915–1919 (1900, 1914, 1920 liegen vor), aufsteigend, ohne Wochenbudget und immer nur einen Band
zur Zeit (`zh_weekly.py --years 1900-1920`, cron stündlich). Die Übernahme auf dem Mac läuft alle
zwei Stunden, damit jeder gelesene Band gleich danach eingearbeitet wird. Die übrigen Bände von
Strom A (ab 1921) und Strom B warten, bis das Fenster abgearbeitet ist; dann den cron auf den
Wochenlauf ohne `--years` zurückstellen.

**Seit 3.12.2026: 1877–1899.** Das Fenster 1900–1920 ist gelesen. Auf Tobias' Wunsch kommen jetzt die 22 Bände 1877–1899 (1885 liegt vor),
ohne auf den 15.12. zu warten: `zh_weekly.py --years 1877-1899`, aufsteigend.

**Strom A ohne Pause (vorbereitet 9.12.2026).** Statt nach 1899 auf den Wochenlauf ohne `--years` zurückzustellen (täglich ein
Lauf, höchstens 10 Bände je Woche), wird das Fenster auf `--years 1877-1944` erweitert (`crontab.txt`). Der Lauf liest dann
aufsteigend weiter: den Rest bis 1899, danach die 19 Bände 1921–1944 von Strom A, einen je Lauf, stündlich gestartet. Bände
ab 1915 gehen nur ins Zürcher Repo; in `convert.py` brauchen sie `KREIS[<Jahr>]` (1921–1933 Kreis 1–8, ab 1934 1–11).
- **Reihenfolge:** Zürich beginnt erst, wenn Basel fertig ist (`bs_weekly.py` und die Nachlese `bs_nachlese.py`), und wartet, solange Bern
  oder ein anderer Lesedurchgang läuft. Nach jedem Band endet der Lauf, damit Bern und die Basler Häuserverzeichnisse dazwischenkommen.
- **Ausfall:** Ist der GPU-Dienst oder die ZB weg, bleibt der Band offen und wird beim nächsten Lauf fortgesetzt (gelesene Seiten zählen).
- **Schrift:** An 16 der 22 Bände je eine Seite angesehen (3.12.2026): alle Antiqua.
- **1905, 1906, 1908** (3.12.2026) und **1912** (4.12.2026) sind mit `gemini-3.8-flash` gelesen und übernommen (`scripts/gemini/`, `data/gemini/`), dazu
  die 273 Lückenseiten der Bände 1901–1940 (`data/gemini/luecken/`). Das Fenster 1900–1920 ist damit vollständig.
- **1877** übernommen am 6.12.2026 (31e65b8, Stichprobe 19/20). Die Zuordnung der Seiten traf das Ende des Berufsregisters nicht: S. 298–301
  (Wirthschaften bis Wollenwaaren) hielt qwen für Einwohner, sie wurden darum nicht gelesen. Bei den nächsten Bänden das Ende des
  Berufsregisters am Bild prüfen; fehlende Seiten wie die Lücken 1901–1940 mit Gemini nachlesen (`scripts/gemini/`).
- **1878** übernommen am 6.12.2026 (Stichprobe 17/20). Seitenzuordnung diesmal richtig (Einwohner S. 14–254, Berufe S. 276–337), alle
  Seiten sauber beendet. Die kleingedruckten Teilhaberzeilen unter Firmen nimmt qwen zum Teil als eigene Einträge ohne Adresse.
- **1879** übernommen am 6.12.2026 (Stichprobe 16/20, genau an der Schwelle). Seitenzuordnung des Wochenlaufs um wenige Seiten daneben
  (Einwohner bis S. 260 statt 255, Berufe ab S. 261 statt 259); in convert.py am Bild berichtigt, alle Seiten waren gelesen.
- **1880** zuerst nicht übernommen (Stichprobe 15/20, `data/review/weekly_1880.csv`): Rubrik weitergetragen, Familienname aus einer
  Teilhaberzeile verlesen, drei Lesefehler. Am 7.12.2026 mit dem Abgleich gegen 1878/1879 übernommen (`scripts/nachbarbaende.py`:
  Rubriken aus dem Kolumnentitel, unbekannte Strassen), frische Stichprobe 18/20 (`weekly_1880b.csv`). Seitenbereiche am Bild:
  Einwohner S. 17–299 ohne die farbigen Inseratblätter (S. 33/34, 51/52, 69/70, 87–90, 107/108, …, 233/234; S. 88 ist eine
  zweite Aufnahme von S. 86), S. 76 und 91 ohne Lesung; Berufe S. 303–370, Spaltenseiten 318–319 fehlen im Digitalisat.
- **1881** zuerst nicht übernommen (Stichprobe 13/20, `data/review/weekly_1881.csv`): «Hi.» hinter dem Stockwerk zweimal als «III»
  gelesen (Gemeinde fehlt), Strassen- und Namensfehler («Königeng» für «Köngeng.», «Münstererg», «Bileter»), eine Rubrik verlesen.
  Am Bild geprüft: Einwohner S. 15–281 (Spaltenseite 1–267), S. 282–284 ungelesen; Berufe S. 285–354 (271–340), S. 355 Waaren-Verzeichnis.
  Am 7.12.2026 mit dem Abgleich gegen 1879/1880/1882 übernommen (`scripts/nachbarbaende.py`, Regeln «rubrikname» und «gebiet» neu):
  erste Stichprobe damit 14/20, frische Stichprobe 18/20 (`weekly_1881b.csv`), zusammen 32/40.
- **1882** und **1883** übernommen am 7.12.2026 (Stichprobe je 16/20, genau an der Schwelle). Seitenbereiche am Bild geprüft; 1883 hatte der
  Wochenlauf die Einwohner bis S. 322 statt 314. Einige Berufsseiten ohne Rubrikkopf haben keine Rubrik.
- **1884** übernommen am 8.12.2026 (Stichprobe 16/20 vom 7.12., genau an der Schwelle; ohne Abgleich). Am Bild: Einwohner S. 15–320 (Spaltenseite 13–318),
  Berufe S. 325–403 (323–401). Der Wochenlauf hatte die Einwohner nur bis S. 319; S. 320 («Zürcher Ing.- u. Arch.-Verein» bis «Zwipf») ist nicht gelesen.
- **1886**, **1887** und **1888** übernommen am 8.12.2026 (Stichproben 17/20, 18/20, 16/20; ohne Abgleich). Seitenbereiche am Bild geprüft;
  1888 hatte der Wochenlauf die Einwohner bis S. 352 (richtig 349; S. 350 Verlagshinweis, S. 351/352 schon Berufe), die Spaltenseiten 349–352 fehlen
  im Digitalisat. Ab 1887 «J.» = Industriequartier hinter der Hausnummer (`OLD_J` in `convert.py`).
- **1889** übernommen am 8.12.2026 (Stichprobe 17/20; ohne Abgleich). Seitenbereiche des Wochenlaufs stimmen; die Spaltenseiten
  399–400 fehlen im Digitalisat, S. 243, 369, 403, 409 endeten nicht sauber.
- **1890** übernommen am 8.12.2026 (Stichprobe 19/20; ohne Abgleich). Seitenbereiche des Wochenlaufs stimmen (Einwohner 42–412,
  Berufe 426–499), keine Lücke im Digitalisat, alle Seiten sauber beendet. Neu «Wd.» = Wiedikon, «Wp.» = Wipkingen (`OLD_W` in `convert.py`).
- **1891** übernommen am 8.12.2026 (Stichprobe 18/20; mit dem Abgleich gegen 1889/1890, der erste Band mit Abgleich vor der Stichprobe).
  Seitenbereiche des Wochenlaufs stimmen (Einwohner 23–366, Berufe 379–457), keine Lücke im Digitalisat, S. 75 nicht sauber beendet.
- **1892** und **1893** übernommen am 9.12.2026 (Stichprobe 17/20 und 19/20; mit dem Abgleich). 1892: Seitenbereiche des Wochenlaufs
  stimmen, neu «Wo.» = Wollishofen; auf S. 485 zwölf erfundene Einträge. 1893: Wochenlauf hatte die Einwohner bis S. 434, S. 425–435 sind
  das Telefonverzeichnis (berichtigt auf 25–424).
- **1894** übernommen am 15.12.2026: neue Stichprobe 71/80 (`data/review/weekly_1894_2.csv`), nachdem die erste am 10.12.2026 nur 15/20
  ergeben hatte. Dazu kam `word_fix` (`nachbarbaende.py`, Regel «woerter», nur 1894 und 1921). Im Druck gemischt: «Z» + Kreis hinter der
  Hausnummer oder die alte Gemeinde (`Z_KREIS_VOLS`). Seitenbereiche des Wochenlaufs stimmen (Einwohner 27–493, Berufe 501–594).
- **1895** übernommen am 10.12.2026 (Stichprobe 19/20; Abgleich nur gegen 1893, ohne Rubriknamen und Gebiet). Wochenlauf hatte die
  Einwohner bis S. 570; S. 569–582 sind Telefonverzeichnis und Behörden (berichtigt auf 31–563). Kreis I–V vor der Strasse wie 1900.
- **1896** übernommen am 10.12.2026 (Stichprobe 19/20; Abgleich gegen 1893 und 1895, ohne Rubriknamen). Wochenlauf hatte die
  Einwohner bis S. 647; S. 615–639 sind Avis, Inserate, Telefonverzeichnis und Titel (berichtigt auf 32–614, Berufe ab S. 640).
- **1897** und **1898** übernommen am 11.12.2026 (Stichproben 17/20 und 16/20; Abgleich gegen die zwei Bände davor und 1900, ohne
  Rubriknamen). 1897: Seitenbereiche des Wochenlaufs stimmen. 1898: Einwohner bis S. 649 (Wochenlauf bis 657), Berufe S. 656–779;
  S. 769–779 (Wirtschaften bis Schluss) hielt qwen für Einwohner, sie sind wie S. 660 nicht gelesen (nachlesen, z. B. mit Gemini).
  Die Lesungen lagen auf tei unter `/home/dh/adressbuch_qwen/full/`; der Forschungsspeicher `/mnt/wbkolleg_dh_1` war nicht eingehängt.
- **1899** übernommen am 11.12.2026 (Stichprobe 18/20; Abgleich gegen 1897, 1898, 1900 und 1901, ohne Rubriknamen). Seitenbereiche
  des Wochenlaufs stimmen (Einwohner S. 33–671, Berufe S. 679–807). Damit ist das Fenster 1877–1899 gelesen; 1894 kam
  am 15.12.2026 dazu.
- Danach Strom A 1921–1944, sobald der cron auf `--years 1877-1944` steht (siehe oben).
- **1923** übernommen am 12.12.2026 (Stichprobe 18/20; Abgleich gegen 1922 und 1925, ohne Rubriknamen). Seitenbereiche des
  Wochenlaufs stimmen (Einwohner S. 33–864, Berufe S. 873–1084). Der Allianzname steht schon 1923 in Klammern
  (`ALLIANCE_PAREN_FROM = 1923`; 1924 am Bild bestätigt).
- **1924** übernommen am 12.12.2026 (Stichprobe 16/20, genau an der Schwelle; Abgleich gegen 1922, 1923 und 1925, ohne
  Rubriknamen; 1923 sieht 1924 nicht). Seitenbereiche des Wochenlaufs stimmen (Einwohner S. 29–867, Berufe S. 877–1081).
  Zwei der vier Fehler kommen aus `convert.py`: «(Paradeplatz)» hinter der Adresse einer Firma als Allianzname,
  «(gesch. Lang)» im Vornamen statt im Zivilstand (1924: 167 Zeilen); beides liesse sich für alle Bände ab 1923 beheben.
- **1926** übernommen am 13.12.2026 (Stichprobe 16/20, genau an der Schwelle; Abgleich gegen 1924, 1925 und 1930, ohne
  Rubriknamen; 1924 sieht 1926 nicht). Einwohner S. 33–908 (stimmt), Berufe S. 917–1134 (Wochenlauf bis S. 1122: S. 1123–1134,
  Wirtschaften ab «Concordia», nicht gelesen). 43 Seiten nicht sauber beendet und darum ohne Einträge (1924: 25).
  Der Share auf tei war beim Holen nicht erreichbar («Host is down»); geholt aus `/home/dh/adressbuch_qwen/full/zurich1926/`.
- **1927** übernommen am 14.12.2026 (Stichprobe 16/20, genau an der Schwelle; Abgleich gegen 1925, 1926 und 1930, ohne
  Rubriknamen; 1926 sieht 1927 nicht). Einwohner S. 33–930 (stimmt); das Berufsregister reicht von S. 939 (Spaltenseite 3) bis
  S. 1158 (222), der Wochenlauf las nur S. 940–1145: S. 939 und S. 1146–1158 (Wirtschaften ab «Central») nicht gelesen.
  30 Seiten nicht sauber beendet. Die Seitenzuordnung (`classify.csv`) meldet viele Seiten als «fraktur»; der Band ist Antiqua.
  Der Share war wieder erreichbar.
- **1928** übernommen am 14.12.2026 (Stichprobe 17/20; Abgleich gegen 1926, 1927 und 1930, ohne Rubriknamen; 1927 sieht
  1928 nicht). Einwohner S. 35–953 (stimmt); das Berufsregister reicht von S. 963 (Spaltenseite 3) bis S. 1184 (224), der
  Wochenlauf las S. 964–1184: nur S. 963 nicht gelesen. 47 Seiten nicht sauber beendet. Der Share war beim Holen wieder nicht
  erreichbar («Host is down»); geholt aus `/home/dh/adressbuch_qwen/full/zurich1928/`.
- **1929** übernommen am 15.12.2026 (Stichprobe 17/20; Abgleich gegen 1927, 1928 und 1930, ohne Rubriknamen; 1928 sieht
  1929 nicht). Einwohner S. 33–1004 (stimmt; die Spaltenseiten 517–518 fehlen im Digitalisat); das Berufsregister reicht von
  S. 1015 (Spaltenseite 3) bis S. 1243 (231), der Wochenlauf las nur S. 1016–1230: S. 1015 und S. 1231–1243 (Wirtschaften ab
  «Casino Tiefenbrunnen») nicht gelesen. 26 Seiten nicht sauber beendet. Der Share war wieder erreichbar.
  Offen: gibt der Abgleich Einträge der vorigen Rubrik zurück, bleibt die verlesene Rubrik in `occupation_raw` stehen, wo
  das Modell sie auch als Beruf gelesen hat (1929: 77 von 476 Einträgen, 1928: 55 von 452, 1927: 37 von 477).
- **1931** übernommen am 15.12.2026 (Stichprobe 16/20, genau an der Schwelle; Abgleich gegen 1929, 1930 und 1935, ohne
  Rubriknamen; 1929 sieht 1931 nicht). Einwohner S. 43–1116 (stimmt); das Berufsregister reicht von S. 1127 (Spaltenseite 3)
  bis S. 1330 (238), der Wochenlauf las nur S. 1127–1315: S. 1316–1330 (Wirtschaften bis Schluss) nicht gelesen. Die
  Spaltenseiten 97–128 fehlen im Digitalisat. 11 Seiten nicht sauber beendet.
  636 Strassen berichtigt (1929: 334), meist beschädigter Satz («s'r» für «str»); sechs zufällige am Bild geprüft, alle richtig.
  Offen: «Boss hard» für gedrucktes «Bosshard» (1931 alle 151 Einträge, 1926–1930 zusammen 619) liesse sich in `convert.py`
  für alle Bände beheben; «B'hofstr» (Bahnhofstrasse) macht der Abgleich zu «Hofstr».
- **1932** übernommen am 16.12.2026 (Stichprobe 16/20, genau an der Schwelle; Abgleich gegen 1930, 1931 und 1935, ohne
  Rubriknamen; 1931 sieht 1932 nicht). Einwohner S. 37–1166 (stimmt); das Berufsregister reicht von S. 1177 (Spaltenseite 3)
  bis S. 1421 (247), der Wochenlauf las nur S. 1177–1407: S. 1408–1421 (Wirtschaften ab «Freihof» bis Schluss) nicht gelesen.
  10 Seiten nicht sauber beendet. Offen für `convert.py`, in mehreren Bänden gleich: Kopfzeilen am Spaltenanfang («Favre.») als
  eigene Einträge ohne Adresse (nach Muster gezählt 1929: 234, 1930: 301, 1931: 408, 1932: 435) und «Genossenschaft Neugut» nur als «Neugut»
  (1931 und 1932 je 104).
- **1936** übernommen am 19.12.2026 (Stichprobe 17/20; Abgleich gegen 1932, 1935 und 1940, ohne Rubriknamen; 1932 sieht 1936
  nicht, 1935 steht nicht in `NACHBARN`). Einwohner S. 33–1182 (stimmt); das Berufsregister reicht von S. 1189 (Spaltenseite 3)
  bis S. 1432 (246), der Wochenlauf las nur S. 1189–1415: S. 1416–1432 (Wirtschaften ab «Bodega zur Treu» bis Schluss) nicht
  gelesen. 15 Seiten nicht sauber beendet (S. 33, 308, 347, 359, 372, 596, 610, 747, 761, 921, 1027, 1245, 1351, 1369, 1371).
  2 012 Seiten, zop-295. 1933 und 1934 bleiben offen (Entscheid Tobias).
- **1937** übernommen am 19.12.2026 (Stichprobe 16/20, genau an der Schwelle; Abgleich gegen 1935, 1936 und 1940, ohne Rubriknamen;
  1936 sieht 1937 nicht). Einwohner S. 29–1210 (stimmt); das Berufsregister reicht von S. 1217 (Spaltenseite 3) bis S. 1455 (240),
  der Wochenlauf las nur S. 1217–1438: S. 1439–1455 (Wirtschaften ab «Cafe Bristol» bis Schluss) nicht gelesen. 15 Seiten nicht
  sauber beendet (S. 29, 69, 106, 257, 305, 341, 535, 558, 562, 1275, 1277, 1321, 1327, 1362, 1393); S. 29 ist die erste Seite der
  Einwohner («Abati» bis «Abegg»). 2 041 Seiten, zop-296.
- **1938** nicht übernommen (20.12.2026, Stichprobe 14/20, `data/review/weekly_1938.csv`): zweimal ein falscher Familienname
  («Rufi» statt «Rufli», Kopf mit fl-Ligatur; «Vöglin» statt «Vögelin» in einer Strich-Zeile), dazu «Holzmachist» statt
  «Holzmaschinist», «Pfälterer» statt «Pflästerer», «Thalsia» statt «Thalysia» und ein nicht gelesenes ☎ im Berufsregister.
  Geprüft mit dem Abgleich gegen 1936, 1937 und 1940, ohne Rubriknamen (Rubriken 619, Strassen 313, Gebiet 76; sonst 148 621
  Einwohner, 19 809 im Berufsregister; 23 599 Kreise als ☎ gelesen, 920 aus der Strasse). Einwohner S. 29–1242 (stimmt); das
  Berufsregister reicht von S. 1249 (Spaltenseite 3) bis S. 1486 (240), der Wochenlauf las nur bis S. 1469: S. 1470–1486
  (Wirtschaften bis Schluss) nicht gelesen. 8 Seiten nicht sauber beendet (S. 371, 391, 450, 610, 674, 1305, 1310, 1431).
  2 080 Seiten, zop-297. Kreise 1–11, eingekreist. Wie bei 1933 und 1934 wäre die Regel «woerter» mit einer frischen
  Stichprobe von 80 Einträgen der nächste Schritt (Entscheid Tobias).
- **1933** nicht übernommen (17.12.2026, Stichprobe 15/20, `data/review/weekly_1933.csv`): zweimal fehlt das Telefonzeichen, dazu
  «Nägeli» statt «Nägelin», die Rubrik «Liegenschafter-Verwaltung» statt «Liegenschaften-Verwaltung», «Postbureaudienner». Geprüft mit
  dem Abgleich gegen 1931, 1932 und 1935, ohne Rubriknamen (Rubriken 523, Strassen 556, Gebiet 168; sonst 107 004 Einwohner, 18 172 im
  Berufsregister). Einwohner S. 33–1202 (stimmt); das Berufsregister reicht von S. 1213 (Spaltenseite 3) bis S. 1456 (246), der
  Wochenlauf las nur bis S. 1442: S. 1443–1456 (Wirtschaften ab «neue Halde» bis Schluss) nicht gelesen. 18 Seiten nicht sauber
  beendet (S. 37, 380, 385, 407, 489, 758, 974, 975, 1021, 1046, 1196, 1213, 1258, 1274, 1325, 1339, 1359, 1421). 2 168 Seiten, zop-292.
  Auf zwölf Berufsseiten haben weniger als 10 % der Einträge ein Telefonzeichen (1932: neun); auf S. 1219 und 1341 fehlt es am Bild
  zu Unrecht. Vorschlag: wie 1894 und 1921 die Regel «woerter» (`word_fix`) und eine frische Stichprobe von 80 Einträgen.
- **1934** nicht übernommen (18.12.2026, Stichprobe 14/20, `data/review/weekly_1934.csv`): dreimal ein falscher Familienname in
  den Strich-Zeilen («Unternehmer» statt «Unternährer», «Köhli» statt «Kohler», «Schärner» statt «Schärrer»), dazu «Merkosz» statt
  «Merksz», «Magazinier» statt «Magaziner», Allianzname «Stempelman» statt «Stempelmann». Auf tei brach `collect.py` beim
  Zusammenfassen ab (`IndexError` bei leerem Vornamen nach dem Komma, Zeile 125), der Wochenlauf meldet darum «gelesen, 0 Einträge»
  und auf dem Share fehlt `entries.csv`; mit einer lokal berichtigten Kopie gesammelt: 149 848 Einträge, 13 Seiten nicht sauber
  beendet (S. 39, 209, 214, 304, 326, 382, 465, 557, 615, 853, 1011, 1031, 1369). Geprüft mit dem Abgleich gegen 1931, 1932, 1935
  und 1940, ohne Rubriknamen (Rubriken 659, Strassen 280, Gebiet 152; sonst 130 614 Einwohner, 18 629 im Berufsregister).
  Einwohner S. 37–1156 (stimmt); das Berufsregister reicht von S. 1165 (Spaltenseite 3) bis S. 1401 (239), der Wochenlauf las nur
  bis S. 1386: S. 1387–1401 (Wirtschaften ab «Einkehr» bis Schluss) nicht gelesen. 1 942 Seiten, zop-293. Kreise 1–11, eingekreist.
- **1921** übernommen am 15.12.2026: neue Stichprobe 71/80 (`data/review/weekly_1921_2.csv`; erste am 12.12.2026 15/20), mit `word_fix`
  wie 1894. Seitenbereiche stimmen (Einwohner S. 27–714, Berufe S. 723–956). Liegt ein neuer Band knapp unter 80 %, lohnt sich vor einer
  Neulesung eine grössere Stichprobe: 20 Einträge streuen um ±18 Prozentpunkte.
- 1921 und 1923 liegen auf tei nur unter `/home/dh/adressbuch_qwen/full/zurich<Jahr>/`, nicht auf dem Share
  (`/mnt/wbkolleg_dh_1/tei/adressbuch_qwen/full/`): von dort holen.

## Ablauf

**1. Lesen auf tei** (`zh_weekly.py`, `zh_classify.py`; Kopie in `tei:/home/dh/adressbuch_qwen/weekly/`).
- Der cron startet `zh_weekly.py` stündlich (`crontab.txt`). Ohne `--years` nimmt der Lauf je Kalenderwoche und Strom
  höchstens 10 Bände.
- Er wartet, solange ein anderer Lesedurchgang läuft, und hält an, wenn auf `/` weniger als 3 GB
  frei sind.
- Je Band:
  1. Manifest der ZB holen, Seitentabelle schreiben (`weekly/<Jahr>/iiif_pages.csv`).
  2. Jede Seite zuordnen: ein Bild mit 600 px Breite, qwen3.8 nennt den Teil (Einwohner,
     Berufe, Häuser, Strassen, Behörden, Inserate, anderes). Der grösste zusammenhängende Block
     ergibt die Seitenbereiche Einwohner und Berufe. Die Schrift, die qwen nennt, ist nur ein
     Hinweis: An 1901 (Antiqua) sagte es «fraktur».
  3. Die Seiten der beiden Teile über IIIF holen (halbe Breite des Scans, etwa 150 dpi) und mit
     `run_qwen.py` lesen (2× vergrössert, zwei Durchgänge), wie die übrigen Bände.
     `collect.py` sammelt die Einträge.
  4. Ergebnis auf den Forschungsspeicher (`/mnt/wbkolleg_dh_1/tei/adressbuch_qwen/full/zurich<Jahr>/`),
     Seitenbilder löschen. Es werden keine PDFs geladen: Die Bilder kommen Seite für Seite über
     IIIF und sind jederzeit wieder holbar.
- Den Stand zeigt `python3 zh_weekly.py --status` (`state.json`, Protokoll `weekly.log`).

**2. Übernahme auf dem Mac** (geplanter Claude-Auftrag «Zürich: gelesene Bände übernehmen»,
täglich 07:30, Anleitung in [TASK.md](TASK.md)). Je gelesenen Band:
1. Ergebnis von tei holen.
2. Am Seitenbild prüfen, ob der Band Fraktur ist; dann mit Gemini neu lesen.
3. `convert.py` um Seitenbereiche und Kreis-Muster ergänzen, umwandeln, testen, Stichprobe von
   20 Einträgen gegen das Seitenbild.
4. Seite, Karte und IIIF-Tabellen aktualisieren, committen, im sauberen Klon prüfen, pushen.
5. Bis 1913 dazu in Vernetzte Schweiz: Pin heben, einlesen, verknüpfen (Einheiten,
   Normdaten, HLS, Elites suisses), Wanderungen neu rechnen, pushen, Deploy prüfen.

Die Seitenbilder verlinkt die Seite über IIIF direkt bei der ZB, wie für die übrigen Bände.

## Grenzen

- Ab 1915 kommen die Bände nur in dieses Repo. Vernetzte Schweiz bleibt bei 1860–1914.
- Die Seitenbereiche sind maschinell bestimmt. Der Auftrag auf dem Mac prüft sie an den Rändern,
  bevor er umwandelt.
- Liest der GPU-Dienst langsamer (VPN, Last), verschiebt sich der Plan. Das Wochenbudget zählt
  begonnene Bände, nicht fertige.
