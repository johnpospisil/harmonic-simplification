"""P10: quality filters, duplicate tabs, cover flags and genre groups.

Every Chordonomicon row is kept in the output with a ``drop_reason`` (null = kept), so each
filter's effect can be counted and reversed. Steps, in order (a row gets the first reason that
applies):

1. ``no_chords``   no parseable chord changes
2. ``short``       fewer than ``MIN_CHANGES`` chord changes after collapsing repeats
                   (mostly fragments; see docs/validation/filters.md)
3. ``bad_spotify_link``        the tab shares its Spotify track ID with other tabs. These are
                               mostly *different* songs linked to the wrong track (only ~21% of
                               pairs have similar progressions), Chordonomicon gives none of them
                               a date, and their title/artist/genre come from the wrong track.
4. ``dup_chords_same_artist``  identical chord string by the same artist
5. ``dup_title_same_artist``   same normalised title by the same artist (titled songs only)

Within a duplicate group we keep the tab with the most chord changes (ties: lowest id) and
record it in ``dup_of``. Filters run before dedup, so a short tab never wins a group.

Covers are **flagged, not dropped** (user decision 2026-11-25): among kept titled songs with the
same normalised title but different artists, every version except the earliest is flagged
``is_cover``. The flag is deliberately broad (some shared titles are different songs). We tried to
confirm covers by progression similarity, but two tabs of the *same* song by the same artist
overlap little more than random pairs, so similarity can't separate covers from namesakes. The
key-free similarity is kept in ``cover_sim`` for anyone who wants a stricter cut.

Output: ``data/interim/songs_filtered.parquet`` and ``filter_report.json``.
Usage: ``uv run python -m hs.build.dedup``
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

from hs.build import genres
from hs.build.parse_chords import parse_chordonomicon
from hs.textnorm import norm_title

DATA = Path("data/interim")
MIN_CHANGES = 8  # user decision 2026-11-25
_SECTION = re.compile(r"^<.*>$")


def keep_best(df: pd.DataFrame, key: str | list[str], eligible: pd.Series, reason: str) -> None:
    """Mark all but the longest tab in each duplicate group (in place)."""
    cand = df[eligible & df["drop_reason"].isna()]
    keys = [key] if isinstance(key, str) else key
    cand = cand.dropna(subset=keys)
    dup = cand[cand.duplicated(keys, keep=False)]
    if dup.empty:
        return
    order = dup.sort_values(["n_changes", "id"], ascending=[False, True])
    best = order.drop_duplicates(keys).set_index(keys)["id"]
    winner = (
        dup.join(best.rename("winner"), on=keys)["winner"] if len(keys) > 1 else dup[key].map(best)
    )
    lose = dup.index[dup["id"] != winner]
    df.loc[lose, "drop_reason"] = reason
    df.loc[lose, "dup_of"] = winner.loc[lose].to_numpy()


def moves(chords: str) -> frozenset[tuple]:
    """Key-free progression fingerprint: set of consecutive pairs of chord moves.

    A move is (root interval mod 12, triad from, triad to), so it doesn't depend on the key
    estimate or on transposition (capo).
    """
    seq: list[tuple[int, str]] = []
    for t in chords.split():
        if _SECTION.match(t):
            continue
        c = parse_chordonomicon(t)
        if c is not None and (not seq or seq[-1] != (c.root, c.triad)):
            seq.append((c.root, c.triad))
    mv = [((b[0] - a[0]) % 12, a[1], b[1]) for a, b in zip(seq, seq[1:], strict=False)]
    return frozenset(zip(mv, mv[1:], strict=False))


def jaccard(a: frozenset, b: frozenset) -> float:
    return len(a & b) / len(a | b) if a or b else 0.0


def cover_pairs(df: pd.DataFrame) -> pd.DataFrame:
    """Every non-earliest version vs the earliest version of each shared title."""
    t = df[df["drop_reason"].isna() & df["title_norm"].fillna("").ne("")]
    t = t[t.groupby("title_norm")["artist_key"].transform("nunique") > 1]
    t = t.sort_values(["title_norm", "year_corrected", "id"], na_position="last")
    first = t.drop_duplicates("title_norm").set_index("title_norm")
    other = t[~t["id"].isin(first["id"])]
    other = other.assign(orig_id=other["title_norm"].map(first["id"]),
                         orig_artist=other["title_norm"].map(first["artist_key"]))  # fmt: skip
    other = other[other["artist_key"] != other["orig_artist"]]
    chords = df.set_index("id")["chords"]
    bg = {i: moves(chords[i]) for i in set(other["id"]) | set(other["orig_id"])}
    sim = [jaccard(bg[a], bg[b]) for a, b in zip(other["id"], other["orig_id"], strict=True)]
    return other.assign(cover_sim=sim)[["id", "orig_id", "cover_sim"]]


def build() -> tuple[pd.DataFrame, dict]:
    cn = pd.read_parquet(
        DATA / "chordonomicon.parquet",
        columns=["id", "chords", "spotify_song_id", "spotify_artist_id", "artist_id",
                 "spotify_genres", "main_genre"],
    )  # fmt: skip
    ms = pd.read_parquet(DATA / "measures_chordonomicon.parquet", columns=["id", "n_changes"])
    meta = pd.read_parquet(
        DATA / "song_meta.parquet",
        columns=["id", "artist_name", "track_title", "year_corrected", "date_uncertain"],
    )
    df = cn.merge(ms, on="id", how="left").merge(meta, on="id", how="left")
    df["artist_key"] = df["spotify_artist_id"].fillna(df["artist_id"])
    df["title_norm"] = df["track_title"].map(norm_title, na_action="ignore")
    df["drop_reason"] = pd.Series(pd.NA, index=df.index, dtype="string")
    df["dup_of"] = pd.Series(pd.NA, index=df.index, dtype="Int64")

    nc = df["n_changes"].fillna(0)
    df.loc[nc == 0, "drop_reason"] = "no_chords"
    df.loc[df["drop_reason"].isna() & (nc < MIN_CHANGES), "drop_reason"] = "short"
    sid = df["spotify_song_id"]
    shared = sid.notna() & sid.duplicated(keep=False)
    df.loc[df["drop_reason"].isna() & shared, "drop_reason"] = "bad_spotify_link"
    every = pd.Series(True, index=df.index)
    keep_best(df, ["artist_key", "chords"], every, "dup_chords_same_artist")
    keep_best(df, ["artist_key", "title_norm"], df["title_norm"].fillna("").ne(""),
              "dup_title_same_artist")  # fmt: skip

    pairs = cover_pairs(df).set_index("id")
    df["is_cover"] = df["id"].isin(pairs.index)
    df["cover_of"] = df["id"].map(pairs["orig_id"]).astype("Int64")
    df["cover_sim"] = df["id"].map(pairs["cover_sim"])
    titled = df["kept"] if "kept" in df else df["drop_reason"].isna()
    n_art = df[titled].groupby("title_norm")["artist_key"].nunique()
    df["title_n_artists"] = df["title_norm"].map(n_art).astype("Int64")

    df["genre_group"] = genres.assign(df["spotify_genres"])
    df["kept"] = df["drop_reason"].isna()
    report = make_report(df, pairs)
    cols = ["id", "kept", "drop_reason", "dup_of", "n_changes", "artist_key", "title_norm",
            "is_cover", "cover_of", "cover_sim", "title_n_artists", "genre_group",
            "main_genre"]  # fmt: skip
    return df[cols], report


def make_report(df: pd.DataFrame, pairs: pd.DataFrame) -> dict:
    dec = (df["year_corrected"] // 10 * 10).astype("Int64")
    steps = df["drop_reason"].fillna("kept").value_counts()
    by_dec = (
        pd.crosstab(dec, df["drop_reason"].fillna("kept"), normalize="index")
        .loc[1950:2020]
        .round(4)
    )
    kept = df[df["kept"]]
    return {
        "rows_in": len(df),
        "rows_kept": int(df["kept"].sum()),
        "by_reason": {k: int(v) for k, v in steps.items()},
        "by_decade_share": {str(k): v for k, v in by_dec.to_dict(orient="index").items()},
        "covers": {
            "titled_kept": int(kept["title_norm"].fillna("").ne("").sum()),
            "shared_title_other_artist": len(pairs),
            "flagged": int(kept["is_cover"].sum()),
            "flagged_sim_ge_0.3": int((kept["cover_sim"] >= 0.3).sum()),
            "sim_quantiles": pairs["cover_sim"]
            .quantile([0.1, 0.25, 0.5, 0.75, 0.9])
            .round(3)
            .to_dict(),
        },  # fmt: skip
        "genre_groups_kept": kept["genre_group"].fillna("unknown").value_counts().to_dict(),
    }


def main() -> None:
    df, report = build()
    df.to_parquet(DATA / "songs_filtered.parquet", index=False)
    (DATA / "filter_report.json").write_text(json.dumps(report, indent=2, default=float))
    print(json.dumps({k: report[k] for k in ["rows_in", "rows_kept", "by_reason", "covers"]},
                     indent=2, default=float))  # fmt: skip


if __name__ == "__main__":
    np.seterr(all="ignore")
    main()
