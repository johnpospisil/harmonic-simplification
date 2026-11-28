"""P22: the public derived-measures release.

One row per kept Chordonomicon song (P10 filters), derived values only: no chords, no titles or
artist names, no chart positions, no Spotify or MusicBrainz IDs. Songs are identified by their
Chordonomicon row ``id`` so users can join back to the original dataset.

Licence: CC BY-NC 4.0, matching Chordonomicon. Output in ``release/``:
- ``harmonic_measures_v1.csv.gz``
- ``DATA_CARD.md`` is hand-written and committed; this module checks it lists every column.

Usage: ``uv run python -m hs.release``
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import pandas as pd

SONGS = Path("data/processed/songs.parquet")
OUT = Path("release")
NAME = "harmonic_measures_v1.csv.gz"

COLUMNS = {
    "id": "chordonomicon_id",
    "year": "year",
    "year_source": "year_source",
    "date_checked": "date_checked",
    "date_uncertain": "date_uncertain",
    "in_window": "in_window",
    "genre_group": "genre_group",
    "is_cover": "possible_cover",
    "on_hot100": "on_hot100",
    "est_tonic_name": "key_tonic",
    "est_mode": "key_mode",
    "key_low_conf": "key_low_confidence",
    "n_changes": "n_changes",
    "distinct_chords": "distinct_chords",
    "distinct_w": "distinct_w",
    "h1_w": "h1_w",
    "h2_w": "h2_w",
    "lz_w": "lz_w",
    "stm_w": "chord_surprise",
    "loop": "main_loop",
    "loop_coverage": "loop_coverage",
    "nondiatonic_share": "nondiatonic_share",
    "nondiatonic_excl_borrowed": "nondiatonic_excl_borrowed",
    "secondary_share": "secondary_share",
    "borrowed_share": "borrowed_share",
    "chromatic_share": "chromatic_share",
    "extended_share": "extended_share",
    "conv_surprisal": "conventionality_surprisal",
}
# source columns that must never be released (raw chords, names, IDs, chart positions)
FORBIDDEN_SOURCE = {
    "chords", "roman", "categories", "track_title", "title_norm", "artist_name", "artist_key",
    "cover_of", "spotify_song_id", "spotify_artist_id", "spotify_genres", "mb_artist_id",
    "mb_recording_id", "mb_date", "release_date", "hot100_key", "hot100_peak", "hot100_weeks",
    "hot100_first_date", "hot100_debut_rank", "hot100_score", "mcgill_id",
}  # fmt: skip
# words that must not appear in any released column name
FORBIDDEN_WORDS = ("title", "artist", "spotify", "peak", "weeks", "roman", "mcgill")


def build(s: pd.DataFrame) -> pd.DataFrame:
    out = s[list(COLUMNS)].rename(columns=COLUMNS)
    out["year"] = out["year"].astype("Int64")
    for c in ["date_checked", "date_uncertain", "in_window", "possible_cover", "on_hot100",
              "key_low_confidence"]:  # fmt: skip
        out[c] = out[c].fillna(False).astype(bool)
    num = out.select_dtypes("float").columns
    out[num] = out[num].round(4)
    bad = [k for k in COLUMNS if k in FORBIDDEN_SOURCE]
    bad += [c for c in out.columns if any(w in c for w in FORBIDDEN_WORDS)]
    if bad:
        raise ValueError(f"forbidden columns in release: {bad}")
    return out.sort_values("chordonomicon_id").reset_index(drop=True)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    out = build(pd.read_parquet(SONGS))
    card = (OUT / "DATA_CARD.md").read_text()
    missing = [c for c in out.columns if f"`{c}`" not in card]
    if missing:
        raise SystemExit(f"DATA_CARD.md does not document: {missing}")
    path = OUT / NAME
    out.to_csv(path, index=False, compression={"method": "gzip", "mtime": 0})
    sha = hashlib.sha256(path.read_bytes()).hexdigest()
    print(f"{path}: {len(out):,} rows × {out.shape[1]} columns, "
          f"{path.stat().st_size / 1e6:.1f} MB, sha256 {sha}")  # fmt: skip


if __name__ == "__main__":
    main()
