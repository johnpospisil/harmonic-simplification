# Four Chords and the Truth

*Seventy years of harmony in popular music, from 400,000 chord charts.*

Has pop harmony become simpler? We turned 410,908 fan-written chord charts (1955–2022, from the
[Chordonomicon](https://huggingface.co/datasets/ailsntua/Chordonomicon) dataset) into Roman
numerals and measured how predictable each song's harmony is. We also measured how many
different chords each song uses and how much of it is one repeating loop.

**Read the article and search for a song:** <https://johnpospisil.github.io/harmonic-simplification/>

## Findings

- **Harmony became more predictable after the mid-1970s.** Chord surprise (how hard the next
  chord is to guess from the song so far) peaked in 1972. It fell 0.52 bits (about half a
  standard deviation) from 1975 to 2022. Before then it had been rising.
- **It happened inside genres** (77% of the 1970s→2020s change), not through a shift in genre
  mix. It was carried mostly by new artists (75%).
- **The biggest step was the 2000s→2010s.** In that decade continuing artists simplified too,
  the I–V–vi–IV loop spread (0.1% of songs in the late 1950s, 8.5% by 2020–22), and verses and
  choruses converged: 33% now use exactly the same chords, against 16% in the 1970s–80s.
- **Minor keys roughly tripled** (8% → 24% of songs; 2% → 37% of Hot 100 songs).
- **Since 2005, more predictable hits stay on the Hot 100 longer.** This is an association, not
  a cause.
- **Checks:**
  - Tabs agree with expert transcriptions (McGill Billboard, 1958–1991) on the headline measure.
  - 32 of 36 robustness checks pass a pre-set rule.

*Simpler is not worse.* These measures describe harmony, not quality.

## Reproduce

```bash
make setup     # uv sync (Python 3.12)
make all       # data → build → eda → models → figures → explorer → report (no API calls)
make test      # 250+ tests
make release   # release/harmonic_measures_v1.csv.gz (derived measures)
```

`make all` rebuilds everything from the raw downloads plus the cached API responses in
`data/raw/`. A clean rebuild took 21 minutes on a laptop and reproduces every number exactly. The API jobs (Spotify oEmbed titles and
MusicBrainz artists and release dates, about 1 request per second) run only through
`make fetch`, which takes about 20 hours from empty caches. Without those caches the pipeline
still runs, but with fewer names and corrected dates.

Requirements: [uv](https://docs.astral.sh/uv/), [Quarto](https://quarto.org) ≥ 1.4, about 3 GB
of disk.

## Derived data

`harmonic_measures_v1.csv.gz` (GitHub Releases) has per-song measures for 658,242 songs,
licensed CC BY-NC 4.0. See [release/DATA_CARD.md](release/DATA_CARD.md). Raw chord charts, chart
data and API responses are not redistributed. See [DATA.md](DATA.md).

## Layout

```
src/hs/ingest/   download and tidy the raw sources; cached API clients
src/hs/build/    chord parsing, key estimation, Roman numerals, measures, metadata, filters, joins
src/hs/models/   trends, decomposition, loops and minor key, McGill validation, success, robustness
src/hs/viz/      theme and final figures
src/hs/eda.py    exploratory analysis (docs/eda/)
src/hs/release.py  the public derived-measures file
tests/           parser fixtures, key estimation, pinned measures, model checks on simulated data
docs/            validation notes, EDA, one write-up per model, review packet, post drafts
report/          Quarto site: the article (index.qmd) and the song explorer (explorer.qmd)
config/          genre map (hand-reviewable)
```

Detailed write-ups: [trends](docs/models/trends.md) ·
[decomposition](docs/models/decomposition.md) · [loops and minor key](docs/models/loops_minor.md) ·
[McGill validation](docs/models/mcgill_validation.md) · [success](docs/models/success.md) ·
[robustness](docs/models/robustness.md).

## Citation and licences

- **Code:** MIT.
- **Derived data:** CC BY-NC 4.0.
- **Please cite:**
  - Kantarelis et al. (2024), *Chordonomicon*
  - Burgoyne, Wild & Fujinaga (2011), *McGill Billboard*
