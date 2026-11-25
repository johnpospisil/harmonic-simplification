"""P11: match Chordonomicon songs to the Hot 100 and to McGill, then build songs.parquet.

Matching works on kept, titled songs (P10). Three passes, first match wins:

1. ``exact``         normalised title == Hot 100 title and an artist candidate matches
2. ``fuzzy_title``   an artist candidate matches; title similarity >= ``TITLE_MIN``
3. ``fuzzy_artist``  normalised title matches; artist similarity >= ``ARTIST_MIN``

Thresholds come from a hand-checked sample (docs/validation/joins.md). McGill songs are matched
the same way against the same Chordonomicon songs, and every McGill match was hand-checked.

Output: ``data/processed/songs.parquet``: one row per kept Chordonomicon song with measures, key,
metadata, genre, flags and matches. Dropped rows stay in ``data/interim/songs_filtered.parquet``.

Usage:
  uv run python -m hs.build.joins sample   # write candidate matches for hand-checking
  uv run python -m hs.build.joins          # build songs.parquet
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd
from rapidfuzz import fuzz

from hs.textnorm import artist_candidates, norm, norm_title

DATA = Path("data/interim")
OUT = Path("data/processed/songs.parquet")
TITLE_MIN = 90.0  # set from the hand-checked sample (see docs/validation/joins.md)
ARTIST_MIN = 85.0
SCAN_MIN = 75.0  # lowest score kept as a candidate, so the sample can show what fails


_ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6"}
_BRACKETS = re.compile(r"\([^)]*\)|\[[^\]]*\]")
MIN_CORE_LEN = 8  # very short titles ("Let Go" vs "Let's Go") are too easy to confuse


def title_head(raw: str) -> str:
    """Normalised title without Spotify ' - ...' suffixes (brackets kept)."""
    return norm(re.split(r"\s[-\u2013]\s", str(raw), maxsplit=1)[0]) or norm(raw)


def title_core(raw: str) -> str:
    """``title_head`` without bracketed parts."""
    head = re.split(r"\s[-\u2013]\s", str(raw), maxsplit=1)[0]
    return norm(_BRACKETS.sub(" ", head)) or title_head(raw)


def numbers(text: str) -> frozenset[str]:
    """Numbers in a normalised title, with part/Roman numerals unified ('pt ii' -> '2')."""
    toks = text.replace("pt ", "part ").split()
    out = {t for t in toks if t.isdigit()}
    out |= {_ROMAN[b] for a, b in zip(toks, toks[1:], strict=False) if a == "part" and b in _ROMAN}
    out |= {_ROMAN[t] for t in toks[-1:] if t in _ROMAN and t != "i"}  # trailing 'II', 'III'
    return frozenset(out)


def title_score(a_raw: str, b_raw: str) -> float:
    """Similarity of two raw titles; 0 when their numbers differ or a title is very short."""
    ha, hb = title_head(a_raw), title_head(b_raw)
    if numbers(ha) != numbers(hb) or min(len(ha), len(hb)) < MIN_CORE_LEN:
        return 0.0
    return max(fuzz.ratio(ha, hb), fuzz.ratio(title_core(a_raw), title_core(b_raw)))


_NUM = dict(zip(
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
    "fifteen sixteen seventeen eighteen nineteen twenty".split(), map(str, range(21)), strict=True
)) | {"thirty": "30", "forty": "40", "fifty": "50", "sixty": "60", "seventy": "70",
      "eighty": "80", "ninety": "90", "hundred": "100"}  # fmt: skip


def _num_words(s: str) -> str:
    return " ".join(_NUM.get(w, w) for w in s.split())


def artist_score(a: str, b: str) -> float:
    """100 when one name's words are all in the other ('reba' / 'reba mcentire');
    otherwise plain character similarity, so a shared surname alone ('graham nash' /
    'crosby stills nash and young') doesn't count."""
    a, b = _num_words(a), _num_words(b)
    ta, tb = set(a.split()), set(b.split())
    short = min(a, b, key=len)
    if ta and tb and (ta <= tb or tb <= ta) and len(short) >= 4:  # not 'who' in 'guess who'
        return 100.0
    return fuzz.ratio(a, b)


def _targets_hot100() -> pd.DataFrame:
    hs = pd.read_parquet(DATA / "hot100_songs.parquet")
    ha = pd.read_parquet(DATA / "hot100_artists.parquet")
    t = ha.merge(hs[["song_key", "title_norm", "title"]], on="song_key")
    return t.rename(columns={"artist_cand": "artist_norm", "title": "title_raw"})[
        ["song_key", "title_norm", "title_raw", "artist_norm"]
    ].drop_duplicates()


def _targets_mcgill() -> pd.DataFrame:
    m = pd.read_parquet(DATA / "mcgill_songs.parquet")
    m = m[m["has_annotation"] & ~m["is_duplicate"]]
    rows = []
    for i, t, a in zip(m["id"], m["title"], m["artist"], strict=True):
        for c in artist_candidates(a):
            rows.append({"song_key": int(i), "title_norm": norm_title(t), "title_raw": t,
                         "artist_norm": c})  # fmt: skip
    return pd.DataFrame(rows).drop_duplicates()


def match(songs: pd.DataFrame, targets: pd.DataFrame, scan_min: float = SCAN_MIN) -> pd.DataFrame:
    """Best candidate per song: id, song_key, match_type, score (exact = 100).

    ``songs`` needs id, title_norm, track_title, artist_name. ``targets`` needs song_key,
    title_norm, title_raw, artist_norm (one row per artist candidate).
    """
    s = songs[["id", "title_norm", "track_title", "artist_name"]].copy()
    s["cands"] = s["artist_name"].map(artist_candidates)
    ex = s.explode("cands").rename(columns={"cands": "artist_norm"}).dropna(subset=["artist_norm"])

    # 1. exact
    m1 = ex.merge(targets, on=["title_norm", "artist_norm"])[["id", "song_key"]]
    m1 = m1.drop_duplicates("id").assign(match_type="exact", score=100.0)
    rest = ex[~ex["id"].isin(m1["id"])]

    # 2. same artist, fuzzy title
    by_artist = defaultdict(list)
    for k, t, a in targets[["song_key", "title_raw", "artist_norm"]].itertuples(index=False):
        by_artist[a].append((k, t))
    best: dict[int, tuple[float, object, str]] = {}
    for i, t, a in rest[["id", "track_title", "artist_norm"]].itertuples(index=False):
        for k, tt in by_artist.get(a, ()):
            sc = title_score(t, tt)
            if sc >= scan_min and sc > best.get(i, (-1,))[0]:
                best[i] = (sc, k, "fuzzy_title")

    # 3. same title, fuzzy artist
    by_title = defaultdict(list)
    for k, t, a in targets[["song_key", "title_norm", "artist_norm"]].itertuples(index=False):
        by_title[t].append((k, a))
    for i, t, a in rest[["id", "title_norm", "artist_norm"]].itertuples(index=False):
        for k, aa in by_title.get(t, ()):
            sc = artist_score(a, aa)
            if sc >= scan_min and sc > best.get(i, (-1,))[0]:
                best[i] = (sc, k, "fuzzy_artist")
    m2 = pd.DataFrame(
        [(i, k, typ, sc) for i, (sc, k, typ) in best.items()],
        columns=["id", "song_key", "match_type", "score"],
    )
    return pd.concat([m1, m2], ignore_index=True)


def accept(m: pd.DataFrame) -> pd.DataFrame:
    ok = (
        (m["match_type"] == "exact")
        | ((m["match_type"] == "fuzzy_title") & (m["score"] >= TITLE_MIN))
        | ((m["match_type"] == "fuzzy_artist") & (m["score"] >= ARTIST_MIN))
    )
    return m[ok]


def titled_songs() -> pd.DataFrame:
    f = pd.read_parquet(DATA / "songs_filtered.parquet", columns=["id", "kept", "title_norm"])
    meta = pd.read_parquet(DATA / "song_meta.parquet", columns=["id", "artist_name", "track_title"])
    s = f[f["kept"]].merge(meta, on="id")
    return s[s["title_norm"].fillna("").ne("") & s["artist_name"].notna()]


def sample(n_per_band: int = 25, seed: int = 0) -> None:
    """Write fuzzy Hot 100 candidates by score band, plus every McGill candidate."""
    songs = titled_songs()
    hs = pd.read_parquet(DATA / "hot100_songs.parquet").set_index("song_key")
    m = match(songs, _targets_hot100())
    m = m.merge(songs[["id", "track_title", "artist_name"]], on="id")
    fz = m[m["match_type"] != "exact"].copy()
    fz["band"] = pd.cut(fz["score"], [74.9, 80, 85, 90, 95, 100])
    smp = fz.groupby(["match_type", "band"], observed=True).sample(
        frac=1, random_state=seed
    ).groupby(["match_type", "band"], observed=True).head(n_per_band)  # fmt: skip
    smp = smp.assign(hot_title=smp["song_key"].map(hs["title"]),
                     hot_artist=smp["song_key"].map(hs["artist"]))  # fmt: skip
    cols = ["id", "match_type", "band", "score", "track_title", "artist_name", "hot_title",
            "hot_artist"]  # fmt: skip
    smp[cols].to_csv(DATA / "hot100_fuzzy_sample.csv", index=False)
    print(fz.groupby(["match_type", "band"], observed=True).size().to_string())

    mg = pd.read_parquet(DATA / "mcgill_songs.parquet").set_index("id")
    mm = match(songs, _targets_mcgill()).merge(songs[["id", "track_title", "artist_name"]], on="id")
    mm = mm.assign(
        mc_title=mm["song_key"].map(mg["title"]), mc_artist=mm["song_key"].map(mg["artist"])
    )
    mm.to_csv(DATA / "mcgill_candidates.csv", index=False)
    print(mm["match_type"].value_counts().to_string())


def build() -> dict:
    songs = titled_songs()
    hm = accept(match(songs, _targets_hot100()))
    hs = pd.read_parquet(DATA / "hot100_songs.parquet")
    hm = hm.merge(hs[["song_key", "first_chart_date", "peak", "weeks", "debut_rank"]],
                  on="song_key")  # fmt: skip
    hm = hm.rename(columns={"song_key": "hot100_key", "match_type": "hot100_match",
                            "score": "hot100_score", "first_chart_date": "hot100_first_date",
                            "peak": "hot100_peak", "weeks": "hot100_weeks",
                            "debut_rank": "hot100_debut_rank"})  # fmt: skip

    mc = accept(match(songs, _targets_mcgill()))
    rej_path = Path("config/mcgill_rejects.json")  # hand-check: ids judged wrong
    rejects = set(json.loads(rej_path.read_text())) if rej_path.exists() else set()
    mc = mc[~mc["id"].isin(rejects)]
    mc = mc.rename(columns={"song_key": "mcgill_id", "match_type": "mcgill_match",
                            "score": "mcgill_score"})  # fmt: skip

    f = pd.read_parquet(DATA / "songs_filtered.parquet")
    f = f[f["kept"]].drop(columns=["kept", "drop_reason", "dup_of", "n_changes"])
    meta = pd.read_parquet(DATA / "song_meta.parquet").drop(
        columns=["hot100_key", "hot100_first_date", "hot100_peak", "hot100_weeks", "artist_charted"]
    )
    cn = pd.read_parquet(DATA / "chordonomicon.parquet", columns=["id", "spotify_genres"])
    keys = pd.read_parquet(DATA / "chordonomicon_keys.parquet").drop(columns=["n_changes"])
    ms = pd.read_parquet(DATA / "measures_chordonomicon.parquet").rename(
        columns={"short": "under_window"}  # fewer chord changes than one 32-chord window
    )
    df = (
        f.merge(meta, on="id", how="left")
        .merge(cn, on="id", how="left")
        .merge(keys, on="id", how="left")
        .merge(ms, on="id", how="left")
        .merge(hm, on="id", how="left")
        .merge(mc, on="id", how="left")
    )
    # Hot 100 debut can only move a date earlier (P09 rule); refresh with the fuzzy matches.
    deb = pd.to_datetime(df["hot100_first_date"]).dt.year.astype("Int64")
    earlier = deb.notna() & (df["year_corrected"].isna() | (deb < df["year_corrected"]))
    df.loc[earlier, "year_corrected"] = deb[earlier]
    df.loc[earlier, "year_source"] = "hot100"
    # Chordonomicon can also be too *early* (~1.4% of Hot 100 songs). When MusicBrainz and the
    # Hot 100 debut both say more than a year later, trust them (P11 check).
    mby = pd.to_numeric(df["mb_date"].astype("string").str[:4], errors="coerce").astype("Int64")
    later = pd.concat([mby, deb], axis=1).min(axis=1).astype("Int64")
    too_early = (
        mby.notna() & deb.notna() & df["release_year"].notna()
        & (df["release_year"] < mby - 1) & (df["release_year"] < deb - 1)
    ).fillna(False)  # fmt: skip
    df.loc[too_early, "year_corrected"] = later[too_early]
    df.loc[too_early, "year_source"] = "mb+hot100"
    df["cn_date_too_early"] = too_early
    df["year_shift"] = (df["release_year"] - df["year_corrected"]).astype("Int64")
    df["date_checked"] = df["date_checked"] | df["hot100_key"].notna()
    df["date_uncertain"] = df["date_uncertain"] & ~df["date_checked"]
    df["year"] = df["year_corrected"]
    df["in_window"] = df["year"].between(1955, 2023).fillna(False).astype(bool)
    df["on_hot100"] = df["hot100_key"].notna()
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUT, index=False)

    rep = {
        "rows": len(df),
        "in_window": int(df["in_window"].sum()),
        "hot100_by_type": df["hot100_match"].value_counts().to_dict(),
        "hot100_distinct_songs": int(df["hot100_key"].nunique()),
        "mcgill_by_type": df["mcgill_match"].value_counts().to_dict(),
        "mcgill_distinct_songs": int(df["mcgill_id"].nunique()),
        "mcgill_rejected_by_hand": len(rejects),
        "cn_date_too_early_fixed": int(df["cn_date_too_early"].sum()),
    }
    (DATA / "joins_report.json").write_text(json.dumps(rep, indent=2))
    print(json.dumps(rep, indent=2))
    return rep


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "sample":
        sample()
    else:
        build()
