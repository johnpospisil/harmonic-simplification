# Distribution drafts (not posted)

Drafts for the venues in the spec (§9). Each one is written for its own audience. Check each
community's current self-promotion rules before posting. Link everything to the article:
<https://johnpospisil.github.io/harmonic-simplification/>

---

## r/musictheory

**Title:** I turned 400k fan chord charts into Roman numerals to test the "pop got simpler"
claim. Harmony did get more predictable after ~1975, but mostly within genres, and verse and
chorus increasingly use the same chords.

**Body:**

I analysed 410,908 songs (1955–2022) from the Chordonomicon dataset of user-submitted chord
charts. Each chart was converted to Roman numerals in an estimated key. The key model was
checked against the McGill Billboard expert keys: 83% exact tonic, 93% major/minor agreement.

The main measure is *chord surprise*: the mean surprisal of each chord given the song's own
earlier chords, an IDyOM-style short-term model. So it captures order, not just chord count.

What I found:

- It rises into the early 1970s, peaks in 1972, then falls about half a standard deviation by
  2022.
- 77% of the 1970s→2020s change happens *within* genres. The genre mix barely matters.
- The vocabulary shift is toward vi and iii, the diatonic chords of the I–V–vi–IV loop. The
  bVII peaks in the 1970s, and V7/V and bII nearly vanish.
- 33% of 2020s songs use exactly the same chord set in verse and chorus, up from 16% in the
  1970s–80s. Part of the "simplification" is less contrast between sections.
- Minor keys roughly triple (8% → 24%).

Choices you may want to argue with (I'd like to hear it):

- I7/IV7 count as diatonic, judged on triad tones.
- V and vii° are diatonic in minor.
- Minor loops are renumbered from the relative major when grouping loop families.
- For I–V–vi–IV-type loops, the estimator often prefers the major reading where listeners hear
  minor. A by-ear study of 2005–09 hits found 57.5% minor; we get 37%.

Article and song explorer: [link]. Code and per-song measures: [repo link].

*Not a claim that music got worse.* Predictability describes harmony, not quality.

---

## r/WeAreTheMusicMakers

**Title:** Data on 400k songs: what changed in pop chord progressions since the 70s (and what
didn't)

**Body:**

If you write songs, this might be useful context, or just fun. I analysed fan chord charts for
410k songs from 1955 to 2022.

- **The I–V–vi–IV loop went from 0.1% of songs to 1 in 12.** It has been the most common main
  loop since the 2010s.
- **Verse and chorus increasingly share the same chords:** 33% of recent songs do, against 16%
  in the 1970s–80s.
- **Fewer songs use any 7th chords** (down 16 points since 1975). Songs that still use them use
  them as much as ever.
- **Minor keys tripled.**
- **Plenty of today's songs are harmonically adventurous.** The spread within any era is huge
  compared with the change in the average.

There's a search page where you can look up any song or artist and see its main loop and how
it compares with songs from the same years: [link].

---

## r/dataisbeautiful

**Title:** [OC] Pop harmony became more predictable after the mid-1970s: chord surprise in
410,908 songs, 1955–2022

**Image:** `report/figures/hero.png`

**Required source comment:**

> **Source:** Chordonomicon (user-submitted chord charts, CC BY-NC 4.0), Billboard Hot 100,
> McGill Billboard (expert transcriptions, for validation), MusicBrainz (release dates).
>
> **Tools:** Python (pandas, NumPy; spline regressions with artist-clustered errors),
> matplotlib, and Quarto with Observable Plot for the interactive version.
>
> **Measure:** "chord surprise" = how hard each next chord is to guess from the song so far,
> in bits per chord (lower = more predictable). The lines are regression trends on release
> year, with a 95% confidence band for all songs.
>
> Interactive article plus a song lookup: [link]. Validation and robustness checks are in the
> article's methods section.

---

## Hacker News

**Title:** Four Chords and the Truth: 70 years of pop harmony from 400k chord charts

**URL:** [article link]

**First comment (author):**

> Author here. I measured how predictable each song's harmony is using an online
> short-term-model surprisal (the IDyOM idea from music cognition), on Roman numerals from
> 410k fan chord charts. Some things that surprised me:
>
> - **Genre mix explains little.** 77% of the decline is within genres.
> - **It's mostly new artists.** Artists' own careers barely change, except in the 2000s→2010s
>   step.
> - **Verses and choruses converged.** Twice as many songs now use the same chords in both.
> - **Fan tabs hold up.** On the headline measure they're unbiased against expert
>   transcriptions (1958–91), though they drop about 40% of the 7th chords.
>
> Caveats are in a "what we won't claim" section. Code, tests and per-song measures (CC BY-NC)
> are in the repo: [repo link].

---

## Pitch to music-theory YouTubers (email or DM)

**Subject:** Data for a video: 400k songs show *where* pop harmony got simpler

Hi [name],

I've published an analysis of 410,000 songs' chord progressions (1955–2022) that tests the
"pop got simpler" idea with data. It confirms part of it: harmony did get more predictable
after the mid-1970s. But the more interesting results are where and how:

- **It happened inside genres.** It wasn't caused by rap or EDM taking over.
- **It sped up sharply in the 2010s.**
- **The I–V–vi–IV loop spread.** It went from 0.1% of songs to 1 in 12.
- **Verses and choruses started sharing chords.** Twice as many songs do it now as in the
  1970s.
- **Minor keys tripled.**

The charts are free to use with credit (CC BY-NC). There's also a page where viewers can look
up any song or artist: [link]. I'd be happy to share the underlying numbers for any genre,
artist or decade you want to dig into.

[signature]
