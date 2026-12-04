"""korrektur_daten.py — gepackte Daten der Kontrollseite (korrektur/data/), gebraucht von 90_seite.py.

Alle Dateien sind JSON, mit gzip gepackt; Pages liefert .gz unverändert aus, der Browser entpackt mit
DecompressionStream (wie die Suche, scripts/site_search.py):

- `<Band>-<Teil>.json.gz`            die Zeilen des Bandes, Spalten wie META.tabs[Teil].cols; «other_volume» ist leer
- `<Band>-<Teil>-andere.json.gz`     dieselbe Person in anderen Bänden: je Treffer Stufe, Belege und die ID, *ohne* Text
- `<Band>-text/<n>.json.gz`          die gelesenen Zeilen der Einwohner, je SEITEN Seiten eine Datei. Die Seite holt sie erst,
                                     wenn die Maus auf einem Treffer steht.

Bis 4.12.2026 stand jeder Treffer mit dem Text des anderen Eintrags in der Zeile selbst; diese Kopien waren der grösste
Teil der Seite und wuchsen mit dem Quadrat der Bände. Der Text ist immer die gelesene Zeile im anderen Band (81_baende.py
kürzt sie auf 160 Zeichen). Wo das nicht stimmt, weil der andere Band nach 81_baende.py geändert wurde oder den Eintrag
nicht mehr hat, steht der Text aus web/baende in der Datei der Treffer selbst («x»).

Format der Treffer: {"l": [[Stufe, Belege], …], "b": {Band: [Einträge, andere Einträge, Nummer in l]}, "x": {ID: Text}}.
Die Einträge sind Nummern aus Seite und Zeile (code: Seite × 1000 + Zeile), aufsteigend nach Eintrag geordnet und als
Differenz zur Nummer davor geschrieben; so lassen sie sich gut packen. Im Browser liest das `hits()` in 90_seite.py.
"""
from __future__ import annotations

import gzip
import json
import re
from pathlib import Path
from typing import Iterable

SEITEN = 20  # Seiten des Bandes je Textdatei: rund 2500 Zeilen, gepackt unter 100 KB
TEXT_MAX = 160  # so lang ist other_text aus 81_baende.py höchstens
_ID = re.compile(r"(\d{4})-([a-z]+)-(\d{3,})-(\d{3})")


def split_id(eid: str) -> tuple[str, str, int]:
    """«1915-einwohner-033-001» → («1915», «einwohner», 33001). Andere Formen gibt es nicht; sonst ValueError."""
    m = _ID.fullmatch(eid)
    if not m or (len(m[3]) > 3 and m[3][0] == "0"):
        raise ValueError(f"entry_id nicht in der Form Band-Teil-Seite-Zeile: {eid!r}")
    return m[1], m[2], int(m[3]) * 1000 + int(m[4])


def join_id(vol: str, part: str, code: int) -> str:
    return f"{vol}-{part}-{code // 1000:03d}-{code % 1000:03d}"


def _delta(xs: list[int]) -> list[int]:
    return [x - y for x, y in zip(xs, [0] + xs)]


def _undelta(xs: list[int]) -> list[int]:
    out, n = [], 0
    for x in xs:
        n += x
        out.append(n)
    return out


def pack_hits(rows: Iterable[tuple[str, str, str, str, str, str]], text_of) -> dict[str, dict]:
    """Zeilen (entry_id, Stufe, anderer Band, andere ID, Text, Belege) → «Band-Teil» → Treffer im Format oben.

    text_of(andere ID) ist die gelesene Zeile im anderen Band oder None."""
    parts: dict[str, dict] = {}
    for eid, tier, ov, oid, text, ev in rows:
        vol, part, a = split_id(eid)
        v2, p2, b = split_id(oid)
        if (v2, p2) != (ov, "einwohner"):  # 81_baende.py sucht nur in den Einwohnern des anderen Bandes
            raise ValueError(f"{eid}: Treffer {oid} liegt nicht in den Einwohnern von {ov}")
        d = parts.setdefault(f"{vol}-{part}", {"l": {}, "b": {}, "x": {}})
        d["b"].setdefault(ov, []).append((a, b, d["l"].setdefault((tier, ev), len(d["l"]))))
        now = text_of(oid)
        if now is None or now[:TEXT_MAX] != text:
            d["x"][oid] = text
    for d in parts.values():
        d["l"] = [list(k) for k in d["l"]]
        for ov, hs in d["b"].items():
            hs.sort(key=lambda h: h[0])  # stabil: mehrere Treffer eines Eintrags bleiben in der Folge der Quelle
            d["b"][ov] = [_delta([h[0] for h in hs]), _delta([h[1] for h in hs]), [h[2] for h in hs]]
    return parts


def unpack_hits(key: str, d: dict) -> Iterable[tuple[str, str, str, str, str]]:
    """Umkehrung von pack_hits ohne Text: (entry_id, Stufe, anderer Band, andere ID, Belege)."""
    vol, part = key.split("-")
    for ov, (src, tgt, leg) in d["b"].items():
        for a, b, n in zip(_undelta(src), _undelta(tgt), leg):
            yield join_id(vol, part, a), d["l"][n][0], ov, join_id(ov, "einwohner", b), d["l"][n][1]


def text_files(rows: Iterable[tuple[str, str]]) -> dict[int, dict[int, str]]:
    """(entry_id, Text) eines Bandes → Nummer der Textdatei → {code: Text}."""
    out: dict[int, dict[int, str]] = {}
    for eid, text in rows:
        code = split_id(eid)[2]
        out.setdefault(code // 1000 // SEITEN, {})[code] = text
    return out


def write_gz(path: Path, obj) -> int:
    """JSON gepackt schreiben; mtime=0, damit gleiche Daten gleiche Bytes geben. → Grösse in Bytes."""
    path.parent.mkdir(parents=True, exist_ok=True)
    data = gzip.compress(json.dumps(obj, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 9, mtime=0)
    path.write_bytes(data)
    return len(data)
