# Four Chords and the Truth

*Seventy years of harmony in popular music.* Are pop songs getting harmonically simpler?

This project measures chord vocabulary, predictability and out-of-key chord use across ~666k songs
(Chordonomicon) from the 1950s to today. It validates the results against expert annotations
(McGill Billboard) and separates within-genre change from changes in genre mix.

> Status: scaffolding (P01). See [CLAUDE.md](CLAUDE.md) for the build plan and
> [18-harmonic-simplification.md](18-harmonic-simplification.md) for the full spec.

## Quick start

```bash
make setup   # uv sync
make test
make all     # data → build → models → figures → report
```

## Layout

```
src/hs/ingest/   download + tidy raw sources
src/hs/build/    chord parsing, key estimation, Roman numerals, measures, joins
src/hs/models/   trend models, genre-mix decomposition, success analysis
src/hs/viz/      theme + figures
tests/           parser fixtures, key-estimation checks, pinned measures
report/          Quarto visual essay + Observable JS song explorer
data/            raw / interim / processed (gitignored; see DATA.md)
```

## Data and licensing

Raw data is not redistributed. See [DATA.md](DATA.md).
