# Exploratory data analysis (P12)

Data: `data/processed/songs.parquet`, the 419,455 kept songs dated 1955–2023. Code: `hs.eda`
(`uv run python -m hs.eda`). Tables are in [tables/](tables/) and figures in [figures/](figures/).

These are descriptive patterns only. No model, no controls, no uncertainty. P13 (trend models),
P14 (genre mix) and P18 (robustness) decide what holds up.

Two weightings are used throughout:
- **per song:** every tab counts once.
- **artist-balanced:** each artist counts once per year.

## Coverage

![coverage](figures/coverage.png)

- **The corpus is heavily weighted to recent years.** There are about 1,700 songs a year in the
  1970s and over 25,000 in 2020. The 1955–59 years have 1,370 songs in total.
- **2023 is incomplete:** 8,551 songs, against 20,608 in 2022. It behaves differently (see
  below).
- **Genre is known for ~95% of songs before 1990**, falling to 73% in the 2020s, because newer
  artists are often untagged.
- **Checked dates** (MusicBrainz or Hot 100) cover most 1950s songs but under 5% after 2000,
  where the reissue-date problem is largest (P09).

## Trends in the six focus measures

![trends](figures/trends.png)

Decade means, per song (artist-balanced values are within ~0.05 of these; see
`tables/focus_by_decade_weighting.csv`):

| Measure | 1950s | 1960s | 1970s | 1980s | 1990s | 2000s | 2010s | 2020s |
|---|---|---|---|---|---|---|---|---|
| `stm_w`: within-song surprisal (bits) | 2.65 | 2.69 | 2.70 | 2.62 | 2.58 | 2.51 | 2.33 | 2.26 |
| `distinct_w`: distinct chords / 32-chord window | 6.63 | 6.46 | 6.55 | 6.23 | 5.96 | 5.74 | 5.43 | 5.46 |
| `nondiatonic_share` | 0.139 | 0.158 | 0.171 | 0.159 | 0.145 | 0.127 | 0.099 | 0.097 |
| `loop_coverage` | 0.559 | 0.531 | 0.500 | 0.509 | 0.526 | 0.537 | 0.566 | 0.591 |
| `extended_share` | 0.273 | 0.181 | 0.159 | 0.115 | 0.103 | 0.083 | 0.074 | 0.103 |
| `conv_surprisal`: corpus surprisal (bits) | 3.01 | 2.93 | 3.11 | 3.07 | 3.01 | 2.98 | 2.90 | 2.98 |

What the raw data shows:

- **There are two eras, not one steady slide.** Most measures rise or hold from the late 1950s
  to a peak around 1968–1978, then fall:
  - `stm_w` goes from 2.77 at its 1968 peak to 2.23 by 2020.
  - Distinct chords per window go from about 6.8 to 5.4.
  - The non-diatonic share goes from 0.19 to 0.10.
  - The share of the song spent in its main loop does the opposite. It falls to 0.49 around 1977,
    then climbs to 0.60.
  So the "simplification" story, if it holds, is a post-1975 story. The 1960s were getting
  *more* complex.
- **The drop is moderate in per-song terms.** From the 1970s to the 2020s `stm_w` falls by
  0.44 bits, about half of the per-song standard deviation (0.91). Simple and complex songs
  exist in every decade (see the distribution figure).
- **The decline is fastest in 2005–2015**, then flattens from about 2018.
- **The two weightings agree closely**, so prolific artists don't drive the trend.
- **Extended chords** (7ths and up) fall steadily from 27% of chords in the late 1950s, which is
  partly the jazz-heavy early corpus, to 7% around 2012. They then rise again to about 10–11% by
  2020. That late rise is worth watching in P13–P18: it could be a real style shift (R&B and
  neo-soul colour chords in pop), or tabbers writing more detail.
- **Conventionality** (`conv_surprisal`, how predictable a song's progressions are from the whole
  corpus) moves much less than within-song repetition, and doesn't fall steadily. Songs have
  become more repetitive internally more than they have converged on the same progressions.

### The 2023 jump is a collection artefact, not music

Every measure moves sharply in 2023 alone: `stm_w` goes from 2.23 to 2.37. The jump appears in
every genre at once (pop 2.19 → 2.39, folk 2.23 → 2.44, country 2.04 → 2.13). With 2023 only
partly collected, the songs tabbed early are a different selection. **Recommendation: end
trend models at 2022, or down-weight 2023.**

## Distributions

![distributions](figures/distributions.png)

The spread within each decade is much larger than the shift between decades, for every measure.
The non-diatonic, extended and chromatic shares are zero for most songs (median non-diatonic
share 0.03; 90th percentile 0.36), so they need models that handle many zeros, or a split into
"any / how much".

## By genre

![genres](figures/genres_stm_w.png)

Decade means of `stm_w` (shown for decades with at least 150 songs):

| Genre | 1960s | 1970s | 1980s | 1990s | 2000s | 2010s | 2020s |
|---|---|---|---|---|---|---|---|
| pop | 2.98 | 2.91 | 2.81 | 2.80 | 2.70 | 2.33 | 2.23 |
| r&b/soul | 2.70 | 2.88 | 2.81 | 2.77 | 2.49 | 2.26 | 2.14 |
| latin | 2.94 | 2.88 | 2.86 | 2.73 | 2.65 | 2.52 | 2.43 |
| christian | | | 3.17 | 3.05 | 2.74 | 2.42 | 2.31 |
| country | 2.30 | 2.35 | 2.43 | 2.37 | 2.29 | 2.12 | 2.02 |
| folk | 2.48 | 2.59 | 2.54 | 2.45 | 2.36 | 2.28 | 2.28 |
| rock | 2.74 | 2.78 | 2.65 | 2.62 | 2.59 | 2.52 | 2.50 |
| alternative | | 2.46 | 2.34 | 2.47 | 2.43 | 2.26 | 2.25 |
| punk | | 2.46 | 2.31 | 2.39 | 2.42 | 2.29 | 2.28 |
| metal | | | 2.56 | 2.63 | 2.63 | 2.59 | 2.56 |
| jazz | 3.52 | 3.34 | 3.58 | 3.22 | 3.08 | 2.96 | 3.07 |
| prog | | 3.01 | 2.76 | 2.58 | 2.50 | 2.62 | 2.72 |
| stage & screen | | 2.61 | 2.81 | 2.83 | 3.06 | 2.92 | 2.89 |
| gospel | | | | 2.79 | 2.84 | 2.80 | 2.61 |
| hip hop | | | | | 1.90 | 1.68 | 1.67 |
| electronic | | | | 2.27 | 2.28 | 2.07 | 2.00 |

- **The decline is within genres, not just genre mix.** It is clearest in pop (−0.75 bits,
  1960s → 2020s), R&B/soul, Christian (worship music's shift to loop-based songs), Latin and,
  after 1980, country.
- **Some genres resist:** metal is flat, and rock and punk barely move after 1980. Prog, stage &
  screen, and gospel stay well above average. Jazz is highest throughout but also drifts down.
  This matches the spec's question about which genres resist simplification.
- **Genre mix matters too.** The simplest groups (hip hop at ~1.7, electronic, reggae, country)
  grow, while rock, the most complex large group in the 1970s, falls from 37% to 4% of songs
  (`tables/genre_mix_by_decade.csv`). P14 will split the two effects apart.
- Small genre-decade cells are noisy. Treat the lines in the figure as rough.

Two more figures show the same panels for the non-diatonic share and loop coverage:
[genres_nondiatonic_share.png](figures/genres_nondiatonic_share.png),
[genres_loop_coverage.png](figures/genres_loop_coverage.png).

## How the measures relate

![correlations](figures/correlations.png)

- **Repetition / vocabulary family:** `stm_w`, `lz_w` (ρ 0.97), `distinct_w` (0.85) and
  `loop_coverage` (−0.79) are nearly interchangeable. Reporting `stm_w` with `distinct_w` and
  loop coverage as easy-to-explain companions loses little.
- **Harmonic-colour family:** the non-diatonic, chromatic, borrowed and secondary shares, and to
  a lesser extent `extended_share`, correlate with each other (ρ 0.2–0.9) but only moderately with
  the repetition family (ρ 0.3–0.55). These are different dimensions of "complexity", and the
  article should keep them apart.
- **Song length is not a hidden driver:** `n_changes` has ρ ≈ 0 with `stm_w` (0.03) and the
  windowed measures, so the 32-chord windowing does its job. The unwindowed `distinct_chords`
  still correlates with length (0.28), as expected.
- `h2_w` (plug-in conditional entropy) relates only weakly to everything else (ρ ≤ 0.63, and
  −0.12 with conventionality). This confirms the P08 decision to drop it as the headline.

## Things for later prompts

1. End the trend window at 2022 (or flag 2023) because of the incomplete final year.
2. Model the zero-heavy share measures as "any / how much", or use fractional/hurdle models.
3. The late rise in extended chords (2016–2022) deserves its own look in P13–P18.
4. The two-era shape (rise to the 1970s, then decline) means a straight-line year term would be
   wrong. Splines, as planned, are needed.
5. Dropping `date_uncertain` songs makes recent years slightly simpler (2020: 2.19 vs 2.23),
   which fits the P09 finding that reissue dates mask the trend.
