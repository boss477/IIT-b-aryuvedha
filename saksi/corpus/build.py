"""Parse GRETIL plain-text transformations into one JSON record per śloka.

Verse IDs follow the proposal's Text.Sthāna.Adhyāya.Śloka scheme, e.g. AH.Ni.10.3.
Only the mūla text is kept; commentary (Āyurvedadīpikā) and variant-reading lines
are dropped. Output: data/corpus/verses.jsonl
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "corpus" / "raw"
OUT = ROOT / "data" / "corpus" / "verses.jsonl"

GRETIL = "https://gretil.sub.uni-goettingen.de/gretil/corpustei/transformations/plaintext/"
LICENCE = "CC BY-NC-SA 4.0 (GRETIL). Not bundled; fetched at build time."

STHANA = {
    "sūtrasthāna": "Su", "śārīrasthāna": "Sa", "nidānasthāna": "Ni",
    "cikitsāsthāna": "Ci", "kalpasthāna": "Ka", "uttarasthāna": "Ut",
    "vimānasthāna": "Vi", "indriyasthāna": "In", "siddhisthāna": "Si",
}


def _clean(s: str) -> str:
    s = re.sub(r"\s+", " ", s).strip(" /|")
    return s.strip()


def strip_commentary(text: str) -> str:
    """Remove '[{āyurvedadīpikā} ... ]' blocks (bracket-balanced, may span lines)."""
    out, depth, i = [], 0, 0
    while i < len(text):
        if text.startswith("[{", i):
            depth += 1
            i += 2
            continue
        c = text[i]
        if depth:
            if c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
        else:
            out.append(c)
        i += 1
    return "".join(out)


def body(path: Path) -> str:
    t = path.read_text(encoding="utf-8", errors="replace")
    return t.split("# Text", 1)[1]


def parse_ah(path: Path):
    """Aṣṭāṅgahṛdaya: each chapter opens with a line naming its sthāna."""
    counts: dict[str, int] = {}
    sth, ch, buf, seen = None, 0, [], set()
    for line in body(path).splitlines():
        raw = line.rstrip()
        name = raw.strip()
        key = next((k for k in STHANA if name.endswith(k[1:]) and len(name) <= len(k) + 2), None)
        if key and len(name.split()) == 1:
            sth = STHANA[key]
            counts[sth] = counts.get(sth, 0) + 1
            ch, buf = counts[sth], []
            continue
        if not sth or not name:
            continue
        if re.match(r"^\s+\d+\.\d+", line):  # variant-reading apparatus
            continue
        m = re.search(r"\|\|\s*(\d+)[^|]*\|\|\s*$", name)
        buf.append(re.sub(r"\|\|\s*\d+[^|]*\|\|\s*$", "", name))
        if m:
            vid = f"AH.{sth}.{ch}.{m.group(1)}"
            n = 2
            while vid in seen:
                vid = f"AH.{sth}.{ch}.{m.group(1)}_{n}"
                n += 1
            seen.add(vid)
            yield dict(id=vid, text="Aṣṭāṅgahṛdaya", sthana=sth, adhyaya=ch,
                       sloka=m.group(1), iast=_clean(" ".join(buf)).replace("|", "/"),
                       source=GRETIL + path.name)
            buf = []


def parse_caraka(path: Path):
    txt = strip_commentary(body(path))
    sth = None
    # sthāna name comes from header lines "carakasaṃhitā, <sthāna>, <n> ..."
    pos = 0
    for m in re.finditer(r"carakasaṃhitā,\s*(\S+sthāna)|//\s*car_(\d+),([\d.]+)", txt):
        if m.group(1):
            sth = STHANA.get(m.group(1), m.group(1)[:2].title())
            pos = m.end()
            # skip the rest of the header line
            nl = txt.find("\n", pos)
            hdr = txt[pos:nl]
            pos = nl if not re.search(r"//\s*car_", hdr) else pos + len(re.match(r"[^a-zāīū]*(\[[^\]]*\])?[\s,\d]*(\[[^\]]*\])?", hdr).group(0))
            continue
        verse = _clean(txt[pos:m.start()])
        pos = m.end()
        parts = m.group(3).split(".")
        if not verse or not sth:
            continue
        yield dict(id=f"CS.{sth}." + ".".join(parts), text="Carakasaṃhitā", sthana=sth,
                   adhyaya=int(parts[0]), sloka=".".join(parts[1:]), iast=verse,
                   source=GRETIL + path.name)


def parse_bp(path: Path):
    varga = None
    buf = []
    for line in body(path).splitlines():
        name = line.strip()
        m = re.match(r"bhāvaprakāśa,\s*\S+,\s*(\S+)", name)
        if m:
            varga, buf = m.group(1), []
            continue
        if not varga or not name:
            continue
        v = re.search(r"//\s*(\d+)\s*$", name)
        buf.append(re.sub(r"//\s*\d+\s*$", "", name))
        if v:
            short = varga.replace("varga", "")[:6]
            yield dict(id=f"BP.{short}.{v.group(1)}", text="Bhāvaprakāśa", sthana="Pu",
                       adhyaya=varga, sloka=v.group(1), iast=_clean(" ".join(buf)),
                       source=GRETIL + path.name)
            buf = []


def main() -> None:
    from indic_transliteration import sanscript
    from indic_transliteration.sanscript import transliterate

    files = {
        "sa_vAgbhaTa-aSTAGgahRdayasUtra.txt": parse_ah,
        "sa_agniveza-carakasaMhitA-parts-comm.txt": parse_caraka,
        "sa_bhAvamizra-bhAvaprakAza.txt": parse_bp,
    }
    n = 0
    with OUT.open("w", encoding="utf-8") as fh:
        for fname, fn in files.items():
            p = RAW / fname
            if not p.exists():
                sys.exit(f"missing {p}; run scripts/fetch_corpus.sh")
            for rec in fn(p):
                if len(rec["iast"]) < 8:
                    continue
                rec["devanagari"] = transliterate(rec["iast"], sanscript.IAST, sanscript.DEVANAGARI)
                rec["licence"] = LICENCE
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                n += 1
    print(f"wrote {n} verses -> {OUT}")


if __name__ == "__main__":
    main()
