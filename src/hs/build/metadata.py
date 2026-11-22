"""P09: song metadata (artist names, titles) and corrected release dates.

Pipeline (each step's API job is resumable and cached):
1. ``artists``: Spotify artist ID → name, from MusicBrainz's Spotify-URL relations
   (plus the ~560 names fetched from the Spotify Web API before the quota block).
2. ``charted artists``: names that match a Hot 100 artist candidate (``hs.textnorm``).
3. ``title targets``: every song by a charted artist, plus a decade-balanced random sample of
   songs by other named artists. Titles come from Spotify oEmbed.
4. ``Hot 100 song match``: normalised title + any artist candidate.
5. ``MusicBrainz date queries``: every Hot 100-matched song plus a decade-balanced sample.
6. ``corrected date``: earliest of (MusicBrainz first release, Hot 100 first chart date,
   Chordonomicon date). An original release can't be later than any of them.

Usage:
  uv run python -m hs.build.metadata targets   # write title targets (after artist lookup)
  uv run python -m hs.build.metadata queries   # write MB date queries (after titles)
  uv run python -m hs.build.metadata build     # assemble data/interim/song_meta.parquet
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from hs.ingest import musicbrainz as mb
from hs.ingest import oembed
from hs.ingest.spotify import CACHE as SPOTIFY_CACHE
from hs.textnorm import artist_candidates, norm, norm_title

DATA = Path("data/interim")
SAMPLE_PER_DECADE_TITLES = 3000
SAMPLE_PER_DECADE_MB = 2500
DECADES = range(1950, 2030, 10)


def artist_names() -> pd.DataFrame:
    """spotify_artist_id → artist_name, mb_artist_id, name_source."""
    m = mb.spotify_artist_table()
    cols = {"spotify_id": "spotify_artist_id", "name": "artist_name", "mbid": "mb_artist_id"}
    m = m[m["name"].notna()].rename(columns=cols)
    m["name_source"] = "musicbrainz"
    rows = []
    if SPOTIFY_CACHE.exists():
        con = sqlite3.connect(SPOTIFY_CACHE)
        for i, body in con.execute(
            "SELECT id, body FROM responses WHERE kind='artist' AND status=200"
        ):
            rows.append({"spotify_artist_id": i, "artist_name": json.loads(body)["name"]})
    sp = pd.DataFrame(rows, columns=["spotify_artist_id", "artist_name"])
    sp = sp[~sp["spotify_artist_id"].isin(m["spotify_artist_id"])].assign(name_source="spotify_api")
    return pd.concat([m[["spotify_artist_id", "artist_name", "mb_artist_id", "name_source"]], sp],
                     ignore_index=True)  # fmt: skip


def hot100_candidate_set() -> set[str]:
    return set(pd.read_parquet(DATA / "hot100_artists.parquet")["artist_cand"])


def songs_with_artists() -> pd.DataFrame:
    cn = pd.read_parquet(
        DATA / "chordonomicon.parquet",
        columns=["id", "spotify_song_id", "spotify_artist_id", "release_year", "release_date"],
    )
    names = artist_names()
    df = cn.merge(names, on="spotify_artist_id", how="left")
    cands = hot100_candidate_set()
    df["artist_norm"] = df["artist_name"].map(norm)
    df["artist_charted"] = df["artist_norm"].isin(cands) & df["artist_norm"].ne("")
    return df


def title_targets(seed: int = 0) -> pd.DataFrame:
    df = songs_with_artists()
    df = df[df["spotify_song_id"].notna() & df["artist_name"].notna()]
    charted = df[df["artist_charted"]]
    rest = df[~df["artist_charted"] & df["release_year"].notna()]
    rng = np.random.default_rng(seed)
    dec = rest["release_year"] // 10 * 10
    sample = pd.concat(
        [
            rest[dec == d].sample(
                min(SAMPLE_PER_DECADE_TITLES, int((dec == d).sum())),
                random_state=int(rng.integers(1e9)),
            )
            for d in DECADES
        ]  # fmt: skip
    )
    out = pd.concat([charted.assign(target="charted_artist"), sample.assign(target="sample")])
    return out.drop_duplicates("spotify_song_id")


def with_titles(df: pd.DataFrame) -> pd.DataFrame:
    t = oembed.titles().rename(columns={"track_id": "spotify_song_id", "title": "track_title"})
    return df.merge(t[["spotify_song_id", "track_title"]], on="spotify_song_id", how="left")


def match_hot100(df: pd.DataFrame) -> pd.DataFrame:
    """Exact match on normalised title + any artist candidate. Adds hot100 columns."""
    hs = pd.read_parquet(DATA / "hot100_songs.parquet")
    ha = pd.read_parquet(DATA / "hot100_artists.parquet")
    hkey = ha.merge(hs[["song_key", "title_norm"]], on="song_key")
    hkey = hkey.drop_duplicates(["title_norm", "artist_cand", "song_key"])
    d = df[df["track_title"].notna()].copy()
    d["title_norm"] = d["track_title"].map(norm_title)
    d["cands"] = d["artist_name"].map(artist_candidates)
    ex = d[["id", "title_norm", "cands"]].explode("cands").rename(columns={"cands": "artist_cand"})
    m = ex.merge(hkey[["title_norm", "artist_cand", "song_key"]], on=["title_norm", "artist_cand"])
    m = m.drop_duplicates("id")  # first match per song
    m = m.merge(hs[["song_key", "first_chart_date", "peak", "weeks"]], on="song_key")
    m = m.rename(columns={"song_key": "hot100_key", "first_chart_date": "hot100_first_date",
                          "peak": "hot100_peak", "weeks": "hot100_weeks"})  # fmt: skip
    return df.merge(m.drop(columns=["title_norm", "artist_cand"]), on="id", how="left")


def mb_queries(df: pd.DataFrame, seed: int = 1) -> pd.DataFrame:
    d = df[df["track_title"].notna() & df["artist_name"].notna()]
    charted = d[d["hot100_key"].notna()]
    rest = d[d["hot100_key"].isna() & d["release_year"].notna()]
    dec = rest["release_year"] // 10 * 10
    sample = pd.concat(
        [
            rest[dec == k].sample(
                min(SAMPLE_PER_DECADE_MB, int((dec == k).sum())), random_state=seed + k
            )
            for k in DECADES
        ]  # fmt: skip
    )
    q = pd.concat([charted.assign(mb_target="hot100"), sample.assign(mb_target="sample")])
    return q.rename(columns={"id": "key", "track_title": "title", "artist_name": "artist"})[
        ["key", "title", "artist", "mb_target"]
    ].drop_duplicates("key")


def corrected_dates(df: pd.DataFrame) -> pd.DataFrame:
    """Earliest of MB first release, Hot 100 debut and Chordonomicon date (as years)."""
    yrs = pd.DataFrame(
        {
            "chordonomicon": df["release_year"].astype("Float64"),
            "hot100": pd.to_datetime(df["hot100_first_date"]).dt.year.astype("Float64"),
            "musicbrainz": pd.to_numeric(
                df["mb_date"].astype("string").str[:4], errors="coerce"
            ).astype("Float64"),
        },
        index=df.index,
    )
    df["year_corrected"] = yrs.min(axis=1, skipna=True).astype("Int64")
    df["year_source"] = yrs.idxmin(axis=1, skipna=True).where(yrs.notna().any(axis=1))
    df["year_shift"] = (df["release_year"] - df["year_corrected"]).astype("Int64")
    df["date_checked"] = df["mb_looked_up"].fillna(False) | df["hot100_key"].notna()
    return df


def main(step: str) -> None:
    if step == "targets":
        t = title_targets()
        (DATA / "oembed_targets.txt").write_text("\n".join(t["spotify_song_id"]))
        print(t["target"].value_counts().to_string(), "\ntotal", len(t))
    elif step == "queries":
        df = match_hot100(with_titles(songs_with_artists()))
        q = mb_queries(df)
        q.to_parquet(DATA / "mb_queries.parquet", index=False)
        print(q["mb_target"].value_counts().to_string())
    elif step == "build":
        df = match_hot100(with_titles(songs_with_artists()))
        q = pd.read_parquet(DATA / "mb_queries.parquet")
        res = mb.results(q).rename(columns={"key": "id"})
        df = df.merge(res, on="id", how="left")
        df = corrected_dates(df)
        df.drop(columns=["artist_norm"]).to_parquet(DATA / "song_meta.parquet", index=False)
        print(df[["artist_name", "track_title", "hot100_key", "mb_date"]].notna().mean().round(3))
    else:
        raise SystemExit(f"unknown step {step}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "")
