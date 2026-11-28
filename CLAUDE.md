# CLAUDE.md — Harmonic Simplification (Project 18)

Spec: [18-harmonic-simplification.md](18-harmonic-simplification.md). Working title: *Four Chords and the Truth*.

## Working agreement
- Work through the prompts below **one at a time, in order**. The user triggers each one (e.g. "do P05").
- After each prompt: (1) list the **deliverables** (files created/changed, tests run with pass/fail counts, key numbers, figures), (2) give anything surprising in the data, (3) ask **clarifying questions** that affect the next prompt.
- Mark finished prompts as `- [x] ✅ DONE! **Pxx: …** _Done YYYY-MM-DD: one-line result_`. Add "✅ DONE" to a phase heading once all its items are done.
- Python via `uv`; package lives in `src/hs/`; tests in `tests/` (pytest). Raw data in `data/raw/` (gitignored), intermediate in `data/interim/`, final tables in `data/processed/` (parquet).
- **Licensing:** never commit or publish raw Chordonomicon / McGill / chart data. Publish derived per-song measures only, subject to the license check in P02–P04.
- Don't frame simpler as worse. Simplicity is a characteristic, not a judgement.

## Decisions (2026-11-20)
- **Git:** GitHub repo; commit after each completed prompt.
- **Release dates (P09):** MusicBrainz API (1 req/s) on a subset only, meaning charted songs plus a stratified sample of ~20–50k. Use it to estimate how wrong the dates are, then correct or flag the rest. No full dump.
- **Modeling (P13):** Python only (statsmodels MixedLM or variance-components equivalent; check fits on a subsample). No R.
- **Explorer (P20):** Quarto + Observable JS, static, GitHub Pages.
- **Chordonomicon license:** CC BY-NC 4.0, so non-commercial use with attribution only.
- **Titles/artists (2026-11-20):** Chordonomicon has none. Fetch them from the **Spotify Web API** (`/tracks`, 50 IDs per call) using credentials in a gitignored `.env` (`SPOTIFY_CLIENT_ID`, `SPOTIFY_CLIENT_SECRET`). Do this in P09, alongside the MusicBrainz date work.
- **Spotify batch blocked (2026-11-21):** `/tracks?ids=` returns 403 for our dev-mode app, but single `/tracks/{id}` works. P09 is **artists-first**: look up all unique Spotify artist IDs, match names to Hot 100 artists, then single-track lookups only for charted artists plus a random sample. Cache every request so the job can resume; back off on 429 `Retry-After`.
- **Chord parsing (2026-11-21):** our own lightweight parser (not music21; checked against fixtures plus a music21 sample). Power chords (`5`, `no3d`) are their own `power` class: in key by root, ignored for mode. Keep full detail (`label_full`) for vocabulary and extended-chord share; predictability and loop measures use `label_simple` (triad class + 7th type).
- **Key estimation (2026-11-21):** count each chord change once (consecutive repeats collapsed) in both datasets; McGill timing-weighted only as a side check. McGill mode = major/minor tonic-chord majority (close calls left out of the mode check). Compare Krumhansl–Kessler, Temperley and a McGill-learned profile (5-fold CV), keep the best. One key per song with a poor-fit flag; songs that change key are scored against both their opening and their most-used tonic.
- **Low-confidence keys (P06):** `key_margin < 0.387` sets `key_low_conf`. These songs are kept in the main analysis (low confidence is more common later and in metal/electronic/rap), and P18 re-runs key-dependent measures without them.
- **Roman numerals (2026-11-22):** minor keys are numbered from the minor tonic (i–bVI–bIII–bVII), and P15 loop detection treats a loop and its relative-key rotation as the same loop. Minor diatonic = natural minor or harmonic minor (so V and vii° count). Categories: diatonic → secondary dominant (non-diatonic major/dominant chord resolving down a fifth to a diatonic non-tonic chord, e.g. V7/ii) → borrowed (fits the parallel mode) → chromatic. The non-diatonic measure is reported with and without borrowed chords.
- **Blues sevenths (2026-11-22):** the diatonic/borrowed/chromatic category uses triad tones only (I7/IV7 are diatonic). Sevenths are measured by `extended_share`.
- **Predictability (2026-11-22):** compute both within-song predictability (headline) and corpus conventionality (`conv_surprisal`). Length correction: 32-chord windows (≤5, averaged), Miller–Madow for short songs, length as a model control. **Headline = `stm_w`** (IDyOM-style online surprisal), not plug-in `h2_w`, which is degenerate on short windows; confirmed by user 2026-11-22.
- **MusicBrainz User-Agent (2026-11-22):** `harmonic-simplification/0.1 ( https://github.com/johnpospisil/harmonic-simplification )`, the repo URL as contact (user approved). Never use the user's email.
- **Long jobs (2026-11-22):** OK to run API jobs in the background (cached, resumable); check in with progress rather than waiting silently.
- **Spotify quota hit (2026-11-22):** after ~560 single lookups our dev-mode app got HTTP 429 with `Retry-After` ≈ 9¼ h, a daily-style quota, so bulk Spotify lookups are not feasible. Probed alternatives: MusicBrainz Spotify-URL lookup finds 12/20 sampled artists but 0/20 tracks; Spotify oEmbed (no app) returns the title only, 30/30 at ~1.4/s. P09 plan pending user decision.
- **P09 route (2026-11-22):** MusicBrainz Spotify-URL artist lookup + Spotify oEmbed titles + MusicBrainz date search (user chose this knowing oEmbed bulk use is a grey area; keep it polite and only for needed songs). Artist lookup is capped at the **40k most prolific artists** (~20 h, covers ~89% of songs with an artist ID). Start oEmbed titles for charted artists once ~20k artists are done; MB date searches run after the artist lookup (shared MB rate limit). Progress is checked when the user next messages.
- **Genres:** build our own genre groups from the Spotify sub-genres (adding R&B, gospel, prog, EDM and filling gaps in `main_genre`). Put it in P10 as a reviewable mapping file.
- **P09 date rule (2026-11-25):** MusicBrainz date = second-earliest distinct release (one misdated release can't set it); `year_corrected` = min(MB, Hot 100 debut, Chordonomicon). `date_uncertain` = unchecked and >10 y after artist median or >20 y after artist 10th-pct year.
- **P10 filters (2026-11-25):** year = `year_corrected`; drop <8 chord changes; tabs sharing a Spotify ID are **bad links** (no date in Chordonomicon; ~21% same song), all dropped; same-artist duplicates keep the tab with most changes; covers flagged (title-based, broad; `title_n_artists`, `cover_sim` for stricter cuts), never dropped. Progression similarity can't confirm covers: two tabs of one song overlap barely more than random songs.
- **Genre groups (2026-11-25):** `config/genre_map.csv` (rules + overrides, `group_override` column for edits); song group = majority of artist sub-genres, ties to the more specific group.
- **P11 matching (2026-11-25):** exact → fuzzy title (≥90, numbers must agree, titles ≥8 chars, Spotify suffixes stripped) → fuzzy artist (≥85; word-subset = 100 if shorter name ≥4 chars). Chordonomicon dates more than a year earlier than *both* MB and the Hot 100 debut are replaced (`mb+hot100`). `adult standards` stays mapped to jazz.
- **P12 EDA (2026-11-25):** markdown + PNGs in `docs/eda/` (committed, derived data only); every trend shown per song and artist-balanced (each artist once per year); unknown genre kept as its own line.
- **P13 trend models (2026-11-25):** window 1955–2022 (2023 excluded as a partial year). Own exact REML random-intercept fit (`ri_fit`, matches statsmodels to 1e-6) because MixedLM didn't converge with genre. **Headline = population-average trend (OLS + artist-clustered SEs)**, because the random-intercept estimate shifts with artist cluster sizes (full −0.25 vs subsample −0.43); RE and within-artist (FE) reported as a decomposition. Change reported 1975→2022; genre curves only where ≥50 songs per 5-year window. Confirmed by user 2026-11-26.
- **P14 decomposition (2026-11-26):** shift-share on per-song decade means (within / mix / interaction) plus Melitz–Polanec artist turnover (stayers / entry / exit); both exact; 200-rep artist-cluster Poisson bootstrap; `unknown` genre kept as its own group, known-only variant as sensitivity.
- **P15 loops/minor (2026-11-26):** loop-based = main 4-chord loop covers ≥50% of changes (0.4/0.6/0.75 sensitivity); tokens reduced to plain numerals, minor loops renumbered from the relative major. Minor-key comparison rebuilds S&vS's year-end top 40 from weekly chart points; Rogan–Gladen correction with McGill CV error rates (recall 0.80, false-minor 0.044).
- **P16 McGill validation (2026-11-26):** three McGill versions (expert key / our estimated key / repeats collapsed). Tab-vs-expert gap has no significant time drift 1958–91, so tab level biases (fewer 7ths, fewer distinct chords, more conventional) don't drive trends. Expert check cannot cover post-1991 (the 2000s step); S01 is the route.
- **P17 success (2026-11-27):** charted songs only (headline), debut-year + genre FE, log length, artist-clustered SEs; within-artist (artist FE) alongside; outcomes log weeks (headline), top 10, −log peak; measures in SD units, `stm_w` pre-chosen; shape via deciles + Simonsohn two-lines; era interactions with genre×era check; which-songs-chart among charted artists' titled songs is exploratory only.
- **Analysis window:** trend analysis covers **1955–2023**. Earlier songs stay in the data but are excluded from trends.

## Data size estimates
| Source | Download | Notes |
|---|---|---|
| Chordonomicon v2 | 264 MB CSV (~60–80 MB parquet) | ~666k songs; ~1–2 GB in pandas memory |
| McGill Billboard | ~10–20 MB | ~890 songs, expert annotations |
| Hot 100 history | ~20–30 MB | ~350k song-week rows (1958–present) |
| MusicBrainz (API subset) | <100 MB cached JSON | 20–50k lookups ≈ 6–14 h at 1 req/s |
| Derived `songs.parquet` | ~50–150 MB | one row per song, all measures |
| **Total on disk** | **~0.5–1 GB** | Fine on a laptop; no cloud compute needed |

## Prompts

### Phase 0: Setup and data access ✅ DONE
- [x] ✅ DONE! **P01: Repo scaffold.** _Done 2026-11-20: uv/Py3.12 env, src/hs stubs, Makefile, 13 smoke tests + ruff pass, Quarto renders, private GitHub repo pushed._ `git init` + create GitHub repo, `uv` project (`pyproject.toml`, `uv.lock`), `src/hs/` layout from spec §7, `Makefile` targets (`data`, `build`, `models`, `figures`, `report`, `test`), ruff + pytest config, `.gitignore` for `data/`, stub `README.md` and `DATA.md`.
- [x] ✅ DONE! **P02: Chordonomicon ingest + license check.** _Done 2026-11-20: 679,807 songs → 80 MB parquet + profile; CC BY-NC 4.0; no titles/artist names (Spotify IDs only); 62% dated._ `src/hs/ingest/chordonomicon.py`: download from Hugging Face, cache to `data/raw/`, write parquet. Profile fields (chords, section tags, genres, release date, Spotify IDs), null rates, year/genre coverage. Record license and source terms in `DATA.md`.
- [x] ✅ DONE! **P03: McGill Billboard ingest.** _Done 2026-11-21: 890 annotations / 740 unique songs (1958–91) → songs/chords/sections parquet; CC0; tonic has no mode._ `src/hs/ingest/mcgill.py`: download annotations + metadata, parse into tidy song / section / chord tables with tonic, timing and chart dates. Record license in `DATA.md`.
- [x] ✅ DONE! **P04: Hot 100 ingest.** _Done 2026-11-21: 356k song-weeks (1958–2026) → 32,772 songs + 13,925 artist-name candidates; shared `hs.textnorm` matching helpers._ `src/hs/ingest/hot100.py`: weekly chart history → per-song summary (peak position, weeks on chart, first chart date). Record source and terms in `DATA.md`.

### Phase 1: Chord grammar, key and Roman numerals ✅ DONE
- [x] ✅ DONE! **P05: Chord parser.** _Done 2026-11-21: one parser for both grammars; 1/52M Chordonomicon tokens and 0 McGill labels unparsed; matches music21; 128 tests pass._ `src/hs/build/parse_chords.py`: normalise Chordonomicon tokens and Harte (McGill) labels to `(root, quality, extensions, bass)`. Fixture-driven tests covering enharmonics, slash chords, sus/add/dim/aug/no-3rd, N.C. Report unparseable-token rate.
- [x] ✅ DONE! **P06: Key estimation + validation.** _Done 2026-11-21: learned conditional logit, 83.4% tonic / 81.6% key on McGill (CV) vs 73% Krumhansl–Kessler; low-confidence flag (20% of songs), flagged not dropped._ `src/hs/build/key_estimate.py`: Krumhansl–Schmuckler-style key fit from chord pitch-class profiles, with a confidence score. Validate on McGill tonics: exact accuracy and error types (relative, parallel, fifth). Choose a confidence cutoff.
- [x] ✅ DONE! **P07: Roman numerals.** _Done 2026-11-22: per-song numerals + d/s/b/c categories for both corpora; Chordonomicon 86.6% diatonic vs McGill 80.3%; ~94/100 sample keys clearly right._ `src/hs/build/roman.py`: transpose to tonic, emit Roman numerals (major/minor-aware, borrowed and secondary chords flagged), diatonic flag per chord. Day-one check: parse 100 random songs and eyeball them in a markdown table.

### Phase 2: Measures and dataset build ✅ DONE
- [x] ✅ DONE! **P08: Complexity measures.** _Done 2026-11-22: 13 per-song measures for 680k + 740 songs; headline switched from plug-in h2 (degenerate on 32-chord windows) to IDyOM-style `stm_w` (pending confirmation)._ `src/hs/build/measures.py`: distinct chords, non-diatonic share, transition entropy, conditional entropy of next chord given the previous two (with a length correction), compression ratio, share in the most common 4-chord loop, 7th/extended share. Pinned-value tests on toy progressions.
- [x] ✅ DONE! **P09: Titles + release dates (Spotify, MusicBrainz).** _Done 2026-11-25: names for 54.5% of songs, 111k titles, 10,263 Hot 100 matches; ~1 in 8 post-2000 songs carries a reissue date (corrected where checked, `date_uncertain` flag for the rest)._ Fetch title/artist/album date from the Spotify API for all Spotify IDs. Fix reissue/compilation dates: use earliest MusicBrainz release date per recording where available; flag songs whose date is uncertain.
- [x] ✅ DONE! **P10: Dedup + quality filters.** _Done 2026-11-25: 658,242 of 679,807 kept (419k in 1955–2023); shared Spotify IDs found to be bad links (18k dropped); covers flagged by title (25k, broad); 19 genre groups from 5,137 Spotify sub-genres._ Collapse duplicate tabs and covers of the same song; filter very short or broken progressions; document every filter and how many rows it drops.
- [x] ✅ DONE! **P11: Joins.** _Done 2026-11-25: songs.parquet (658k rows, 419k in window); 9,343 Hot 100 matches (~99.8% precision, hand-checked), 322 of 740 McGill songs (all reviewed); 119 too-early Chordonomicon dates fixed._ `src/hs/build/joins.py`: fuzzy title/artist matching to Hot 100 and to McGill, with a hand-checked sample to estimate precision. Output `data/processed/songs.parquet` (one row per song, all measures + metadata).

### Phase 3: Analysis
- [x] ✅ DONE! **P12: EDA.** _Done 2026-11-25: docs/eda (7 figures, 7 tables); complexity rises to a ~1968–75 peak then falls (stm_w 2.77→2.23), within most genres; 2023 is a partial-year artefact._ Distributions of each measure by decade and genre, coverage over time, correlations between measures. Short notebook or markdown summary with charts.
- [x] ✅ DONE! **P13: Trend models.** _Done 2026-11-25: stm_w −0.52 ± 0.04 bits 1975→2022 (−0.57 SD); 86% survives genre-mix control; mostly between artists (within-career −0.09); hero chart v1._ `src/hs/models/trends.py`: mixed-effects regression of each measure on release year (splines), genre and artist random effects. Hero chart v1 (conditional entropy by year, overall + within-genre).
- [x] ✅ DONE! **P14: Genre-mix decomposition.** _Done 2026-11-26: 1970s→2020s stm_w −0.47 is 77% within genres (mix 7%, n.s.); 75% from new artists; 2000s→2010s is the big step, where continuing artists simplify too._ `src/hs/models/decomposition.py`: shift-share split of the overall trend into within-genre change vs genre-mix change, by decade.
- [x] ✅ DONE! **P15: Loops and minor key.** _Done 2026-11-26: loop-based songs U-shaped (45% 1970s → 60% 2020s); I–V–vi–IV 0.1% → 8.5%; minor share 8% → 24% (Hot 100 2% → 37%); matches Schellenberg & von Scheve 1965–99, below them for 2005–09._ Share of songs built mainly on one repeated 4-chord loop (incl. I–V–vi–IV and rotations) by decade; minor-key share over time vs Schellenberg & von Scheve (2012).
- [x] ✅ DONE! **P16: McGill validation.** _Done 2026-11-26: 322 matched songs: no tab bias in stm_w (+0.02 ± 0.09), tabs drop 40% of 7ths (level, not trend); tabs are not shorthand; experts show the same rise-to-1975-then-fall shape (1958–91 only)._ Same measures on McGill; compare trends over the overlapping years and per-song agreement on matched songs (transcription-bias check).
- [x] ✅ DONE! **P17: Success analysis.** _Done 2026-11-27: 9,182 hits: +1 SD within-song surprisal → ~5% fewer chart weeks (within artist −6%), no inverted U (most predictable fifth stands out); link appears only after 1990 and is strongest 2005–22 (−17%/SD, not genre)._ `src/hs/models/success.py`: within release-year cohorts, regress peak position / weeks on chart on complexity, with genre fixed effects.
- [ ] **P18: Robustness.** Verse/chorus-only measures; reweighting by chart presence; excluding low-key-confidence songs; length controls. Summary table: does the headline survive each check?

### Phase 4: Figures, explorer and write-up
- [ ] **P19: Viz theme + final figures.** `src/hs/viz/theme.py`, `figures.py`: the six charts in spec §6, publication quality, colour-blind-safe.
- [ ] **P20: Song explorer.** `app/`: search a song or artist, show its progression in Roman numerals and how its measures compare with its era. Uses derived data only.
- [ ] **P21: Article.** `report/index.qmd`: visual-essay write-up with figures, methods, limitations, "what we won't claim".
- [ ] **P22: Review + publish.** `make all` reproduces everything from scratch; README and DATA.md final; derived-measures release; theorist-review packet; distribution post drafts (spec §9).

### Stretch (optional)
- [ ] **S01:** Audio chord recognition on a sample to validate tabs.
- [ ] **S02:** Melody complexity from Lakh MIDI.
- [ ] **S03:** Artist harmonic fingerprints in the explorer.
