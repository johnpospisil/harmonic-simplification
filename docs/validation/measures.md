# Complexity measures (P08)

Code: `src/hs/build/measures.py` · Outputs: `data/interim/measures_{chordonomicon,mcgill}.parquet` · Report: `data/interim/measures_report.json`

## Definitions
All measures use Roman numerals with simple quality (triad + seventh type). Consecutive identical numerals are collapsed first.

| Measure | What it is | Length handling |
|---|---|---|
| `n_changes` | chord changes | (control) |
| `distinct_chords`, `distinct_w` | distinct numerals, whole song / windowed | windowed |
| `stm_w` | **headline predictability**: mean online surprisal (bits/chord) of each chord given the previous two, learned from earlier in the same song (IDyOM-style short-term model, Witten–Bell backoff to a uniform 48-symbol base). Lower = more predictable | windowed |
| `h1_w`, `h2_w` | plug-in conditional entropy given 1 / 2 previous chords | windowed; Miller–Madow if short |
| `lz_w` | LZ76 phrases per chord (compressibility) | windowed |
| `loop`, `loop_coverage` | most frequent 4-chord cycle (rotation-invariant) and the share of positions it covers | whole song |
| `nondiatonic_share` | secondary + borrowed + chromatic chords | whole song |
| `nondiatonic_excl_borrowed` | secondary + chromatic only | whole song |
| `extended_share` | chords with a 7th or colour tone (before collapsing) | whole song |
| `conv_surprisal` | conventionality: mean surprisal under a corpus trigram model (Jelinek–Mercer), trained on a decade-balanced sample (≤8k songs per decade, 2-fold cross-fitted) | whole song |

**Windows:** up to 5 evenly spaced windows of 32 chord changes, averaged. 11.5% of songs are shorter than 32 (`short`) and use the whole song.

## Why `stm_w` replaced `h2_w` as the headline
The agreed headline was "conditional entropy of the next chord given the previous two". Computed directly (plug-in) on 32-chord windows, most two-chord contexts occur only once, and a context seen once always looks deterministic. **A song of 32 all-different chords scores h2 = 0, the same as a pure four-chord loop.** On the corpus, h2 is almost unrelated to other complexity measures (Spearman ρ with distinct chords 0.12, with non-diatonic share −0.05).

`stm_w` asks the same question (how predictable is the next chord from the previous two, within the song) with a proper sequential predictor:

| Spearman ρ with | n_changes | distinct_w | loop_coverage | lz_w | nondiatonic | conv_surprisal |
|---|---|---|---|---|---|---|
| `h2_w` | −0.04 | 0.12 | −0.44 | 0.37 | −0.05 | −0.12 |
| `stm_w` | **0.02** | **0.83** | **−0.78** | **0.97** | 0.42 | 0.48 |

It is length-independent and behaves as a complexity measure should. `h2_w` stays in the output for transparency.

## Corpus summary (Chordonomicon, 679,807 songs, before de-duplication)

| Measure | Mean | Median | IQR |
|---|---|---|---|
| n_changes | 75.6 | 70 | 47–96 |
| distinct_chords | 6.5 | 6 | 4–8 |
| stm_w (bits/chord) | 2.44 | 2.38 | 1.80–3.00 |
| loop_coverage | 0.55 | 0.52 | 0.37–0.73 |
| nondiatonic_share | 11.5% | 2.9% | 0–19% |
| extended_share | 9.6% | 0% | 0–11% |

**Most common loops** (song's top cycle): I–IV–I–IV 34.4k · I–V–vi–IV 33.5k · I–IV–I–V 33.0k · I–vi–IV–V 18.4k · I–V–IV–V 11.2k · I–V–I–V 10.9k · I–vi–V–IV 10.4k · bIII–bVII–i–bVI 7.9k (the minor-key rotation of I–V–vi–IV).

**McGill (740 songs, expert):** median distinct chords 8, stm_w 2.67, loop coverage 0.47, non-diatonic 9.3%, extended 19.8%.

## First look by decade (Chordonomicon medians, before dedup, date fixes or genre controls; **not a finding yet**)

| Decade | stm_w | h2_w | distinct_w | loop_cov. | nondiatonic | conv_surprisal |
|---|---|---|---|---|---|---|
| 1950s | 2.48 | 0.39 | 5.6 | 0.55 | 7.1% | 2.70 |
| 1960s | 2.62 | 0.40 | 6.0 | 0.50 | 10.0% | 2.78 |
| 1970s | 2.64 | 0.39 | 6.0 | 0.47 | 11.4% | 2.93 |
| 1980s | 2.56 | 0.39 | 5.8 | 0.48 | 9.0% | 2.87 |
| 1990s | 2.52 | 0.40 | 5.4 | 0.50 | 7.1% | 2.81 |
| 2000s | 2.46 | 0.40 | 5.0 | 0.51 | 4.4% | 2.79 |
| 2010s | 2.27 | 0.39 | 5.0 | 0.54 | 0.7% | 2.71 |
| 2020s | 2.20 | 0.37 | 5.0 | 0.57 | 0.0% | 2.77 |
