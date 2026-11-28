# Song explorer (P20)

A static Quarto + Observable JS page: search a song or an artist and see its main 4-chord loop,
most-used chords and six harmony measures, each placed against songs from the same era
(release year ±2).

Build and preview locally:

```bash
make app                      # builds app/data/*.csv (hs.build.app_data), then quarto render app/
python3 -m http.server 8765 --directory app/_site   # open http://127.0.0.1:8765/
```

- **Data** (`app/data/`, generated, not committed): `songs.csv` (106k titled songs, 1955–2022),
  `artists.csv` (11k artists), `era.csv` (era quantiles per measure). These hold derived values
  only. Full chord progressions, chart positions and source IDs are left out on purpose
  (licensing, see DATA.md).
- **Hosting:** the repo is private. Whether to publish it (GitHub Pages or elsewhere) is decided
  in P22.
