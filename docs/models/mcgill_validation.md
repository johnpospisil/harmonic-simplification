# Validation against expert annotations: McGill Billboard (P16)

Code: `hs.models.mcgill_validation` (`uv run python -m hs.models.mcgill_validation`, about 7 s).
Results are in `data/processed/models/mcgill_*.parquet`.

The McGill Billboard corpus (Burgoyne et al., 2011) has expert, time-aligned chord annotations
for 740 distinct songs that charted between 1958 and 1991. P11 matched **322** of them to our
tabs, and every match was checked by hand.

## Three versions of every McGill measure

| Version | Key | Repeats | What a difference from the tabs means |
|---|---|---|---|
| `expert` | expert's annotated key, modulations included | all written out | everything together |
| `est_key` | **our** estimated key (P06, cross-validated) | all written out | transcription only (the key is analysed the same way as for tabs) |
| `tab_style` | our estimated key | first occurrence of each section and first pass of `xN` only (42% of chords kept, median) | whether tabs behave like shorthand transcriptions |

`conv_surprisal` for McGill is scored with the P08 corpus model (Chordonomicon, fold 0).

## 1. Per-song agreement (322 matched songs)

![Bland–Altman](figures/mcgill_bland_altman.png)

Tab vs McGill (`est_key` version): correlation, and mean difference (tab − McGill) with 95% CI.

| Measure | Pearson r | Spearman ρ | Tab mean | McGill mean | Tab − McGill | In SDs |
|---|---|---|---|---|---|---|
| `stm_w` within-song surprisal | 0.59 | 0.61 | 2.68 | 2.66 | **+0.017** ± 0.089 | +0.02 |
| `distinct_w` | 0.71 | 0.71 | 6.52 | 7.02 | **−0.50** ± 0.23 | −0.18 |
| `loop_coverage` | 0.61 | 0.60 | 0.497 | 0.487 | +0.010 ± 0.021 | +0.05 |
| `nondiatonic_share` | 0.61 | 0.62 | 0.161 | 0.170 | −0.009 ± 0.017 | −0.05 |
| …excluding borrowed | 0.47 | 0.58 | 0.063 | 0.075 | −0.013 ± 0.013 | −0.11 |
| `extended_share` | 0.52 | 0.44 | 0.169 | 0.277 | **−0.108** ± 0.029 | −0.37 |
| `conv_surprisal` | 0.60 | 0.65 | 3.13 | 3.52 | **−0.39** ± 0.13 | −0.27 |

- **The headline measure has no bias.** On average a tab is exactly as predictable as the expert
  transcription of the same song (difference +0.02 bits, CI ±0.09). The same holds for loop
  coverage and the out-of-key share.
- **Tabs leave out chord colour.** They have **40% fewer 7th and extended chords** than the
  expert annotations (0.17 vs 0.28). They also have half a distinct chord fewer per window, and
  are more conventional (−0.39 bits). The diagonal streak in the Bland–Altman panel is tabs with
  *no* 7ths for songs the expert annotated with some.
- **Per-song agreement is moderate** (r ≈ 0.5–0.7). A single tab is a noisy measurement of a
  song. Averages over thousands of songs are what the trends rest on, so noise matters less than
  bias, and the bias is the next check.
- **The tab–expert gap doesn't drift over time.** Regressing the per-song difference on chart
  year finds no significant slope for any measure (per decade: `stm_w` +0.12 ± 0.12,
  `extended_share` +0.005 ± 0.036, `distinct_w` +0.08 ± 0.32, out-of-key +0.008 ± 0.020,
  loops −0.026 ± 0.025, conventionality −0.11 ± 0.17). Where there is a hint, for `stm_w`, it
  points to tabs being relatively *more* complex later. That would hide part of the decline, not
  create it. So the tabs' undercount of extended chords shifts their **level**, not their
  **trend**, at least for 1958–1991.
- **Key estimation hardly matters here.** Using the expert key instead of ours changes the mean
  differences by at most 0.09 (distinct chords) and the correlations by at most 0.06.

### Are tabs shorthand?

A worry from P15: tab writers often write a section once and say "repeat". That would make tabs
look less repetitive than the song. If tabs were shorthand, they would match the `tab_style`
McGill version better than the full one. They match it **worse**:

| | McGill, all repeats (`est_key`) | McGill, repeats collapsed (`tab_style`) |
|---|---|---|
| `stm_w`: tab − McGill | +0.017 ± 0.089 | **−0.60** ± 0.12 |
| `stm_w`: correlation | 0.59 | 0.45 |
| `loop_coverage`: tab − McGill | +0.010 | +0.044 |
| `loop_coverage`: correlation | 0.61 | 0.53 |

Collapsing repeats makes McGill songs look much less repetitive (surprisal +0.6 bits), and the
tabs don't look like that. **On average, the tabs behave like full transcriptions.** The P15
caveat about tab shorthand doesn't hold up.

## 2. Trends over the overlap, 1958–1991

![trends](figures/mcgill_trends.png)

The population-average spline model (P13), fitted separately on McGill (chart year, 740 songs)
and on our tabs (release year: all 50,260 songs, and the 5,115 on the Hot 100). Change with
95% CI:

| Measure | McGill (expert) 1960→75 | Tabs, all 1960→75 | McGill (expert) 1975→90 | Tabs, all 1975→90 |
|---|---|---|---|---|
| `stm_w` | **+0.32** ± 0.31 | +0.08 ± 0.12 | −0.13 ± 0.30 | **−0.12** ± 0.05 |
| `distinct_w` | +1.03 ± 1.03 | +0.24 ± 0.39 | −0.70 ± 0.95 | **−0.58** ± 0.16 |
| `loop_coverage` | **−0.095** ± 0.066 | **−0.060** ± 0.024 | +0.019 ± 0.066 | **+0.023** ± 0.011 |
| `nondiatonic_share` | **+0.078** ± 0.045 | **+0.041** ± 0.015 | −0.047 ± 0.051 | **−0.025** ± 0.009 |
| …excluding borrowed | −0.014 ± 0.034 | −0.005 ± 0.011 | **−0.035** ± 0.025 | **−0.013** ± 0.005 |
| `extended_share` | −0.019 ± 0.092 | **−0.045** ± 0.026 | −0.078 ± 0.086 | **−0.052** ± 0.012 |
| `conv_surprisal` | **+0.76** ± 0.38 | **+0.30** ± 0.13 | +0.23 ± 0.51 | **−0.14** ± 0.06 |

(Bold = the interval excludes zero. The Hot 100 tab columns and the estimated-key McGill columns
are in `mcgill_trend_summary.parquet`; they tell the same story.)

- **The experts show the same shape: a rise to the mid-1970s, then a decline.** That holds for
  within-song surprisal, distinct chords and the out-of-key share. Loop coverage moves the
  opposite way, as it should. The 1975→1990 changes have the **same sign in McGill and the
  tabs for six of seven measures**, with very close point estimates for `stm_w` (−0.13 vs
  −0.12) and loops (+0.019 vs +0.023).
- **The expert data shows a *steeper* 1960s rise** (`stm_w` +0.32 vs +0.08; out-of-key share
  +0.078 vs +0.041). Tabs flatten the 1960s peak. If anything, tabs understate how far
  complexity fell from it.
- **The one disagreement is conventionality after 1975:** McGill +0.23 ± 0.51 against tabs
  −0.14 ± 0.06. McGill's interval is wide and includes the tab estimate, so this is "not
  confirmed" rather than "contradicted".
- **McGill is small** (740 songs), so most of its 1975→1990 intervals include zero. On its own
  it can't establish the decline; it can show the decline isn't an artefact of tabs over this
  period.

## What this does and doesn't establish

- **It does:**
  - The headline measure has no tab bias.
  - Tabs aren't shorthand.
  - The tab–expert gap is stable over 1958–1991.
  - The experts show the same rise-then-fall shape, with a steeper early rise.
- **It doesn't:**
  - **The validation stops in 1991.** The largest part of the decline, the 2000s→2010s step
    (P14), happens after McGill ends. There is no expert-annotated corpus to check it against
    here. Audio chord recognition (S01) is the way to extend the check.
  - **Levels from tabs aren't expert levels for extended chords and chord vocabulary.** The
    article should say "tabs show fewer 7ths than experts hear", and report those two measures
    as trends rather than absolute values.
