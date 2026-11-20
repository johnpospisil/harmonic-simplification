# Data sources and terms

Raw data is downloaded by `make data` into `data/raw/` and is **never committed**. Only derived
per-song measures may be published, and only where the source terms allow it.

| Source | License / terms | Version / retrieved | Ingest | Notes |
|---|---|---|---|---|
| Chordonomicon (`ailsntua/Chordonomicon`, Hugging Face) | **CC BY-NC 4.0** (dataset card); attribution + non-commercial only | `chordonomicon_v2.csv`, HF revision `f3a8b678`, retrieved 2026-11-20 | `hs.ingest.chordonomicon` | Chords scraped from user-submitted tabs (Ultimate Guitar), so the underlying tab text may carry its own site terms. We publish derived measures only. |
| McGill Billboard | TBD (P03) | TBD | `hs.ingest.mcgill` | Expert annotations, ~890 songs, 1958–1991 |
| Billboard Hot 100 history | TBD (P04) | TBD | `hs.ingest.hot100` | Community dataset |
| MusicBrainz | CC0 (core data) | TBD (P09) | TBD | API subset, 1 req/s |

## Citation

Kantarelis, S. et al. (2024). *Chordonomicon: A Dataset of 666,000 Songs and their Chord Progressions.*

## Chordonomicon notes (P02 profile)

Profile: `data/interim/chordonomicon_profile.json`. Parquet: `data/interim/chordonomicon.parquet` (80 MB).

- **679,807 rows**, 10 columns: `id, chords, release_date, genres, decade, rock_genre, artist_id, main_genre, spotify_song_id, spotify_artist_id`. Added: `release_year`, `date_precision`, `spotify_genres` (pipe-joined).
- **No song title or artist name.** `artist_id` is an anonymized label (`artist_N`). Titles must come from Spotify IDs (via the Spotify API, or MusicBrainz URL relations).
- **Missing data:** release date 37.9%, Spotify song ID 35.2%, `main_genre` 48.2% (28.6% among dated songs). Every dated song has a Spotify ID.
- **Date precision:** 382,936 day, 961 month, 38,284 year-only. 11% are `-01-01` (likely year-only padded).
- **Dated songs by decade:** 1950s 1.4k · 60s 8.2k · 70s 16k · 80s 18k · 90s 40k · 00s 87k · 10s 172k · 20s 79k. Early decades are thin, and Spotify dates may be remaster dates (to fix in P09).
- **Chords:** median 71 chord tokens per song (1st–99th pct 10–201). 58% have section tags (verse, chorus, intro, outro, bridge, instrumental, interlude, solo). Vocabulary is 4,314 distinct tokens. Sharps are spelled `s` (`Fs`, `Csmin`); qualities are `min`, `7`, `maj7`, `sus4`, `add9`, `add13`, `no3d`, with slash bass (`A/Cs`).
- **Duplicates:** 9,961 repeated Spotify song IDs, 2,608 identical chord strings (handled in P10).
- **Genres:** `main_genre` has 12 values (pop, rock, country, alternative, pop rock, punk, metal, rap, soul, jazz, reggae, electronic). No R&B, gospel, prog or EDM as top-level genres, so those must be derived from `spotify_genres` (sub-genres).
