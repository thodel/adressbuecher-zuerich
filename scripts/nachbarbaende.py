"""Lesefehler eines Bandes mit den Nachbarbänden abfangen (von convert.py aufgerufen, nur für Bände in NACHBARN).

Zürich 1880 scheiterte mit qwen an der Stichprobe (15/20). Zwei Regeln halten einer Durchsicht stand (7.12.2026):

- **Rubrik weitergetragen** (Berufsregister): Die Rubriken stehen alphabetisch, die Namen in jeder Rubrik auch. Eine
  Überschrift ausser der Reihe der Rubriken, unter der das Alphabet der vorigen Rubrik einfach weiterläuft, ist verlesen
  oder verrutscht («Hutfabrikation» mitten in den Holzhandlungen); ihre Einträge bleiben in der vorigen Rubrik.
- **Strasse**: Eine Strasse, die es in den Nachbarbänden nicht gibt, wird durch die einzige ähnliche dort ersetzt
  («Vordeldorf» → «Vorderdorf»).

Verworfen nach Durchsicht: dasselbe für Berufswörter (aus «Bettwaarenhdlr.» würde «-hdlg.», aus «Steingut röhren» «rohen»)
und Familiennamen derselben Person in den Nachbarbänden (aus «Pfenninger» würde «Pfenniger», aus «Boss hard» «Bossard»:
die Schreibung schwankt auch im Druck). Systematische Lesefehler, die schon in den Nachbarbänden stehen («Vordeldorf» für
«Vorderdorf», 267-mal 1878/1879), fängt der Abgleich nicht.

Seit 7.12.2026 auch für 1878, 1879 und 1881, mit den Regeln je Band in REGELN (dazu verlesene Rubriknamen, das Gebiet aus der
Strasse und das Schonen von Schreibvarianten). Eine Durchsicht von 20 Korrekturen in 1878/1879 am Bild ergab drei Verschärfungen:
keine Einträge in eine leere Rubrik, «u.»/«&» und Plural-e in Rubriknamen sind Schreibvarianten, Gräben der Altstadt bleiben.

Seit 8.12.2026 auch für 1884 und 1886–1890 (je bis zu zwei Bände davor und danach). Durchsicht von 20 Korrekturen am Bild:
19 richtig; falsch «Feldgütli» → «Feldgütlig». Eine Regel gegen ein angehängtes «g» wurde verworfen: qwen lässt das «g» von
«Seilerg.» oft weg, die Regel hätte solche richtigen Korrekturen rückgängig gemacht.

Jede Änderung steht in `qa_flags` («nb_strasse», «nb_rubrik»), der gelesene Text in `text` bleibt.
"""
from __future__ import annotations

import re
import unicodedata
from collections import Counter, defaultdict

# Reihenfolge zählt: ein Band sieht seine Nachbarn so, wie sie bis dahin berichtigt sind. 1880 und 1881 kommen zuerst, damit
# sie bleiben, wie sie geprüft und übernommen sind; 1878 und 1879 (nachträglich, 7.12.2026) sehen 1880/1881 berichtigt.
NACHBARN = {"1880": ("1878", "1879"), "1881": ("1879", "1880", "1882"),
            "1878": ("1877", "1879", "1880"), "1879": ("1878", "1880", "1881"),
            # 1884–1890 nachträglich (8.12.2026): je bis zu zwei Bände davor und danach
            "1884": ("1882", "1883", "1885", "1886"), "1886": ("1884", "1885", "1887", "1888"),
            "1887": ("1885", "1886", "1888", "1889"), "1888": ("1886", "1887", "1889", "1890"),
            "1889": ("1887", "1888", "1890", "1891"), "1890": ("1888", "1889", "1891", "1892"),
            "1891": ("1889", "1890", "1892", "1893"), "1892": ("1890", "1891", "1893"), "1893": ("1891", "1892"),
            # 1895 (10.12.2026) sieht 1893 (1894 nicht übernommen, Stichprobe 15/20), aber 1893 nicht umgekehrt: 1895 schreibt neu
            # («Lackierer», «Gipser», «Waren»), und mit 1894/1895 als Nachbarn fielen in 1893 richtige Korrekturen weg
            # («Oberdorfg» → «Oberdofg»).
            "1895": ("1893",),
            # 1896 (10.12.2026) sieht 1893 und 1895; 1895 sieht 1896 nicht: 1895 käme vor 1896 an die Reihe und sähe den Band
            # unberichtigt. Im Versuch fielen dann 139 richtige Strassenkorrekturen weg («Bürglist», «Neikenstr» stehen auch in
            # der rohen Lesung von 1896), bei 56 neuen und 69 Gebieten aus der Strasse.
            "1896": ("1893", "1895"),
            # 1897 und 1898 (11.12.2026): je die zwei Bände davor und 1900 danach; die Vorgänger sehen die neuen Bände nicht
            # (wie bei 1895/1896: sie kämen vorher an die Reihe und sähen sie unberichtigt).
            "1897": ("1895", "1896", "1900"), "1898": ("1896", "1897", "1900"),
            # 1899 (11.12.2026): die zwei Bände davor, 1900 und 1901 danach; 1897/1898 sehen 1899 nicht (wie oben).
            "1899": ("1897", "1898", "1900", "1901"),
            # 1923 (12.12.2026, Strom A): 1922 davor und 1925 danach (1921 nicht übernommen, Stichprobe 15/20; im Versuch
            # mit ("1919", "1920", "1922") als Nachbarn). 1922 und 1925 stehen nicht hier und bleiben, wie sie sind.
            "1923": ("1922", "1925"),
            # 1924 (12.12.2026, Strom A): 1922 und 1923 davor, 1925 danach; 1923 sieht 1924 nicht (wie bei 1895–1899: der
            # Band käme vorher an die Reihe und sähe 1924 unberichtigt) und bleibt, wie er geprüft ist.
            "1924": ("1922", "1923", "1925"),
            # 1926 (13.12.2026, Strom A): 1924 und 1925 davor, 1930 danach; 1924 sieht 1926 nicht (wie 1923 bei 1924) und
            # bleibt, wie er geprüft ist.
            "1926": ("1924", "1925", "1930"),
            # 1927 (14.12.2026, Strom A): 1925 und 1926 davor, 1930 danach; 1926 sieht 1927 nicht (wie 1924 bei 1926) und
            # bleibt, wie er geprüft ist.
            "1927": ("1925", "1926", "1930"),
            # 1928 (14.12.2026, Strom A): 1926 und 1927 davor, 1930 danach; 1927 sieht 1928 nicht (wie 1926 bei 1927) und
            # bleibt, wie er geprüft ist.
            "1928": ("1926", "1927", "1930"),
            # 1929 (15.12.2026, Strom A): 1927 und 1928 davor, 1930 danach; 1928 sieht 1929 nicht (wie 1927 bei 1928) und
            # bleibt, wie er geprüft ist.
            "1929": ("1927", "1928", "1930"),
            # 1931 (15.12.2026, Strom A): 1929 und 1930 davor, 1935 danach (seine Kreise 9–11 zählen nicht: nur Gebiete, die im
            # Band selbst vorkommen); 1929 sieht 1931 nicht (wie 1928 bei 1929) und bleibt, wie er geprüft ist.
            "1931": ("1929", "1930", "1935"),
            # 1894 und 1921 (15.12.2026): in der ersten Stichprobe je 15/20, darum dazu die Regeln für einzelne Wörter
            # (word_fix). Kein anderer Band sieht sie als Nachbarn.
            "1894": ("1892", "1893", "1895", "1896"), "1921": ("1919", "1920", "1922", "1923"),
            # 1932 (16.12.2026, Strom A): 1930 und 1931 davor, 1935 danach; 1931 sieht 1932 nicht (wie 1929 bei 1931) und
            # bleibt, wie er geprüft ist.
            "1932": ("1930", "1931", "1935"),
            # 1936 (19.12.2026, Strom A): 1932 und 1935 davor, 1940 danach; 1935 steht nicht in NACHBARN und 1932 sieht 1936
            # nicht (wie 1931 bei 1932): beide bleiben, wie sie geprüft sind.
            "1936": ("1932", "1935", "1940"),
            # 1937 (19.12.2026, Strom A): 1935 und 1936 davor, 1940 danach; 1936 sieht 1937 nicht (wie 1932 bei 1936) und
            # bleibt, wie er geprüft ist.
            "1937": ("1935", "1936", "1940")}
# Regeln je Band. 1880 ist mit «rubrik» und «strasse» geprüft und übernommen (7.12.2026); 1881 braucht dazu die verlesene
# Rubrik («Speereihandlungen») und das fehlende Gebiet («34 I Hi.» als «34 I III»).
ALLE = {"rubrik", "strasse", "rubrikname", "gebiet", "varianten"}
REGELN = {"1880": {"rubrik", "strasse"}, "1881": ALLE, "1878": ALLE, "1879": ALLE,
          "1884": ALLE, "1886": ALLE, "1887": ALLE, "1888": ALLE, "1889": ALLE, "1890": ALLE, "1891": ALLE, "1892": ALLE, "1893": ALLE,
          "1895": ALLE - {"rubrikname"}, "1896": ALLE - {"rubrikname"},
          "1897": ALLE - {"rubrikname"}, "1898": ALLE - {"rubrikname"},
          "1899": ALLE - {"rubrikname"},
          "1923": ALLE - {"rubrikname"},
          "1924": ALLE - {"rubrikname"},
          "1926": ALLE - {"rubrikname"},
          "1927": ALLE - {"rubrikname"},
          "1928": ALLE - {"rubrikname"},
          "1929": ALLE - {"rubrikname"},
          "1931": ALLE - {"rubrikname"},
          "1894": {"rubrik", "strasse", "varianten", "woerter"},
          "1921": (ALLE - {"rubrikname"}) | {"woerter"},
          "1932": ALLE - {"rubrikname"},
          "1936": ALLE - {"rubrikname"},
          "1937": ALLE - {"rubrikname"}}
# Rubriknamen 1921/1923/1924 nicht (12.12.2026): im Versuch wurde «Elektrische Apparate.» zu «E ektrische Apparate.» (Lesefehler
# von 1922), «Gashöfe.» zu «Gasherde.», «Commissions.» zu «Coiffeurs u. Coiffeuses.», «Zink-Handel» zu «Zinkographie».
# Rubriknamen 1896 nicht: gegen 1895 allein würde «Metalldreherei.» zu «Metalldreherci.» (Lesefehler von 1895), gegen 1893
# und 1895 «b) Natur-(Laien-) Aerzte.» zu «b) Natur- (Laie n-) Ärzte.». Richtig wären «Kunstmler.» → «Kunstmaler» (40 Einträge)
# und «Parquetbodenwiche.» → «Parquetbodenwichse.» gewesen; sie bleiben, wie gelesen.
# Rubriknamen 1895 nicht: 1895 schreibt neu, die Regel machte aus gedrucktem «Gipser.» «Gypser.» und aus «Lackierer» «Lackirer».
# Für 1894 (im Druck gemischt: alte Gemeinde oder «Z» mit Kreis) taugten weder das Gebiet aus der Strasse noch die Rubriknamen.
# Gräben der Altstadt, gedruckt «-gr.»: nie zu einer «-g.» (Gasse) machen, auch wenn die Nachbarbände die Form nicht haben
GRABEN = {"hirschengr", "seilergr", "schanzengr", "froschengr", "schutzengr", "wolfbachgr"}
GEBIET_SHARE = 0.9       # Gebiet aus der Strasse: so viele Einträge der Strasse in den Nachbarbänden im selben Gebiet
MIN_NEIGHBOUR = 3        # so oft muss die Ersatzform in den Nachbarbänden stehen
MAX_OWN = 2              # die verlesene Form höchstens so oft im Band selbst …
MIN_LEN = 6              # … und mindestens so lang (kurze Wörter haben zu viele Nachbarn)


def key(s: str) -> str:
    s = unicodedata.normalize("NFKD", (s or "").lower()).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z]", "", s)


def lev1(a: str, b: str) -> bool:
    """Genau eine Ersetzung, Einfügung oder Auslassung."""
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) > len(b):
        a, b = b, a
    i = 0
    while i < len(a) and a[i] == b[i]:
        i += 1
    return a[i + 1:] == b[i + 1:] if len(a) == len(b) else a[i:] == b[i + 1:]


def variants(k: str) -> set[str]:
    """Der Schlüssel und alle Formen mit einem Buchstaben weniger: zwei Wörter mit Abstand 1 teilen eine davon."""
    return {k} | {k[:i] + k[i + 1:] for i in range(len(k))}


def deletion_index(near: Counter) -> dict[str, set[str]]:
    idx: dict[str, set[str]] = defaultdict(set)
    for c, n in near.items():
        if n >= MIN_NEIGHBOUR:
            for v in variants(c):
                idx[v].add(c)
    return idx


def spelling(k: str) -> str:
    """Schreibung ohne die Schwankungen des Drucks: Doppelbuchstaben, th/t, c/k."""
    k = re.sub(r"(.)\1", r"\1", k)
    return re.sub(r"(.)\1", r"\1", k.replace("th", "t").replace("c", "k"))


def lexicon_fix(word: str, own: Counter, near: Counter, idx: dict[str, set[str]], keep_variants: bool = False) -> str | None:
    """Ersatzform für ein Wort, das es in den Nachbarbänden nicht gibt; nur wenn sie eindeutig ist. Mit `keep_variants`
    bleibt eine Form, die sich nur in der Schreibung unterscheidet («Rathhauspl.», «Bonnetterie», «z. Neugut»)."""
    k = key(word)
    if len(k) < MIN_LEN or near[k] or own[k] > MAX_OWN:
        return None
    cands = {c for v in variants(k) for c in idx.get(v, ()) if lev1(k, c)}
    if len(cands) != 1:
        return None
    c = next(iter(cands))
    if keep_variants and (spelling(c) == spelling(k) or key(re.sub(r"^z\.\s*", "", word)) == c or k == "z" + c):
        return None                                           # nur Schreibung oder «z.» davor («z. Engehof» / «Engehof»)
    if k in GRABEN:
        return None                                           # «Schützengr.» ist Schützengraben, nicht «Schützeng.»
    return c


def rubric_fix(rows: list[dict]) -> int:
    """Berufsregister: verrutschte Überschriften der vorigen Rubrik zurückgeben. Gibt die Zahl der Einträge zurück."""
    runs: list[list[dict]] = []
    for r in rows:
        if runs and runs[-1][0]["heading"] == r["heading"]:
            runs[-1].append(r)
        else:
            runs.append([r])
    n = 0
    for i in range(1, len(runs) - 1):
        h0, h1, h2 = (key(runs[j][0]["heading"]) for j in (i - 1, i, i + 1))
        if not (h0 < h2 and not h0 <= h1 <= h2):
            continue                                  # Überschrift steht in der Reihe der Rubriken
        if not runs[i - 1][0]["heading"]:
            continue                                  # die vorige Rubrik ist leer (Seite ohne Kopf): nichts zu übernehmen
        names = [key(r["surname"]) for r in runs[i] if r["surname"]]
        last0 = next((key(r["surname"]) for r in reversed(runs[i - 1]) if r["surname"]), "")
        if not names or not last0 or names[0] < last0 or names != sorted(names):
            continue                                  # das Alphabet beginnt neu: eigene Rubrik
        for r in runs[i]:
            r["qa_flags"] = ";".join(x for x in (r["qa_flags"], f"nb_rubrik:{r['heading']}") if x)
            r["heading"] = runs[i - 1][0]["heading"]
            n += 1
    return n


def neighbour_fix(rows: list[dict], near_rows: list[dict], rules: set[str] = frozenset({"strasse"})) -> Counter:
    """Strassen (und je nach `rules` Rubrik und Gebiet) gegen die Nachbarbände prüfen (ändert `rows`)."""
    stats: Counter = Counter()
    own_st, near_st = Counter(key(r["street_raw"]) for r in rows), Counter(key(r["street_raw"]) for r in near_rows)
    form_st: dict[str, Counter] = defaultdict(Counter)       # Schlüssel → gedruckte Formen in den Nachbarbänden
    area: dict[str, Counter] = defaultdict(Counter)          # Strasse → Gebiet in den Nachbarbänden
    own_d = {r["district"] for r in rows if r["district"]}  # nur Gebiete der eigenen Art (alte Gemeinde oder Kreis, ab 1894)
    for r in near_rows:
        form_st[key(r["street_raw"])][r["street_raw"]] += 1
        if r["district"] in own_d and r["street_raw"]:
            area[key(r["street_raw"])][r["district"]] += 1

    idx = deletion_index(near_st)

    def flag(r: dict, what: str, old: str) -> None:
        r["qa_flags"] = ";".join(x for x in (r["qa_flags"], f"{what}:{old}") if x)
        stats[what] += 1

    for r in rows:
        st = r["street_raw"]
        if "strasse" in rules and st and not re.search(r"\d", st):   # mit Nummer im Feld nicht
            fix = lexicon_fix(st, own_st, near_st, idx, "varianten" in rules)
            if fix:
                r["street_raw"] = form_st[fix].most_common(1)[0][0]
                flag(r, "nb_strasse", st)
        # nur in der Stadt: «Seestr. 185, Kilchberg» bekam sonst den Kreis der Zürcher Seestrasse (Versuch 1921: 14 Einträge)
        if "gebiet" in rules and not r["district"] and r["street_raw"] and r.get("municipality", "Zürich") == "Zürich":
            # «Langg. 34 I Hi.» als «34 I III» gelesen: das Gebiet fehlt; die Strasse liegt in den Nachbarbänden in einem Gebiet
            a = area.get(key(r["street_raw"]))
            if a and sum(a.values()) >= MIN_NEIGHBOUR and a.most_common(1)[0][1] >= GEBIET_SHARE * sum(a.values()):
                r["district"] = a.most_common(1)[0][0]
                flag(r, "nb_gebiet", "")
    if "rubrikname" in rules:
        # Rubriken heissen jedes Jahr gleich: eine Rubrik, die es in den Nachbarbänden nicht gibt, wird die einzige ähnliche dort
        near_h = Counter(key(r["heading"]) for r in near_rows if r["section"] == "berufe" and r["heading"])
        form_h: dict[str, Counter] = defaultdict(Counter)
        for r in near_rows:
            if r["section"] == "berufe" and r["heading"]:
                form_h[key(r["heading"])][r["heading"]] += 1
        idx_h = deletion_index(near_h)
        fixed: dict[str, str | None] = {}
        for r in rows:
            h = r["heading"]
            if r["section"] != "berufe" or not h:
                continue
            if h not in fixed:
                k = key(h)
                cands = set() if near_h[k] or len(k) < MIN_LEN else {c for v in variants(k) for c in idx_h.get(v, ()) if lev1(k, c)}
                if "varianten" in rules:
                    def loose(x: str) -> str:              # «u.»/«und»/«&» und ein Plural-e sind Schreibvarianten
                        return spelling(re.sub(r"(und|u)(?=[a-z])", "", x)).rstrip("e")
                    raw_k = key(re.sub(r"\s(u\.|und|&)\s", " ", h))
                    cands = {c for c in cands if spelling(c) != spelling(k) and loose(c) != loose(raw_k)
                             and not any(loose(key(f)) == loose(raw_k) for f in form_h[c])}
                fixed[h] = form_h[next(iter(cands))].most_common(1)[0][0] if len(cands) == 1 else None
            if fixed[h]:
                r["heading"] = fixed[h]
                flag(r, "nb_rubrikname", h)
    return stats


# ── Einzelne Wörter (1894 und 1921, 15.12.2026) ──────────────────────────
# Buchstaben, die das Modell in diesem Satz verwechselt, je als Paar (Schlüssel ohne Umlautpunkte)
CONFUSED = {frozenset(p) for p in ("ce", "un", "li", "eo", "ao", "rn", "it", "lt", "fl", "sf", "bh", "gq", "ij", "ae", "rt", "cg", "ft", "hb")}
WORD = re.compile(r"[^\W\d_]{4,}")


def confused(a: str, b: str) -> bool:
    """Eine Ersetzung aus CONFUSED oder ein verdoppelter bzw. halbierter Buchstabe («Relstab»/«Rellstab»)."""
    if len(a) == len(b):
        d = [(x, y) for x, y in zip(a, b) if x != y]
        return len(d) == 1 and frozenset(d[0]) in CONFUSED
    return re.sub(r"(.)\1", r"\1", a) == re.sub(r"(.)\1", r"\1", b)


def order_context(rows: list[dict], near: Counter) -> tuple[list[str], list[str]]:
    """Je Zeile der nächste in den Nachbarbänden bekannte Familienname davor und danach (im selben Teil, bei den Berufen
    in derselben Rubrik); leer am Rand."""
    def walk(seq):
        out, last, group = [], "", None
        for r in seq:
            g = (r["section"], r["heading"] if r["section"] == "berufe" else "")
            if g != group:
                last, group = "", g
            out.append(last)
            k = key(r["surname"])
            if near[k]:
                last = k
        return out
    return walk(rows), walk(rows[::-1])[::-1]


def word_fix(rows: list[dict], near_rows: list[dict]) -> Counter:
    """Wörter, die es in den Nachbarbänden nicht gibt und die dort genau eine häufige ähnliche Form haben.

    - Strasse («Steinalde» → «Steinhalde») und Beruf («Asphaltteur» → «Asphalteur»): ein Buchstabe, nicht am Wortende
      («Optisch»/«Optische»: Beugung), keine blosse Schreibvariante («Inspector»/«Inspektor»).
    - Vorname und Allianzname: nur verwechselte Buchstaben («Hcnr», «Fauny»), sonst gibt es die Namen («Romed», «Noach»).
    - Familienname: nur wenn die gelesene Form nicht ins Alphabet passt und die Ersatzform passt («Eppier» bei «Eppler»).
      Ohne diese Bedingung würden echte Namen geändert («Bourqui», «Bundi», «Riedo», «Kellner»).
    - «Kálin» → «Kälin»; ein Vorname, den das Modell als Allianznamen ablegte («— Ludwig, Gärtnermeister»), wird Vorname.
    """
    stats: Counter = Counter()

    def flag(r: dict, what: str, old: str) -> None:
        r["qa_flags"] = ";".join(x for x in (r["qa_flags"], f"{what}:{old}") if x)
        stats[what] += 1

    first = Counter((r["forename"].split() or [""])[0].strip(".,") for r in near_rows)
    last = Counter(r["surname"] for r in near_rows)
    for r in rows:
        m = re.match(r"[☎*§\s]*[—–]\s*([A-ZÄÖÜ][\w.]*)", r["text"])   # ohne Bindestrich vor dem Namen
        al = r["alliance_name"].strip()
        if m and al and not r["forename"] and m.group(1).strip(".") == al.split()[0].strip(".") and first[al.split()[0].strip(".")] >= 20 \
                and first[al.split()[0].strip(".")] > 3 * last[al]:
            r["forename"], r["alliance_name"] = al.strip(" .,"), ""
            flag(r, "nb_vorname", al)
        if re.search("[áóú]", r["surname"]):
            new = r["surname"].translate(str.maketrans("áóú", "äöü"))
            if last[new] >= MIN_NEIGHBOUR:
                flag(r, "nb_name", r["surname"])
                r["surname"] = new

    spec = {"street_raw": (8, 2, "nb_wort"), "occupation_raw": (8, 2, "nb_wort"),
            "forename": (50, 2, "nb_name"), "alliance_name": (8, 2, "nb_name"), "surname": (8, 10 ** 6, "nb_name")}
    for field, (often, own_max, what) in spec.items():
        near: Counter = Counter()
        form: dict[str, Counter] = defaultdict(Counter)
        for r in near_rows:
            for w in WORD.findall(r[field] or ""):
                near[key(w)] += 1
                form[key(w)][w] += 1
        own = Counter(key(w) for r in rows for w in WORD.findall(r[field] or ""))
        idx: dict[str, set[str]] = defaultdict(set)
        for k, n in near.items():
            if n >= often:
                for v in variants(k):
                    idx[v].add(k)
        fix: dict[str, str] = {}
        for k, n in own.items():
            if near[k] or n > own_max or len(k) < 4:
                continue
            c = {x for v in variants(k) for x in idx.get(v, ()) if lev1(k, x)}
            if len(c) != 1:
                continue
            t = next(iter(c))
            if field in ("street_raw", "occupation_raw"):
                end = t[:-1] == k[:-1] or t[:-1] == k or k[:-1] == t
                variant = frozenset("ck") == frozenset(k) ^ frozenset(t) or k.replace("c", "k") == t.replace("c", "k") \
                    or k.replace("y", "i") == t.replace("y", "i") or k.replace("th", "t") == t.replace("th", "t")
                if field == "occupation_raw":                      # kein geschlossener Wortschatz: nur typische Lesefehler
                    cut = next((i for i, (x, y) in enumerate(zip(k, t)) if x != y), len(k))
                    variant |= not (confused(k, t) or len(k) != len(t) and cut < min(len(k), len(t)) - 3)
                if len(k) >= 5 and not end and not variant and k not in GRABEN:
                    fix[k] = t
            elif field != "surname":
                if confused(k, t):
                    fix[k] = t
            else:
                fix[k] = t                                         # unten am Alphabet geprüft
        before, after = order_context(rows, near) if field == "surname" else ([], [])
        for i, r in enumerate(rows):
            old = r[field] or ""

            def one(m: re.Match) -> str:
                w, k = m.group(0), key(m.group(0))
                t = fix.get(k)
                if not t:
                    return w
                if field == "surname":
                    if w != old:
                        return w                                   # nur einfache Namen
                    a, z = before[i], after[i]
                    if not (a and z and a <= t <= z) or a <= k <= z:
                        return w                                   # «Bundi», «Riedo» stehen richtig im Alphabet und bleiben
                elif field in ("street_raw", "occupation_raw") and not w[0].isupper():
                    return w                                       # Bruchstück («Nep tunstr», «A dvokat»)
                f = form[t].most_common(1)[0][0]
                return f[0].upper() + f[1:] if w[0].isupper() else f[0].lower() + f[1:]

            new = WORD.sub(one, old)
            if new != old:
                r[field] = new
                flag(r, what, old)
    return stats
