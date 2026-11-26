# Trend models (P13)

Code: `hs.models.trends` (`uv run python -m hs.models.trends`; `... check` compares our estimator
with statsmodels). Data: 410,908 kept songs dated **1955–2022**. 2023 is left out because it is a
partial-year artefact (P12). Predictions and summaries are in `data/processed/models/`.

## Models

Each measure is regressed on a natural cubic spline of release year (6 degrees of freedom). The
change is reported between **1975 and 2022**, the peak era to the end of the window, with 95%
confidence intervals.

| Name | Formula | Question it answers |
|---|---|---|
| `raw` | y ~ spline(year) | What happened on average? |
| `adjusted` | y ~ spline(year) + genre | What happened with the genre mix held at its 1955–2022 average? |
| `by_genre` | y ~ genre × spline(year, df=4) | What happened inside each genre? |

Each is fitted three ways:

| Estimator | What it estimates |
|---|---|
| **`ols`: population average**, artist-clustered SEs | the average song's trend, honest about artists repeating (**headline**) |
| `re`: artist random intercept, REML | a precision-weighted blend of within- and between-artist change |
| `fe`: artist fixed effects | change *within* artists' careers only (shape only, anchored at 1975 in plots) |

### Why the headline uses the population average, not the planned random-intercept model

The plan was a random-intercept mixed model. Two things changed that.

1. **statsmodels `MixedLM` didn't converge** on the genre models: 110k songs, 29k artists,
   singular-covariance warnings, 2–5 minutes a fit. So we wrote an exact REML fit for the
   random-intercept model (`ri_fit`). For a given variance ratio, the GLS estimate only needs
   per-artist sums, so REML becomes a 1-D search. It matches statsmodels to about 1e-6 on the
   model statsmodels can fit: predictions, coefficients, standard errors and both variances
   (`docs/models/ri_fit_check.json`). It also passes simulated-data tests. All 49 fits on the
   full data take about two minutes.
2. **The random-intercept estimate depends on how many songs each artist has.** On the full
   data the `stm_w` change is −0.25; on two year-stratified subsamples (≤2,000 songs a year) it
   is −0.43. A random-intercept model weights within-artist change more heavily when artists
   have many songs. That only matters if within-artist and between-artist change differ, and
   here they do (next section). The population-average estimate doesn't move:

| `stm_w` change 1975→2022 | full data | stratified, seed 1 | stratified, seed 2 |
|---|---|---|---|
| population average (`raw_ols`) | −0.519 | −0.525 | −0.532 |
| genre-adjusted (`adjusted_ols`) | −0.448 | −0.47 | −0.47 |
| random intercept (`raw_re`) | −0.254 | −0.431 | −0.427 |
| within artist (`raw_fe`) | −0.094 | −0.174 | −0.200 |

All seven measures follow the same pattern (`data/processed/models/trends_stability.parquet`).
So the headline is the population-average trend with artist-clustered uncertainty. The other
two estimators are reported as a decomposition, not discarded.

## Hero chart v1

![hero](figures/hero_stm_w.png)

Genre curves are drawn only where the genre has at least 50 songs in a 5-year window, so there is
no extrapolation. Small-multiples version for all genres:
[by_genre_stm_w.png](figures/by_genre_stm_w.png).

## Results

### Overall change, 1975 → 2022 (95% CI)

| Measure | As observed | Genre mix fixed | Within artists | As observed, in SDs of the measure |
|---|---|---|---|---|
| `stm_w` within-song surprisal (bits) | **−0.52 ± 0.04** | −0.45 ± 0.04 | −0.09 ± 0.04 | −0.57 |
| `distinct_w` distinct chords / window | −1.19 ± 0.13 | −1.03 ± 0.11 | −0.19 ± 0.13 | −0.53 |
| `loop_coverage` | +0.106 ± 0.009 | +0.089 ± 0.008 | +0.021 ± 0.010 | +0.45 |
| `nondiatonic_share` | −0.081 ± 0.007 | −0.076 ± 0.006 | −0.035 ± 0.007 | −0.49 |
| …excluding borrowed chords | −0.031 ± 0.003 | −0.031 ± 0.003 | −0.012 ± 0.004 | −0.30 |
| `extended_share` | −0.045 ± 0.009 | −0.044 ± 0.008 | −0.005 ± 0.011 | −0.24 |
| `conv_surprisal` corpus surprisal (bits) | −0.135 ± 0.051 | −0.151 ± 0.041 | −0.074 ± 0.043 | −0.13 |

![raw vs adjusted](figures/trends_raw_vs_adjusted.png)

1. **Every measure moves toward simpler between 1975 and 2022, and the intervals exclude zero.**
   The size is moderate: about half a standard deviation for the repetition measures and the
   out-of-key share, and a quarter or less for extended chords and conventionality.
2. **The peak is in the early 1970s.** `stm_w` peaks in 1972, distinct chords in 1975, and the
   out-of-key share in 1972. Loop coverage is lowest in the late 1970s. Before then most measures
   were rising, so this is a post-1975 decline, not a 70-year slide.
3. **Genre mix explains only a small part.** Holding the mix fixed keeps 86% of the `stm_w`
   decline (−0.45 of −0.52), 87% for distinct chords, 94% for the out-of-key share, and 84% for
   loops. Conventionality falls *more* with the mix fixed. P14 will split this properly by
   decade.
4. **The decline happens mostly between artists, not within careers.** Inside artists' own
   catalogues the change is a fifth or less of the total (`stm_w` −0.09 of −0.52, and extended
   chords essentially zero). Newer artists write more repetitive, more diatonic songs than the
   artists they replaced. Established artists don't simplify much as they go. The share of
   variance that is artist-level (ICC) is 0.31 for `stm_w`, 0.33 for distinct chords and 0.32 for
   extended chords.
5. **The out-of-key decline is not just fewer borrowed chords.** Excluding borrowed chords, the
   share still falls by 0.031 (−0.30 SD), so secondary dominants and chromatic chords decline too.

![estimators](figures/estimators.png)

### Within genres (`stm_w`, population average, 1975 → 2022)

| Genre | Change (95% CI) | In SDs | Songs |
|---|---|---|---|
| christian (from 1980) | −0.80 ± 0.21 | −0.89 | 18,796 |
| r&b/soul | −0.78 ± 0.14 | −0.86 | 9,098 |
| pop | −0.75 ± 0.08 | −0.83 | 47,831 |
| electronic | −0.59 ± 0.36 | −0.65 | 7,413 |
| latin | −0.55 ± 0.17 | −0.61 | 21,485 |
| unknown genre | −0.51 ± 0.09 | −0.56 | 58,905 |
| country | −0.41 ± 0.15 | −0.45 | 30,756 |
| folk | −0.38 ± 0.12 | −0.42 | 40,101 |
| jazz | −0.37 ± 0.22 | −0.41 | 3,642 |
| prog | −0.37 ± 0.22 | −0.41 | 3,073 |
| rock | −0.33 ± 0.08 | −0.36 | 39,759 |
| hip hop (from 1994) | −0.29 ± 0.23 | −0.32 | 8,242 |
| gospel (from 1992) | −0.23 ± 0.30 | −0.26 | 1,833 |
| other | −0.20 ± 0.14 | −0.22 | 12,398 |
| alternative | −0.19 ± 0.23 | −0.21 | 60,308 |
| punk | −0.16 ± 0.15 | −0.18 | 23,866 |
| blues | −0.13 ± 0.15 | −0.14 | 3,631 |
| reggae | −0.02 ± 0.31 | −0.02 | 5,919 |
| metal (from 1978) | +0.06 ± 0.20 | +0.06 | 9,301 |
| stage & screen | +0.20 ± 0.21 | +0.22 | 4,551 |

- **Largest declines:** worship/Christian (the move to loop-based congregational songs), R&B/soul
  and pop. Each falls by about 0.8 standard deviations.
- **No detectable change** in metal, reggae, blues, punk or alternative: their intervals include
  zero, or the change is small.
- **Musicals and soundtracks get more complex.** On the spec's question about genres that resist:
  jazz, prog and gospel stay far above average but **still decline**. They resist in level, not
  in direction.

Per-genre panels for the out-of-key share and loop coverage:
[by_genre_nondiatonic_share.png](figures/by_genre_nondiatonic_share.png),
[by_genre_loop_coverage.png](figures/by_genre_loop_coverage.png).

## Caveats

- **These are trends in tabs, not in recordings.** A tab is a noisy transcription (P10). P16
  compares the trends with expert McGill annotations.
- **Recent dates are partly reissue dates** (P09). That biases recent years toward older, more
  complex songs, so the decline is, if anything, understated. P18 re-runs without
  `date_uncertain` songs.
- **The share measures are zero-heavy** and modelled as plain linear shares here. A two-part
  model is a P18 check.
- **The genre-adjusted curve fixes the mix at its 1955–2022 average.** Other reference mixes
  would shift the level but not the shape.
