# Complexity and chart success (P17)

Code: `hs.models.success` (`uv run python -m hs.models.success`, about 7 s). Results are in
`data/processed/models/success_*.parquet`.

**Question:** among songs that reached the Billboard Hot 100, do more or less harmonically
complex songs do better? This is an association, not a cause: the measures describe a tab, and
chart runs depend on promotion, radio, streaming and much else.

## Sample and models

- **Charted songs:** 9,182 Hot 100 entries matched to tabs (P11), debuting 1958–2022, one tab
  per chart entry (the longest), from 2,357 artists.
- **Outcomes**, all oriented so that higher = more successful:
  - `log weeks on chart` (headline)
  - `P(top 10)`: whether the song peaked in the top 10 (linear probability model)
  - `−log peak position`: +0.69 means twice as high on the chart (e.g. #40 → #20)
- **Complexity:** each measure in SD units over charted songs (1 SD of `stm_w` = 1.04 bits).
  `stm_w` is the pre-chosen test. The other measures are supporting evidence, given the 7 × 3
  comparisons.
- **Specifications**, all with artist-clustered 95% CIs:
  - **All hits:** fixed effects for debut year and genre, plus log length (chord changes).
    Debut-year fixed effects compare each hit only with hits from the same chart year. That
    also absorbs Billboard's rule changes (SoundScan in 1991, recurrent rules, streaming in
    2012).
  - **Within artist:** adds an artist fixed effect, which also absorbs genre (genre is constant
    per artist). It asks whether an artist's *own* more complex hits did better or worse.
    1,425 artists have two or more hits.
  - **No length control:** the same estimates, within 0.01. Length isn't driving anything.

## 1. Across all hits: more predictable hits chart a little longer

![coefficients](figures/success_coefs.png)

Effect of +1 SD of each measure (95% CI):

| Measure | log weeks: all hits | log weeks: within artist | P(top 10): all hits | P(top 10): within artist | −log peak: all hits | −log peak: within artist |
|---|---|---|---|---|---|---|
| `stm_w` within-song surprisal | **−0.047** ± 0.024 | **−0.058** ± 0.026 | **−0.015** ± 0.010 | **−0.029** ± 0.013 | **−0.052** ± 0.031 | **−0.097** ± 0.037 |
| `distinct_w` | −0.023 ± 0.023 | **−0.037** ± 0.022 | −0.005 ± 0.011 | **−0.019** ± 0.013 | −0.018 ± 0.032 | **−0.064** ± 0.038 |
| `loop_coverage` | **+0.074** ± 0.026 | **+0.065** ± 0.026 | **+0.019** ± 0.010 | **+0.025** ± 0.012 | **+0.079** ± 0.029 | **+0.103** ± 0.033 |
| `nondiatonic_share` | **−0.022** ± 0.020 | **−0.021** ± 0.021 | −0.007 ± 0.009 | −0.004 ± 0.012 | −0.025 ± 0.027 | −0.017 ± 0.033 |
| …excluding borrowed | **−0.027** ± 0.021 | **−0.026** ± 0.022 | −0.005 ± 0.009 | −0.006 ± 0.012 | −0.017 ± 0.027 | −0.022 ± 0.034 |
| `extended_share` | +0.007 ± 0.022 | +0.014 ± 0.024 | **+0.016** ± 0.010 | +0.012 ± 0.012 | **+0.046** ± 0.029 | **+0.041** ± 0.035 |
| `conv_surprisal` | −0.015 ± 0.023 | −0.013 ± 0.025 | +0.004 ± 0.009 | +0.002 ± 0.012 | +0.001 ± 0.027 | −0.011 ± 0.036 |

(Bold = the interval excludes zero.)

- **More repetitive, loop-based hits do slightly better on every outcome.**
  - All hits: +1 SD of within-song surprisal goes with about **5% fewer weeks** on the chart,
    1.5 points lower odds of reaching the top 10 (base rate 21%), and a peak about 5% lower.
  - Loop coverage shows the same pattern from the other side: +1 SD goes with about 8% more
    weeks.
- **The pattern holds within artists, and is a little stronger there.** Comparing an artist's
  own hits, the more predictable ones lasted longer (−0.058) and peaked higher (−0.097, about
  10% higher per SD). So "big stars write simpler songs" doesn't explain it.
- **Extended chords are the exception.** Hits with more 7ths and extended chords peaked
  slightly *higher* (+0.046) and reached the top 10 a little more often. They didn't last
  longer.
- **Conventionality doesn't matter.** Whether a progression follows the common patterns of the
  whole corpus (`conv_surprisal`) has no link to success on any outcome.
- **The effects are small.** One SD of complexity is the difference between a typical and a
  quite repetitive song. It goes with a few percent more chart weeks, while weeks on the chart
  vary by a factor of about 3 between the 25th and 75th percentile.

## 2. Shape: no sweet spot; the most predictable fifth stands out

![deciles](figures/success_deciles.png)

Outcome by `stm_w` decile, adjusted for debut year, genre and length:

- **There is no inverted U.** The most predictable two deciles (median surprisal 0.9–1.3 bits)
  do best. Deciles 3–10 are flat.
- **Weeks on chart:** deciles 1–2 average 2.31–2.35 log weeks against about 2.13–2.18 for
  deciles 4–10, about **19% more weeks**.
- **The two-lines test** (Simonsohn 2018) agrees:
  - For weeks on the chart, the fitted curve has no interior maximum. Split at the median, the
    slope is −0.108 ± 0.079 below it and +0.020 ± 0.035 above it. So the relation sits in the
    more predictable half.
  - For P(top 10), the spline has a maximum near the 8th percentile, but the rising segment
    below it is not significant (+0.18 ± 0.21).
  - No measure passes the inverted-U test on any outcome.

## 3. The relation is recent

![eras](figures/success_era.png)

The effect of `stm_w` on log weeks by debut era (95% CI):

| Era | All hits | All hits, genre effects by era | Within artist | Hits |
|---|---|---|---|---|
| 1958–1974 | +0.005 ± 0.029 | −0.016 ± 0.027 | **−0.049** ± 0.033 | 2,582 |
| 1975–1989 | +0.025 ± 0.027 | +0.029 ± 0.027 | −0.022 ± 0.036 | 2,253 |
| 1990–2004 | **−0.064** ± 0.039 | −0.022 ± 0.037 | **−0.053** ± 0.050 | 1,366 |
| 2005–2022 | **−0.176** ± 0.072 | **−0.189** ± 0.070 | **−0.101** ± 0.068 | 2,981 |

- **Before 1990, complexity had no relation to chart longevity across hits.** Complex and
  simple hits lasted equally long.
- **Since 2005, more predictable hits last much longer:** about 16–17% more weeks per SD. The
  same holds for distinct chords (−0.22), loop coverage (+0.17) and the out-of-key share
  (−0.10). It is the only era where conventionality matters as well (−0.095).
- **It is not a genre effect.** Letting each genre's average success differ by era (for
  example, rap's rise in the streaming era) leaves it unchanged (−0.189).
- **Within artists the link is steadier across eras** (−0.02 to −0.10). Since 2005 it is the
  same direction but about half the across-artist size. In the streaming era, then, part of
  the pattern is *which artists* have long-running hits, and part is an artist's own more
  repetitive songs lasting longer.
- **Peak position and P(top 10)** show the same timing: no relation before 1990, then
  negative.

## 4. Which of an artist's songs chart (exploratory)

All 69,024 titled songs (1958–2022) by the 2,357 artists with at least one matched hit; 13.4%
of them charted. The model is P(charted) ~ complexity + release-year FE + length + artist FE:

| Measure | Change in P(charted) per +1 SD |
|---|---|
| `stm_w` | **−0.94** ± 0.33 points (about −7% relative) |
| `distinct_w` | **−0.73** ± 0.35 |
| `loop_coverage` | **+1.05** ± 0.31 |
| `nondiatonic_share` | **−0.35** ± 0.29 |
| …excluding borrowed | **−0.51** ± 0.26 |
| `extended_share` | +0.03 ± 0.31 |
| `conv_surprisal` | −0.30 ± 0.31 |

Within an artist's tabbed songs, the more repetitive ones were a little more likely to be the
singles that charted. **This is descriptive only:** an artist's non-hits appear in the corpus
only if someone tabbed them, and album tracks may be tabbed because they are harmonically
interesting. Singles were also chosen by labels, so this says as much about which songs got
*released* as singles as about what listeners chose.

## What this does and doesn't show

- **It does:** among hits, more repetitive and loop-based songs lasted longer and peaked
  slightly higher. This holds within artists and doesn't depend on genre. Across artists the
  link appears only after 1990 and is strongest since 2005. There is no sweet spot: the most
  predictable fifth of hits stands out, and the rest are flat.
- **It doesn't:**
  - **Show cause.** Repetitive songs may suit the radio formats and playlists of their era. The
    streaming-era chart (since 2012) also counts repeat plays, which plausibly favours songs
    built for repeat listening.
  - **Cover songs that never charted.** The success question is asked among hits.
  - **Fully rule out a link between success and how a tab is written.** A big hit gets more
    tab views and corrections, although 99% of charted songs here have only one tab, and the
    longest tab is kept with length controlled.
- **Simpler isn't worse, or better, here.** The finding is that in recent decades the chart has
  favoured repetition. It's a description of the market, not of musical quality.
