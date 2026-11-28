# Data sources and terms

Raw data is downloaded by `make data` into `data/raw/` and is **never committed**. Only derived
per-song measures may be published, and only where the source terms allow it.

| Source | License / terms | Version / retrieved | Ingest | Notes |
|---|---|---|---|---|
| Chordonomicon (`ailsntua/Chordonomicon`, Hugging Face) | **CC BY-NC 4.0** (dataset card); attribution + non-commercial only | `chordonomicon_v2.csv`, HF revision `f3a8b678`, retrieved 2026-11-20 | `hs.ingest.chordonomicon` | Chords scraped from user-submitted tabs (Ultimate Guitar), so the underlying tab text may carry its own site terms. We publish derived measures only. |
| McGill Billboard (Burgoyne, Wild & Fujinaga) | **CC0**; project asks that public work cite Burgoyne et al. (2011) | billboard-2.0 SALAMI chords + index (Dropbox links on ddmal.ca), retrieved 2026-11-21 | `hs.ingest.mcgill` | Expert annotations, 890 files / 740 unique songs, 1958–1991 |
| Billboard Hot 100 history (`mhollingshead/billboard-hot-100`, GitHub) | **No license file.** Chart positions are Billboard's; used for matching/analysis only, raw rows never redistributed | `all.json`, retrieved 2026-11-21 (repo updated daily) | `hs.ingest.hot100` | 3,564 weekly charts, 1958-08-04 → 2026-11-21 |
| MusicBrainz | **CC0** (core data) | `/ws/2/url` (Spotify artist → MB artist) and `/ws/2/recording` search, retrieved 2026-11-22 → 11-25 | `hs.ingest.musicbrainz` | API subset at ≤1 req/s; 40,000 artist lookups, 27,980 date searches; responses cached (not committed) |
| Spotify oEmbed (`open.spotify.com/oembed`) | Spotify Developer Terms; meant for embedding players. Grey area for bulk use (user decision 2026-11-22) | retrieved 2026-11-23 → 11-24 | `hs.ingest.oembed` | Track titles only, 111,415 songs at ≤1 req/s. Titles used for matching; never redistributed as a dataset |
| Spotify Web API | Spotify Developer Terms | ~620 artist names before the quota block, 2026-11-22 | `hs.ingest.spotify` | Not used further (dev-mode quota) |

## What is published (P22)

| Published | Where | Contents | Licence |
|---|---|---|---|
| Derived per-song measures | GitHub Releases: `harmonic_measures_v1.csv.gz` ([data card](release/DATA_CARD.md)) | Chordonomicon row id, corrected year and flags, genre group, estimated key, main loop, 15 measures, Hot 100 yes/no | CC BY-NC 4.0 |
| Figure data | `report/data/*.csv` | Yearly and decade aggregates behind the article's charts | CC BY-NC 4.0 |
| Explorer data | the site's `explorer-data/` (built by `make explorer`, not committed) | For 106k songs with names: title, artist name, year, genre, key, main loop, top-5 chord shares, 6 measures and era percentiles, Hot 100 yes/no | CC BY-NC 4.0 |

Never published: Chordonomicon chord strings or full numeral sequences, McGill annotations,
Hot 100 weekly rows, peak positions or weeks, and raw Spotify or MusicBrainz responses.

**API request lists and caches** live in `data/raw/spotify/` and `data/raw/musicbrainz/`
(`oembed_targets.txt`, `mb_queries.parquet`, `*.sqlite`). They are not committed. `make fetch`
regenerates them, and `make all` only reads them.

## Citation

Burgoyne, J. A., Wild, J., & Fujinaga, I. (2011). An Expert Ground Truth Set for Audio Chord Recognition and Music Analysis. *ISMIR 2011*.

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

## McGill Billboard notes (P03 profile)

Project page: https://ddmal.ca/research/The_McGill_Billboard_Project_(Chord_Analysis_Dataset)/ (the old ddmal.music.mcgill.ca URL is a 404).
Tables: `data/interim/mcgill_{songs,chords,sections}.parquet`; profile `mcgill_profile.json`.

- **Index:** 1,300 random chart samples; 890 annotated (the rest have blank titles). **740 unique songs**; 131 songs were sampled on more than one chart date (`is_duplicate`, `canonical_id`). Use canonical rows only.
- **Chart years:** 1958–1991. Annotated per decade: 1950s 27, 60s 252, 70s 316, 80s 252, 90s 43. The index also gives `peak_rank` and `weeks_on_chart`.
- **Tonic only, no mode.** `# tonic:` gives a pitch class. Major/minor must be inferred (e.g. tonic-chord quality) for P06 validation. 82 songs change key mid-song; each chord event carries the tonic in force at that point.
- **Chords:** 115,730 chord events (excluding N/&pause), 974 distinct Harte labels, median 120 per song. `.` beats are folded into the previous chord's `beats`; `xN` repeats are expanded; times are interpolated within each line (`start_s`, `dur_s`).
- **Sections:** verse/chorus/intro/bridge/solo/interlude/outro/trans/pre-chorus… (note `prechorus` vs `pre-chorus`, `trans` vs `transition` to normalise later).

## Hot 100 notes (P04 profile)

Tables: `data/interim/hot100_{weekly,songs,artists}.parquet`; profile `hot100_profile.json`.

- **356,387 song-week rows** over 3,564 weeks (13 weeks have 99 entries; one 12-day gap in 1962 when the publication day changed).
- **32,772 charting songs** (keyed by normalised title + credit). By decade of first entry: 1950s 925 (from Aug 1958) · 60s 6,850 · 70s 5,296 · 80s 4,113 · 90s 3,422 · 00s 3,418 · 10s 4,430 · 20s 4,318. 1,195 number ones; median 9 weeks on chart; 2,855 songs re-entered after dropping off (e.g. holiday songs).
- **Peak and weeks are recomputed** from the weekly rows (`peak`, `weeks`), not taken from Billboard's running fields.
- **Artist candidates:** 11,314 distinct credits → 13,925 normalised name candidates (full credit, primary artist, and pieces split on featuring/with/&/and/x/,). Ambiguous splits (e.g. "Earth, Wind & Fire" → "earth") stay as lower-ranked candidates; P09/P11 matching prefers the full credit.
- **Title normalisation** (`hs.textnorm.norm_title`) drops version suffixes (`- Remastered 2009`, `(Live)`, `(From "…")`, `(feat. …)`). It also drops a few real bracketed title parts like "(With You)", but it is applied the same way on both sides of every match.

## Chord parsing notes (P05)

Parser: `hs.build.parse_chords` (both grammars → one interval-set representation). Report: `data/interim/parse_report.json`.

- **Chordonomicon:** 51,994,634 chord tokens, 4,314 distinct, 58 suffixes, all mapped explicitly. Only **1 token unparsed** (`sC`). Sharps are `s`, so `Csus4` = C sus4 while `Cssus4` = C# sus4. About 450k sus tokens would be misread as sharps without this rule. Sixth chords are written `add13` (`Gadd13` = G6). 1,563 tokens end in a bare `/` with no bass; it's ignored.
- **McGill:** 115,730 chord events, 974 distinct Harte labels, **0 unparsed**.
- **Cross-check:** pitch-class sets match music21 for the 21 most common suffixes in all 12 roots, plus slash-bass cases.
- **Triad mix:** Chordonomicon maj 71.2%, min 25.7%, power 1.4%, sus4 0.9%. McGill maj 69.7%, min 22.1%, power 4.3%, sus4 3.0%. Tabs show fewer power and sus chords; to be tested in P16 (different eras).
- **Label granularity:** 3,126 distinct full labels (with extensions and bass) → 211 distinct root + simple labels. 9.4% of Chordonomicon chords are extended (have a 7th or colour tone).

## Titles and release dates (P09)

Output: `data/interim/song_meta.parquet` (679,807 rows, one per Chordonomicon song). Details in
[docs/validation/release_dates.md](docs/validation/release_dates.md).

- **Artist names** for 54.5% of songs (MusicBrainz: 369,011; Spotify API: 1,623). Only the
  40,000 most prolific artists were looked up; 64% of them are linked in MusicBrainz.
- **Titles** for 16.8% (111,415): every song by an artist whose name matches a Hot 100 artist,
  plus a decade-balanced sample of 20,093.
- **Hot 100 match** (exact normalised title + artist): 10,263 songs = 9,361 of 32,772 Hot 100
  songs (29%).
- **Corrected year** `year_corrected` = earliest of the MusicBrainz release date (second-earliest
  distinct release, to ignore one misdated release), the Hot 100 debut and the Chordonomicon date.
  `year_source` says which; `year_shift` = Chordonomicon year − corrected year.
- **`date_checked`** (4.2%): a MusicBrainz or Hot 100 date exists. **`date_uncertain`** (5.2%):
  unchecked and dated >10 y after the artist's median year or >20 y after their 10th-percentile
  year (likely a reissue date).
- Among checked songs, 11.3% of Chordonomicon years were more than a year late, and 10% move to an
  earlier decade. Late decades are hit hardest (see the doc).

## Filters and genre groups (P10)

Output: `data/interim/songs_filtered.parquet` (all 679,807 rows with `drop_reason`). Details in
[docs/validation/filters.md](docs/validation/filters.md).

- Kept: **658,242** (96.8%); 419,455 of them fall in the 1955–2023 window.
- Dropped: 18,005 tabs that share a Spotify track ID with other tabs (mostly different songs on
  a wrong link; Chordonomicon gives them no date), 3,359 with fewer than 8 chord changes, 201
  same-artist duplicates.
- Covers are flagged (`is_cover`, 25,107 of the 108,133 titled songs), not dropped.
- `genre_group`: 19 groups from Spotify artist sub-genres via `config/genre_map.csv` (a derived
  mapping of genre names, committed). 37% of kept songs have no sub-genres (`unknown`).

## Joins and final table (P11)

`data/processed/songs.parquet`: one row per kept song (658,242), 64 columns: measures, key,
metadata, corrected year, genre, flags, Hot 100 and McGill matches. Details and the hand-check
in [docs/validation/joins.md](docs/validation/joins.md).

- Hot 100: 9,343 songs matched (9,294 distinct chart songs), ~99.8% estimated precision.
- McGill: 322 of 740 songs matched; every candidate reviewed by hand.
- 119 Hot 100 songs whose Chordonomicon date was too early now use the MusicBrainz/debut year.
- Not committed (contains titles/artists alongside derived measures); the public release (P22)
  will be derived measures only.
