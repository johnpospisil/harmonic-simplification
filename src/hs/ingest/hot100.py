"""Billboard Hot 100 ingest (mhollingshead/billboard-hot-100, weekly charts 1958–present).

Outputs (data/interim/):
- ``hot100_weekly.parquet``: one row per song × chart week
- ``hot100_songs.parquet``: one row per charting song (title + credit), with peak, weeks, dates
- ``hot100_artists.parquet``: one row per (song, normalised artist-name candidate), for joins

Usage: ``uv run python -m hs.ingest.hot100``
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import requests

from hs.textnorm import artist_candidates, norm, norm_title, primary_artist

URL = "https://raw.githubusercontent.com/mhollingshead/billboard-hot-100/main/all.json"
RAW = Path("data/raw/hot100/all.json")
OUT_DIR = Path("data/interim")


def download(force: bool = False) -> Path:
    if RAW.exists() and not force:
        return RAW
    RAW.parent.mkdir(parents=True, exist_ok=True)
    r = requests.get(URL, timeout=300)
    r.raise_for_status()
    RAW.write_bytes(r.content)
    return RAW


def weekly_table(charts: list[dict]) -> pd.DataFrame:
    rows = [
        {
            "chart_date": w["date"],
            "rank": e["this_week"],
            "title": e["song"],
            "artist": e["artist"],
            "last_week": e["last_week"],
            "peak_position": e["peak_position"],
            "weeks_on_chart": e["weeks_on_chart"],
        }
        for w in charts
        for e in w["data"]
    ]
    df = pd.DataFrame(rows)
    df["chart_date"] = pd.to_datetime(df["chart_date"])
    for c in ["rank", "last_week", "peak_position", "weeks_on_chart"]:
        df[c] = df[c].astype("Int64")
    return df


def songs_table(weekly: pd.DataFrame) -> pd.DataFrame:
    w = weekly.assign(
        title_norm=weekly["title"].map(norm_title), artist_norm=weekly["artist"].map(norm)
    )
    w["song_key"] = w["title_norm"] + "|" + w["artist_norm"]
    g = w.groupby("song_key")
    songs = g.agg(
        title=("title", "first"),
        artist=("artist", "first"),
        title_norm=("title_norm", "first"),
        artist_norm=("artist_norm", "first"),
        first_chart_date=("chart_date", "min"),
        last_chart_date=("chart_date", "max"),
        peak=("rank", "min"),
        weeks=("chart_date", "nunique"),
        debut_rank=("rank", "first"),
    ).reset_index()
    # 'first' above follows chart order because weekly is sorted by date then rank
    songs["first_chart_year"] = songs["first_chart_date"].dt.year
    songs["primary_artist_norm"] = songs["artist"].map(lambda a: norm(primary_artist(a)))
    songs["n_runs"] = (
        g["chart_date"].apply(lambda d: int((d.sort_values().diff().dt.days > 7).sum()) + 1).values
    )
    return songs


def artists_table(songs: pd.DataFrame) -> pd.DataFrame:
    rows = [
        {"song_key": k, "artist_cand": c, "cand_rank": i}
        for k, credit in zip(songs["song_key"], songs["artist"], strict=True)
        for i, c in enumerate(artist_candidates(credit))
    ]
    return pd.DataFrame(rows)


def main() -> None:
    charts = json.loads(download().read_text())
    weekly = weekly_table(charts).sort_values(["chart_date", "rank"]).reset_index(drop=True)
    songs = songs_table(weekly)
    artists = artists_table(songs)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    weekly.to_parquet(OUT_DIR / "hot100_weekly.parquet", index=False)
    songs.to_parquet(OUT_DIR / "hot100_songs.parquet", index=False)
    artists.to_parquet(OUT_DIR / "hot100_artists.parquet", index=False)

    gaps = weekly["chart_date"].drop_duplicates().sort_values().diff().dt.days
    prof = {
        "weeks": int(weekly["chart_date"].nunique()),
        "date_range": [
            str(weekly["chart_date"].min().date()),
            str(weekly["chart_date"].max().date()),
        ],
        "weekly_rows": len(weekly),
        "rows_per_week": weekly.groupby("chart_date").size().value_counts().to_dict(),
        "week_gap_days": gaps.value_counts().to_dict(),
        "songs": len(songs),
        "songs_by_decade": (songs["first_chart_year"] // 10 * 10)
        .value_counts()
        .sort_index()
        .to_dict(),
        "distinct_artist_credits": int(songs["artist"].nunique()),
        "distinct_artist_candidates": int(artists["artist_cand"].nunique()),
        "songs_with_reentry": int((songs["n_runs"] > 1).sum()),
        "number_ones": int((songs["peak"] == 1).sum()),
        "weeks_on_chart_median": float(songs["weeks"].median()),
        "weeks_field_vs_count_mismatch": int(
            (
                weekly.groupby(weekly["title"].map(norm_title) + "|" + weekly["artist"].map(norm))[
                    "weeks_on_chart"
                ].max()
                < songs.set_index("song_key")["weeks"]
            ).sum()
        ),
    }
    prof = json.loads(json.dumps(prof, default=str))
    (OUT_DIR / "hot100_profile.json").write_text(json.dumps(prof, indent=2))
    print(json.dumps(prof, indent=2))


if __name__ == "__main__":
    main()
