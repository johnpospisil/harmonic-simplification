# ruff: noqa: E501  (markdown text for the packet)
"""P22: build the music-theorist review packet (``review/theorist_packet.md``).

The packet contains chord material: Roman-numeral openings of 20 songs, and McGill expert keys.
It is meant to be shared privately with a reviewer, so ``review/`` is gitignored and only this
generator is committed.

Contents:
1. Definitions of every measure, with the decisions a theorist might dispute
2. 20 charted songs (two per decade, 1955–2022, fixed seed): opening numerals, main loop,
   estimated key and measures with era percentiles
3. Key-estimation errors on McGill songs, by error type
4. Specific questions for the reviewer

Usage: ``uv run python -m hs.review_packet``
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from hs.build.app_data import era_percentiles

SONGS = Path("data/processed/songs.parquet")
ROMAN = Path("data/interim/chordonomicon_roman.parquet")
KEYS = Path("data/interim/mcgill_key_eval.parquet")
OUT = Path("review/theorist_packet.md")
NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
SHOW = 24  # opening chord changes shown per song

DEFINITIONS = """\
## 1. What we measure, and the choices you might dispute

All measures use Roman numerals in the song's **estimated key**, with consecutive repeats
collapsed: `I I V V` becomes `I V`.

| Measure | Definition | Choice to check |
|---|---|---|
| Chord surprise (`stm_w`, headline) | Mean −log2 P(chord \\| previous two chords), where P is learned **online from the same song's earlier chords** (IDyOM-style short-term model, Witten–Bell backoff to a uniform 48-chord base). Computed on up to five 32-change windows and averaged | Is "predictable from the song itself" a fair reading of harmonic simplicity? |
| Distinct chords | Distinct numerals per 32-change window | Quality detail kept: I and I7 count as different chords |
| Loop coverage | Share of chord positions covered by the song's most frequent 4-chord cycle (any rotation) | Minor-key loops are renumbered from the relative major when grouping families (i–bVI–bIII–bVII = vi–IV–I–V) |
| Out-of-key share | Share of non-diatonic chords, judged on **triad tones only**. Categories: secondary dominant (major/dominant chord resolving down a fifth to a diatonic non-tonic chord), borrowed (fits the parallel mode), chromatic | Blues I7/IV7 count as diatonic; minor = natural or harmonic minor, so V and vii° are diatonic in minor |
| 7th / extended share | Share of chords with a 7th or added tone | Power chords are their own class: in key by root, ignored for mode |
| Corpus surprisal | The same trigram idea, but trained on *other* songs (decade-balanced, cross-fitted): how conventional the moves are | |

**Key estimation.** A learned profile model, cross-validated on McGill experts: 83.4% exact
tonic and 92.9% major/minor agreement. One key per song. About 20% of songs are flagged
low-confidence and kept in the analysis.
"""

QUESTIONS = """\
## 4. Questions for you

1. **Surprise as simplicity.** Does a song that keeps returning to its own earlier progressions
   count as harmonically simpler, even if those progressions are rich? If not, what would you
   measure instead?
2. **Diatonic boundaries.** Should I7/IV7 in blues-based songs be diatonic, as here? Should
   V and vii° count as diatonic in minor?
3. **Relative-key ambiguity.** Among 2005–09 top-40 hits that loop I–V–vi–IV, our estimator
   calls 71% of them major. Listeners in Schellenberg & von Scheve (2012) heard 57.5% of all
   2005–09 top-40 hits as minor, against our 37%. Which reading should a corpus study use for
   these loops?
4. **Verse/chorus sameness.** 33% of 2020s songs use the same chord set in verse and chorus
   (16% in the 1970s). Is "contrast between sections" the right way to describe what changed?
5. **The 20 samples.** Are the numerals and keys in section 2 analysed as you would analyse
   them? Please flag any that look wrong.
6. **Anything we should not claim?**
"""


def md_table(df: pd.DataFrame) -> str:
    def cell(v) -> str:
        return f"{v:.2f}" if isinstance(v, float) else str(v)

    rows = ["| " + " | ".join(map(str, df.columns)) + " |", "|" + "---|" * df.shape[1]]
    rows += ["| " + " | ".join(cell(v) for v in r) + " |" for r in df.itertuples(index=False)]
    return "\n".join(rows)


def opening(roman: str, n: int = SHOW) -> str:
    toks = [t for t in roman.split() if t[0] != "<"]
    seq = [t for i, t in enumerate(toks) if i == 0 or t != toks[i - 1]]
    more = " …" if len(seq) > n else ""
    return " ".join(seq[:n]) + more


def sample_songs(s: pd.DataFrame, per_decade: int = 2, seed: int = 22) -> pd.DataFrame:
    h = s[s["on_hot100"].fillna(False).astype(bool) & s["year"].between(1955, 2022)]
    h = h[h["track_title"].notna()].copy()
    h["decade"] = (h["year"] // 10 * 10).astype(int)
    rng = np.random.default_rng(seed)
    picks = [g.sample(min(per_decade, len(g)), random_state=int(rng.integers(1e9)))
             for _, g in h.groupby("decade")]  # fmt: skip
    return pd.concat(picks).sort_values("year")


def key_errors(k: pd.DataFrame, n: int = 12) -> pd.DataFrame:
    e = k[k["err"] != "correct"].copy()
    e["expert"] = [f"{NAMES[t]} {m}" for t, m in zip(e["tonic_main"], e["mode"], strict=True)]
    e["estimated"] = [f"{NAMES[t]} {m}" for t, m in zip(e["est_tonic"], e["est_mode"],
                                                        strict=True)]  # fmt: skip
    return (e.sort_values(["err", "chart_year"]).groupby("err").head(3)
            [["title", "artist", "chart_year", "expert", "estimated", "err", "key_margin"]]
            .head(n))  # fmt: skip


def build() -> str:
    s = pd.read_parquet(SONGS)
    smp = sample_songs(s)
    rom = pd.read_parquet(ROMAN).set_index("id")["roman"]
    ref = s[s["year"].between(1955, 2022)]
    pct = era_percentiles(ref["year"].to_numpy(), ref["stm_w"].to_numpy(float),
                          smp["year"].to_numpy(), smp["stm_w"].to_numpy(float))  # fmt: skip
    lines = ["# Four Chords and the Truth: theorist review packet", "",
             "Private: contains chord material from the Chordonomicon dataset (CC BY-NC 4.0). "
             "Please don't redistribute.", "", DEFINITIONS,
             "## 2. Twenty charted songs (two per decade, random, seed 22)", "",
             f"Opening {SHOW} chord changes in Roman numerals (repeats collapsed). "
             "Chord surprise percentile = rank among songs released within ±2 years.", ""]  # fmt: skip
    for (_, r), p in zip(smp.iterrows(), pct, strict=True):
        flag = " (key low-confidence)" if r["key_low_conf"] else ""
        lines += [
            f"**{r['track_title']}**, {r['artist_name']} ({int(r['year'])}, {r['genre_group']})",
            f"- key: {r['est_tonic_name']} {r['est_mode']}{flag}",
            f"- opening: `{opening(rom.get(r['id'], ''))}`",
            f"- main loop: `{r['loop']}` (covers {r['loop_coverage']:.0%})",
            f"- chord surprise {r['stm_w']:.2f} bits (percentile {p:.0f} of its era), "
            f"distinct chords {r['distinct_w']:.1f}, out-of-key {r['nondiatonic_share']:.0%}, "
            f"7ths {r['extended_share']:.0%}",
            "",
        ]  # fmt: skip
    k = pd.read_parquet(KEYS)
    acc = (k["err"] == "correct").mean()
    lines += ["## 3. Where key estimation goes wrong (McGill, cross-validated)", "",
              f"{acc:.1%} of {len(k)} songs are fully correct. Error types:", "",
              md_table(k["err"].value_counts().rename_axis("type").reset_index()),
              "", "Examples (up to three per type):", "",
              md_table(key_errors(k)), "", QUESTIONS]  # fmt: skip
    return "\n".join(lines)


def main() -> None:
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(build())
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
