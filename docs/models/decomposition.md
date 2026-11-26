# Decomposing the change: genre mix and artist turnover (P14)

Code: `hs.models.decomposition` (`uv run python -m hs.models.decomposition`, about 5 minutes).
Data: 410,908 songs dated 1955–2022, all with an artist ID. Results are in
`data/processed/models/decomposition.parquet`.

Both splits work on per-song decade means, the same population-average view as the P13
headline, and **add up exactly** to the observed change (checked to 1e-15). The 95% intervals
come from 200 bootstrap resamples of artists: each artist's songs are reweighted together, so
prolific artists can't make the intervals look tighter than they are. "1950s" means 1955–59
(1,370 songs) and "2020s" means 2020–22.

## The two splits

**Genre shift-share.** The change in the average splits into:
- **within genres:** genres changed, with the mix held at the earlier decade's;
- **genre mix:** the shares moved toward simpler or more complex genres, with each genre's average
  held at the earlier decade's;
- **interaction:** genres that grew also changed.

**Artist turnover** (Melitz–Polanec):
- **continuing artists:** the change among artists with songs in both decades;
- **entry:** how much new artists differ from continuing ones, times their share of songs;
- **exit:** how much departing artists differed from continuing ones, times their share.

## Long run: 1970s → 2020s

![long run](figures/decomp_long_run.png)

Change in each part, 1970s → 2020–22 (95% bootstrap CI):

| Measure | Total | Within genres | Genre mix | Interaction |
|---|---|---|---|---|
| `stm_w` within-song surprisal | **−0.473** [−0.515, −0.430] | **−0.363** [−0.405, −0.329] | −0.032 [−0.118, +0.023] | −0.077 [−0.134, +0.011] |
| `distinct_w` | −1.136 [−1.278, −0.988] | −0.916 [−1.042, −0.788] | −0.122 [−0.325, +0.064] | −0.098 [−0.290, +0.105] |
| `loop_coverage` | +0.096 [+0.088, +0.105] | +0.071 [+0.062, +0.079] | −0.000 [−0.010, +0.025] | +0.026 [+0.001, +0.037] |
| `nondiatonic_share` | −0.076 [−0.083, −0.070] | −0.064 [−0.070, −0.058] | +0.005 [−0.006, +0.013] | −0.017 [−0.027, −0.006] |
| …excluding borrowed | −0.030 [−0.033, −0.027] | −0.026 [−0.030, −0.023] | +0.001 [−0.003, +0.006] | −0.004 [−0.010, −0.000] |
| `extended_share` | −0.053 [−0.062, −0.045] | −0.058 [−0.067, −0.050] | **−0.028** [−0.036, −0.017] | +0.033 [+0.022, +0.040] |
| `conv_surprisal` | −0.115 [−0.167, −0.066] | −0.133 [−0.182, −0.081] | −0.031 [−0.087, +0.034] | +0.049 [−0.013, +0.098] |

| Measure | Total | Continuing artists | Entry (new artists) | Exit (departing artists) |
|---|---|---|---|---|
| `stm_w` | −0.473 | −0.105 [−0.194, −0.015] | **−0.355** [−0.438, −0.286] | −0.013 [−0.076, +0.039] |
| `distinct_w` | −1.136 | −0.328 [−0.564, −0.059] | **−0.748** [−0.965, −0.529] | −0.060 [−0.237, +0.112] |
| `loop_coverage` | +0.096 | +0.023 [+0.002, +0.046] | **+0.068** [+0.050, +0.087] | +0.005 [−0.007, +0.018] |
| `nondiatonic_share` | −0.076 | −0.037 [−0.050, −0.025] | −0.037 [−0.048, −0.024] | −0.002 [−0.011, +0.008] |
| …excluding borrowed | −0.030 | −0.012 [−0.020, −0.006] | −0.017 [−0.022, −0.011] | −0.001 [−0.005, +0.004] |
| `extended_share` | −0.053 | −0.006 [−0.025, +0.009] | −0.032 [−0.046, −0.016] | −0.016 [−0.028, −0.003] |
| `conv_surprisal` | −0.115 | −0.157 [−0.257, −0.069] | **+0.119** [+0.034, +0.202] | −0.076 [−0.150, −0.006] |

1. **The change happens within genres, not through genre mix.** For `stm_w`, 77% of the long-run
   change happens inside genres. The genre-mix part is small (7%) and its interval includes
   zero. The same holds for distinct chords, loops and the out-of-key share. "Rap and EDM pulled
   the average down" doesn't explain it: those genres are too small in this corpus, and the
   genres that *are* big simplified themselves.
2. **The exception is extended chords**, where genre mix is a real, significant part (−0.028).
   That is the jazz and adult-standards share shrinking from the 1950s–60s. Inside genres
   extended chords fall even more (−0.058). The positive interaction (+0.033) means the
   shift in shares and the within-genre changes partly offset each other. Which genres drive that
   hasn't been checked yet.
3. **New artists carry most of the change.** For `stm_w`, 75% of the drop comes from entry, 22%
   from continuing artists and 3% from exit. Loops and distinct chords look the same. This
   matches the within-artist result in P13.
4. **The out-of-key share splits evenly** between continuing artists and entrants. Established
   artists also dropped borrowed and chromatic chords.
5. **Conventionality runs the other way for newcomers.** Over the long run, entrants are *less*
   conventional than continuing artists (+0.119): their progressions are rarer *in the
   corpus*, even though they repeat more *within* a song. Continuing artists became more
   conventional (−0.157). New artists repeat a few chords a lot, but not necessarily the same
   few chords as everyone else.

The 1970s → 2020s "continuing artists" are a small group: 458 artists, 37% of 1970s songs but
only 2.6% of 2020s songs. The decade-to-decade view below is the fairer test of the artist
split.

The genre variant without the `unknown` group gives the same picture (`stm_w`: within −0.358,
mix −0.044 [−0.152, +0.032]; `split == "genre_known_only"` in the parquet).

## Decade by decade (`stm_w`)

![genre split by decade](figures/decomp_genre_stm_w.png)

![artist split by decade](figures/decomp_artist_stm_w.png)

| Decades | Total | Within genres | Genre mix | Continuing | Entry | Exit |
|---|---|---|---|---|---|---|
| 1955–59 → 60s | +0.057 [−0.093, +0.181] | +0.159 | **−0.162** | +0.071 | −0.022 | +0.008 |
| 60s → 70s | −0.003 [−0.068, +0.047] | +0.025 | **−0.045** | +0.065 | −0.035 | −0.034 |
| 70s → 80s | **−0.082** [−0.122, −0.047] | −0.070 | −0.013 | −0.023 | **−0.062** | +0.003 |
| 80s → 90s | **−0.042** [−0.074, −0.011] | −0.021 | −0.029 | +0.022 | **−0.045** | −0.019 |
| 90s → 2000s | **−0.067** [−0.086, −0.047] | **−0.065** | +0.001 | −0.006 | **−0.054** | −0.007 |
| 2000s → 10s | **−0.197** [−0.209, −0.183] | **−0.169** | −0.013 | **−0.085** | **−0.110** | −0.002 |
| 2010s → 2020–22 | **−0.084** [−0.097, −0.071] | **−0.059** | −0.019 | **−0.041** | −0.009 | **−0.035** |

Bold = the 95% interval excludes zero.

- **Before 1970 there is no net change, but parts cancel.** Genres themselves got more complex
  (within +0.16 in the late 1950s → 1960s), while the mix moved away from jazz and standards
  toward rock, country and folk (mix −0.16). The late-1960s peak is rock and soul getting more
  harmonically adventurous while the jazz era faded.
- **From the 1970s to the 2000s the decline is steady and modest** (−0.04 to −0.08 per decade),
  each time mainly through new artists.
- **The 2000s → 2010s is the big step** (−0.197, about 40% of the whole post-1970s decline). It
  is the one decade where **continuing artists simplify almost as much as entrants**
  (−0.085 vs −0.110). Something changed across the field, not just in who was writing. Loop-based
  production, streaming-era songwriting and worship music's turn to loops (P13) are candidate
  explanations that fit the timing; none of them is tested here.
- **In the 2010s → 2020s step, entry contributes nothing** (−0.009). The decline comes from
  continuing artists (−0.041) and from more complex artists leaving (−0.035). The newest artists
  are about as predictable as the artists already there, which fits the flattening after about
  2018 seen in P12.
- **Genre mix is small and mostly negative after 1970** (−0.01 to −0.03 per decade). It never
  explains more than a fraction of a decade's change.

## Caveats

- **Decade means are per song,** so decades with more songs (the 2010s) dominate a decade-pair
  comparison only through their own mean, not their size.
- **"Continuing artist" means having songs in both decades of the corpus**, not a career in the
  real world. Tab coverage of an artist's older songs can be thin.
- **The 1950s and 2020s ends are short** (5 and 3 years) and noisy.
- **Reissue-dated songs** (P09 `date_uncertain`) can make a new-looking "entrant" out of an old
  song; P18 re-runs this without them.
