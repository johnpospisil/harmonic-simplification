"""Roman-numeral analysis: chords relative to the song's key, with a diatonic category.

Numerals are named from the tonic using major-scale degrees with accidentals, in both modes, so
minor keys read i, ii°, bIII, iv, v/V, bVI, bVII (theorist convention). Case shows chord quality
(upper = major/aug/sus/power, lower = minor/dim).

Category, first match wins:
1. ``diatonic``: triad tones fit the key's scale (sevenths ignored, so blues I7/IV7 count).
   Minor keys accept natural or harmonic minor, so V and vii° are diatonic.
2. ``secondary``: a non-diatonic major or dominant-7th chord whose root falls a fifth to the
   next chord, when that next chord is diatonic and not the tonic (e.g. A7 → Dm in C = V7/ii).
3. ``borrowed``: chord tones fit the parallel mode (major key ← natural minor; minor key ← major).
4. ``chromatic``: anything else.

Usage: ``uv run python -m hs.build.roman`` (writes per-song numeral sequences + 100-song sample)
"""

from __future__ import annotations

import json
import random
import re
from functools import cache
from pathlib import Path

import pandas as pd

from hs.build.parse_chords import Chord, parse_chordonomicon, parse_harte

DEGREE = ["I", "bII", "II", "bIII", "III", "IV", "#IV", "V", "bVI", "VI", "bVII", "VII"]
MAJOR = frozenset({0, 2, 4, 5, 7, 9, 11})
NAT_MINOR = frozenset({0, 2, 3, 5, 7, 8, 10})
HARM_MINOR = frozenset({0, 2, 3, 5, 7, 8, 11})
CAT_CODE = {"diatonic": "d", "secondary": "s", "borrowed": "b", "chromatic": "c"}
DATA = Path("data/interim")

SUFFIX = {
    "maj": "", "min": "", "dim": "°", "aug": "+", "sus4": "sus4", "sus2": "sus2", "power": "5",
    "7": "7", "maj7": "maj7", "min7": "7", "minmaj7": "maj7", "hdim7": "ø7", "dim7": "°7",
    "dimmaj7": "°maj7", "aug7": "+7", "augmaj7": "+maj7", "7sus4": "7sus4", "7sus2": "7sus2",
    "maj7sus4": "maj7sus4", "maj7sus2": "maj7sus2",
}  # fmt: skip


def _core_intervals(c: Chord, tonic: int) -> frozenset[int]:
    """Triad tones relative to the tonic. Sevenths, extensions and bass are ignored, so blues
    I7/IV7 count as diatonic (decision 2026-11-22); sevenths are measured separately."""
    third = {"maj": 4, "aug": 4, "min": 3, "dim": 3, "sus4": 5, "sus2": 2}.get(c.triad)
    fifth = {"dim": 6, "aug": 8}.get(c.triad, 7)
    ivs = {0, fifth} | ({third} if third is not None else set())
    return frozenset((c.root - tonic + i) % 12 for i in ivs)


def numeral(c: Chord, tonic: int) -> str:
    """Roman numeral with quality suffix, e.g. 'bVII', 'vi', 'V7', 'viiø7', 'IVsus4'."""
    deg = DEGREE[(c.root - tonic) % 12]
    if c.triad in ("min", "dim"):
        deg = deg.lower()
    return deg + SUFFIX[c.simple]


def is_diatonic(c: Chord, tonic: int, mode: str) -> bool:
    tones = _core_intervals(c, tonic)
    if mode == "major":
        return tones <= MAJOR
    return tones <= NAT_MINOR or tones <= HARM_MINOR


def _is_borrowed(c: Chord, tonic: int, mode: str) -> bool:
    tones = _core_intervals(c, tonic)
    return tones <= (NAT_MINOR if mode == "major" else MAJOR)


@cache
def _base(c: Chord, tonic: int, mode: str) -> tuple[str, bool, bool]:
    return numeral(c, tonic), is_diatonic(c, tonic, mode), _is_borrowed(c, tonic, mode)


def analyse(chords: list[Chord], tonic: int, mode: str) -> list[tuple[str, str]]:
    """[(numeral, category)] for a chord sequence in one key."""
    base = [_base(c, tonic, mode) for c in chords]
    out = []
    for i, (c, (rn, diat, borrowed)) in enumerate(zip(chords, base, strict=True)):
        if diat:
            out.append((rn, "diatonic"))
            continue
        nxt = chords[i + 1] if i + 1 < len(chords) else None
        is_dominant_type = c.triad == "maj" and c.seventh in (None, "b7")
        if is_dominant_type and nxt is not None and (c.root + 5) % 12 == nxt.root:
            if base[i + 1][1] and nxt.root != tonic:
                v = "V7" if c.seventh == "b7" else "V"
                target = DEGREE[(nxt.root - tonic) % 12]
                if nxt.triad in ("min", "dim"):
                    target = target.lower()
                out.append((f"{v}/{target}", "secondary"))
                continue
        out.append((rn, "borrowed" if borrowed else "chromatic"))
    return out


# ---------------------------------------------------------------- corpus processing


def song_roman(chords_str: str, tonic: int, mode: str) -> tuple[str, str]:
    """Chordonomicon chord string -> (numeral string with <section> tags kept, category codes).

    Section tags are kept as tokens so later steps can filter verse/chorus.
    Category codes are one letter per chord (d/s/b/c), sections omitted.
    """
    toks, chords, pos = [], [], []
    for t in chords_str.split():
        if t[0] == "<":
            toks.append("<" + re.sub(r"_?\d*>$", "", t[1:]) + ">")
            continue
        c = parse_chordonomicon(t)
        if c is not None:
            pos.append(len(toks))
            toks.append("")
            chords.append(c)
    res = analyse(chords, tonic, mode)
    for p, (rn, _) in zip(pos, res, strict=True):
        toks[p] = rn
    return " ".join(toks), "".join(CAT_CODE[cat] for _, cat in res)


def build_chordonomicon() -> pd.DataFrame:
    songs = pd.read_parquet(DATA / "chordonomicon.parquet", columns=["id", "chords"])
    keys = pd.read_parquet(
        DATA / "chordonomicon_keys.parquet", columns=["id", "est_tonic", "est_mode"]
    )
    df = songs.merge(keys, on="id")
    rn, cats = [], []
    for s, k, m in zip(df["chords"], df["est_tonic"], df["est_mode"], strict=True):
        a, b = song_roman(s, int(k), m)
        rn.append(a)
        cats.append(b)
    out = pd.DataFrame({"id": df["id"], "roman": rn, "categories": cats})
    out.to_parquet(DATA / "chordonomicon_roman.parquet", index=False)
    return df.assign(roman=rn, categories=cats)


def build_mcgill() -> pd.DataFrame:
    """McGill numerals from the annotated local tonic and inferred mode (ambiguous → major)."""
    from hs.build.key_estimate import NOTE_PC, mcgill_truth

    truth, _, _ = mcgill_truth()
    ch = pd.read_parquet(DATA / "mcgill_chords.parquet")
    ch = ch[ch["id"].isin(truth["id"]) & ~ch["chord"].isin(["N", "X", "&pause"])]
    mode = dict(zip(truth["id"], truth["mode"].replace("ambiguous", "major"), strict=True))
    rows = []
    for sid, g in ch.groupby("id"):
        chords = [parse_harte(x) for x in g["chord"]]
        tonics = [NOTE_PC[t] for t in g["tonic"]]
        res = []
        # analyse each stretch in its local tonic, so modulations are handled
        start = 0
        for i in range(1, len(chords) + 1):
            if i == len(chords) or tonics[i] != tonics[start]:
                res.extend(analyse(chords[start:i], tonics[start], mode[sid]))
                start = i
        rows.append(
            {"id": sid, "roman": " ".join(r for r, _ in res),
             "categories": "".join(CAT_CODE[c] for _, c in res), "mode": mode[sid]}
        )  # fmt: skip
    out = pd.DataFrame(rows)
    out.to_parquet(DATA / "mcgill_roman.parquet", index=False)
    return out


def sample_table(df: pd.DataFrame, n: int = 100, seed: int = 18, width: int = 16) -> str:
    """Markdown table of n random songs: original chords vs numerals (first `width` chords)."""
    rng = random.Random(seed)
    idx = rng.sample(range(len(df)), n)
    names = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
    lines = ["| id | key | chords | numerals | categories |", "|---|---|---|---|---|"]
    for i in idx:
        r = df.iloc[i]
        ch = [t for t in r["chords"].split() if t[0] != "<"][:width]
        rn = [t for t in r["roman"].split() if t[0] != "<"][:width]
        key = names[int(r["est_tonic"])] + ("m" if r["est_mode"] == "minor" else "")
        lines.append(
            f"| {r['id']} | {key} | {' '.join(ch)} | {' '.join(rn)} | {r['categories'][:width]} |"
        )
    return "\n".join(lines)


def main() -> None:
    df = build_chordonomicon()
    mc = build_mcgill()
    (DATA / "roman_sample_100.md").write_text(sample_table(df))

    def shares(cats: pd.Series) -> dict:
        s = "".join(cats)
        return {k: round(s.count(v) / len(s), 4) for k, v in CAT_CODE.items()}

    rn_counts = pd.Series(
        [t for s in df["roman"].sample(50000, random_state=0) for t in s.split() if t[0] != "<"]
    ).value_counts()
    report = {
        "chordonomicon_category_share": shares(df["categories"]),
        "chordonomicon_top_numerals_50k_sample": (rn_counts.head(30) / rn_counts.sum())
        .round(4)
        .to_dict(),
        "mcgill_category_share": shares(mc["categories"]),
        "chordonomicon_by_mode": {m: shares(g["categories"]) for m, g in df.groupby("est_mode")},
    }
    (DATA / "roman_report.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
