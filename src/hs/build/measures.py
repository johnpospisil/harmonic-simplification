"""Per-song harmonic complexity measures.

Input per song: Roman-numeral tokens (``roman.py``, quality = triad + seventh type), category
codes (d/s/b/c) and parsed chords (for the extended-chord share). Consecutive identical numerals
are collapsed first (an inversion change like I → I/3 is not a chord change).

Length correction (decision 2026-11-22): entropy, distinct-chord and compression measures are
computed on fixed windows of ``W = 32`` chord changes (up to ``K = 5`` evenly spaced windows,
averaged). Songs shorter than ``W`` use the whole song, with Miller–Madow bias correction for
entropies; ``short`` flags them. Song length stays available as a model control.

Measures:
- ``n_changes``: chord changes after collapsing
- ``distinct_chords`` (whole song) and ``distinct_w``: distinct numerals (windowed)
- ``h1_w``: conditional entropy H(next | previous chord), bits
- ``h2_w``: plug-in conditional entropy H(next | previous two chords), bits. Kept for
  transparency only: in 32-chord windows most two-chord contexts occur once, so it reads ~0 for
  both pure loops and never-repeating songs (see docs/validation/measures.md)
- ``stm_w``: **headline within-song predictability**, mean online surprisal (bits/chord)
  predicting each chord from the previous two using earlier chords of the same song
  (IDyOM-style short-term model, Witten–Bell backoff). Lower = more predictable
- ``lz_w``: Lempel–Ziv (LZ76) phrases per chord. Lower = more repetitive/compressible
- ``loop`` / ``loop_coverage``: the song's most frequent 4-chord cycle (rotation-invariant) and
  the share of chord positions covered by any rotation of it
- ``nondiatonic_share`` (s+b+c), ``nondiatonic_excl_borrowed`` (s+c), plus ``secondary_share``,
  ``borrowed_share``, ``chromatic_share``
- ``extended_share``: share of chords with a 7th or colour tone (pre-collapse)
- ``conv_surprisal``: mean −log2 P(chord | two previous) under a corpus trigram model trained on
  a decade-balanced sample with 2-fold cross-fitting (lower = more conventional)

Usage: ``uv run python -m hs.build.measures``
"""

from __future__ import annotations

import json
import math
from collections import Counter, defaultdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

from hs.build.parse_chords import parse_chordonomicon, parse_harte

W = 32
K = 5
DATA = Path("data/interim")

# ---------------------------------------------------------------- sequence helpers


def collapse(rn: list[str], cats: str) -> tuple[list[str], str]:
    out, oc = [], []
    for r, c in zip(rn, cats, strict=True):
        if not out or r != out[-1]:
            out.append(r)
            oc.append(c)
    return out, "".join(oc)


def windows(n: int, w: int = W, k: int = K) -> list[tuple[int, int]]:
    """Up to k evenly spaced [start, end) windows of length w over a sequence of length n."""
    if n <= w:
        return [(0, n)]
    starts = np.unique(np.linspace(0, n - w, k).round().astype(int))
    return [(int(s), int(s) + w) for s in starts]


def _entropy(counts: Counter, mm: bool) -> float:
    n = sum(counts.values())
    if n == 0:
        return 0.0
    h = -sum(c / n * math.log2(c / n) for c in counts.values())
    if mm:  # Miller–Madow: + (m - 1) / (2N) nats, converted to bits
        h += (len(counts) - 1) / (2 * n * math.log(2))
    return h


def cond_entropy(seq: list[str], order: int, mm: bool = False) -> float:
    """H(X_t | X_{t-order..t-1}) = H(context, next) − H(context), plug-in (optionally MM)."""
    if len(seq) <= order:
        return float("nan")
    joint, ctx = Counter(), Counter()
    for i in range(order, len(seq)):
        c = tuple(seq[i - order : i])
        joint[(c, seq[i])] += 1
        ctx[c] += 1
    return max(_entropy(joint, mm) - _entropy(ctx, mm), 0.0)


STM_VOCAB = 48  # base distribution: uniform over 12 roots x 4 basic qualities


def stm_surprisal(seq: list[str], order: int = 2, vocab: int = STM_VOCAB) -> float:
    """Mean online surprisal (bits/chord) predicting each chord from earlier in the same sequence.

    IDyOM-style short-term model: Witten–Bell interpolation from order-`order` context down to a
    uniform base over `vocab` symbols, with counts updated after each prediction. A new chord
    is expensive, and a repeated loop quickly becomes cheap. Unlike plug-in conditional
    entropy, it does not reward sequences of never-repeated contexts.
    """
    if not seq:
        return float("nan")
    counts: list[dict] = [defaultdict(Counter) for _ in range(order + 1)]
    total = 0.0
    for i, x in enumerate(seq):
        p = 1.0 / vocab
        for k in range(0, order + 1):  # build up from order 0 to `order`
            if i < k:
                break
            ctx = tuple(seq[i - k : i])
            c = counts[k].get(ctx)
            if c:
                n, t = sum(c.values()), len(c)
                p = (c[x] + t * p) / (n + t)
        total -= math.log2(p)
        for k in range(0, order + 1):
            if i >= k:
                counts[k][tuple(seq[i - k : i])][x] += 1
    return total / len(seq)


def lz76(seq: list[str]) -> int:
    """Number of phrases in the Lempel–Ziv (1976) parsing of a symbol sequence."""
    n, i, phrases = len(seq), 0, 0
    while i < n:
        length = 1
        # extend the phrase while it already occurs starting earlier (may overlap)
        while i + length <= n and _occurs_before(seq, i, length):
            length += 1
        phrases += 1
        i += length
    return phrases


def _occurs_before(seq: list[str], i: int, length: int) -> bool:
    target = seq[i : i + length]
    for j in range(i):
        if seq[j : j + length] == target:
            return True
    return False


def canonical_loop(gram: tuple[str, ...]) -> tuple[str, ...]:
    """Rotation-invariant form of a cycle: the lexicographically smallest rotation."""
    return min(gram[i:] + gram[:i] for i in range(len(gram)))


def top_loop(seq: list[str], size: int = 4) -> tuple[str, float]:
    """Most frequent `size`-chord cycle and the share of positions covered by any rotation."""
    n = len(seq)
    if n < size:
        return "", 0.0
    counts: Counter = Counter()
    canon = []
    for i in range(n - size + 1):
        g = canonical_loop(tuple(seq[i : i + size]))
        # a loop must contain at least 2 distinct chords
        canon.append(g if len(set(g)) > 1 else None)
        if canon[-1]:
            counts[g] += 1
    if not counts:
        return "", 0.0
    best = max(counts.items(), key=lambda kv: (kv[1], kv[0]))[0]
    covered = np.zeros(n, dtype=bool)
    for i, g in enumerate(canon):
        if g == best:
            covered[i : i + size] = True
    return " ".join(best), float(covered.mean())


# ---------------------------------------------------------------- per-song measures


def song_measures(rn_tokens: list[str], cats: str, extended_flags: list[bool]) -> dict:
    """All within-song measures. rn_tokens/cats are pre-collapse, aligned; sections removed."""
    seq, cc = collapse(rn_tokens, cats)
    n = len(seq)
    short = n < W
    win = windows(n)
    h1 = [cond_entropy(seq[a:b], 1, mm=short) for a, b in win]
    h2 = [cond_entropy(seq[a:b], 2, mm=short) for a, b in win]
    lz = [lz76(seq[a:b]) / (b - a) for a, b in win if b > a]
    stm = [stm_surprisal(seq[a:b]) for a, b in win if b > a]
    dist = [len(set(seq[a:b])) for a, b in win]
    loop, cov = top_loop(seq)
    nc = max(len(cc), 1)
    return {
        "n_changes": n,
        "short": short,
        "distinct_chords": len(set(seq)),
        "distinct_w": float(np.mean(dist)) if dist else float("nan"),
        "h1_w": float(np.nanmean(h1)) if n > 1 else float("nan"),
        "h2_w": float(np.nanmean(h2)) if n > 2 else float("nan"),
        "lz_w": float(np.mean(lz)) if lz else float("nan"),
        "stm_w": float(np.mean(stm)) if stm else float("nan"),
        "loop": loop,
        "loop_coverage": cov,
        "nondiatonic_share": sum(c != "d" for c in cc) / nc,
        "nondiatonic_excl_borrowed": sum(c in "sc" for c in cc) / nc,
        "secondary_share": cc.count("s") / nc,
        "borrowed_share": cc.count("b") / nc,
        "chromatic_share": cc.count("c") / nc,
        "extended_share": float(np.mean(extended_flags)) if extended_flags else float("nan"),
    }


def _strip_sections(roman: str) -> list[str]:
    return [t for t in roman.split() if t[0] != "<"]


# ---------------------------------------------------------------- corpus trigram model


class TrigramModel:
    """Interpolated (Jelinek–Mercer) trigram model over numeral tokens."""

    LAMBDAS = (0.6, 0.3, 0.09, 0.01)  # trigram, bigram, unigram, uniform

    def __init__(self) -> None:
        self.tri: dict = defaultdict(Counter)
        self.bi: dict = defaultdict(Counter)
        self.uni: Counter = Counter()

    def fit(self, seqs) -> TrigramModel:
        for s in seqs:
            for i, x in enumerate(s):
                self.uni[x] += 1
                if i >= 1:
                    self.bi[s[i - 1]][x] += 1
                if i >= 2:
                    self.tri[(s[i - 2], s[i - 1])][x] += 1
        self.n_uni = sum(self.uni.values())
        self.vocab = len(self.uni) + 1
        self._bi_tot = {k: sum(v.values()) for k, v in self.bi.items()}
        self._tri_tot = {k: sum(v.values()) for k, v in self.tri.items()}
        return self

    def surprisal(self, s: list[str]) -> float:
        """Mean −log2 P per predicted chord (positions 2..n−1)."""
        if len(s) < 3:
            return float("nan")
        l3, l2, l1, l0 = self.LAMBDAS
        tot = 0.0
        for i in range(2, len(s)):
            x, c2, c1 = s[i], (s[i - 2], s[i - 1]), s[i - 1]
            p3 = self.tri[c2][x] / self._tri_tot[c2] if c2 in self._tri_tot else 0.0
            p2 = self.bi[c1][x] / self._bi_tot[c1] if c1 in self._bi_tot else 0.0
            p1 = self.uni[x] / self.n_uni
            tot -= math.log2(l3 * p3 + l2 * p2 + l1 * p1 + l0 / self.vocab)
        return tot / (len(s) - 2)


def balanced_folds(years: pd.Series, per_decade: int = 8000, seed: int = 0) -> np.ndarray:
    """Fold label per song: 0/1 = in balanced training half A/B, -1 = not in the training pool.

    Each decade 1950s–2020s contributes up to `per_decade` songs, split evenly between folds,
    so the corpus model is not dominated by the (much larger) recent decades.
    """
    rng = np.random.default_rng(seed)
    fold = np.full(len(years), -1)
    dec = (years // 10 * 10).to_numpy()
    for d in range(1950, 2030, 10):
        idx = np.flatnonzero(dec == d)
        take = rng.permutation(idx)[:per_decade]
        fold[take] = np.arange(len(take)) % 2
    return fold


def conventionality(seqs: list[list[str]], years: pd.Series) -> np.ndarray:
    fold = balanced_folds(years)
    models = [
        TrigramModel().fit(s for s, f in zip(seqs, fold, strict=True) if f == k) for k in (0, 1)
    ]
    # songs in fold 0 are scored by model 1 and vice versa; songs outside the pool by model 0
    return np.array(
        [models[1 if f == 0 else 0].surprisal(s) for s, f in zip(seqs, fold, strict=True)]
    )


# ---------------------------------------------------------------- corpus runners


def _cn_row(args):
    sid, roman, cats, chords = args
    toks = _strip_sections(roman)
    ext = [c.is_extended for t in chords.split() if t[0] != "<" and (c := parse_chordonomicon(t))]
    m = song_measures(toks, cats, ext)
    m["id"] = sid
    return m


def build_chordonomicon(processes: int = 8) -> pd.DataFrame:
    rom = pd.read_parquet(DATA / "chordonomicon_roman.parquet")
    src = pd.read_parquet(DATA / "chordonomicon.parquet", columns=["id", "chords", "release_year"])
    df = rom.merge(src, on="id")
    with Pool(processes) as pool:
        rows = pool.map(
            _cn_row,
            zip(df["id"], df["roman"], df["categories"], df["chords"], strict=True),
            chunksize=2000,
        )
    out = pd.DataFrame(rows)
    seqs = [
        collapse(_strip_sections(r), c)[0]
        for r, c in zip(df["roman"], df["categories"], strict=True)
    ]
    out["conv_surprisal"] = conventionality(seqs, df["release_year"].fillna(-1).astype(int))
    out = out[["id"] + [c for c in out.columns if c != "id"]]
    out.to_parquet(DATA / "measures_chordonomicon.parquet", index=False)
    return out


def build_mcgill() -> pd.DataFrame:
    rom = pd.read_parquet(DATA / "mcgill_roman.parquet")
    ch = pd.read_parquet(DATA / "mcgill_chords.parquet")
    ch = ch[~ch["chord"].isin(["N", "X", "&pause"])]
    ext = {sid: [parse_harte(x).is_extended for x in g["chord"]] for sid, g in ch.groupby("id")}
    rows = []
    for sid, roman, cats in zip(rom["id"], rom["roman"], rom["categories"], strict=True):
        m = song_measures(roman.split(), cats, ext[sid])
        m["id"] = sid
        rows.append(m)
    out = pd.DataFrame(rows)
    out = out[["id"] + [c for c in out.columns if c != "id"]]
    out.to_parquet(DATA / "measures_mcgill.parquet", index=False)
    return out


def main() -> None:
    cn = build_chordonomicon()
    mc = build_mcgill()
    num = [
        "n_changes", "distinct_chords", "distinct_w", "h1_w", "h2_w", "stm_w", "lz_w",
        "loop_coverage", "nondiatonic_share", "nondiatonic_excl_borrowed", "extended_share",
        "conv_surprisal",
    ]  # fmt: skip
    report = {
        "chordonomicon": {
            "songs": len(cn),
            "short_share": round(cn["short"].mean(), 4),
            "summary": cn[num].describe().round(3).to_dict(),
            "top_loops": cn["loop"].value_counts().head(15).to_dict(),
            "corr_spearman": cn[num].corr("spearman").round(2).to_dict(),
        },
        "mcgill": {
            "songs": len(mc),
            "summary": mc[[c for c in num if c != "conv_surprisal"]].describe().round(3).to_dict(),
            "top_loops": mc["loop"].value_counts().head(10).to_dict(),
        },
    }
    (DATA / "measures_report.json").write_text(json.dumps(report, indent=2, default=str))
    print(
        json.dumps(
            {
                k: {kk: vv for kk, vv in v.items() if kk != "corr_spearman"}
                for k, v in report.items()
            },
            indent=1,
            default=str,
        )[:6000]
    )


if __name__ == "__main__":
    main()
