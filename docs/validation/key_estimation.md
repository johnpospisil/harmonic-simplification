# Key estimation: validation on McGill Billboard (P06)

Code: `src/hs/build/key_estimate.py` · Full numbers: `data/interim/key_report.json` · Per-song McGill results: `data/interim/mcgill_key_eval.parquet`

## Setup
- **Ground truth:** 740 unique McGill songs. The tonic is the one held longest (`tonic_main`); 67 songs change key and are also scored against their opening tonic.
- **Mode:** McGill gives a tonic pitch only. Mode is inferred from tonic-chord quality: major if at least 2/3 of tonic chords are major, minor if at most 1/3, otherwise ambiguous. That gives 593 major, 125 minor and 22 ambiguous. Ambiguous songs count toward tonic accuracy only.
- **Features:** each chord change counts once (consecutive repeats collapsed), matching Chordonomicon, whose tabs never repeat a chord back-to-back (McGill repeats 23% of the time). The features are four 12-bin profiles: chord tones, chord roots, first-chord root and last-chord root.
- **Learned models** are scored out-of-fold (5-fold CV, trained on clear-mode songs).

## Results

| Model | Tonic acc. | Key acc. (clear mode) | MIREX score | Minor-key tonic acc. | Modulating songs |
|---|---|---|---|---|---|
| Krumhansl–Kessler (tones) | 73.4% | 72.1% | 0.807 | 65.6% | 56.7% |
| Temperley (tones) | 67.8% | 66.6% | 0.775 | 44.0% | 50.7% |
| Learned templates (CV) | 73.8% | 71.5% | 0.800 | 78.4% | 47.8% |
| **Learned conditional logit (CV), chosen** | **83.4%** | **81.6%** | **0.866** | **80.0%** | **77.6%** |
| Logit, duration-weighted (side check only) | 87.0% | 85.4% | 0.897 | 84.8% | 79.1% |

The conditional logit scores each of the 24 keys as `w · features rotated to that tonic` and learns the weights. Unlike template correlation, it can use "songs start and end on the tonic". Fifth errors (I vs V) fall from 97 (K–K) to 58. Errors for the chosen model on clear-mode songs: 586 correct, 58 fifth, 46 other, 15 relative, 13 parallel. L2 = 0.03, the lowest value in the grid; 0.1 is within 0.4 pp, so the choice is not sensitive.

Duration weighting would help, but Chordonomicon has no durations, so it is not used.

## Confidence

`key_margin` = P(best key) − P(second-best key). Out-of-fold on McGill:

| Keep most-confident | Min margin | Tonic acc. | Key acc. |
|---|---|---|---|
| 100% | — | 83.4% | 81.6% |
| 90% | 0.163 | 87.4% | 86.0% |
| **80%** | **0.387** | **91.1%** | **90.0%** |
| 70% | 0.557 | 92.9% | 93.0% |
| 50% | 0.829 | 97.0% | 97.3% |

**Cutoff:** `key_low_conf = key_margin < 0.387`. That keeps about 80% of McGill at about 91% tonic accuracy, and flags 20.3% of Chordonomicon.

**Songs are flagged, not dropped.** In Chordonomicon the low-confidence share rises from 11% (1950s) to about 21% (1980s onward). By genre it is highest for electronic (29%), metal (29%) and rap (26%) and lowest for country (14%). It also rises with song length. Dropping these songs would bias trends toward simplicity, so the main analysis keeps all songs and P18 re-runs key-dependent measures without them.

## Chordonomicon output
`data/interim/chordonomicon_keys.parquet`: 679,807 songs, with `est_tonic`, `est_mode`, `key_score`, `key_margin` and `key_low_conf`.
- **Most common tonics:** G, C, A, D, E (guitar-friendly keys, as expected from tabs, where a capo shifts the written key).
- **Estimated minor share by decade (1955–2023):** 1950s 9.6% · 60s 12.1% · 70s 15.4% · 80s 21.7% · 90s 19.2% · 00s 22.9% · 10s 24.5% · 20s 23.8%. It rises, in line with Schellenberg & von Scheve (2012). Analysed properly in P15.

## Caveats
- The model is trained on 1958–1991 chart pop and applied to a corpus that is mostly 2000s–2020s, with more modal and loop-based genres. That is not validated beyond McGill's era, so the confidence flag and the P18 robustness check matter.
- Mode labels for McGill are inferred, not annotated.
