"""Chord parsing for Chordonomicon tokens and Harte (McGill) labels into one representation.

Both grammars are converted to a set of intervals above the root, then classified the same way:

- ``triad``: maj, min, dim, aug, sus2, sus4, power (no third: ``5``/``no3d``/``1``)
- ``seventh``: None, ``b7`` (minor 7th), ``7`` (major 7th), ``bb7`` (diminished 7th)
- ``ext``: remaining colour tones, named ``b9 9 #9 11 #11 b13 13`` (or ``add9``/``add11``/``6``
  when there is no seventh)
- ``bass``: absolute pitch class of a slash bass, or None when it is the root

``Chord.simple`` (triad + seventh type, e.g. ``min7``) feeds predictability/loop measures.
``Chord.full`` keeps extensions and bass for vocabulary and extended-chord measures.

Usage (corpus report): ``uv run python -m hs.build.parse_chords``
"""

from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from functools import cache
from pathlib import Path

PC_NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
LETTER_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}

# ---------------------------------------------------------------- classification


SIMPLE = {
    ("maj", None): "maj", ("maj", "b7"): "7", ("maj", "7"): "maj7",
    ("min", None): "min", ("min", "b7"): "min7", ("min", "7"): "minmaj7",
    ("dim", None): "dim", ("dim", "b7"): "hdim7", ("dim", "bb7"): "dim7", ("dim", "7"): "dimmaj7",
    ("aug", None): "aug", ("aug", "b7"): "aug7", ("aug", "7"): "augmaj7",
    ("sus4", None): "sus4", ("sus4", "b7"): "7sus4", ("sus4", "7"): "maj7sus4",
    ("sus2", None): "sus2", ("sus2", "b7"): "7sus2", ("sus2", "7"): "maj7sus2",
    ("power", None): "power", ("power", "b7"): "7", ("power", "7"): "maj7",
}  # fmt: skip

EXT_WITH_7 = {1: "b9", 2: "9", 3: "#9", 5: "11", 6: "#11", 8: "b13", 9: "13"}
EXT_NO_7 = {1: "b9", 2: "add9", 3: "#9", 5: "add11", 6: "#11", 8: "b13", 9: "6"}
BASS_NAMES = {1: "b2", 2: "2", 3: "b3", 4: "3", 5: "4", 6: "b5", 7: "5", 8: "#5", 9: "6",
              10: "b7", 11: "7"}  # fmt: skip


@dataclass(frozen=True)
class Chord:
    root: int
    triad: str
    seventh: str | None
    ext: tuple[str, ...]
    bass: int | None
    intervals: frozenset[int]

    @property
    def simple(self) -> str:
        return SIMPLE[(self.triad, self.seventh)]

    @property
    def label_simple(self) -> str:
        return f"{PC_NAMES[self.root]}:{self.simple}"

    @property
    def label_full(self) -> str:
        s = self.label_simple
        if self.ext:
            s += "(" + ",".join(self.ext) + ")"
        if self.bass is not None:
            s += "/" + BASS_NAMES[(self.bass - self.root) % 12]
        return s

    @property
    def pcs(self) -> frozenset[int]:
        """Absolute pitch classes sounding (chord tones + bass)."""
        s = {(self.root + i) % 12 for i in self.intervals}
        if self.bass is not None:
            s.add(self.bass)
        return frozenset(s)

    @property
    def is_extended(self) -> bool:
        """Has a seventh or any colour tone beyond the triad."""
        return self.seventh is not None or bool(self.ext)


_EXT_ORDER = ["6", "add9", "add11", "b9", "9", "#9", "11", "#11", "b13", "13"]


def classify(root: int, ivs: set[int], bass: int | None = None, dim7: bool = False) -> Chord:
    """Classify an interval set (semitones above root, 0 included) into a Chord."""
    ivs = {i % 12 for i in ivs} | {0}
    rest = set(ivs) - {0}
    if 4 in ivs and 8 in ivs and 7 not in ivs:
        triad, used = "aug", {4, 8}
    elif 3 in ivs and 6 in ivs and 7 not in ivs:
        triad, used = "dim", {3, 6}
    elif 4 in ivs:
        triad, used = "maj", {4} | ({7} & ivs)
    elif 3 in ivs:
        triad, used = "min", {3} | ({7} & ivs)
    elif 5 in ivs and (7 in ivs or not rest - {5, 10, 11}):
        triad, used = "sus4", {5} | ({7} & ivs)
    elif 2 in ivs and (7 in ivs or not rest - {2, 10, 11}):
        triad, used = "sus2", {2} | ({7} & ivs)
    else:
        triad, used = "power", {7} & ivs
    rest -= used

    seventh = None
    if triad == "dim" and dim7 and 9 in rest:
        seventh = "bb7"
        rest.discard(9)
    elif 10 in rest:
        seventh = "b7"
        rest.discard(10)
    elif 11 in rest:
        seventh = "7"
        rest.discard(11)

    names = EXT_WITH_7 if seventh else EXT_NO_7
    if triad == "dim":
        names = {**names, 9: "13" if seventh else "6"}
    ext = []
    for i in sorted(rest):
        if i in names:
            ext.append(names[i])
        elif i == 4 and triad == "min":  # both thirds (rare #9 spelling)
            ext.append("#9")
        elif i == 7:  # fifth over dim/aug (e.g. b5 + 5)
            ext.append("5")
    ext = tuple(sorted(set(ext), key=lambda e: _EXT_ORDER.index(e) if e in _EXT_ORDER else 99))
    if bass is not None and bass % 12 == root:
        bass = None
    return Chord(root, triad, seventh, ext, None if bass is None else bass % 12, frozenset(ivs))


# ---------------------------------------------------------------- Chordonomicon grammar

# Suffix -> (intervals above root, dim7 hint). Covers all 58 suffixes in chordonomicon_v2.
CN_SUFFIX: dict[str, tuple[set[int], bool]] = {
    "": ({0, 4, 7}, False),
    "min": ({0, 3, 7}, False),
    "7": ({0, 4, 7, 10}, False),
    "min7": ({0, 3, 7, 10}, False),
    "no3d": ({0, 7}, False),
    "maj7": ({0, 4, 7, 11}, False),
    "add9": ({0, 4, 7, 2}, False),
    "sus4": ({0, 5, 7}, False),
    "sus2": ({0, 2, 7}, False),
    "add13": ({0, 4, 7, 9}, False),  # Chordonomicon writes sixth chords as add13
    "9": ({0, 4, 7, 10, 2}, False),
    "7sus4": ({0, 5, 7, 10}, False),
    "dim": ({0, 3, 6}, False),
    "add11": ({0, 4, 7, 5}, False),
    "min9": ({0, 3, 7, 10, 2}, False),
    "minadd13": ({0, 3, 7, 9}, False),
    "dim7": ({0, 3, 6, 9}, True),
    "maj9": ({0, 4, 7, 11, 2}, False),
    "aug": ({0, 4, 8}, False),
    "13": ({0, 4, 7, 10, 2, 9}, False),
    "min11": ({0, 3, 7, 10, 2, 5}, False),
    "11": ({0, 4, 7, 10, 2, 5}, False),
    "7sus2": ({0, 2, 7, 10}, False),
    "minadd9": ({0, 3, 7, 2}, False),
    "minmaj7": ({0, 3, 7, 11}, False),
    "7b9": ({0, 4, 7, 10, 1}, False),
    "maj7sus2": ({0, 2, 7, 11}, False),
    "augmaj7": ({0, 4, 8, 11}, False),
    "majs9": ({0, 4, 7, 11, 3}, False),  # maj7(#9)
    "minadd11": ({0, 3, 7, 5}, False),
    "maj13": ({0, 4, 7, 11, 2, 9}, False),
    "maj911s": ({0, 4, 7, 11, 2, 6}, False),  # maj9(#11)
    "min13": ({0, 3, 7, 10, 2, 9}, False),
    "13b": ({0, 4, 7, 10, 8}, False),  # 7(b13)
    "maj7sus4": ({0, 5, 7, 11}, False),
    "maj11": ({0, 4, 7, 11, 2, 5}, False),
    "augmaj9": ({0, 4, 8, 11, 2}, False),
    "majs911s": ({0, 4, 7, 11, 3, 6}, False),  # maj7(#9,#11)
    "dimb7": ({0, 3, 6, 10}, False),  # half-diminished
    "dim9": ({0, 3, 6, 9, 2}, True),
    "13b9": ({0, 4, 7, 10, 1, 9}, False),
    "minmaj9": ({0, 3, 7, 11, 2}, False),
    "11s": ({0, 4, 7, 10, 6}, False),  # 7(#11)
    "minb9": ({0, 3, 7, 10, 1}, False),
    "maj1311s": ({0, 4, 7, 11, 2, 9, 6}, False),
    "11b9": ({0, 4, 7, 10, 1, 5}, False),
    "dimadd13": ({0, 3, 6, 9}, False),  # dim(6): kept distinct from dim7 as written
    "dim13b9": ({0, 3, 6, 9, 1}, True),
    "dimb9": ({0, 3, 6, 1}, False),
    "minmaj11": ({0, 3, 7, 11, 2, 5}, False),
    "minmaj13": ({0, 3, 7, 11, 2, 9}, False),
    "min1113b": ({0, 3, 7, 10, 2, 5, 8}, False),
    "dimadd11": ({0, 3, 6, 5}, False),
    "dim11b9": ({0, 3, 6, 10, 1, 5}, False),
    "augmaj11": ({0, 4, 8, 11, 2, 5}, False),
    "dim11": ({0, 3, 6, 10, 2, 5}, False),
}

# Root: letter + optional 's' (sharp) or 'b' (flat). 's' is NOT a sharp when it starts 'sus'.
CN_RE = re.compile(r"^([A-G])(s(?!us)|b)?(.*?)(?:/([A-G])(s|b)?)?/?$")


def _pc(letter: str, acc: str | None) -> int:
    return (LETTER_PC[letter] + {"s": 1, "#": 1, "b": -1}.get(acc or "", 0)) % 12


@cache
def parse_chordonomicon(token: str) -> Chord | None:
    """Parse one Chordonomicon chord token (e.g. 'Fsmin7', 'Csus4', 'A/Cs'). None if unknown."""
    m = CN_RE.match(token)
    if not m:
        return None
    letter, acc, suffix, bl, bacc = m.groups()
    if suffix not in CN_SUFFIX:
        return None
    ivs, dim7 = CN_SUFFIX[suffix]
    root = _pc(letter, acc)
    bass = _pc(bl, bacc) if bl else None
    return classify(root, set(ivs), bass, dim7)


# ---------------------------------------------------------------- Harte grammar

HARTE_SHORTHAND: dict[str, tuple[set[int], bool]] = {
    "maj": ({0, 4, 7}, False), "min": ({0, 3, 7}, False), "dim": ({0, 3, 6}, False),
    "aug": ({0, 4, 8}, False), "maj7": ({0, 4, 7, 11}, False), "min7": ({0, 3, 7, 10}, False),
    "7": ({0, 4, 7, 10}, False), "dim7": ({0, 3, 6, 9}, True), "hdim7": ({0, 3, 6, 10}, False),
    "minmaj7": ({0, 3, 7, 11}, False), "maj6": ({0, 4, 7, 9}, False),
    "min6": ({0, 3, 7, 9}, False), "9": ({0, 4, 7, 10, 2}, False),
    "maj9": ({0, 4, 7, 11, 2}, False), "min9": ({0, 3, 7, 10, 2}, False),
    "sus4": ({0, 5, 7}, False), "sus2": ({0, 2, 7}, False), "1": ({0}, False),
    "5": ({0, 7}, False), "11": ({0, 4, 7, 10, 2, 5}, False),
    "min11": ({0, 3, 7, 10, 2, 5}, False), "13": ({0, 4, 7, 10, 2, 9}, False),
    "maj13": ({0, 4, 7, 11, 2, 9}, False), "min13": ({0, 3, 7, 10, 2, 9}, False),
}  # fmt: skip

DEGREE_ST = {1: 0, 2: 2, 3: 4, 4: 5, 5: 7, 6: 9, 7: 11, 9: 2, 10: 4, 11: 5, 12: 7, 13: 9}
HARTE_RE = re.compile(r"^([A-G])([#b]*):?([^(/]*)(?:\(([^)]*)\))?(?:/(.+))?$")


def _degree(s: str) -> int | None:
    m = re.fullmatch(r"([#b]*)(\d+)", s.strip())
    if not m or int(m.group(2)) not in DEGREE_ST:
        return None
    acc = m.group(1)
    return (DEGREE_ST[int(m.group(2))] + acc.count("#") - acc.count("b")) % 12


@cache
def parse_harte(label: str) -> Chord | None:
    """Parse a Harte label (e.g. 'Ab:maj', 'C:7/5', 'G:sus4(b7,9)', 'F:min/b3'). None for N/X."""
    m = HARTE_RE.match(label.strip())
    if not m:
        return None
    letter, accs, short, extlist, bass_s = m.groups()
    root = (LETTER_PC[letter] + accs.count("#") - accs.count("b")) % 12
    short = short or ("maj" if not extlist else "")
    if short and short not in HARTE_SHORTHAND:
        return None
    ivs, dim7 = (
        (set(HARTE_SHORTHAND[short][0]), HARTE_SHORTHAND[short][1]) if short else ({0}, False)
    )
    for item in (extlist or "").split(","):
        item = item.strip()
        if not item:
            continue
        omit = item.startswith("*")
        d = _degree(item.lstrip("*"))
        if d is None:
            return None
        (ivs.discard if omit else ivs.add)(d)
    bass = None
    if bass_s:
        d = _degree(bass_s)
        if d is None:
            return None
        bass = (root + d) % 12
    return classify(root, ivs, bass, dim7)


# ---------------------------------------------------------------- song-level helpers


def parse_song(chords: str) -> tuple[list[tuple[str | None, Chord]], int]:
    """Parse a Chordonomicon chord string -> ([(section, Chord)], n_unparsed)."""
    out, bad, section = [], 0, None
    for tok in chords.split():
        if tok.startswith("<"):
            section = re.sub(r"_?\d*>$", "", tok[1:])
            continue
        c = parse_chordonomicon(tok)
        if c is None:
            bad += 1
        else:
            out.append((section, c))
    return out, bad


def corpus_report(path: Path = Path("data/interim/chordonomicon.parquet")) -> dict:
    import pandas as pd

    tokens: Counter[str] = Counter()
    for s in pd.read_parquet(path, columns=["chords"])["chords"]:
        tokens.update(t for t in s.split() if not t.startswith("<"))
    total = sum(tokens.values())
    parsed = {t: parse_chordonomicon(t) for t in tokens}
    bad = {t: n for t, n in tokens.items() if parsed[t] is None}
    simple, triad, full = Counter(), Counter(), Counter()
    for t, n in tokens.items():
        c = parsed[t]
        if c is not None:
            simple[c.simple] += n
            triad[c.triad] += n
            full[c.label_full] += n
    return {
        "tokens": total,
        "distinct_tokens": len(tokens),
        "unparsed_tokens": sum(bad.values()),
        "unparsed_rate": round(sum(bad.values()) / total, 6),
        "unparsed_top": dict(Counter(bad).most_common(15)),
        "triad_share": {k: round(v / total, 4) for k, v in triad.most_common()},
        "simple_share": {k: round(v / total, 5) for k, v in simple.most_common()},
        "distinct_full_labels": len(full),
        "distinct_simple_labels_with_root": len(
            {parsed[t].label_simple for t in tokens if parsed[t]}
        ),
        "extended_share": round(
            sum(n for t, n in tokens.items() if parsed[t] and parsed[t].is_extended) / total, 4
        ),
    }


def mcgill_report(path: Path = Path("data/interim/mcgill_chords.parquet")) -> dict:
    import pandas as pd

    labels = pd.read_parquet(path, columns=["chord"])["chord"]
    labels = labels[~labels.isin(["N", "X", "&pause"])]
    counts = labels.value_counts()
    bad = {lab: int(n) for lab, n in counts.items() if parse_harte(lab) is None}
    return {
        "events": int(counts.sum()),
        "distinct_labels": len(counts),
        "unparsed_events": sum(bad.values()),
        "unparsed_rate": round(sum(bad.values()) / int(counts.sum()), 6),
        "unparsed_top": dict(Counter(bad).most_common(15)),
    }


def main() -> None:
    rep = {"chordonomicon": corpus_report(), "mcgill": mcgill_report()}
    out = Path("data/interim/parse_report.json")
    out.write_text(json.dumps(rep, indent=2))
    print(json.dumps(rep, indent=2))


if __name__ == "__main__":
    main()
