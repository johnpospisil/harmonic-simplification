"""P20: data files for the song explorer page (``report/explorer.qmd``).

Derived values only (licensing, CLAUDE.md): per song the title and artist name, release year,
genre group, estimated key, the main 4-chord loop, the five most-used chords (as % of chord
changes, in the song's own key), the seven measures and their **era percentiles**, and a
Hot 100 yes/no flag. No full chord progressions, no chart positions.

Era percentile: the song's rank among all in-window songs (titled or not) released within
±2 years (mid-rank for ties), 0–100.

Outputs (``report/explorer-data/``):
- ``songs.csv``   one row per titled song in 1955–2022
- ``era.csv``     5/25/50/75/95th percentiles of each measure per release year (±2 y window)
- ``artists.csv`` per artist: songs, years, mean of each measure and mean song percentile

Usage: ``uv run python -m hs.build.app_data``
"""

from __future__ import annotations

from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

SONGS = Path("data/processed/songs.parquet")
ROMAN = Path("data/interim/chordonomicon_roman.parquet")
OUT = Path("report/explorer-data")
Y0, Y1 = 1955, 2022
HALF = 2
MEASURES = ["stm_w", "distinct_w", "loop_coverage", "nondiatonic_share", "extended_share",
            "conv_surprisal"]  # fmt: skip
QUANTS = [5, 25, 50, 75, 95]
TOP_CHORDS = 5


def era_percentiles(year: np.ndarray, value: np.ndarray, target_year: np.ndarray,
                    target_value: np.ndarray, half: int = HALF) -> np.ndarray:  # fmt: skip
    """Mid-rank percentile of each target value among reference values within ±half years."""
    out = np.full(len(target_value), np.nan)
    ok_ref = ~np.isnan(value)
    for y in np.unique(target_year):
        ref = np.sort(value[ok_ref & (np.abs(year - y) <= half)])
        idx = np.flatnonzero((target_year == y) & ~np.isnan(target_value))
        if len(ref) == 0 or len(idx) == 0:
            continue
        v = target_value[idx]
        lo = np.searchsorted(ref, v, side="left")
        hi = np.searchsorted(ref, v, side="right")
        out[idx] = 100 * (lo + hi) / 2 / len(ref)
    return out


def era_quantiles(d: pd.DataFrame, half: int = HALF) -> pd.DataFrame:
    rows = []
    yr = d["year"].to_numpy()
    for y in range(Y0, Y1 + 1):
        w = d[np.abs(yr - y) <= half]
        for m in MEASURES:
            q = np.nanpercentile(w[m].to_numpy(float), QUANTS)
            rows.append(
                {"year": y, "measure": m, **{f"p{k}": v for k, v in zip(QUANTS, q, strict=True)}}
            )
    return pd.DataFrame(rows)


def top_chords(roman: str, k: int = TOP_CHORDS) -> str:
    """'I 31|V 24|vi 18|IV 15|ii 4' — share (%) of chord changes, sections dropped."""
    toks = [t for t in roman.split() if t[0] != "<"]
    seq = [t for i, t in enumerate(toks) if i == 0 or t != toks[i - 1]]
    if not seq:
        return ""
    c = Counter(seq)
    n = len(seq)
    return "|".join(f"{t} {round(100 * v / n)}" for t, v in c.most_common(k))


def build() -> dict[str, pd.DataFrame]:
    cols = ["id", "track_title", "artist_name", "artist_key", "year", "genre_group",
            "est_tonic_name", "est_mode", "key_low_conf", "loop", "on_hot100", "n_changes",
            *MEASURES]  # fmt: skip
    s = pd.read_parquet(SONGS, columns=cols)
    s = s[s["year"].between(Y0, Y1)].copy()
    s["year"] = s["year"].astype(int)
    era = era_quantiles(s)
    t = s[s["track_title"].notna() & s["artist_name"].notna()].copy()
    for m in MEASURES:
        t[f"{m}_pct"] = era_percentiles(s["year"].to_numpy(), s[m].to_numpy(float),
                                        t["year"].to_numpy(), t[m].to_numpy(float))  # fmt: skip
    rom = pd.read_parquet(ROMAN, columns=["id", "roman"])
    rom = rom[rom["id"].isin(t["id"])]
    t = t.merge(rom.assign(top=[top_chords(r) for r in rom["roman"]])[["id", "top"]], on="id",
                how="left")  # fmt: skip
    t["key"] = t["est_tonic_name"] + np.where(t["est_mode"] == "minor", " minor", " major")
    t["loop"] = t["loop"].fillna("").str.replace(" ", "–")
    t["genre"] = t["genre_group"].fillna("unknown")
    t["hot100"] = t["on_hot100"].fillna(False).astype(int)
    t["key_low_conf"] = t["key_low_conf"].fillna(False).astype(int)
    keep = ["id", "track_title", "artist_name", "artist_key", "year", "genre", "key",
            "key_low_conf", "loop", "top", "hot100", "n_changes", *MEASURES,
            *[f"{m}_pct" for m in MEASURES]]  # fmt: skip
    names = {"track_title": "title", "artist_name": "artist", "artist_key": "artist_id"}
    songs = t[keep].rename(columns=names)
    songs = songs.sort_values(["artist", "year", "title"]).reset_index(drop=True)
    # compact integer artist id (ordered by name) instead of the Spotify ID; no song IDs
    songs["artist_id"] = pd.factorize(songs["artist_id"])[0]
    songs = songs.drop(columns="id")
    for m in MEASURES:
        songs[m] = songs[m].round(3)
        songs[f"{m}_pct"] = songs[f"{m}_pct"].round(0).astype("Int64")
    g = songs.groupby("artist_id")
    artists = pd.DataFrame({
        "artist": g["artist"].first(), "n_songs": g.size(), "year_min": g["year"].min(),
        "year_max": g["year"].max(), "year_median": g["year"].median().round(0).astype(int),
        "genre": g["genre"].agg(lambda x: x.mode().iat[0]), "hot100_songs": g["hot100"].sum(),
        **{m: g[m].mean().round(3) for m in MEASURES},
        **{f"{m}_pct": g[f"{m}_pct"].mean().round(0) for m in MEASURES},
    }).reset_index()  # fmt: skip
    artists = artists.sort_values("n_songs", ascending=False).reset_index(drop=True)
    return {"songs": songs, "era": era.round(3), "artists": artists}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    out = build()
    for name, df in out.items():
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"{name}: {len(df)} rows, {(OUT / f'{name}.csv').stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
