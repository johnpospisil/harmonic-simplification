# Release dates: how wrong are the Chordonomicon years? (P09)

Chordonomicon's release date comes from Spotify, which dates a track by the album it sits on. A
1971 song on a 2011 remaster or a 2019 compilation is dated 2011 or 2019. P09 measures how often
that happens, corrects the songs it can check, and flags the rest.

## Sources and coverage

| Step | Source | Result |
|---|---|---|
| Artist names | MusicBrainz Spotify-URL lookup, 40,000 most prolific artists | 64% of artists found; names for 54.5% of all songs |
| Titles | Spotify oEmbed | 111,415 titles (all songs by Hot 100-matched artists, plus 20,093 sampled) |
| Hot 100 match | exact normalised title + artist candidate | 10,263 songs (9,361 distinct Hot 100 songs, 29% of the chart history) |
| Release dates | MusicBrainz recording search, official non-video releases, up to 300 results | 28,876 queries (10,263 Hot 100 + 18,613 decade-balanced sample); 94.5% matched |

Coverage by Chordonomicon decade (share of songs):

| Decade | Songs | Artist | Title | Hot 100 | Date checked | Date uncertain |
|---|---|---|---|---|---|---|
| 1950s | 1,436 | 0.83 | 0.83 | 0.054 | 0.83 | 0.000 |
| 1960s | 8,248 | 0.87 | 0.87 | 0.104 | 0.41 | 0.000 |
| 1970s | 15,990 | 0.87 | 0.79 | 0.071 | 0.23 | 0.002 |
| 1980s | 18,376 | 0.85 | 0.62 | 0.072 | 0.21 | 0.027 |
| 1990s | 39,608 | 0.80 | 0.37 | 0.027 | 0.09 | 0.080 |
| 2000s | 86,618 | 0.73 | 0.22 | 0.018 | 0.05 | 0.082 |
| 2010s | 172,152 | 0.72 | 0.16 | 0.011 | 0.03 | 0.090 |
| 2020s | 79,488 | 0.69 | 0.19 | 0.012 | 0.04 | 0.114 |

## Choosing the MusicBrainz date

A first pass took the earliest date among matching recordings. Against Hot 100 debuts it was
mostly right, but a hand check of songs where MusicBrainz was more than 5 years earlier than the
debut found about 1 in 5 wrong. Each came from a single misdated release, for example Shinedown
"Second Chance" (2000, before the band formed), Hinder "Lips of an Angel" (a stray 1995-01-01
release) and Genesis "Mama" (1972). The rule is now the **second-earliest distinct release date**,
or the only one if there is just one. That fixes those cases, keeps genuine ones (Supertramp
"Dreamer" 1974, charted 1980; Springsteen "Fire" 1978) and moves the Proclaimers to the correct
1988.

Against the Hot 100 debut year (10,194 songs with both):

| MusicBrainz year vs debut | Share |
|---|---|
| within ±1 year | 85.3% |
| more than 2 years earlier | 1.5% (sleepers, re-charts, a few residual errors) |
| more than 2 years later | 9.8% (MB missed the original; the debut wins in the minimum) |

Because the corrected year is the minimum over sources, a missed original costs nothing when the
Hot 100 debut is known. The remaining risk is a too-early MB date for sampled songs. The figures
above suggest it is around 1–2%.

## How late are the Chordonomicon years?

Decade-balanced sample (songs not on the Hot 100, with a MusicBrainz date):

| Decade (Chordonomicon) | n | Late by >1 y | Late by >5 y | Median shift when late |
|---|---|---|---|---|
| 1950s | 1,012 | 6.9% | 1.8% | 3 y |
| 1960s | 2,333 | 1.3% | 0.5% | 3.5 y |
| 1970s | 2,316 | 1.7% | 0.9% | 6 y |
| 1980s | 2,355 | 4.2% | 2.9% | 10 y |
| 1990s | 2,311 | 9.4% | 6.8% | 11.5 y |
| 2000s | 2,317 | 13.0% | 10.7% | 15 y |
| 2010s | 2,272 | 12.6% | 10.5% | 19 y |
| 2020s | 2,167 | 15.2% | 12.6% | 20 y |

**About 1 in 8 songs dated 2000 or later is really an older song**, usually by decades. This
blurs the trend in one direction: older songs counted as recent make late decades look more like
early ones, so any simplification trend is understated, not invented. P13 and P18 should compare
the trend on checked songs, on all songs, and with `date_uncertain` songs dropped.

## Flagging unchecked songs

96% of songs can't be checked. The best predictor of a late date in the sample is the song's
year relative to the rest of its artist's catalogue in Chordonomicon:

| Song year − artist's 10th-percentile year | Late by >1 y |
|---|---|
| ≤ 0 | 2.8% |
| 0–5 | 2.7% |
| 5–10 | 5.3% |
| 10–20 | 11.7% |
| > 20 | 36.7% |

Title suffixes ("Remastered", "Live") help less (12.1% vs 7.5%), and titles are missing for most
songs anyway. `date_uncertain` = unchecked **and** (more than 10 y after the artist's median year
**or** more than 20 y after their 10th-percentile year). On the sample this flags 12.9% of songs.
Of those, 34% really are more than a year late, and the flag catches 55% of >1 y errors and 66% of
>5 y errors. It flags 5.2% of the whole corpus, since songs without an artist ID or year can't be
flagged. Flagged songs stay in the data; P18 drops them as a robustness check.

## Limits

- The checked songs are not a random sample of the corpus. Hot 100 songs are over-represented
  in early decades. Error rates above use the decade-balanced sample, not the Hot 100 songs.
- Songs by the ~46% of artists we couldn't name have no title, so they can't be checked or
  flagged by title. They can still be flagged by the artist-catalogue rule, since that only uses
  the Spotify artist ID.
- MusicBrainz release dates can't distinguish a re-recording from the original when both are
  credited to the same artist under the same title. The earlier date wins.
