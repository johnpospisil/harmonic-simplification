# Loops and minor key (P15)

Code: `hs.models.loops` (`uv run python -m hs.models.loops`). Data: 410,908 songs, 1955–2022.
Shares come with artist-clustered 95% CIs. Tables are in `data/processed/models/loops_*.parquet`
and `minor_*.parquet`.

## How loops are identified

P08 finds each song's **main 4-chord cycle** (rotation-invariant) and the share of the song's
chord changes it covers. For P15 the cycle is normalised further:
- **Chord detail is dropped:** `V7` → `V`, `bVImaj7` → `bVI`, `I5`/`Isus4` → `I`. Secondary
  dominants (`V/V`) are kept as they are and never join a family.
- **Minor-key loops are renumbered from the relative major.** So i–bVI–bIII–bVII and I–V–vi–IV
  are the *same* loop (decision 2026-11-22), and so are their rotations: vi–IV–I–V, IV–I–V–vi
  and so on.

A song is **loop-based** when its main loop covers **at least 50%** of its chord changes.
Thresholds of 40%, 60% and 75% are shown for sensitivity.

Named families:

| Family | Pattern (relative-major numbering, any rotation) |
|---|---|
| I–V–vi–IV ("axis") | I V vi IV, which includes vi–IV–I–V and minor-key i–bVI–bIII–bVII |
| I–vi–IV–V ("doo-wop") | I vi IV V |
| I–bVII–IV (Mixolydian) | any 4-cycle using exactly I, bVII and IV |
| i–bVII–bVI–V (Andalusian) | minor i bVII bVI V (= vi V IV III) |
| two-chord vamp | any 4-cycle with only two different chords (I–IV–I–IV, i–bVII–i–bVII…) |

## Loop-based songs

![loops](figures/loops.png)

| Decade | % loop-based (≥50%) [95% CI] | ≥40% | ≥60% | ≥75% |
|---|---|---|---|---|
| 1955–59 | 55.5 [50.0, 61.0] | 68.3 | 44.1 | 29.1 |
| 1960s | 49.9 [47.6, 52.2] | 64.8 | 36.7 | 21.1 |
| 1970s | **45.4** [43.8, 47.1] | 61.4 | 31.4 | 17.1 |
| 1980s | 47.0 [45.6, 48.3] | 63.9 | 32.0 | 16.9 |
| 1990s | 50.6 [49.7, 51.4] | 66.8 | 35.3 | 19.2 |
| 2000s | 52.1 [51.5, 52.6] | 68.7 | 36.4 | 20.2 |
| 2010s | 56.6 [56.2, 56.9] | 72.2 | 41.6 | 25.2 |
| 2020–22 | **60.2** [59.7, 60.7] | 74.5 | 46.4 | 30.1 |

- **The share is U-shaped, and the result doesn't depend on the threshold.** It is lowest in the
  1970s, back to the 1950s level by the 2010s, and highest in 2020–22. At every threshold the
  2020s are above the 1970s, by 13–15 percentage points.
- **The 1950s are loop-heavy for a different reason.** Their main "loops" are mostly blues and
  rock-and-roll I–IV–I–V shapes: 20% of all 1955–59 songs have I–IV–I–V as their main loop.
  Since 2010 the leading loop is I–V–vi–IV. "Built on a repeating cycle" is old. *Which* cycle
  has changed.

## Loop families

Share of **all** songs whose main loop is in the family:

| Decade | I–V–vi–IV | I–vi–IV–V | I–bVII–IV | i–bVII–bVI–V | two-chord vamp |
|---|---|---|---|---|---|
| 1955–59 | 0.1% | 2.8% | 1.1% | 0.4% | 24.1% |
| 1960s | 0.3% | 4.1% | 1.7% | 0.4% | 29.1% |
| 1970s | 0.9% | 1.8% | 2.2% | 0.3% | 28.0% |
| 1980s | 1.8% | 2.6% | 1.9% | 0.5% | 26.1% |
| 1990s | 2.9% | 3.0% | 1.6% | 0.5% | 22.9% |
| 2000s | 5.4% | 3.1% | 1.1% | 0.5% | 19.8% |
| 2010s | 8.1% | 3.0% | 0.8% | 0.4% | 17.4% |
| 2020–22 | **8.5%** | 3.1% | 0.8% | 0.4% | **15.4%** |

Most common main loops among loop-based songs, as a share of each decade's songs:

| Decade | 1st | 2nd | 3rd |
|---|---|---|---|
| 1955–59 | I–IV–I–V 19.9% | I–V–I–V 5.6% | I–IV–I–IV 5.0% |
| 1960s | I–IV–I–V 12.0% | I–IV–I–IV 5.5% | I–V–I–V 3.5% |
| 1970s | I–IV–I–V 8.5% | I–IV–I–IV 4.8% | I–V–I–V 2.6% |
| 1980s | I–IV–I–V 6.4% | I–IV–I–IV 4.1% | I–V–I–V 2.2% |
| 1990s | I–IV–I–V 6.6% | I–IV–I–IV 4.2% | I–V–I–V 2.3% |
| 2000s | I–IV–I–V 4.7% | I–IV–I–IV 3.6% | **I–V–vi–IV 3.4%** |
| 2010s | **I–V–vi–IV 5.5%** | I–IV–I–IV 3.6% | I–IV–I–V 3.5% |
| 2020–22 | **I–V–vi–IV 6.1%** | I–IV–I–IV 3.5% | I–IV–I–V 2.8% |

- **The I–V–vi–IV family went from almost absent to about 1 song in 12.** It was 0.1% in the late
  1950s, rose steadily from the 1980s, and reached 8.5% by 2020–22. Since the 2010s it has been
  the single most common main loop.
- **The doo-wop loop** spikes in the early 1960s (about 9% around 1962), as expected, then
  settles near 3%.
- **Two-chord vamps decline** from about 30% in the late 1960s to 15%. So the rise in
  loop-based songs is not songs collapsing onto two chords. It is four-chord cycles,
  increasingly the same one, replacing other patterns. That fits P13–P14: more repetition,
  but the I–V–vi–IV cycle uses four distinct chords.
- **The Mixolydian and Andalusian loops are rare throughout** (≤2.2% and ≤0.5%).

## Minor key

![minor key](figures/minor_key.png)

| Decade | All songs [95% CI] | High-confidence keys only | Songs on the Hot 100 |
|---|---|---|---|
| 1955–59 | 8.4% [6.2, 10.5] | 7.4% | 2.3% |
| 1960s | 11.6% [10.4, 12.8] | 10.3% | 6.7% |
| 1970s | 15.3% [14.3, 16.3] | 14.0% | 15.5% |
| 1980s | 21.6% [20.5, 22.7] | 20.3% | 22.4% |
| 1990s | 19.3% [18.6, 19.9] | 17.7% | 22.7% |
| 2000s | 22.9% [22.4, 23.4] | 21.1% | 25.1% |
| 2010s | 24.5% [24.2, 24.9] | 22.3% | **36.9%** [33.4, 40.4] |
| 2020–22 | 24.0% [23.5, 24.5] | 21.5% | 36.0% [29.8, 42.2] |

- **The minor-key share roughly triples** across the corpus (8% → 24%). On the Hot 100 it rises
  from 2% to 36–37%.
- **Since the 1990s, charting songs are more often minor than the corpus as a whole.** The gap is
  biggest in the 2010s (37% vs 25%). The Hot 100 minor share peaks around 2017 (44%, 3-year mean)
  and eases back to about 34% by 2021–22.
- **Excluding low-confidence keys** lowers every decade by 1–3 points but doesn't change the trend.

### How accurate is the mode estimate?

On McGill songs with a clear mode, cross-validated (P06): **92.9% agreement** (718 songs).
- 80% of minor songs are called minor; 4.4% of major songs are called minor.
- The estimated minor share (17.5%) matches the true share (17.4%) almost exactly at McGill's
  base rate.
- The errors are unequal, though, so when the true minor share is high the estimate
  **understates** it. A Rogan–Gladen correction for these error rates is shown for the comparison
  below.

### Comparison with Schellenberg & von Scheve (2012)

Their sample: the top 40 recordings of each year's Billboard year-end Hot 100 for 1965–69,
1975–79, 1985–89, 1995–99 and 2005–09 (1,010 recordings). Mode was judged **by ear** by two
trained assistants as the mode of the tonic triad; they consulted scores where needed and
excluded 9 indeterminate songs (*Psychology of Aesthetics, Creativity, and the Arts* 6(3),
196–203, doi:10.1037/a0028024; Table 2).

We rebuilt their sample from the weekly Hot 100: the 40 songs with the most chart points
(Σ 101 − rank) in each calendar year. This approximates Billboard's year-end ranking. We then
matched those songs to our tabs (61–80 of 200 per block).

| Years | Theirs: % minor | Ours, same top 40 (matched) [95% CI] | Ours, error-corrected | Matched songs |
|---|---|---|---|---|
| 1965–69 | 15.0 | 11.7 [4.5, 18.9] | 9.7 | 77 |
| 1975–79 | 24.9 | 23.8 [14.5, 33.1] | 25.6 | 80 |
| 1985–89 | 22.0 | 16.2 [8.1, 24.3] | 15.7 | 80 |
| 1995–99 | 37.3 | 47.5 [35.0, 60.0] | 57.1 | 61 |
| 2005–09 | **57.5** | **36.6** [25.4, 47.8] | 42.6 | 71 |

- **For 1965–1999 the two agree:** their figure lies inside our 95% interval in all four blocks.
  Both show the same rise, from about 15% minor in the late 1960s to about 40% by the late
  1990s. Their figures come from listening to recordings and ours from user-submitted chord
  tabs, so the agreement supports both the tab corpus and our key estimate.
- **2005–09 is the exception.** We find 37% minor; they found 57.5%, outside our interval. Two
  checks:
  - **Sample selection doesn't explain it.** The 129 unmatched songs are ordinary pop, rock and
    R&B hits ("Love Story", "Breakaway", "Poker Face", "Far Away"). They are missing because
    our title coverage has gaps, not because of genre.
  - **Major/minor ambiguity explains part of it.** 10% of the matched 2005–09 songs loop
    I–V–vi–IV, which is as easily heard in the relative minor (vi–IV–I–V). Our estimator calls
    71% of those major. Counting every one of them as minor raises our 2005–09 figure to 44%.
    That is closer, but still below 57.5%.

  The rest is plausibly the definition, though this isn't tested. A listener judges the
  *tonic triad* of a recording, which can depend on the bass, the melody and where phrases come
  to rest. A tab gives only the chord labels. Loop-based
  pop that cycles a major key's chords around its vi is exactly where those disagree.

## Caveats

- **Loops are tab loops.** A tab writer who notates one pass of a repeated section and writes
  "repeat" makes a song look less loop-based. Whether that habit changed over time hasn't been checked;
  the P16 McGill comparison is the check on it.
- **"Main loop covers ≥50%" is a choice.** The full threshold table shows the shape doesn't
  depend on it.
- **The year-end top 40 is rebuilt from weekly charts by calendar year.** Billboard's real
  year-end chart uses its own tracking year and formula, so some songs differ.
- **Matched top-40 samples are small** (61–80 songs per block), hence the wide intervals.
