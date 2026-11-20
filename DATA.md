# Data sources and terms

Raw data is downloaded by `make data` into `data/raw/` and is **never committed**. Only derived
per-song measures may be published, and only where the source terms allow it.

| Source | License / terms | Version / retrieved | Ingest | Notes |
|---|---|---|---|---|
| Chordonomicon (`ailsntua/Chordonomicon`, Hugging Face) | CC BY-NC 4.0 (from dataset card; full terms to confirm in P02) | TBD (P02) | `hs.ingest.chordonomicon` | Chords come from user-submitted tabs |
| McGill Billboard | TBD (P03) | TBD | `hs.ingest.mcgill` | Expert annotations, ~890 songs, 1958–1991 |
| Billboard Hot 100 history | TBD (P04) | TBD | `hs.ingest.hot100` | Community dataset |
| MusicBrainz | CC0 (core data) | TBD (P09) | TBD | API subset, 1 req/s |

## Citation

Kantarelis, S. et al. (2024). *Chordonomicon: A Dataset of 666,000 Songs and their Chord Progressions.*
