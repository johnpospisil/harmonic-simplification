# Project 18: Are Pop Songs Getting Simpler?

**Backlog ID:** MU-1 · **Difficulty:** Medium · **Data access:** Open (check dataset license) · **Estimated time:** 5–6 weeks

**Working title:** *Four Chords and the Truth: Seventy Years of Harmony in Popular Music*

**One-sentence pitch:** Use chord progressions for hundreds of thousands of songs (the Chordonomicon dataset), validated against expert annotations, to measure whether popular music's harmony has become simpler and more predictable over time, and in which genres it hasn't.

---

## 0. Day-one access check
- [ ] Download Chordonomicon from Hugging Face; confirm fields (chords, genre, release date, Spotify IDs) and **check its license and source terms** (the chords come from user-submitted tabs).
- [ ] Download the McGill Billboard dataset (expert chord annotations for ~900 Billboard songs, 1958–1991) for validation.
- [ ] Parse 100 chord sequences into Roman-numeral form relative to an estimated key.

## 1. The question

**Primary:** Has harmonic complexity in popular music (chord vocabulary, predictability of progressions, use of chords outside the key) declined from the 1950s to today?

**Secondary:**
- **Loops:** what share of songs consist mainly of one repeated 4-chord loop (e.g. I–V–vi–IV), by decade?
- **Genre:** do jazz, prog, R&B and gospel-influenced genres resist simplification? Did hip-hop and EDM change the averages through genre mix rather than within-genre change?
- **Key and mode:** minor-key share over time (Schellenberg & von Scheve, 2012, found rising minor-mode use in the Top 40).
- **Success:** within an era, are simpler songs more successful (Billboard chart peak), or is that a myth?

**A finding that would be wrong if:** complexity measures are flat within genres once you account for genre mix, or the trend disappears on expert-annotated data.

## 2. Why now
- "Pop music is getting simpler" is a constant online argument. Most evidence is anecdotal or comes from melody/timbre studies (e.g. Serrà et al., 2012), not harmony at scale.
- Chordonomicon (Kantarelis et al., 2024) made a large chord corpus with dates and genres available for the first time.
- You're a musician and audio person, so you can explain music theory clearly to a general audience.

## 3. Data sources

| Source | What it gives you | Grain | Where |
|---|---|---|---|
| **Chordonomicon** | Chord progressions (with section labels for some), genre, release date, Spotify IDs | song (~666k) | Hugging Face (check license) |
| **McGill Billboard** | Expert chord annotations with timing, keys | song (~900) | ddmal.music.mcgill.ca (check license) |
| **Billboard Hot 100 history** | Chart positions and weeks on chart | song × week | Community datasets on GitHub (check terms) |
| **MusicBrainz** | Release dates and artist metadata for joins | recording | musicbrainz.org (CC0) |
| **Isophonics / RWC / Hooktheory** | Additional expert or semi-expert annotations | song | Check each source's access terms |

## 4. Building the dataset

1. **Parse chords** into a standard grammar (root, quality, extensions, bass) using a chord parser such as `music21` or `harte` notation tools.
2. **Key estimation:** fit key per song from chord frequencies (Krumhansl–Schmuckler-style profiles); validate on McGill's annotated keys.
3. **Roman numerals:** transpose to the tonic, so progressions can be compared across keys.
4. **Measures per song:** distinct chords; share of non-diatonic chords; chord-transition entropy; conditional entropy of next chord given the previous two (predictability); repetition (compression ratio of the progression); share in the most common 4-chord loop; 7th/extended chord share.
5. **Joins:** Hot 100 by title/artist matching (fuzzy matching with manual checks) for success analysis.
6. **Checks:** compare measures on songs that appear in both Chordonomicon and McGill; deduplicate covers and multiple versions of the same song's tab.

## 5. Method

- **Trend models:** mixed-effects regressions of each measure on release year (splines), with genre and artist random effects. Decompose the overall trend into within-genre change and genre-mix change (shift-share).
- **Validation:** run the same measures on McGill; compare trends over the overlapping years.
- **Success:** within release-year cohorts, regress peak chart position (or weeks on chart) on complexity, with genre fixed effects.

### Robustness
- **Transcription bias:** user-submitted tabs may simplify songs, especially older or complex ones. Compare with McGill and with "official"-rated tabs if available.
- **Selection bias:** what gets tabbed reflects what guitarists play. Reweight by chart presence.
- Measures computed only on verse/chorus sections where labels exist.

### What you won't claim
That simpler means worse. Present simplicity as a characteristic, not a judgement.

## 6. Charts

| # | Chart | Purpose |
|---|---|---|
| **Hero** | **Harmonic predictability (conditional entropy) by release year**, overall and within-genre lines | The headline: simpler or not? |
| 2 | Share of songs built on the I–V–vi–IV loop by decade | Shareable |
| 3 | Chord vocabulary heatmap: Roman numeral × decade | Music theory made visual |
| 4 | Genre-mix decomposition (stacked bars) | Is it genre change or within-genre change? |
| 5 | Minor-key share over time | Mood angle |
| 6 | Validation: Chordonomicon vs McGill measures | Trust |

**Interactive:** search a song or artist and see its progression in Roman numerals and how it compares with its era.

## 7. Repo skeleton

```
harmonic-simplification/
  README.md, DATA.md, Makefile, pyproject.toml, uv.lock
  src/hs/
    ingest/chordonomicon.py, mcgill.py, hot100.py
    build/parse_chords.py, key_estimate.py, roman.py, measures.py, joins.py
    models/trends.py, decomposition.py, success.py
    viz/theme.py, figures.py
  tests/          # chord parsing fixtures, key estimation vs McGill, pinned measures
  report/index.qmd
  app/
```

## 8. Milestones

| Week | Deliverable |
|---|---|
| 1 | Ingest; chord parser with tests |
| 2 | Key estimation + validation; measures |
| 3 | Trend models; hero chart v1 |
| 4 | Genre decomposition; McGill validation; success analysis |
| 5 | Article + song explorer |
| 6 | Review by a music theorist; publish |

## 9. Distribution
- r/musictheory, r/WeAreTheMusicMakers, r/dataisbeautiful, music YouTubers who discuss theory, Hacker News.
- The Pudding-style visual essay format would suit this project well.

## 10. Risks and mitigations

| Risk | Mitigation |
|---|---|
| Tab quality and simplification | Expert-annotation validation; sensitivity analysis |
| License of scraped chord data | Check before use; publish derived measures only |
| Key estimation errors | Validation; exclude low-confidence songs |
| Prior claims | Cite melody/timbre studies; harmony at scale is the new part |

## 11. Stretch goals
- Audio-based chord recognition on a sample to validate tabs further.
- Melody complexity using MIDI datasets (e.g. Lakh MIDI).
- Artist "harmonic fingerprints" for an explorer.
