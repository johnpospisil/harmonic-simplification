# Matching to the Hot 100 and McGill (P11)

Code: `hs.build.joins`. Output: `data/processed/songs.parquet` (658,242 kept songs, 64 columns).
Only titled songs can be matched (P09: 16% of kept songs, concentrated on artists who have
charted), so the match counts below are lower bounds on true overlap.

## Rules

Three passes, first match wins. All titles and artists are normalised with `hs.textnorm`.

| Pass | Artist | Title | Accept |
|---|---|---|---|
| `exact` | a credited-artist candidate equals a Hot 100 candidate | equal | always |
| `fuzzy_title` | equal | similarity ≥ **90** | yes |
| `fuzzy_artist` | similarity ≥ **85** | equal | yes |

**Title similarity** is the best of (a) the titles with Spotify's ` - Remastered 2009`-style
suffixes removed and (b) the same with bracketed parts also removed. It is set to 0 when:
- the titles' **numbers differ**, with part numbers unified, so "Pt. 2" equals "Part II". This
  rejects "The Unforgiven III" vs "II", "Revolution 1" vs "Revolution", and "Rock and Roll
  Part 1" vs "Part 2".
- either title is **under 8 characters**, e.g. "Let Go" vs "Let's Go".

**Artist similarity** is 100 when every word of one name appears in the other, e.g. "Reba" in
"Reba McEntire" or "Flatt & Scruggs" in "Lester Flatt & Earl Scruggs". The shorter name must be
at least 4 characters, so "The Who" doesn't match "The Guess Who". Otherwise it is plain
character similarity, so a shared surname alone isn't enough: Graham Nash vs Crosby, Stills,
Nash & Young scores 31. Number words become digits first ("Four Seasons" = "4 Seasons").

## Hand check

Candidates were sampled by score band (`hs.build.joins sample`) and judged by eye against the
Hot 100 title and artist.

| Pass, score band | Checked | Right | Notes |
|---|---|---|---|
| fuzzy_title ≥ 90 | 52 | 51 (98%) | one doubtful: "Baby Come On Over" vs "Baby, Come Over (This Is Our Night)" |
| fuzzy_title 85–90 (rejected) | 23 | ~17 (74%) | "Teenage Doll" vs "Teen Age Idol", "Be Somebody" vs "Use Somebody" |
| fuzzy_title < 85 (rejected) | ~75 | mostly wrong | "Back To Love" vs "Back To Sleep", "Same Love" vs "My Love" |
| fuzzy_artist ≥ 85 | 60 | 59 → 60 | the one miss (The Who / The Guess Who) led to the 4-character rule |
| fuzzy_artist < 85 (rejected) | 25 | ~15 | Rob Thomas vs B.J. Thomas, Christina Perri vs Christina Aguilera |

The first draft of the rules was also checked. That check is what led to the number rule, the
suffix stripping (it recovered ~350 real matches hidden behind "- Radio Version" etc.) and the
subset rule for artists.

**Estimated precision of accepted Hot 100 matches: ~99.8%** (exact matches assumed right; the
fuzzy 6% of matches at ~98%). This is the precision of the *title/artist* match. A tab can still
be a poor transcription, or occasionally linked to the wrong Spotify track (P10).

### McGill

All 333 McGill candidates were reviewed:
- **Exact (308):** right. That includes the 80 whose raw titles differ, all of them remaster or
  version suffixes.
- **Fuzzy ≥ threshold:** right, except "Chicago (Live)" by CSNY vs Graham Nash's "Chicago". That
  case is what changed the artist rule, and it is now rejected.
- **Below threshold:** two real matches are lost (J. Geils Band "Musta Got Lost", Yazoo/Yaz
  "Situation"). The rest are wrong ("He Is My Everything" vs "There Goes My Everything",
  "Sunshower" vs "Sunflower", "I Got Shoes" vs "I Got Stripes").

`config/mcgill_rejects.json` can list Chordonomicon ids to reject by hand; none are needed now.

## Results

| | Songs |
|---|---|
| Hot 100: exact / fuzzy title / fuzzy artist | 8,738 / 444 / 161 |
| Hot 100 distinct chart songs matched | 9,294 (28% of 32,772) |
| McGill: exact / fuzzy title / fuzzy artist | 308 / 15 / 2 |
| McGill distinct songs matched | **322 of 740** (44%); a few McGill songs match two tabs |

Per decade, in the 1955–2023 window:

| Decade | Songs | On Hot 100 | McGill | Has genre | Date uncertain | Low-confidence key |
|---|---|---|---|---|---|---|
| 1950s (from 1955) | 1,370 | 222 | 11 | 95.7% | 0.0% | 11.0% |
| 1960s | 9,060 | 1,665 | 80 | 95.3% | 0.0% | 16.5% |
| 1970s | 16,326 | 1,489 | 122 | 94.8% | 0.2% | 19.0% |
| 1980s | 18,586 | 1,546 | 104 | 95.3% | 2.6% | 21.1% |
| 1990s | 39,118 | 882 | 7 | 92.8% | 8.0% | 19.5% |
| 2000s | 85,379 | 1,117 | 0 | 88.7% | 8.3% | 19.9% |
| 2010s | 170,976 | 1,669 | 0 | 85.1% | 9.0% | 21.4% |
| 2020s | 78,644 | 745 | 0 | 72.6% | 11.4% | 21.8% |

## Date checks made possible by matching

- **McGill chart year vs our year** (325 matched rows): median gap 0, interquartile range −1 to 0.
  Larger gaps are re-charts, where our year is correctly the original release. Examples: "Do You
  Love Me" (1962, re-charted 1988 via *Dirty Dancing*), "Foggy Mountain Breakdown" (1950, charted
  1968 via *Bonnie and Clyde*) and Rod Stewart's 1972 "Twistin' the Night Away" (re-released
  1987).
- **Chordonomicon can be too early, too.** P09 assumed its dates could only be late (reissues).
  But for 119 Hot 100 songs (1.4%), both MusicBrainz and the chart debut put the song more than a
  year *later*: Doris Day's 1958 "Everybody Loves a Lover" is dated 1945, and Charlie Rich's 1974
  "A Very Special Love Song" 1970. For these we now take the earlier of MusicBrainz and the
  debut (`year_source = "mb+hot100"`, `cn_date_too_early`). Songs off the Hot 100 can't be
  checked this way.

## Using `songs.parquet`

- `year` (= `year_corrected`) and `in_window` (1955–2023) for trends; `date_uncertain`,
  `key_low_conf`, `is_cover`, `under_window` (< 32 chord changes) for robustness checks.
- `genre_group` (P10), `main_genre` (Chordonomicon's own) for comparison.
- `hot100_*` and `mcgill_*` for P16–P17; `hot100_match`/`mcgill_match` give the match pass.
