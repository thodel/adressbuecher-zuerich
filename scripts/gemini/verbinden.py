"""Lesung mit gemini-3.8-flash (stapel.py) und Zeichen aus der qwen-Lesung verbinden, je Band eine entries.csv wie von collect.py.

    python3 scripts/gemini/verbinden.py --gemini <Ordner mit 1905_35.json …> --qwen <Ordner mit 1905.csv …> --collect <collect.py> 1905 1906 1908

    … dieselben Optionen … luecken      # Seiten aus luecken.csv → data/gemini/luecken/<Jahr>.csv

Schreibt data/gemini/<Jahr>/entries.csv und pages.csv; «luecken» nur die Seiten, die im qwen-Band fehlen (convert.py fügt sie ein). Text und Felder kommen von Gemini; die Zeichen vor dem Namen (☎ Telefon, * Verband)
von qwen, weil Gemini sie unzuverlässig liest (dieselbe Seite einmal 21, einmal 0). Beide lassen im
Berufsregister seitenweise Zeichen weg. Darum gilt dort das ☎, wenn eines der Modelle es las; der Stern, wenn qwen ihn las oder Gemini «☎*» schrieb.
Ein einzelner Stern von Gemini heisst auf vielen Seiten nur «ein Zeichen»; er zählt als ☎, wo qwen blind war und Gemini nur Sterne schrieb
(19 geänderte Zeichen aus 1905, 1906, 1908 und 1912 am Bild geprüft). Die Einträge einer Seite werden der Reihe nach über den Anfang der
Zeile zugeordnet; ohne Partner (oder wenn qwen die Seite nicht zu Ende las) gilt das Zeichen von Gemini. Rubriken des Berufsregisters gelten
über den Seitenwechsel weiter.
"""
import argparse
import csv
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from difflib import SequenceMatcher
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
KEYS = {"f": "surname", "a": "alliance_name", "v": "forename", "t": "title", "s": "civil_status", "b": "occupation", "k": "district", "st": "street",
        "n": "building_no"}
LEAD = re.compile(r'^[^A-Za-zÄÖÜÉäöü0-9„"«(—–-]*')


def parse(text: str) -> list[dict]:
    """Zeilen «gedruckter Text ¦ f=… ¦ v=…»; «# Rubrik» gilt für die folgenden."""
    out, head = [], ""
    for line in text.splitlines():
        if line.startswith("##"):
            continue
        if line.startswith("#"):
            head = line[1:].strip()
            continue
        parts = [p.strip() for p in line.split("¦")]
        if len(parts) < 2 or not parts[0]:
            continue
        e = {"text": parts[0], "heading": head, **dict.fromkeys(KEYS.values(), "")}
        for p in parts[1:]:
            k, eq, v = p.partition("=")
            if eq and k.strip() in KEYS and not e[KEYS[k.strip()]]:
                e[KEYS[k.strip()]] = v.strip()
        out.append(e)
    return out


def norm(t: str) -> str:
    return re.sub(r"[\W_]", "", t).lower()


def pairs(g: list[str], q: list[str]) -> dict[int, int]:
    """Gemini-Zeile → qwen-Zeile. Gleiche Anfänge verankern, dazwischen zählt die Reihenfolge, wenn die Zeilen ähnlich sind."""
    a, b = [norm(x)[:16] for x in g], [norm(x)[:16] for x in q]
    out = {}
    for op, i1, i2, j1, j2 in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            out.update(zip(range(i1, i2), range(j1, j2)))
        elif op == "replace":
            for i in range(i1, i2):
                best = max(((SequenceMatcher(None, norm(g[i]), norm(q[j])).ratio(), -abs((i - i1) - (j - j1)), j)
                            for j in range(j1, j2) if j not in out.values()), default=(0, 0, -1))
                if best[0] > 0.6:
                    out[i] = best[2]
    return out


def sign(text: str) -> str:
    """Zeichen vor dem Namen in der Schreibung von convert.py: ☎ Telefon, * Verband."""
    z = re.sub(r"\s", "", LEAD.match(text).group(0))
    return ("☎" if re.search("[☎§]", z) or z in ("⁑", "‡") else "") + ("*" if "*" in z else "")


def page(text: str, qwen: list[str], head: str, berufe: bool, stats: Counter) -> tuple[list[dict], str]:
    """Einträge einer Seite mit den Zeichen von qwen; gibt auch die zuletzt gültige Rubrik zurück."""
    es = parse(text)
    pair = pairs([e["text"] for e in es], qwen) if qwen else {}
    blind = not any(sign(t) for t in qwen)                # qwen liess auf einigen Seiten alle Zeichen weg
    stars = berufe and blind and not any("☎" in sign(e["text"]) for e in es)  # Gemini schrieb für jedes Zeichen einen Stern
    for i, e in enumerate(es):
        own = sign(e["text"])
        z = sign(qwen[pair[i]]) if i in pair else own
        if berufe or blind:
            own = own.replace("*", "☎") if stars else own.replace("*", "") if "☎" not in own else own
            z = "".join(c for c in "☎*" if c in z + own)
        stats["mit qwen-Partner" if i in pair else "ohne Partner"] += 1
        stats["Zeichen geändert"] += z != own
        if not berufe:
            z = z.replace("*", "")                        # im Einwohnerteil gibt es nur das Telefonzeichen
        e["text"] = z + LEAD.sub("", e["text"], count=1)
        e["phone"] = "1" if "☎" in z else ""
        e["dash_prefix"] = bool(re.match(r"[☎*]*\s*[—–-]", e["text"]))
        head = e["heading"] or head
        e["heading"] = head if berufe else ""
        e["building_no"] = e["building_no"].rstrip(".")
        e["type"] = "entry"
    return es, head


def qwen_lines(d: Path, y: str) -> dict[int, list[str]]:
    q = defaultdict(list)
    with (d / f"{y}.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            q[int(r["page"])].append(r["text"])
    return q


def raw_page(d: Path, y: str, p: int, es: list[dict], fin: str = "STOP") -> None:
    stem = d / f"zurich{y}_p{p:03d}"
    stem.with_suffix(".json").write_text(json.dumps({"seconds": "", "finish_reason": fin, "ended": fin == "STOP"}))
    stem.with_suffix(".jsonl").write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in es), encoding="utf-8")


def fill(y: str, gaps: list[int], a: argparse.Namespace, section_of) -> None:
    """Fehlende Seiten eines qwen-Bandes. collect.py läuft über den ganzen Band, weil es Strassen und Vornamen im Band zählt; behalten werden nur
    die neuen Seiten. Die Rubrik am Seitenanfang ist die letzte der Vorseite."""
    q, stats, pages = qwen_lines(a.qwen, y), Counter(), defaultdict(list)
    with (ROOT / "data" / "qwen" / y / "entries.csv").open(encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            pages[int(r["page"])].append({**r, "type": "entry", "dash_prefix": r["dash_prefix"] == "1"})
    for p in gaps:
        if p in pages:
            raise SystemExit(f"{y} S. {p} steht schon in data/qwen")
    with tempfile.TemporaryDirectory() as t:
        for p in sorted(gaps):  # der Reihe nach: 1917 fehlen S. 428 bis 430
            f = a.gemini / f"{y}_{p}.json"
            d = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}
            if d.get("fin") != "STOP":
                print(y, p, "ohne saubere Lesung")
                continue
            berufe = section_of(y, p) == "berufe"
            head = pages[p - 1][-1]["heading"] if pages.get(p - 1) and berufe and section_of(y, p - 1) == "berufe" else ""
            pages[p], _ = page(d["text"], q[p], head, berufe, stats)
            stats["Seiten"] += 1
        for p, es in pages.items():
            raw_page(Path(t), y, p, es)
        out = Path(t) / "out" / "entries.csv"
        subprocess.run([sys.executable, str(a.collect), t, "--volume", f"zurich{y}", "--out", str(out)], check=True, stdout=subprocess.DEVNULL)
        with out.open(encoding="utf-8") as fh:
            rd = csv.DictReader(fh)
            rows = [r for r in rd if int(r["page"]) in gaps]
        dst = ROOT / "data" / "gemini" / "luecken" / f"{y}.csv"
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, rd.fieldnames)
            w.writeheader()
            w.writerows(rows)
    print(y, len(rows), "Einträge", dict(stats))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("years", nargs="+")
    for x in ("gemini", "qwen", "collect"):
        ap.add_argument(f"--{x}", type=Path, required=True)
    a = ap.parse_args()
    sys.path.insert(0, str(ROOT / "scripts"))
    from convert import section_of
    if "luecken" in a.years:
        with Path(__file__).with_name("luecken.csv").open(encoding="utf-8") as fh:
            gaps = defaultdict(list)
            for r in csv.DictReader(fh):
                gaps[r["volume"]].append(int(r["page"]))
        for y, pages in sorted(gaps.items()):
            fill(y, pages, a, section_of)
        a.years.remove("luecken")
    for y in a.years:
        q = qwen_lines(a.qwen, y)
        head, stats = "", Counter()
        with tempfile.TemporaryDirectory() as t:
            for f in sorted(a.gemini.glob(f"{y}_*.json"), key=lambda f: int(f.stem.split("_")[1])):
                p, d = int(f.stem.split("_")[1]), json.loads(f.read_text(encoding="utf-8"))
                es, head = page(d["text"], q[p], head, section_of(y, p) == "berufe", stats)
                stats["Seiten"] += 1
                raw_page(Path(t), y, p, es, d["fin"])
            out = ROOT / "data" / "gemini" / y
            subprocess.run([sys.executable, str(a.collect), t, "--volume", f"zurich{y}", "--out", str(out / "entries.csv")], check=True)
        print(y, dict(stats))


if __name__ == "__main__":
    main()
