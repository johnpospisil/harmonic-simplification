# Final figures (P19)

Built by `make figures` (`uv run python -m hs.viz.figures`, about 30 s). The theme is in
`src/hs/viz/theme.py`.

Each figure comes as a PNG (200 dpi) and an SVG. The values it plots are in `report/data/<name>.csv`,
which the article (P21) uses for its interactive versions. The CSVs hold derived aggregates only:
no chords, titles or raw chart rows.

| File | Shows | From |
|---|---|---|
| `hero` | How surprising each next chord is (within-song surprisal) by year: all songs with 95% CI, plus pop, rock, country, R&B/soul and alternative | P13 |
| `axis_loop` | Share of songs whose main loop is I–V–vi–IV (any rotation), by decade | P15 |
| `vocabulary` | The 24 most common Roman numerals × decade: cell = % of chord changes, shade = relative to the row's peak | computed here |
| `decomposition` | Decade-to-decade change split into within-genre, genre-mix and interaction parts, plus 1970s→2020–22 | P14 |
| `minor_key` | Minor-key share for all songs and Hot 100 songs, vs Schellenberg & von Scheve (2012) | P15 |
| `validation` | McGill expert annotations vs tabs: 1958–91 trend, and per-song differences in SD units | P16 |
| `verse_chorus` | Songs whose verse and chorus use exactly the same chords, by decade | P18 |
| `success_era` | % change in weeks on the Hot 100 per +1 SD of surprisal, by debut era: all hits vs within artist | P17 |

**Palette:** the dataviz reference instance, checked with its validator (light mode, 6 slots, all
checks pass). Green, yellow and pink fall below 3:1 contrast on white, so every line that uses
them is labelled directly. Text always uses the ink colours, never a series colour. The heatmap
uses a single blue ramp.
