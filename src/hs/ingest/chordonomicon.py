"""Chordonomicon ingest: download from Hugging Face, convert to parquet, profile.

Usage: ``uv run python -m hs.ingest.chordonomicon [--profile-only]``
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd
from huggingface_hub import HfApi, hf_hub_download

REPO_ID = "ailsntua/Chordonomicon"
CSV_NAME = "chordonomicon_v2.csv"
RAW_DIR = Path("data/raw/chordonomicon")
PARQUET = Path("data/interim/chordonomicon.parquet")
PROFILE_JSON = Path("data/interim/chordonomicon_profile.json")

SECTION_RE = re.compile(r"<([a-z_]+?)_?\d*>")

DTYPES = {
    "id": "int64",
    "chords": "string",
    "release_date": "string",
    "genres": "string",
    "decade": "float64",
    "rock_genre": "string",
    "artist_id": "string",
    "main_genre": "string",
    "spotify_song_id": "string",
    "spotify_artist_id": "string",
}


def download() -> tuple[Path, str]:
    """Download the CSV (cached) and return (path, dataset commit sha)."""
    sha = HfApi().dataset_info(REPO_ID).sha
    path = hf_hub_download(REPO_ID, CSV_NAME, repo_type="dataset", local_dir=RAW_DIR, revision=sha)
    hf_hub_download(REPO_ID, "README.md", repo_type="dataset", local_dir=RAW_DIR, revision=sha)
    return Path(path), sha


def parse_genres(s: str | None) -> list[str]:
    """Spotify genre string like "'pop rock' 'post-grunge'" -> list."""
    if not isinstance(s, str) or not s.strip():
        return []
    return re.findall(r"'([^']*)'", s)


def split_tokens(chords: str) -> tuple[list[str], list[str]]:
    """Split a chord string into (chord tokens, section tags)."""
    toks = chords.split()
    sections = [t for t in toks if t.startswith("<")]
    chords_only = [t for t in toks if not t.startswith("<")]
    return chords_only, sections


def load_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path, dtype=DTYPES, keep_default_na=True)
    df["release_date"] = df["release_date"].str.strip()
    # dates come as YYYY-MM-DD, YYYY-MM or YYYY; take the year directly
    df["release_year"] = pd.to_numeric(df["release_date"].str[:4], errors="coerce").astype("Int64")
    df["date_precision"] = df["release_date"].str.len().map({10: "day", 7: "month", 4: "year"})
    # pipe-joined (not a list column) so parquet round-trips cleanly
    df["spotify_genres"] = df["genres"].map(lambda g: "|".join(parse_genres(g))).astype("string")
    return df


def profile(df: pd.DataFrame) -> dict:
    toks = df["chords"].fillna("").map(split_tokens)
    n_chords = toks.map(lambda t: len(t[0]))
    has_sections = toks.map(lambda t: len(t[1]) > 0)
    section_types = (
        toks.map(lambda t: {SECTION_RE.sub(r"\1", s) for s in t[1]}).explode().value_counts()
    )
    vocab = toks.map(lambda t: t[0]).explode().value_counts()
    rd = df["release_date"].dropna()
    year = df["release_year"]
    return {
        "rows": len(df),
        "columns": list(df.columns),
        "null_rate": df.drop(columns=["spotify_genres"]).isna().mean().round(4).to_dict(),
        "duplicate_ids": int(df["id"].duplicated().sum()),
        "duplicate_spotify_song_ids": int(df["spotify_song_id"].dropna().duplicated().sum()),
        "duplicate_chord_strings": int(df["chords"].duplicated().sum()),
        "distinct_artist_ids": int(df["artist_id"].nunique()),
        "chords_per_song": n_chords.describe(percentiles=[0.01, 0.1, 0.5, 0.9, 0.99])
        .round(1)
        .to_dict(),
        "share_with_section_tags": round(float(has_sections.mean()), 4),
        "section_types_top": section_types.head(15).to_dict(),
        "chord_vocab_size": int(len(vocab)),
        "chord_tokens_top30": vocab.head(30).to_dict(),
        "release_date_share_jan01": round(float(rd.str.endswith("-01-01").mean()), 4),
        "release_date_formats": rd.str.len().value_counts().to_dict(),
        "year_min": int(year.min()),
        "year_max": int(year.max()),
        "songs_by_decade": (year.dropna() // 10 * 10)
        .astype(int)
        .value_counts()
        .sort_index()
        .to_dict(),
        "main_genre_counts": df["main_genre"].value_counts(dropna=False).to_dict(),
        "main_genre_by_decade": pd.crosstab(year // 10 * 10, df["main_genre"])
        .rename(index=lambda x: str(int(x)))
        .to_dict(orient="index"),
        "rock_genre_counts": df["rock_genre"].value_counts().head(20).to_dict(),
        "has_spotify_genres": round(
            float((df["spotify_genres"].fillna("").str.len() > 0).mean()), 4
        ),
    }


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    return o


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--profile-only", action="store_true")
    args = ap.parse_args(argv)

    if args.profile_only and PARQUET.exists():
        df = pd.read_parquet(PARQUET)
        meta = {}
    else:
        path, sha = download()
        df = load_csv(path)
        PARQUET.parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(PARQUET, index=False)
        meta = {"hf_revision": sha, "csv_bytes": path.stat().st_size}
    prof = _jsonable({**meta, "parquet_bytes": PARQUET.stat().st_size, **profile(df)})
    PROFILE_JSON.write_text(json.dumps(prof, indent=2, default=str))
    print(json.dumps(prof, indent=2, default=str))


if __name__ == "__main__":
    main()
