# Filters, duplicates, covers and genre groups (P10)

Code: `hs.build.dedup`, `hs.build.genres`. Output: `data/interim/songs_filtered.parquet`. Every
one of the 679,807 rows is kept in the file with a `drop_reason` (null = kept), so each step can
be counted and undone. Full numbers are in `data/interim/filter_report.json`.

## What each step drops

| Step | Rule | Rows dropped | Share |
|---|---|---|---|
| `no_chords` | no parseable chord changes | 0 | 0% |
| `short` | fewer than 8 chord changes after collapsing repeats (user decision 2026-11-25) | 3,359 | 0.49% |
| `bad_spotify_link` | the tab shares its Spotify track ID with other tabs (see below) | 18,005 | 2.65% |
| `dup_chords_same_artist` | identical chord string by the same artist | 3 | ~0% |
| `dup_title_same_artist` | same normalised title by the same artist (titled songs only) | 198 | 0.03% |
| **kept** | | **658,242** | **96.8%** |

In each duplicate group we keep the tab with the most chord changes (ties: lowest id). Filters
run before deduplication, so a short tab never wins a group. Of the kept songs, **419,455** have
a corrected year in the 1955–2023 analysis window.

Share of rows by step and decade (corrected year):

| Decade | Kept | Short | Bad Spotify link | Same-artist duplicate |
|---|---|---|---|---|
| 1950s | 97.5% | 0.2% | 2.0% | 0.2% |
| 1960s | 96.9% | 0.7% | 2.3% | 0.1% |
| 1970s | 98.4% | 0.5% | 1.0% | 0.1% |
| 1980s | 98.4% | 0.5% | 1.0% | 0.1% |
| 1990s | 98.8% | 0.8% | 0.4% | 0.0% |
| 2000s | 99.0% | 0.7% | 0.2% | 0.0% |
| 2010s | 99.4% | 0.4% | 0.2% | 0.0% |
| 2020s | 99.5% | 0.3% | 0.2% | 0.1% |

No step drops more than 2.4% of any decade, so the filters can't drive a trend on their own.

## Shared Spotify IDs are bad links, not duplicates

The first plan treated tabs sharing a Spotify track ID as duplicate tabs of one song. They
mostly aren't:

- 18,103 tabs share 8,142 IDs; one ID is attached to 48 different tabs.
- Comparing their progressions (key-free similarity, below), only ~21% of pairs look like the
  same song. Examples include a Christian-pop tab in E major linked to the same track as a
  different song in F, and a "Disney Studio Chorus" ID shared by unrelated tabs.
- **Chordonomicon gives none of them a release date**, while every other tab with a Spotify ID
  has one. The dataset's authors evidently knew these links were unreliable.

Their title, artist and genre all come from the wrong track (and so does any date we found from
that title), so all of them are dropped. Before dropping, about 1,400 of them had picked up a
corrected year through the wrong title, which is why the step removes ~2% of early decades.

## Covers: flagged, not dropped

A cover is a later version of a title by a different artist (`is_cover`, `cover_of` = the
earliest version). Only titled songs can be checked (108,133 kept songs, 16%). The flag catches
**25,107** songs, and it is deliberately broad: common titles such as "Home" (59 artists),
"Hold On" (38) or "California" (34) are mostly different songs with the same name.

We tried to confirm covers by comparing progressions, using a key-free fingerprint (pairs of
consecutive chord moves: root interval and triad types, so the key estimate and capo don't
matter). It doesn't work. **Two tabs of the same song by the same artist** have a median
similarity of 0.13, almost the same as random pairs of songs (0.12). User-submitted tabs of one
song often differ a lot. Pearl Jam's "Jeremy" is `D Asus4/C# Em7 Gadd9` in one tab and `D C G`
in another, and two Morgan Wallen tabs of "Thought You Should Know" use different chords.

So the flag stays title-based, and two extra columns allow a stricter cut:
- `title_n_artists`: how many artists share the title (10,390 flagged songs have a title shared
  by ≤3 artists).
- `cover_sim`: the progression similarity to the earliest version (3,216 flagged songs ≥ 0.3).

The low agreement between tabs of the same song matters well beyond covers. It means one tab is
a noisy measurement of a song's harmony. P16 (McGill comparison) should measure how noisy.

## Genre groups

Chordonomicon's `main_genre` has 12 labels, is missing for 48% of songs, and folds folk into
country and blues into jazz. We built our own groups from the Spotify artist sub-genres. There
are 5,137 sub-genres, mapped in `config/genre_map.csv`: about 60 exact overrides plus keyword
rules. To change a mapping, fill in `group_override` and rerun `uv run python -m hs.build.genres`;
overrides survive regeneration. A song gets the most common group among its artist's
sub-genres, ties going to the more specific group (order in `genres.GROUPS`). "Other" wins only
when nothing else matches.

Coverage: rules or overrides match 93.6% of sub-genre mentions. 37% of kept songs have no
sub-genres at all (no Spotify artist ID or an untagged artist), and they are `unknown`.

Genre mix of kept songs by decade (share of each decade):

| Group | 1950s | 1960s | 1970s | 1980s | 1990s | 2000s | 2010s | 2020s |
|---|---|---|---|---|---|---|---|---|
| rock | 22.7% | 34.9% | 37.1% | 25.5% | 13.4% | 9.1% | 5.7% | 4.0% |
| alternative | 0.0% | 0.4% | 1.5% | 7.5% | 14.5% | 14.9% | 17.0% | 15.3% |
| pop | 4.7% | 6.6% | 10.2% | 15.9% | 10.2% | 10.5% | 12.1% | 12.7% |
| country | 16.1% | 14.3% | 12.1% | 9.9% | 10.5% | 7.4% | 5.9% | 7.0% |
| folk | 6.7% | 12.3% | 12.8% | 8.9% | 10.2% | 10.3% | 10.0% | 7.2% |
| jazz | 20.3% | 7.4% | 1.4% | 1.1% | 1.1% | 0.7% | 0.6% | 0.5% |
| r&b/soul | 8.3% | 7.7% | 4.2% | 2.4% | 1.3% | 1.1% | 2.3% | 2.6% |
| hip hop | 0.0% | 0.0% | 0.0% | 0.1% | 0.4% | 0.8% | 2.8% | 3.8% |
| electronic | 0.0% | 1.4% | 0.3% | 0.6% | 1.1% | 1.5% | 2.4% | 1.9% |
| unknown | 4.3% | 4.7% | 5.3% | 4.7% | 7.2% | 11.3% | 14.9% | 27.4% |

(Smaller groups, plus christian, latin, punk, metal, prog, gospel, blues, reggae and stage &
screen, are in the report.)

Things to keep in mind for P13–P14:
- **Unknown genre rises to 27% in the 2020s.** Newer artists are often untagged. Within-genre
  trends for recent years rest on fewer songs.
- **Hip hop and electronic are small** (under 4% in any decade), because tab sites carry little
  rap or EDM. The genre-mix question ("did hip hop change the averages?") can only be answered
  for the tab corpus, not for pop music as a whole.
- **Jazz is 20% of the 1950s**, mainly because "adult standards" (Sinatra-style crooners) is
  mapped to jazz. That is a judgement call; mapping it to pop would move most 1950s jazz to pop.
