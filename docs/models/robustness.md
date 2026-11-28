# Robustness (P18)

Code: `hs.models.robustness` (`uv run python -m hs.models.robustness`, about 50 s; add
`sections` to rebuild the verse/chorus measures, about 2 min). Results are in
`data/processed/models/robustness_*.parquet`.

## The three headline claims

| Claim | Baseline estimate (95% CI) | Source |
|---|---|---|
| **A.** Within-song surprisal (`stm_w`) falls 1975→2022 | −0.519 bits [−0.560, −0.478] | P13 population-average spline |
| **B.** Most of the 1970s→2020s change is within genres | 77% [72, 82] | P14 shift-share, artist bootstrap (100 reps) |
| **C.** More predictable hits last longer on the Hot 100 | −0.047 log weeks per SD [−0.071, −0.023] | P17, all hits |

**Pass rule** (agreed before running): a claim *survives* a check if it keeps its sign, its
95% CI excludes zero, and its estimate is within ±50% of the baseline. If it keeps its sign and
excludes zero but falls outside ±50%, it is marked *stronger* or *weaker*.

## Summary: does the headline survive?

![robustness](figures/robustness.png)

| Check | A. trend | B. within genres | C. success |
|---|---|---|---|
| Drop songs with uncertain release dates (−33k) | ✅ −0.554 | ✅ 80% | ✅ −0.047 ¹ |
| Drop songs with low-confidence keys (−85k) | ✅ −0.441 | ✅ 78% | ✅ −0.037 |
| Verse-only measures | ⚠️ weaker −0.250 | ✅ 84% | ❌ −0.019 [−0.045, +0.007] |
| …whole-song measure, same songs | ✅ −0.467 | ✅ 78% | ✅ −0.054 |
| Chorus-only measures | ✅ −0.430 | ✅ 88% | ✅ −0.044 |
| …whole-song measure, same songs | ✅ −0.510 | ✅ 79% | ✅ −0.048 |
| Add back songs with <8 chord changes (+2k) | ✅ −0.523 | ✅ 77% | n/a ² |
| Drop every possible cover (−25k) | ✅ −0.506 | ✅ 77% | ✅ −0.042 |
| Hot 100 songs only | ⚠️ **stronger** −1.240 | ✅ 75% [37, 123] | n/a ³ |
| Hot 100, weighted by weeks on chart | ⚠️ **stronger** −1.288 | ✅ 72% [33, 115] | n/a ³ |
| Include the partial year 2023 | ✅ −0.493 | ✅ 76% | ✅ −0.046 |
| Flip the length control (add to A; remove from C) | ✅ −0.514 | ✅ 77% | ✅ −0.047 |

¹ Charted songs are dated by their chart debut, so none of them are uncertain.
² Short songs were never matched to the Hot 100.
³ Claim C is already about hits only.

**Overall: 32 of 36 check × claim cells survive.** Of the other four:
- **Hot 100 songs (A, twice): the decline is *steeper*, not weaker.** Among charting songs
  `stm_w` falls 1.24 bits (1.2 SD) from 1975 to 2022, about 2.4× the full-corpus decline. So
  the headline is the conservative figure. Weighting by weeks on the chart gives the same
  answer (−1.29).
- **Verse-only measures (A weaker, C not significant).** See the next section.

## Verses, choruses and the sameness between them

Restricting the measure to the verses halves the decline (−0.25 bits). Restricting it to the
choruses keeps 83% of it (−0.43). On the same songs, the whole-song measure falls −0.47 and
−0.51, so the gap comes from the measure, not from which songs have section tags.

Two things explain it:

1. **Length.** Online surprisal depends on how much of the song the model has seen. Verses got
   shorter, from a median of 33 chord changes in the 1970s–80s to 28 in 2020–22, while choruses
   got longer (24 → 33). With a length control the verse-only decline is −0.30, 58% of the
   headline, which would pass.
2. **Verses and choruses have become harmonically alike.** The whole-song measure also counts
   repetition *across* sections: if the chorus reuses the verse's chords, the chorus is
   predictable. That has become much more common:

![verse and chorus](figures/verse_chorus_same.png)

| Decade | Verse and chorus use exactly the same chords | Overlap of their chord sets (Jaccard) | Songs with both tags |
|---|---|---|---|
| 1950s | 28% [23, 34] | 0.65 | 350 |
| 1960s | 22% [19, 24] | 0.61 | 2,648 |
| 1970s | **16%** [15, 18] | 0.57 | 6,839 |
| 1980s | 16% [15, 17] | 0.57 | 9,151 |
| 1990s | 19% [19, 20] | 0.61 | 15,853 |
| 2000s | 23% [22, 23] | 0.64 | 28,702 |
| 2010s | 30% [30, 30] | 0.70 | 97,752 |
| 2020s | **33%** [32, 33] | 0.71 | 51,084 |

So **part of the decline in predictability is a decline in contrast between sections**. In the
2020s, one song in three uses the same chords for verse and chorus (typically one loop under
the whole song), twice the 1970s share. That fits P15: loop-based songs and the I–V–vi–IV
family rose over the same decades. A verse taken on its own changed less than the song as a
whole.

**For success (C)**, verse-only predictability has a smaller and not significant link
(−0.019). The chorus-only (−0.044) and whole-song (−0.054) measures keep it. Hits that stay
longer are the ones whose whole song, and chorus, is predictable.

## Two-part models for zero-heavy measures

Three share measures are zero for many songs. Each 1975→2022 change splits into "does the song
use any?" and "how much, when it does":

| Measure | Songs at zero | Mean change | P(any) in 1975 | Change in P(any) | Change in mean when > 0 |
|---|---|---|---|---|---|
| Out-of-key share | 45% | −0.081 ± 0.007 | 73% | **−25.6 pts** ± 1.6 | **−0.043** ± 0.006 |
| …excluding borrowed | 61% | −0.031 ± 0.003 | 53% | **−20.2 pts** ± 1.6 | **−0.006** ± 0.004 |
| 7th / extended share | 63% | −0.045 ± 0.009 | 56% | **−15.9 pts** ± 1.9 | −0.000 ± 0.012 |

- **Out-of-key chords:** both parts fall. Fewer songs use any, and those that do use fewer.
- **Extended chords:** the whole decline is **fewer songs using any 7ths**. Songs that still
  use them use them as much as in 1975.
- **Mostly zero, mostly about whether:** for every share measure the mean decline is driven
  mainly by songs dropping to zero.

## All seven measures under every check

The 1975→2022 change in SD units (each sample's own SD):

| Check | `stm_w` | `distinct_w` | `loop_coverage` | out-of-key | …excl. borrowed | extended | `conv_surprisal` |
|---|---|---|---|---|---|---|---|
| baseline | −0.57 | −0.53 | +0.45 | −0.49 | −0.30 | −0.24 | −0.13 |
| drop uncertain dates | −0.62 | −0.56 | +0.48 | −0.52 | −0.31 | −0.24 | −0.12 |
| drop low-confidence keys | −0.50 | −0.45 | +0.37 | −0.47 | −0.28 | −0.24 | −0.08 |
| verse only | −0.27 | −0.39 | +0.39 | −0.47 | −0.26 | −0.24 | −0.11 |
| chorus only | −0.47 | −0.34 | +0.45 | −0.48 | −0.27 | −0.25 | −0.13 |
| add <8-change songs | −0.57 | −0.52 | +0.44 | −0.49 | −0.30 | −0.24 | −0.13 |
| drop covers | −0.56 | −0.51 | +0.43 | −0.50 | −0.30 | −0.24 | −0.13 |
| Hot 100 only | −1.20 | −0.98 | +1.19 | −0.66 | −0.40 | −0.12 | −0.12 |
| Hot 100, weeks-weighted | −1.24 | −1.04 | +1.25 | −0.69 | −0.43 | −0.16 | −0.21 |
| include 2023 | −0.54 | −0.51 | +0.43 | −0.48 | −0.29 | −0.24 | −0.13 |
| length control | −0.57 | −0.58 | +0.50 | −0.51 | −0.31 | −0.23 | −0.14 |

**No measure changes sign under any check.** The order of the measures by size of change is
also stable.

## Notes

- **Low-confidence keys** matter most for conventionality (−0.13 → −0.08 SD), which depends on
  the key through Roman numerals. The headline `stm_w` is key-free in practice (it predicts
  chords from the same song's earlier chords), so it moves less.
- **Covers:** the P10 cover flag is broad (any title shared with an earlier song by another
  artist). Dropping every flagged song is the strictest possible cut, and nothing moves.
- **2023:** including the partial year shrinks the 1975→2022 decline by 5%. That is the spline
  bending toward 2023's thin, early-release-heavy sample (P12), and why 2023 stays out of the
  window.
